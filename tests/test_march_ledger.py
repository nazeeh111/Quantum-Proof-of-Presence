"""Check the released receipt clocks and use synthetic cases at the boundaries."""

import copy
import gzip
import json
import unittest
from collections import Counter
from fractions import Fraction

from scripts import march_ledger as m


class Analysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = json.loads((m.OUT / "paired-delivery.json").read_bytes())
        with gzip.open(m.OUT / "paired-delivery.json.gz") as f:
            cls.book = json.load(f)

    def test_closed(self):
        r = m.audit(m.PAIR)
        self.assertEqual(r["looks_and_misses"], [[180, 2], [280, 3]])
        self.assertEqual(r["risk_upper_ppt"], 49274447032)
        self.assertFalse(r["qualified"])
        self.assertEqual(r["rank"], 274)
        comparison = r["comparisons"]["completed vs paper_stop"]
        self.assertEqual(comparison["ideal_reference_floor_ns"], 167982200000)
        self.assertEqual(comparison["certain_before_reference_release"], 278)
        self.assertEqual(comparison["empirical_rank_lead_over_floor_ns"], 18337057082)
        self.assertEqual(
            r["methods"][m.PART]["seconds"][160], [160, 277, 279, 923027, 1000000]
        )
        self.assertEqual(
            r["comparisons"]["completed vs paper_stop"]["empirical_rank_gain_ns"],
            [25950998334, 33522735255],
        )

    def test_three_service_release(self):
        report = m.audit(m.TRIPLE)
        self.assertEqual(report["enrolled"], 396)
        self.assertEqual(report["misses"], [6, 95, 158, 266])
        self.assertEqual(report["unknown"], [6, 95, 266])
        self.assertFalse(report["qualified"])
        self.assertEqual(report["risk_upper_ppt"], 28625756934)
        self.assertEqual(report["rank"], 387)
        for name in (m.ADAPT, m.LOCK):
            arm = report["methods"][name]
            self.assertEqual(arm["seconds"][160], [160, 392, 395, 937922, 1000000])
            comp = report["comparisons"][name + " vs " + m.REF]
            self.assertEqual(comp["certain_leads"], 393)
            self.assertEqual(comp["certain_before_reference_release"], 393)
        pair = report["comparisons"]["range_adapt vs range_fixed"]
        self.assertEqual(
            [
                pair[k]
                for k in ("certain_leads", "certain_losses", "overlap", "unknown")
            ],
            [94, 185, 114, 3],
        )
        self.assertEqual(pair["empirical_rank_gain_ns"], [-1153044236, 17410889])

    def test_joint_miss_counts_through_receipt(self):
        with gzip.open(m.OUT / "triples.json.gz") as f:
            book = json.load(f)
        row = book["records"][158]
        self.assertFalse(row["interrupted"])
        for key in (m.ADAPT, m.LOCK):
            arm = row["arms"][key]
            self.assertLess(arm["published"], 156 * m.NS)
            self.assertGreater(
                min(arm["receipt_ns"], arm["utc_elapsed_ns"]), 161 * m.NS
            )
        final = m.inputs(
            "data/triple-interruption-266.json",
            "7d18a6196c59d7398b6f8b6dc9a5d83f0a1e6a9de3fca0e297956c186e533410",
        )
        m.check_incident(book, m.TRIPLE, final)
        book["records"][266]["arms"].pop(m.ADAPT)
        with self.assertRaisesRegex(ValueError, "interrupted assignment"):
            m.check_incident(book, m.TRIPLE, final)

    def test_native_release(self):
        r = m.audit(m.NATIVE)
        self.assertEqual(r["rank"], 137)
        self.assertEqual(r["misses"], [46, 52, 89])
        self.assertEqual(r["unknown"], r["misses"])
        self.assertFalse(r["qualified"])
        self.assertEqual(r["risk_upper_ppt"], 39883666362)
        self.assertEqual(
            r["methods"][m.ADAPT]["seconds"][390], [390, 137, 140, 851609, 1000000]
        )
        comp = r["comparisons"]["range_adapt vs paper_stop"]
        self.assertEqual(comp["certain_leads"], 137)
        self.assertEqual(comp["certain_before_reference_release"], 137)
        self.assertEqual(comp["empirical_rank_lead_over_floor_ns"], 42762302401)
        self.assertEqual(comp["paired_gain_lower_ns"], 49005502428)
        self.assertEqual(comp["empirical_rank_gain_ns"], [49554034383, 87389181060])

    def test_interruption_identity_and_partial_arm(self):
        row = {"index": 0, "interrupted": True, "arms": {"test": {"bytes": 8}}}
        book = {"records": [row]}
        lock = {"index": 0, "retained": ["test"], "row_sha256": m.sha(m.encode(row))}
        m.check_incident(book, m.TRIPLE, lock)
        m.check_incident({"rows": [row]}, m.NATIVE, lock)
        for other in (
            [],
            [dict(row, interrupted=False)],
            [dict(row, index=1)],
            [dict(row, arms={})],
            [dict(row, arms={"test": {"bytes": 9}})],
            [dict(row, arms={"test": {"bytes": 8}, "extra": {}})],
        ):
            with self.assertRaises(ValueError):
                m.check_incident({"records": other}, m.TRIPLE, lock)

    def test_changed_dispatch_or_identity(self):
        for key, value in (
            ("index", False),
            ("interrupted", True),
            ("mode", "ready"),
            ("order", [m.REF, m.PART]),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                row = dict(self.book["records"][0])
                row[key] = value
                m.inspect(m.PAIR, dict(self.book, records=[row]), self.summary)
        arm = copy.deepcopy(self.book["records"][0]["arms"][m.REF])
        arm["identity"]["status"] = "TIMEOUT"
        self.assertRaisesRegex(
            ValueError,
            "decision",
            m.stages,
            arm,
            m.decisions(m.PAIR)[m.REF],
            m.REF,
            False,
        )

    def test_deadline_charges_the_whole_last_packet(self):
        v = copy.deepcopy(self.book["records"][0]["arms"][m.PART])
        identity = m.decisions(m.PAIR)[m.PART]
        # The score can cross 598 positions inside this packet. The read still waits.
        v["test"][-1][:2] = [138 * m.NS - 2, 138 * m.NS - 1]
        self.assertRaisesRegex(
            ValueError, "premature packet", m.stages, v, identity, m.PART, False
        )

    def test_link_and_overlap(self):
        identity = m.decisions(m.NATIVE)[m.ADAPT]

        def mark(i):
            t = i * 2500000000 + 27000000
            return [t - 5, t, t, t + 1]

        v = {
            "identity": identity,
            "calibration": [mark(i) for i in range(1, 21)],
            "test": [mark(i) for i in range(21, 140)],
            "spawn": 0,
            "release": 2,
            "arrival": 1,
            "build": [20, 5 * m.NS],
            "calibrated": 51 * m.NS,
            "fitted": 51 * m.NS,
            "registered": 52 * m.NS,
            "published": 348 * m.NS,
            "receipt_ns": 349 * m.NS,
            "utc_elapsed_ns": 349 * m.NS,
        }
        parts, compile_time, overlap = m.stages(v, identity, m.ADAPT, True)
        self.assertEqual(sum(parts.values()), 349 * m.NS)
        self.assertLess(overlap, compile_time)
        self.assertEqual(overlap, 5 * m.NS - v["calibration"][0][0])
        v["test"][-1][1] -= 1
        self.assertRaisesRegex(
            ValueError, "premature packet", m.stages, v, identity, m.ADAPT, True
        )

    def test_indeterminate_and_timeout(self):
        self.assertEqual(m.bracket(10_000_001, 12_000_000), (8998801, 13001200))
        self.assertRaises(ValueError, m.bracket, True, 1)
        r = m.panel([(0, None), (m.NS, m.NS), (None, None)], 2)
        self.assertEqual(r["target_ns"], [None, None])
        self.assertEqual(r["seconds"][0][:3], [0, 0, 1])
        self.assertEqual(r["seconds"][1][:3], [1, 1, 2])

    def test_errors_rank_and_design(self):
        self.assertEqual(m.outcome(m.NATIVE, [], 140)[:2], (True, [39883666362]))
        self.assertEqual(
            m.outcome(m.TRIPLE, [2, 5, 88], 396)[:2], (True, [28625756934])
        )
        self.assertFalse(m.outcome(m.TRIPLE, [0, 1, 2, 3], 396)[0])
        self.assertRaises(ValueError, m.outcome, m.TRIPLE, [], 395)
        self.assertRaises(ValueError, m.outcome, m.PAIR, [], 280)
        self.assertRaises(ValueError, m.outcome, m.PAIR, [34], 180)
        self.assertTrue(m.outcome(m.PAIR, [34], 280)[0])
        self.assertTrue(m.outcome(m.PAIR, [4, 6], 348)[0])
        self.assertEqual(
            set(Counter(tuple(m.order(m.TRIPLE, i)) for i in range(396)).values()), {66}
        )
        self.assertEqual(
            m.panel([(i, i) for i in range(1, 397)], 0)["target_ns"], [387, 387]
        )

    def test_direct_probability_endpoint_rounding(self):
        for n in (9, 140, 396):
            for k in (0, 1, n // 2, n - 1, n):
                for a, b in m.RATIOS:
                    z = m.limit(n, k, a, b)

                    def value(j, a=a, b=b, n=n):
                        return (1 + (Fraction(a, b) - 1) * Fraction(j, m.PPM)) ** n

                    target = Fraction(a, b) ** k / m.INVERSE
                    if (a > b and z > 0) or (a < b and z < m.PPM):
                        self.assertLessEqual(value(z), target)
                        self.assertGreaterEqual(value(z + (1 if a > b else -1)), target)
                lo, hi = m.band(n, k, k)
                self.assertLessEqual(lo * n, m.PPM * k)
                self.assertGreaterEqual(hi * n, m.PPM * k)
