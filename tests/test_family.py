"""The global sensitivity check spends one share per registered family."""

import copy
import json
import unittest
from fractions import Fraction as F
from pathlib import Path

from scripts import family as f


class TestSensitivity(unittest.TestCase):
    @staticmethod
    def signed_control():
        from test_ingest import record

        from scripts import ingest

        rows = [record(i) for i in range(f.signed.N)]
        return f.signed.report(rows, ingest.targets())

    def test_new_family_uses_both_tail_gates_and_all_contrasts(self):
        data = self.signed_control()
        for factor, (minimum, maximum) in [(1, (511, 483)), (6, (512, 481))]:
            result = f.signed_report(data, factor)
            self.assertEqual(result["tests"], 196)
            self.assertEqual(result["count_cutoffs"]["minimum_certain"], minimum)
            self.assertEqual(result["count_cutoffs"]["maximum_possible"], maximum)
            self.assertEqual(F(result["budget"]), F(1, 20 * factor))
            self.assertEqual(len(result["comparisons"]), 4)
            self.assertEqual(result["open_left_s"]["streamed"], [5, 8])
            self.assertEqual(result["open_left_s"]["staged"], [64, 80])
            self.assertEqual(
                result["comparisons"]["staged minus streamed"]["strict_lead_s"], 56
            )
            self.assertIsNone(
                result["comparisons"]["stopped minus streamed"]["strict_lead_s"]
            )
            self.assertTrue(result["comparisons"]["stopped minus streamed"]["majority"])
        for key in ("limits_s", "six_limits_s", "grid"):
            broken = copy.deepcopy(data)
            broken["arms"]["streamed"][key][0] = 6 if key != "grid" else [1, 0, 0]
            with self.assertRaises(ValueError):
                f.signed_report(broken, 6 if key == "six_limits_s" else 1)
        with self.assertRaises(ValueError):
            f.signed_report(data, 5)
        data["contrasts"]["staged minus streamed"]["paired_majority_six"] = False
        with self.assertRaises(ValueError):
            f.signed_report(data, 6)

    def test_denominators_and_inversion(self):
        for n in [1, 5, 71, 144, 304, 352, 544, 672, 2048]:
            for cfg in [f.stored, f.fixed, f.cold, f.prior, f.grouped]:
                bets = (
                    [cfg.LOW, cfg.HIGH]
                    if cfg is not f.grouped
                    else [cfg.LOWER, cfg.UPPER]
                )
                for z, alpha in bets + [f.stored.GAIN]:
                    q = f.HALF if (z, alpha) == f.stored.GAIN else f.GOAL
                    for m in [1, 5]:
                        k = f.boundary(n, (z, alpha), m, q)
                        if k is None:
                            self.assertFalse(
                                f.prior.reaches(n, n if z < 1 else 0, (z, alpha / m), q)
                            )
                            continue
                        for i in {0, n, k - 1, k, k + 1}:
                            if 0 <= i <= n:
                                observed = f.passes(n, i, (z, alpha), m, q)
                                self.assertEqual(
                                    observed, f.prior.reaches(n, i, (z, alpha / m), q)
                                )
                                self.assertEqual(observed, i >= k if z < 1 else i <= k)
        self.assertTrue(f.passes(1, 1, (F(1, 2), F(3, 4)), 1, F(1, 2)))
        self.assertIsNone(f.boundary(144, f.prior.LOW))
        self.assertEqual(f.boundary(544, f.cold.LOW), 541)
        self.assertEqual(f.boundary(544, f.cold.HIGH), 517)
        with self.assertRaises(ValueError):
            f.passes(10, True, f.fixed.LOW)
        with self.assertRaises(ValueError):
            f.passes(10, 11, f.fixed.LOW)

    def test_calendar_and_budget(self):
        warm = json.loads(
            (
                Path(__file__).resolve().parents[1] / "results/grouped-stats.json"
            ).read_bytes()
        )["panels"]["warm"]
        prior = {
            "n": 144,
            "joint_timely": 144,
            "possibly_early_reference": 0,
            "qualifies": True,
        }
        fresh = {
            "n": 544,
            "joint_timely": 540,
            "possible_early": 519,
            "qualifies": True,
        }
        fixed = {
            "n": 304,
            "L1_L2_U": [303, 304, 1],
            "gates": [True] * 3,
            "both": True,
            "average_vs_reference": True,
            "coupled_vs_same_score": True,
        }
        store = {
            "n": 352,
            "joint_and_possible_counts": [
                [i, 352 if i >= 10 else 0, 0 if i < 40 else 352]
                for i in f.stored.DEADLINES
            ],
            "wins": 352,
            "candidate_at_most_s": 10,
            "reference_above_s": 32,
            "majority": True,
            "qualifies": True,
        }
        reports = f.audit(prior, fixed, store, fresh, warm)
        expanded = f.six(prior, fixed, store, fresh, warm, self.signed_control())
        from test_serial_clock import row

        from scripts import ingest
        from scripts import serial_stats as serial

        targets = ingest.targets()
        raw = [row(index, serial.SEED, targets) for index in range(serial.N)]
        report = serial.report(raw, targets)
        signed = self.signed_control()
        joint = f.seven(prior, fixed, store, fresh, warm, signed, raw, report)
        self.assertEqual(sum(F(r["budget"]) for r in joint.values()), F(1, 20))
        self.assertEqual(sum(r["tests"] for r in joint.values()), 1348)
        self.assertEqual(joint["signed"]["count_cutoffs"]["minimum_certain"], 512)
        report["seven"]["comparisons"]["wait minus overlap"]["strict_lead_ms"] += 1
        with self.assertRaisesRegex(ValueError, "serial conclusions"):
            f.seven(prior, fixed, store, fresh, warm, signed, raw, report)
        self.assertEqual(sum(F(r["budget"]) for r in expanded.values()), F(1, 20))
        self.assertEqual(sum(r["tests"] for r in expanded.values()), 930)
        self.assertEqual(sum(F(r["budget"]) for r in reports.values()), F(1, 20))
        self.assertEqual(sum(r["tests"] for r in reports.values()), 734)
        self.assertFalse(reports["prior"]["qualifies"])
        self.assertFalse(reports["fresh"]["qualifies"])
        self.assertFalse(reports["stored"]["qualifies"])
        self.assertTrue(reports["fixed"]["coupled_vs_same_score"])
        self.assertFalse(reports["fixed"]["average_vs_reference"])
        self.assertEqual(
            reports["queues"]["count_cutoffs"],
            {"minimum_certain": 2030, "maximum_possible": 1966},
        )
        self.assertEqual(
            reports["queues"]["stored"]["open_left_ms"]["averaged"], [455, 924]
        )
        self.assertEqual(
            reports["queues"]["paced"]["open_left_ms"]["endpoint"], [1482, 2673]
        )
        for field, value in [
            ("n", 351),
            ("majority", False),
            ("candidate_at_most_s", 16),
        ]:
            with self.assertRaises(ValueError):
                f.audit(prior, fixed, {**store, field: value}, fresh, warm)
        bad = copy.deepcopy(warm)
        bad["paced"]["arms"]["endpoint"]["grid_ms_certain_possible"][1][0] += 1
        with self.assertRaises(ValueError):
            f.grouped_report(bad, 1)
        with self.assertRaises(ValueError):
            f.Budget("fresh", 544, 5).seal({})
