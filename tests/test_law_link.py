"""Check ideal law sensitivity with a dependent tree and the exact mask thresholds."""

import importlib.util
import itertools
import unittest
from fractions import Fraction as F

from scripts import law_link as link
from scripts.power import honest


class Laws(unittest.TestCase):
    def test_mapping_and_slot_caps(self):
        p, others, _ = link.laws()
        rows = honest()[0]
        for xy in range(4):
            for a in range(2):
                cells = [4 * p[xy + 4 * a + 24 * z] for z in (0, 1)]
                cells.append(4 * (p[xy + 4 * a + 8] + p[xy + 4 * a + 16]))
                self.assertEqual(cells, rows[xy][3 * a : 3 * a + 3])
        for q in others.values():
            x = link.divergence(p, q)
            self.assertGreater(x, 0)
            self.assertLess(x, F(13, 10**17))
            self.assertEqual(x, sum(b * b / a for a, b in zip(p, q, strict=True)) - 1)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "science environment")
    def test_mask_sampler_thresholds(self):
        from scripts import paired_clock

        self.assertEqual(paired_clock.thresholds(link.law()).tolist(), link.laws()[2])

    def test_lost_support(self):
        self.assertEqual(link.divergence([F(9, 10), F(1, 10)], [F(1), F(0)]), F(1, 9))

    def test_dependent_tree(self):
        # Given P, first toss and second toss are fair. Under Q perturb the
        # second toward the actual preceding outcome, with different strengths.
        p = [F(1, 4)] * 4
        q = [
            F(3, 5) * F(9, 16),
            F(3, 5) * F(7, 16),
            F(2, 5) * F(3, 8),
            F(2, 5) * F(5, 8),
        ]
        half = [F(1, 2)] * 2
        d1 = link.divergence(half, [F(3, 5), F(2, 5)])
        d2 = [link.divergence(half, [x, 1 - x]) for x in (F(9, 16), F(3, 8))]
        cap = d1 + max(d2)
        self.assertNotEqual(d2[0], d2[1])
        self.assertLessEqual(link.divergence(p, q), cap / (1 - cap))
        for bits in itertools.product((0, 1), repeat=4):
            if len(set(bits)) == 1:
                continue
            a = sum(v * b for v, b in zip(p, bits, strict=True))
            y = sum(v * b for v, b in zip(q, bits, strict=True))
            self.assertLessEqual((y - a) ** 2, a * (1 - a) * cap / (1 - cap))
            # Loosen the starting probability bound and check both directions.
            for side, sign in (("lower", -1), ("upper", 1)):
                t = int(link.PPB * (a + sign * F(1, 16)))
                moved = link.transport(t, side, cap)
                self.assertGreaterEqual(sign * (moved - y * link.PPB), 0)

    def test_nearest_target_survives(self):
        report = link.prove()
        self.assertEqual(len(report["bounds"]), 20)
        gaps = [abs(v["robust_ppb"] - link.GOAL) for v in report["bounds"].values()]
        self.assertEqual(min(gaps), 4568)
        self.assertEqual(link.ceiling_sqrt(F(0)), 0)
        self.assertEqual(link.ceiling_sqrt(F(100)), 10)
        self.assertEqual(link.ceiling_sqrt(F(100001, 1000)), 11)
