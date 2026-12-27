"""Lattice certificate, exact tariff, filtration and probability controls."""

import copy
import gzip
import io
import json
import struct
import tempfile
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

import check
import stake_check as verify
from qpv import lab
from qpv.core import UNIT, digest, wire
from scripts import stake_bounds as bound
from scripts import stake_demo as demo
from scripts import stake_forward as forward
from scripts import stake_issue as issuer
from scripts import stake_math as calc

DIR = Path(__file__).resolve().parents[1] / "results"


class Stakes(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.root.cleanup)
        self.home = Path(self.root.name)
        self.table = DIR / "stake-peak.bin.gz"
        self.plan, self.raw = demo.control("peak", "last")

    def simulate(self, plan, raw, table):
        return issuer.stream(plan, io.BytesIO(raw), issuer.prepare(plan, table))

    def save(self, p, cert, tape, trace):
        paths = [self.home / t for t in ("plan", "trace", "receipt", "tape")]
        for path, val in zip(paths, (wire(p), trace, wire(cert), tape), strict=True):
            path.write_bytes(val)
        return (*paths[:3], self.table, paths[3], digest(wire(p)))

    def test_changing_stakes_and_neighbors(self):
        for mode in ("peak", "joint"):
            table = DIR / ("stake-" + mode + ".bin.gz")
            result = []
            for name in ("last", "next"):
                plan, raw = demo.control(mode, name)
                cert, record, trace = self.simulate(plan, raw, table)
                call = list(self.save(plan, cert, record, trace))
                call[3] = table
                self.assertEqual(verify.verify(*call), cert)
                self.assertEqual(cert["max_total_standard_robustness"], 480)
                self.assertLessEqual(
                    cert["grid_log_lower_ticks"], cert["bell_log_lower_ticks"]
                )
                self.assertGreater(
                    len({x // 2 for x in trace[: cert["bell_slots"]]}), 1
                )
                result.append((cert, trace, record))
            a, b = result
            self.assertEqual((a[0]["status"], b[0]["status"]), ("CROSSING", "TIMEOUT"))
            self.assertEqual(a[0]["setting_rank"] + 1, b[0]["setting_rank"])
            t = a[0]["bell_slots"]
            self.assertEqual(a[1][:t], b[1][:t])
            self.assertEqual(a[2][: 38 * t], b[2][: 38 * t])

    def test_no_lookahead_and_spent_abort(self):
        p, raw = demo.control("peak", "early")
        policy = issuer.prepare(p, self.table)

        class Limit(io.BytesIO):
            def read(self, n):
                if n != 38 or self.tell() >= 38 * 1599:
                    raise AssertionError("read through stop")
                return super().read(n)

        cert, raw, trace = issuer.stream(p, Limit(raw), policy)
        self.assertEqual((cert["consumed"], len(trace)), (1599, 1599))
        plan = self.home / "registered"
        path = self.home / "cut"
        plan.write_bytes(wire(self.plan))
        path.write_bytes(self.raw[:-1])
        ledger = self.home / "ledger"
        with self.assertRaises((ValueError, EOFError)):
            issuer.run(
                plan,
                path,
                self.home / "job",
                ledger,
                digest(wire(self.plan)),
                self.table,
            )
        path.write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError, "reuse"):
            issuer.run(
                plan,
                path,
                self.home / "again",
                ledger,
                digest(wire(self.plan)),
                self.table,
            )
        for q in ("job", "again"):
            self.assertFalse((self.home / q / "certificate.json").exists())

    def test_mutations_and_unordered_data(self):
        c, raw, act = self.simulate(self.plan, self.raw, self.table)
        paths = self.save(self.plan, c, raw, act)
        self.assertEqual(verify.verify(*paths), c)
        for k, v in (
            ("risk_denominator", 2**63),
            ("max_total_standard_robustness", 479),
            ("debit_upper_ticks", 0),
            ("grid_log_lower_ticks", c["grid_log_lower_ticks"] + 1),
            ("enclosure", None),
            ("observed_enclosure", None),
            ("setting_rank", 0),
        ):
            self.assertRaises(
                ValueError,
                verify.verify,
                *self.save(self.plan, dict(c, **{k: v}), raw, act),
            )
        for stream in (
            raw[:-1],
            raw[:-38],
            raw + raw[:38],
            raw[38:] + raw[:38],
            raw[:8] + b"\2" + raw[9:],
        ):
            self.assertRaises(
                ValueError, verify.verify, *self.save(self.plan, c, stream, act)
            )
        forged = bytes([act[0] ^ 2]) + act[1:]
        self.assertRaises(
            ValueError, verify.verify, *self.save(self.plan, c, raw, forged)
        )
        self.assertRaises(ValueError, verify.verify, *paths[:-1], "0" * 64)

    def test_missing_and_late_replies(self):
        original = self.simulate(self.plan, self.raw, self.table)
        changed = bytearray(self.raw)
        t = original[0]["bell_slots"]
        for j in range(t):
            # The unscored port is past its gate or absent on every row.
            base = j * lab.TAG.size
            y = changed[base + 9] ^ changed[base + 10]
            changed[base + 13 - y] ^= 1
        for j in range(t, len(changed) // 38):
            changed[38 * j + 11] ^= 1
        cert, raw, trace = self.simulate(self.plan, bytes(changed), self.table)
        self.assertEqual(original[2], trace)
        self.assertEqual(original[0]["status"], cert["status"])
        self.assertNotEqual(original[0]["prefix_sha256"], cert["prefix_sha256"])
        self.assertEqual(verify.verify(*self.save(self.plan, cert, raw, trace)), cert)

    def test_plan_grammar(self):
        for key, v in (
            ("expected_slots", 5430),
            ("arm", "basic"),
            ("tariff", "joint"),
            ("slots", 2),
            ("block", True),
            ("prior", [1] * 32),
            ("action_sha256", "1" * 64),
            ("evidence", "laboratory"),
            ("extension", "range"),
            ("schedule", "anytime"),
            ("version", "bell-finish/1"),
        ):
            with self.subTest(key=key):
                bad = dict(self.plan, **{key: v})
                self.assertRaises(ValueError, issuer.prepare, bad, self.table)
                self.assertRaises(ValueError, verify.read_plan, bad, self.table)
        bad = copy.deepcopy(self.plan)
        bad["candidates"][2] = [2 * i for i in bad["candidates"][2]]
        self.assertRaises(ValueError, issuer.prepare, bad, self.table)
        self.assertRaises(ValueError, verify.read_plan, bad, self.table)

    def test_table_payload_and_insufficient_payment(self):
        p = self.plan
        table = bytearray(gzip.decompress(self.table.read_bytes()))
        path = self.home / "changed.gz"
        for val in (table[:-1], table + b"\0", b"\xff" * 4 + table[4:]):
            path.write_bytes(gzip.compress(val, mtime=0))
            bad = dict(p, action_sha256=digest(val))
            self.assertRaises(ValueError, issuer.prepare, bad, path)
            self.assertRaises(ValueError, verify.read_plan, bad, path)
        c, raw, trace = self.simulate(p, self.raw, self.table)
        g = verify.read_plan(p, self.table)
        d = c["setting_slots"]
        j = c["loss_index"] - g.offset(c["bell_slots"])
        struct.pack_into("<I", table, 4 * ((d - 1) * g.width + j - 1), g.k + 8**d - 1)
        path.write_bytes(gzip.compress(table, mtime=0))
        self.assertRaises(ValueError, issuer.prepare, p, path)
        self.assertRaises(ValueError, verify.read_plan, p, path)
        bad = dict(p, action_sha256=digest(table))
        self.assertRaisesRegex(ValueError, "cost", self.simulate, bad, raw, path)
        args = list(self.save(bad, c, raw, trace))
        args[3] = path
        self.assertRaisesRegex(ValueError, "unfunded", verify.verify, *args)


class Price(unittest.TestCase):
    def test_ratio_and_breakpoint(self):
        c = F(77, 500)
        a, b = 1 + c / 2, 1 - 3 * c / 2
        for t in (959, 960, 961, 5412):
            q = min(F(1), F(3, 4) + F(240, t))
            div = 1 + c * min(F(1, 2), F(480, t))
            self.assertEqual(div, q * a + (1 - q) * b)
            for j in (0, 1, t // 4):
                self.assertEqual(
                    a ** (t - j) * b**j / div**t,
                    (b / a) ** j / (1 - (1 - b / a) * (1 - q)) ** t,
                )

    def test_universal_immediate_upper(self):
        with localcontext() as ctx:
            ctx.prec = 70
            for t in (960, 961, 1300, 2000, 4017, 5411, 5438):
                q = min(Decimal(1), Decimal("0.75") + Decimal(240) / t)
                for j in (0, 1, 100, t // 8, t // 6, 950, t):
                    u = Decimal(t - j) / t
                    x = -64 * Decimal(2).ln()
                    if u > q:
                        x += t * u * (u / q).ln()
                        if u < 1:
                            x += t * (1 - u) * ((1 - u) / (1 - q)).ln()
                    self.assertGreaterEqual(bound.above(t, j), x * UNIT)
                    self.assertLessEqual(bound.below(t, j), x * UNIT)

    def test_log_and_grid_conservatism(self):
        for d in range(1, 7):
            for k in (1, 2, 3, 8**d - 1, 8**d // 2):
                v = forward.lower_log(8**d, k)
                with localcontext() as ctx:
                    ctx.prec = 60
                    self.assertLessEqual(v, (Decimal(8**d) / k).ln() * UNIT)
        for name in ("peak", "joint"):
            b = calc.design(name)
            a, v = b["log_ticks"][0]
            for rates, moves in zip(b["log_ticks"], b["moves"], strict=True):
                for g, h in zip(rates, moves, strict=True):
                    self.assertLessEqual(a * b["mesh"] - h * (a - v), g * b["mesh"])
                    self.assertGreater(a * b["mesh"] - (h - 1) * (a - v), g * b["mesh"])
            self.assertEqual(b["moves"][0], [0, b["mesh"]])

    def test_stated_probabilities(self):
        bounds = check.single(DIR / "stake-bounds.json")[0]
        numbers = check.single(DIR / "stake-policy.json")[0]
        separate = json.loads((DIR / "stake-forward.json").read_bytes())
        for kind, u, v in (("switch", 5411, 5412), ("ordinary", 5438, 5439)):
            self.assertEqual(
                [bounds[kind + "_" + i]["slots"] for i in ("upper", "lower")], [u, v]
            )
            self.assertLess(bounds[kind + "_upper"]["power_ppt"], 977250000000)
            self.assertGreaterEqual(bounds[kind + "_lower"]["power_ppt"], 977250000000)
        for kind, n in (("peak", 5431), ("joint", 5409)):
            self.assertEqual(numbers[kind]["horizon"], n)
            self.assertGreaterEqual(
                separate[kind]["lower_ppt"], numbers[kind]["probability_lower_ppt"]
            )
            self.assertGreaterEqual(
                numbers[kind]["probability_lower_ppt"], 977250000000
            )
            self.assertGreater(separate[kind]["least_extra_ticks"], 0)
            self.assertEqual(
                sum(numbers[kind]["action_counts"]), numbers[kind]["width"] * 400
            )
