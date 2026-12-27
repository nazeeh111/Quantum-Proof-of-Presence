"""Regression tests for standalone timing reaggregation."""

import copy
import unittest

from scripts import receipt_clocks as c


def entry(end=10_000, utc=10_001, status="CROSSING"):
    return {"receipt_ns": end, "utc_elapsed_ns": utc, "status": status}


class ReceiptBounds(unittest.TestCase):
    def test_asymmetric_clocks_and_ceil(self):
        self.assertEqual(c.interval(entry()), (0, 1_010_003, 1))
        self.assertEqual(c.interval(entry(10_001, 10_000)), (0, 1_010_003, 1))
        r = entry(1_100_000_000, 1_500_000_000)
        self.assertEqual(c.interval(r), (1_098_850_000, 1_501_150_000, 400_000_000))
        self.assertEqual(c.interval(dict(entry(), cold=r)), c.interval(r))
        for bad in (entry(True), entry(0.0), entry(-1), entry(status="UNKNOWN")):
            with self.assertRaises(ValueError):
                c.interval(bad)

    def test_inclusive_ties_loss_and_interruption(self):
        rows = [
            {"arms": {"a": entry()}},
            {"arms": {"a": entry()}},
            {"arms": {"a": entry(0, 200, "TIMEOUT")}},
            {"interrupted": True, "arms": {"a": entry()}},
        ]
        report = {
            "arms": {
                "a": {
                    "crossings": 2,
                    "unresolved": 1,
                    "timeouts": 1,
                    "target_acceptance_ns": [None, None],
                    "complete_pair_costs": {"max_clock_difference_ns": 200},
                }
            },
            "n": 4,
            "complete_pairs": 3,
            "rank": 4,
        }
        curves, alerts, other = c.check_panel(rows, 4, report)
        self.assertEqual(curves["a"], [[0, 0, 3], [1_010_003, 2, 3]])
        self.assertEqual(alerts, [])
        self.assertEqual(other["a"], [None, None])
        for k in ("crossings", "unresolved", "timeouts", "target_acceptance_ns"):
            bad = copy.deepcopy(report)
            bad["arms"]["a"][k] = 7
            with self.assertRaises(ValueError):
                c.check_panel(rows, 4, bad)

    def test_cross_arm_sensitivity_and_fixed_rank(self):
        a, b = entry(), entry(0, 2 * c.SECOND)
        rows = [{"arms": {"a": a, "b": b}}]
        summary = {"n": 1, "rank": 1, "complete_pairs": 1, "arms": {}}
        for name, reading in zip(("a", "b"), (a, b)):
            lo, hi, delta = c.interval(reading)
            summary["arms"][name] = {
                "crossings": 1,
                "timeouts": 0,
                "unresolved": 0,
                "target_acceptance_ns": [lo, hi],
                "complete_pair_costs": {"max_clock_difference_ns": delta},
            }
        curves, alerts, other = c.check_panel(rows, 1, summary)
        self.assertEqual(alerts, [0])
        self.assertEqual(other, {"a": [0, None], "b": [0, None]})
        self.assertEqual(curves["a"][-1], [1_010_003, 1, 1])
        self.assertEqual(c.inverse([3] * 3910, [9] * 3909, 4000), [3, 9])
        self.assertEqual(c.inverse([3] * 3910, [9] * 3908, 4000), [3, None])

    def test_median_counts_missing_at_both_ends(self):
        def pair(later):
            return {
                "services": {
                    "overlap": entry(10_000_000, 10_000_000),
                    "wait": entry(later, later),
                }
            }

        miss = {"interrupted": True}
        obs = [pair(t * 10**6) for t in (11, 13, 17, 19, 23)]
        complete = c.serial_leads(obs, "wait")
        self.assertEqual(complete["all"], complete["complete"])
        full = c.serial_leads(obs + [miss], "wait")
        self.assertEqual(full["observed"], 5)
        self.assertEqual(full["all"], [997700, 9002700])
        self.assertEqual(full["complete"], complete["complete"])
        self.assertEqual(c.serial_leads([miss] * 7 + obs, "wait")["all"], [None, None])
