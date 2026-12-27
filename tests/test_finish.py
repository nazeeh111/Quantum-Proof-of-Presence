"""Admissibility, terminal authorization, optional spending and proof arithmetic."""

import copy
import io
import json
import tempfile
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import finish_check as check
from qpv import lab
from qpv.core import digest, wire
from scripts import finish as f
from scripts import finish_demo as demo
from scripts import finish_math as calc


class Rules(unittest.TestCase):
    def test_nearest_two_ranks(self):
        info = []
        for kind in ("switch", "neighbor", "fixed", "ordinary", "timeout"):
            plan, tape, _, _, _ = demo.construct(kind)
            cert, raw, trace = f.stream(plan, io.BytesIO(tape))
            self.assertEqual(len(trace), cert["consumed"])
            self.assertEqual(raw, tape[: 38 * len(trace)])
            self.assertEqual(
                cert["status"] == "TIMEOUT", kind in ("timeout", "neighbor")
            )
            self.assertEqual(cert["debit_upper_ticks"], 480 * 152800000000000)
            self.assertEqual(cert["risk_denominator"], 2**64)
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
                home = Path(d)
                files = [home / t for t in ("plan", "trace", "receipt", "raw")]
                for path, b in zip(
                    files, [wire(plan), trace, wire(cert), raw], strict=True
                ):
                    path.write_bytes(b)
                pin = digest(wire(plan))
                self.assertEqual(check.verify(*files, pin), cert)
                self.assertRaises(ValueError, check.verify, *files, "0" * 64)
                for index, b in (
                    (1, trace[:-1]),
                    (2, wire(dict(cert, max_total_standard_robustness=0))),
                    (2, wire(dict(cert, setting_rank=12345))),
                    (3, raw[:-1]),
                    (3, raw + raw[-38:]),
                    (3, raw[:-38] + bytes(38)),
                ):
                    old = files[index].read_bytes()
                    files[index].write_bytes(b)
                    self.assertRaises(ValueError, check.verify, *files, pin)
                    files[index].write_bytes(old)
            info.append(cert)
        a, b = info[:2]
        self.assertEqual(a["setting_rank"] + 1, b["setting_rank"])
        self.assertEqual(a["favorable_leaves"], b["setting_rank"])
        self.assertEqual(a["bell_slots"], 5427)
        self.assertEqual(a["setting_slots"], 6)
        self.assertEqual(a["enclosure"], b["enclosure"])
        self.assertNotEqual(a["observed_enclosure"], a["enclosure"])
        self.assertEqual(info[3]["consumed"], 1599)

    def test_registration_spent_on_abort(self):
        plan, raw, *_ = demo.construct("ordinary")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            root = Path(d)
            spec = root / "plan"
            tape = root / "tags"
            spec.write_bytes(wire(plan))
            token = digest(wire(plan))
            tape.write_bytes(raw[:38])
            self.assertRaises(
                ValueError, f.run, spec, tape, root / "short", root / "job", token
            )
            tape.write_bytes(raw)
            self.assertRaisesRegex(
                ValueError,
                "attempt",
                f.run,
                spec,
                tape,
                root / "retry",
                root / "job",
                token,
            )
            self.assertFalse((root / "short/certificate.json").exists())

    def test_switch_before_new_digits_and_missing_settings(self):
        plan, raw, d, k, *_ = demo.construct("switch")
        n = plan["expected_slots"] - d
        cert, _, _ = f.stream(plan, io.BytesIO(raw))
        changed = bytearray(raw)
        for j in range(n, n + d):
            changed[38 * j + 11] ^= 1
        other, _, _ = f.stream(plan, io.BytesIO(changed))
        self.assertEqual(other["favorable_leaves"], k)
        self.assertEqual(other["status"], cert["status"])
        self.assertNotEqual(other["prefix_sha256"], cert["prefix_sha256"])
        changed[38 * n + 8] = 2
        self.assertRaises(ValueError, f.stream, plan, io.BytesIO(changed))
        short = io.BytesIO(raw[: -lab.TAG.size])
        self.assertRaises(ValueError, f.stream, plan, short)

    def test_both_plan_grammars(self):
        plan = demo.plan("switch")
        for mode in (
            "double",
            "overpay",
            "duplicate",
            "changed",
            "seventh",
            "malformed",
            "swap",
        ):
            bad = copy.deepcopy(plan)
            rules = bad["terminal"]["rules"]
            if mode == "double":
                bad["candidates"][0] = [x * 2 for x in bad["candidates"][0]]
            if mode == "overpay":
                rules[0][2] = 7
            if mode == "duplicate":
                rules.append(rules[0])
            if mode == "changed":
                bad["expected_slots"] += 1
            if mode == "seventh":
                rules[0][0] = 7
            if mode == "malformed":
                rules[-1][2] = True
            if mode == "swap":
                bad["arm"] = "basic"
            with self.subTest(mode=mode):
                self.assertRaises(ValueError, f.prepare, bad)
                self.assertRaises(ValueError, check.schedule, bad)

    def test_prefix_no_readahead(self):
        class Exact(io.BytesIO):
            def read(self, n):
                if self.tell() + n > 38 * 1599:
                    raise ValueError("asked for the next slot")
                return super().read(n)

        p, raw, *_ = demo.construct("ordinary")
        cert, _, _ = f.stream(p, Exact(raw))
        self.assertEqual(cert["status"], "CROSSING")

    def test_packed_variant(self):
        p, raw, *_ = demo.construct("switch")
        p["evidence"] = "packed-replay"
        tape = lab.convert(raw, 0, p["geometry"])
        cert, capture, trace = f.stream(p, io.BytesIO(tape))
        self.assertEqual(cert["setting_slots"], 6)
        self.assertEqual(capture, tape)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            files = [Path(d) / t for t in ("plan", "trace", "receipt", "raw")]
            for path, b in zip(
                files, [wire(p), trace, wire(cert), capture], strict=True
            ):
                path.write_bytes(b)
            self.assertEqual(check.verify(*files, digest(wire(p))), cert)
            tail = capture[:-1] + bytes([64])
            files[-1].write_bytes(tail)
            self.assertRaises(ValueError, check.verify, *files, digest(wire(p)))


