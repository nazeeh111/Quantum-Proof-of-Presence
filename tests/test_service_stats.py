"""Pre-registered time-grid inference with fixed effects and lost receipts."""

import unittest
from fractions import Fraction

from scripts import service_stats as s


def example(i, ref=42, new=9):
    row = {"index": i, "case": "endpoint", "services": {}, "interrupted": False}
    for name, t in zip(s.CHANNELS, (ref, new), strict=True):
        row["services"][name] = {
            "status": "CROSSING",
            "receipt_ns": t * s.NS,
            "utc_elapsed_ns": t * s.NS,
        }
    return row


class TimeGrid(unittest.TestCase):
    def test_budget_and_balance(self):
        self.assertEqual(
            (s.LOW[1] + s.HIGH[1]) * len(s.DEADLINES) + s.GAIN[1], Fraction(1, 20)
        )
        for name in ("endpoint", *s.SECTIONS):
            for j in range(0, 672, 2):
                self.assertEqual(s.order(name, j)[::-1], s.order(name, j + 1))

    def test_never_select_an_earlier_bad_prefix(self):
        rows = [example(j) for j in range(s.FIRST + s.STEP)]
        r = s.audit_stop(rows[: s.FIRST])
        self.assertTrue(r["qualifies"])
        self.assertTrue(r["majority"])
        self.assertEqual(r["candidate_at_most_s"], 10)
        self.assertEqual(r["reference_above_s"], 40)
        with self.assertRaisesRegex(ValueError, "past stop"):
            s.audit_stop(rows)
        with self.assertRaisesRegex(ValueError, "boundary"):
            s.gate(rows[:-1])
        with self.assertRaisesRegex(ValueError, "consecutive"):
            s.gate(rows[::-1])

    def test_lost_service_counts_against_both(self):
        rows = [example(j) for j in range(s.FIRST)]
        rows[0]["interrupted"] = True
        rows[0]["services"] = {}
        result = s.gate(rows)
        self.assertEqual(result["interrupted"], [0])
        self.assertFalse(result["qualifies"])
        self.assertEqual(result["wins"], s.FIRST - 1)
        for t, lower, upper in result["joint_and_possible_counts"]:
            self.assertEqual(lower, s.FIRST - 1 if t > 9 else 0)
            self.assertEqual(upper, 1 if t < 42 else s.FIRST)

    def test_rounding_and_missing_target(self):
        rows = [example(j, 32, 32) for j in range(s.LAST)]
        self.assertFalse(s.audit_stop(rows)["qualifies"])
        self.assertTrue(s.completed(rows))
        for r in rows[:16]:
            r["services"]["reference"]["status"] = "TIMEOUT"
        self.assertEqual(s.conservative(rows)["reference"], [None, None])
        self.assertEqual(s.gate(rows)["wins"], 0)

    def test_majority_alone_does_not_establish_target(self):
        rows = [example(j, 42, 9 if j % 10 else 100) for j in range(s.FIRST)]
        report = s.gate(rows)
        self.assertTrue(report["majority"])
        self.assertFalse(report["qualifies"])
