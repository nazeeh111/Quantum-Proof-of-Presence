import math
import unittest
from fractions import Fraction as Q

from scripts.validation import N, P, interval_difference, ranks
from scripts.validation import Q as D


class Rank(unittest.TestCase):
    def test_ranks(self):
        low, point, high = ranks()
        self.assertEqual(point, 2002)

        def weight(k):
            return math.comb(N, k) * P**k * (D - P) ** (N - k)

        den = D**N
        tail = sum(weight(k) for k in range(high, N + 1))
        opposite = den - sum(weight(k) for k in range(low, N + 1))
        for num, next_mass in [(tail, weight(high - 1)), (opposite, weight(low))]:
            self.assertLessEqual(Q(num, den), Q(1, 400))
            self.assertGreater(Q(num + next_mass, den), Q(1, 400))

    def test_boundaries(self):
        self.assertEqual(ranks(4, 1, 2, 16), (1, 2, 4))
        self.assertEqual(ranks(4, 1, 2, 17), (0, 2, 5))
        self.assertIsNone(interval_difference([1, 2, None], [1, 2, 3]))
        self.assertEqual(interval_difference([5, 6, 7], [2, 3, 9]), [-4, 3, 5])
