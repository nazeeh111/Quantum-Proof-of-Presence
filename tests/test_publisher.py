"""Independent checks on the publisher comparison and axial formula."""

import json
import unittest
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
from random import Random

from scripts import publisher_audit as pa

ROOT = Path(__file__).resolve().parents[1]


class Journal(unittest.TestCase):
    def test_pinned_summary(self):
        ref = json.loads((ROOT / "results/publisher.json").read_bytes())
        self.assertEqual(ref["sha256"], pa.HASH)
        self.assertEqual(ref["geometry"], pa.geometry())
        self.assertEqual(Q(ref["displayed_expectation"]), Q("1.000000005525"))

    def test_axis_general(self):
        r = Random(772)
        for _ in range(128):
            # Use units in which light travels 1 length per time.
            d = r.randrange(10, 200)
            delta = r.randrange(1 - d, d)
            end = r.randrange(1 - d, d)
            sa = 300
            sb = sa + delta
            ra = max(sb + d, sa + d - end) + r.randrange(1, 500)
            rb = ra + end
            obs = pa.axis([Q(z) / pa.V for z in (sa, sb, ra, rb)] + [Q(d)])
            swapped = pa.axis(
                [Q(z) / pa.V for z in (sa, sb, ra, rb)] + [Q(d)], swap=True
            )
            self.assertEqual(obs, swapped)
            self.assertEqual(obs[1], obs[0] + d)
            self.assertEqual(obs[3], obs[2] + 1)
            self.assertEqual(obs[4], obs[3] + 1)

    def test_all_corners(self):
        # Recheck endpoints by clipping the four axial light cones.
        lo, hi = map(Q, pa.geometry()["union_ratio_exact_box"])
        for signs in product((-1, 1), repeat=5):
            s, t, r, u, d = [
                x + 3 * f * y
                for x, y, f in zip(pa.NOMINAL, pa.UNCERTAINTY, signs, strict=True)
            ]
            intervals = []
            for center, deadline in ((0, r), (d, u)):
                low = -(10**6)
                high = 10**6
                for origin, send in ((0, s), (d, t)):
                    dist = pa.V * (deadline - send)
                    low = max(low, (origin + center - dist) / 2)
                    high = min(high, (origin + center + dist) / 2)
                intervals.append((low, high))
            (a, b), (c, e) = intervals
            self.assertTrue(a <= c < b <= e)
            self.assertTrue(lo <= (e - a) / (b - c) <= hi)
        self.assertGreater(lo, Q("3.40"))
        self.assertLess(hi, Q("3.55"))

    def test_bad_projection(self):
        self.assertRaises(ValueError, pa.axis, (0, 2000, 4000, 5000, 100))
        self.assertRaises(ValueError, pa.axis, (0, 20, 100, 120, 500))
        self.assertRaises(ValueError, pa.columns, "(2, 1) 0.9 0.3", 2, 10)
