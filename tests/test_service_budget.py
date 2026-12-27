"""Check the inverse of the integer time gate, even at infinities and ties."""

import math
import unittest
from fractions import Fraction

from scripts.service_budget import limits


class DelayBudgets(unittest.TestCase):
    def test_rounded_gate(self):
        # First scale suffers an interruption. Last scale has an unknown upper rank.
        r = [[1, 2, 3], [2, 3, 4], [3, 4, 6]]
        xs = [-13, -10, -7, -6, -4]
        d = [None, 4, 3]
        self.assertEqual(
            limits(xs, d, r, 5), [Fraction(1, 4), Fraction(1, 2), Fraction(5, 4)]
        )
        self.assertEqual(limits(xs, d, r, 6), [0, Fraction(1, 4), 1])
        self.assertEqual(limits(xs, d, r, 7), [None, 0, Fraction(3, 4)])
        self.assertEqual(limits(xs, d, r, 11), [None] * 3)
        self.assertEqual(limits(xs, [None, None, None], r, 1), [None] * 3)
        self.assertEqual(limits(xs, [None, 0, 0], r, 5), [math.inf] * 3)

    def test_matches_direct_quantiles(self):
        ranks = [[1, 1, 2], [2, 3, 4], [4, 4, 5]]
        for xs in ([], [-7, -4, -2], [-7, -4, -3, -3, 0]):
            for costs in ([None, 5, 2], [None, None, 1], [None, 1, 0], [4, 3, 2]):
                for lead in range(1, 9):
                    cuts = limits(xs, costs, ranks, lead)
                    for i, cut in enumerate(cuts):
                        for j in range(20):
                            s = Fraction(j, 3)
                            good = any(
                                d is not None
                                and k[2 - i] <= len(xs)
                                and xs[k[2 - i] - 1] + math.ceil(s * d) <= -lead
                                for k, d in zip(ranks, costs, strict=True)
                            )
                            self.assertEqual(good, cut is not None and s <= cut)


if __name__ == "__main__":
    unittest.main()
