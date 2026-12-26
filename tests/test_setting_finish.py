"""Check the early rule's information order, exact pricing and raw certificate."""

import copy
import importlib.util
import io
import json
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path
from unittest.mock import patch

import setting_check as other
from qpv import lab
from scripts import setting as s
from qpv.core import digest, parse, wire
from scripts import scalar_cdf
from scripts import setting_finish as price


def example(look=1163):
    return s.template("unit-xy", "manufactured", look)


class Price(unittest.TestCase):
    def test_all_ranks_ties_and_tick_conventions(self):
        _, c, g = s.rules(example())
        self.assertEqual((c, g), (price.C, price.GATE))
        lower = price.thresholds(64, Q(1, 8))
        self.assertEqual(len(set(lower)), 64)
        for j, t in enumerate(lower, 1):
            self.assertEqual(g - t, s.winning_ticks(j))
            self.assertEqual(g - t, other.payoff(j))
            self.assertEqual(s.select(t - 1, g), j - 1)
            self.assertEqual(s.select(t, g), j)
            self.assertEqual(s.select(t + 1, g), j)
            wealth = [Q(1, 8) + (Q(56, j) if k < j else 0) for k in range(64)]
            self.assertEqual(sum(wealth), 64)
            self.assertEqual(
                sum(
                    t + (s.winning_ticks(j) if k < j else -3 * s.log_tick(2, 1, True))
                    >= g
                    for k in range(64)
                ),
                j,
            )
            while len(wealth) > 1:
                parents = [sum(wealth[i : i + 4]) / 4 for i in range(0, len(wealth), 4)]
                for i, p in enumerate(parents):
                    self.assertGreater(p, 0)
                    self.assertEqual(sum(x / p for x in wealth[4 * i : 4 * i + 4]), 4)
                wealth = parents

    def test_rounded_and_ideal_rank_counts_differ(self):
        w, _, g = s.rules(example())
        counts = [93, 29_022_937, 604_495, 6_232_186]
        self.assertEqual(sum(counts), s.EARLY - 3)
        score = sum(a * b for a, b in zip(counts, w[:4], strict=True))
        self.assertEqual(g - s.winning_ticks(1), score + 1)
        self.assertEqual(s.select(score, g), 0)
        self.assertEqual(s.log_tick(449, 8) + score, g + 1)

    def test_probability_witnesses(self):
        info = json.loads(scalar_cdf.REPORT.read_bytes())
        self.assertEqual(info["analytic_checks"], scalar_cdf.analytical_bounds())
        self.assertEqual(info["frequency_cover"], scalar_cdf.phase_cover())
        self.assertEqual(info["rows"][3], scalar_cdf.boundary(3))
        self.assertEqual(price.late_bound()["miss_at_most_two_to_minus"], 27)


