"""The extremal loss moves the fastest residuals to infinity."""

import gzip
import itertools
import json
import math
import unittest
from bisect import bisect_right
from fractions import Fraction

from scripts import delay_figure
from scripts import delay_stress as stress


class DelayStress(unittest.TestCase):
    def test_exact_margin_between_cost_ticks(self):
        # The first two lines exchange order at 1/3. Connecting tick
        # values directly would put the displayed guarantee too high.
        lines = [(10, 6), (9, 3), (6, 0), (7, 3)]
        points = delay_figure.points(lines)
        self.assertIn((Fraction(1, 3), 8), points)
        for (x, u), (y, v) in itertools.pairwise(points):
            for t in (x, (x + y) / 2, y):
                shown = u + (v - u) * (t - x) / (y - x)
                exact = max(a - math.ceil(t * d) for a, d in lines)
                self.assertEqual(math.floor(shown), exact)

    def test_exact_cdf_shortfall(self):
        # Whole atoms, repetitions, a missing assignment and scale zero.
        original = [0, 1, 1, 3, None]
        for h in range(len(original) + 1):
            for s in (0, 1, 2):
                worst = stress.least_timely(original, h, s)
                for t in range(-1, 8):
                    base = sum(v is not None and s * v <= t for v in original)
                    actual = bisect_right([v for v in worst if v is not None], t)
                    self.assertEqual(actual, max(0, base - h))
                    for spent in itertools.combinations(range(len(original)), h):
                        keep = sum(
                            i not in spent and v is not None and s * v <= t
                            for i, v in enumerate(original)
                        )
                        self.assertLessEqual(actual, keep)

    def test_rank_cut_and_failure(self):
        xs = [-12, -11, -9, -4]
        rank = [[1, 1, 2], [2, 3, 4], [3, 4, 5]]
        d = [0, 3, 4, None]
        self.assertEqual(stress.cut(xs, d, rank), [-7, -5, 0])
        self.assertEqual(
            stress.cut(xs, stress.least_timely(d, 1, 1), rank), [-5, 0, None]
        )
        self.assertEqual(stress.cut(xs, stress.least_timely(d, 2, 0), rank), [None] * 3)
        with self.assertRaises(ValueError):
            stress.least_timely(d, -1, 0)

    def test_reference_day_sensitivity(self):
        src = stress.ROOT / "results"
        with gzip.open(src / "service-transfer.json.gz") as f:
            plan = json.load(f)
        with (src / "service-transfer.json").open() as f:
            report = json.load(f)
        sec = {
            (h, s): [lo, mid, hi]
            for h, s, lo, mid, hi in stress.scenarios(plan, report)
        }
        self.assertEqual(len(sec), 21)
        self.assertEqual(sec[1, 2][2], -8036067764)
        self.assertEqual(sec[2, 1][2], -12656683301)
        self.assertGreater(sec[3, 1][2], 0)
        self.assertEqual(sec[6, 0], [None] * 3)


if __name__ == "__main__":
    unittest.main()