class Arithmetic(unittest.TestCase):
    def test_positive_log_and_exponential_enclosures(self):
        with localcontext() as ctx:
            ctx.prec = 72
            for amount in (0, 1, 10**15 // 3, 10**15, 3 * 10**15, 18 * 10**15):
                x = Decimal(-amount) / calc.UNIT
                true = x.exp() * calc.M
                self.assertLessEqual(calc.exp_fixed(-amount, False), true)
                self.assertGreaterEqual(calc.exp_fixed(-amount, True), true)
            for d in range(1, 7):
                for k in (1, 7, 8**d - 1, 8**d // 2):
                    value = (Decimal(8**d) / k).ln() * calc.UNIT
                    self.assertLessEqual(check.multiplier_floor(k, d), value)
                    self.assertLess(value - check.multiplier_floor(k, d), 20)

    def test_real_bound_at_extreme_loss_counts(self):
        with localcontext() as ctx:
            ctx.prec = 56
            h = 64 * Decimal(2).ln()
            for n in [960, 1500, 3000, 5432, 5434]:
                for j in [0, 1, 100, n // 10, n // 2, n - 1, n]:
                    for k in (0, 33, 382, 1151, 1974):
                        c = Decimal(k) / 3000
                        x = (
                            (n - j) * (1 + c / 2).ln()
                            + j * (1 - 3 * c / 2).ln()
                            - 480 * c
                            - h
                        )
                        self.assertLessEqual(x * calc.UNIT, calc.majorant(n, j))
        self.assertLessEqual(calc.majorant(5434, 930), -18 * calc.UNIT)
        with self.assertRaisesRegex(ValueError, "loss tail"):
            calc.price(5432, upper=True, limit=844)

    def test_stored_claims(self):
        table = json.loads(calc.REPORT.read_bytes())
        for k in (
            "any_upper",
            "ordinary_upper",
            "one_upper",
            "two_upper",
            "short_prefix_upper",
        ):
            self.assertLess(table[k]["picounits"], calc.TARGET)
        for k in ("any_witness", "two_witness"):
            self.assertGreaterEqual(table[k]["picounits"], calc.TARGET)
        self.assertEqual(len(table["any_witness"]["rules"]), 70)
        self.assertEqual(len(table["two_witness"]["rules"]), 12)
        self.assertEqual(Fraction(*table["stake"]), calc.RATE)