class Certificate(unittest.TestCase):
    def setUp(self):
        top = s.ROOT / "build"
        top.mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=top, ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.path = [self.work / x for x in ("plan", "trace", "certificate", "tape")]

    def issue(self, p, data):
        files = self.path
        files[0].write_bytes(wire(p))
        source = io.BytesIO(data)
        with files[1].open("xb") as sink, files[3].open("xb") as spool:
            c = s.consume(p, source, sink, spool)
        files[2].write_bytes(wire(c))
        pin = digest(wire(p))
        self.assertEqual(other.verify(*files, pin, True), c)
        return pin, source, c

    def test_prediction_before_digits_no_read_past_hit(self):
        with patch.object(s, "select", wraps=s.select) as select:

            class Boundary(io.BytesIO):
                def read(src, n):
                    if src.tell() == 1160:
                        self.assertEqual(select.call_count, 1)
                        self.assertEqual(n, 3)
                    else:
                        self.assertEqual(select.call_count, 0)
                    return super().read(n)

            src = Boundary(bytes([57]) * 1160 + bytes([2, 0, 3, 255]))
            tr = io.BytesIO()
            cert = s.consume(example(), src, tr, io.BytesIO())
            # Digits 2,0,3 give 35. At this prefix exactly 36 ranks are eligible.
            self.assertEqual((cert["status"], src.tell()), ("CROSSING", 1163))
            draw = json.loads(tr.getvalue().splitlines()[-1])
            self.assertEqual((draw["rank"], draw["winning"]), (35, 36))

    def test_every_byte_and_bet_is_bound(self):
        a, t, c, f = self.path
        pin, src, result = self.issue(
            example(), bytes([57]) * 1160 + bytes(3) + b"\xff"
        )
        self.assertEqual(src.tell(), 1163)
        self.assertEqual(result["consumed"], 1163)
        data = t.read_bytes()
        for bad in (
            data.replace(b'"winning":36', b'"winning":35'),
            data + data,
            data.splitlines(True)[0],
        ):
            t.write_bytes(bad)
            with self.assertRaises(ValueError):
                other.verify(*self.path, pin)
        t.write_bytes(data)
        for field in (
            "risk_denominator",
            "max_total_standard_robustness",
            "debit_ticks",
            "early_score_ticks",
            "gate_ticks",
        ):
            bad = copy.deepcopy(result)
            bad[field] += 1
            c.write_bytes(wire(bad))
            with self.assertRaises(ValueError):
                other.verify(*self.path, pin)
        c.write_bytes(wire(result))
        raw = f.read_bytes()
        for bad in (raw[:-1], raw[:-1] + b"\x08", raw[:-1] + b"\x80", raw + b"\0"):
            f.write_bytes(bad)
            with self.assertRaises(ValueError):
                other.verify(*self.path, pin, True)
        f.write_bytes(raw)
        with self.assertRaises(ValueError):
            other.verify(*self.path, "0" * 64)
        q = parse(a.read_bytes())
        q["early_slots"] += 1
        a.write_bytes(wire(q))
        with self.assertRaises(ValueError):
            other.verify(*self.path, pin)

    def test_no_free_draw_or_reopening_after_missing_bytes(self):
        a, _, _, data = self.path
        led = self.work / "ledger.sqlite"
        p = example()
        a.write_bytes(wire(p))
        pin = digest(wire(p))
        data.write_bytes(bytes([57]) * 1160 + bytes([2, 1, 0]))
        # Rank 36 loses. The continuation is missing, so the attempt is spent.
        with self.assertRaisesRegex(ValueError, "missing"):
            s.run(a, data, self.work / "failed", led, pin)
        self.assertFalse((self.work / "failed/certificate.json").exists())
        data.write_bytes(bytes([57]) * 1160 + bytes(3))
        with self.assertRaisesRegex(ValueError, "attempt reuse"):
            s.run(a, data, self.work / "again", led, pin)

    def test_bad_clock_or_design(self):
        for k, v in (
            ("early_slots", 3),
            ("early_slots", True),
            ("early_slots", 60_000_000),
            ("slots", 2),
            ("prior", [1] * 32),
            ("assumptions", []),
        ):
            p = example()
            p[k] = v
            for fn in (s.rules, other.parse):
                with self.assertRaises(ValueError):
                    fn(p)
        p = example()
        p["geometry"]["offset_ps"] = 10**9
        for fn in (s.rules, other.parse):
            with self.assertRaises(ValueError):
                fn(p)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "timed checker needs NumPy")
    def test_timed_gates_include_reserved_slots(self):
        p = example()
        p["evidence"] = "timed-lab"
        g = p["geometry"]["gates_ps"]

        def word(i):
            # The missing first reply and late second reply on reserved slots
            # both map to zero. The challenger digits remain available.
            return lab.TAG.pack(
                i,
                int(i < 1160),
                0,
                0,
                1,
                1,
                1,
                g[0],
                g[1],
                g[4],
                g[5],
                g[2] if i < 1160 else -1,
                g[3] + int(i >= 1160),
            )

        stream = b"".join(word(i) for i in range(1163))
        pin, _, result = self.issue(p, stream)
        self.assertEqual(result["status"], "CROSSING")
        bad = stream[:-38] + word(1161)
        self.path[3].write_bytes(bad)
        with self.assertRaisesRegex(ValueError, "clock sequence"):
            other.verify(*self.path, pin)
        with self.assertRaisesRegex(ValueError, "gap or malformed choice"):
            s.consume(p, io.BytesIO(bad), io.BytesIO(), io.BytesIO())
