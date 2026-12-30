"""Positive and negative tilts, pilot isolation, held-out roles and packet replay."""

import copy
import io
import math
import unittest
from fractions import Fraction as F
from unittest.mock import patch

import check
import visibility_check as verify
from qpv import core, lab
from scripts import channel
from scripts import visibility as rule
from scripts import visibility_study as study


class Contrast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p, raw = check.single(rule.PLAN)
        cls.pin = core.digest(raw)

    def test_model(self):
        self.assertEqual(self.pin, study.PIN)
        self.assertEqual(core.wire(rule.design()), core.wire(self.p))
        verify.verify(self.p, self.pin)
        a, b, c = verify.error_controls()
        self.assertTrue(F(86, 10**5) < a < F(87, 10**5))
        self.assertTrue(F(57, 10**6) < b < F(58, 10**6))
        self.assertTrue(F(8306, 10**10) < c < F(8307, 10**10))
        t = self.p["witnesses"]
        self.assertLessEqual(t[2]["r"], verify.GRID)
        self.assertLess(max(t[3]["bound_ticks"], t[4]["bound_ticks"]), 55 * 10**12)
        self.assertLess(c + F(t[2]["bound_ticks"], core.UNIT), F(831, 10**9))
        for j, error in enumerate((a, b)):
            self.assertLess(error + F(t[j]["bound_ticks"], core.UNIT), F(91, 4000))

    def test_tail(self):
        for trial in range(4, 22):
            p = F(1, 4)
            for k in range(1 + trial // 4, trial + 1):
                exact = sum(
                    F(math.comb(trial, j)) * p**j * (1 - p) ** (trial - j)
                    for j in range(k, trial + 1)
                )
                self.assertGreaterEqual(verify.tail(trial, k, p), exact)
                self.assertEqual(verify.tail(trial, k, p, trial - k + 1), exact)

    def test_coupled_receivers(self):
        # Independent per-lane analytic marginal by enumerating both z values.
        for h in (F(63, 64), F(15, 16)):
            total = sum(
                q
                for j, q in enumerate(
                    channel.distribution(
                        F(63, 64), F(1173, 2048), h, (F(12, 13), F(5, 13))
                    )
                )
                if j & 2 == 0 and bool(j & 4) != bool(j & 24)
            )
            got = 2 * total
            self.assertEqual(
                got, (1 - h * F(12, 13) * (1 - F(1, 64) * F(875, 2048))) / 2
            )

    def test_recomputed_digest_cannot_authorize_wrong_bound(self):
        for key in (
            "deadlines",
            "selector",
            "budget",
            "model",
            "comparison_class",
            "witnesses",
            "tables",
        ):
            q = copy.deepcopy(self.p)
            if key == "tables":
                q[key]["F"][9] += 1
            elif key == "witnesses":
                q[key][0]["r"] -= 5000
            elif key in ("selector", "deadlines"):
                q[key][-1] += 1
            else:
                q[key] = 0
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify.verify(q, core.digest(core.wire(q)))
        for j in range(5):
            q = copy.deepcopy(self.p)
            q["witnesses"][j]["bound_ticks"] = 1
            self.assertRaises(ValueError, verify.verify, q)

    def test_boundaries(self):
        for k, m, expected in ((5900, 340, "D"), (5900, 341, "F"), (5899, 0, "F")):
            cells = bytes([4]) * m + bytes(k - m) + bytes([2]) * (12500 - k)
            self.assertEqual(rule.select(cells), [expected, k, m])
            self.assertEqual(rule.select(cells), verify.pilot(cells))
        # Extra opportunities after the quota cannot influence the selection.
        self.assertEqual(rule.select(bytes(5900) + bytes([4]) * 6600), ["D", 5900, 0])

    def test_stream_and_checker(self):
        spool = io.BytesIO()
        src = channel.Simulator(channel.model(), 6541)
        with patch.object(rule, "select", wraps=rule.select) as select:
            record = rule.issue(self.p, src, spool)
            select.assert_called_once()
        self.assertEqual(record["consumed"], 400000)
        self.assertEqual(src.position, 400000)
        self.assertEqual(record["selection"], ["D", 5900, 288])
        spool.seek(0)
        self.assertEqual(record, verify.evidence(self.p, self.pin, spool))
        for bad in (
            spool.getvalue()[:-1],
            spool.getvalue() + b"\x00",
            b"\xff" + spool.getvalue()[1:],
        ):
            self.assertRaises(
                ValueError, verify.evidence, self.p, self.pin, io.BytesIO(bad)
            )

    def test_pilot_only_then_timed(self):
        # A correct pilot answers x=u=v=0. One prior sole click per later
        # scoring slot. A late second port is mapped to zero by both readers.
        data = b"".join(
            lab.TAG.pack(
                i,
                0,
                0,
                0,
                1,
                1,
                1,
                1291000,
                1429000,
                1750000,
                1860000,
                2341800,
                2209501,
            )
            for i in range(37500)
        )
        sink = io.BytesIO()
        r = rule.issue(self.p, io.BytesIO(data), sink, timed=True)
        self.assertEqual(r["consumed"], 25000)
        self.assertEqual(r["active"], 12499)
        self.assertEqual(r["selection"], ["D", 5900, 0])
        sink.seek(0)
        self.assertEqual(r, verify.evidence(self.p, self.pin, sink, True))
        self.assertRaises(
            ValueError, verify.evidence, self.p, self.pin, io.BytesIO(data[38:]), True
        )

    def test_pair_reader(self):
        # Without using any reserved seed, check full denominators and failures.
        rows = []
        for i in range(70000, 70064):
            pair = []
            for model in range(2):
                hit = 25000 if model == 0 else 0
                arm = {
                    "selection": ["D", 5900, 0],
                    "disagreements": 2500,
                    "hits": [hit, 0, 0],
                    "log_ticks": [10**18 if hit else 0, 0, 0],
                    "pilot_sha256": "0" * 64,
                    "counts_sha256": "1" * 64,
                }
                if i in study.CONTROL:
                    arm["control"] = ["0" * 64, "1" * 64]
                pair.append(arm)
            rows.append({"id": i, "words_sha256": "2" * 64, "pair": pair})
        result = study.analyze(rows)
        self.assertEqual(result["joint"], 0)
        self.assertEqual(result["paired_interval_ppm"][0], 0)
        self.assertEqual(
            result["fog"]["arms"]["contrast"]["restricted_mean_seconds"], "240"
        )
        self.assertEqual(result["finite"]["arms"]["contrast"]["in_time"], 64)
        self.assertEqual(result["fog"]["arms"]["contrast"]["timeouts"], 64)
        self.assertIsNone(result["fog"]["arms"]["original"]["rank63"])
        rows[0]["pair"][1]["disagreements"] -= 1
        self.assertRaises(ValueError, study.analyze, rows)
