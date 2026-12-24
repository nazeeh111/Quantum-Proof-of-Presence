"""Exact short laws and independent directed lower/upper bounds."""

import itertools
import math
import unittest
from fractions import Fraction

from scripts import grouped_independent as v


class CountBand(unittest.TestCase):
    def test_every_short_history(self):
        for n, k, bits in ((2, 4, 40), (3, 3, 33), (6, 4, 12), (10, 3, 9)):
            denom = 1 << bits

            def strip(t):
                return t // 6, (t + 2) // 2

            intervals = v.survival(n, range(n, n * (k + 1), n), strip, bits)
            for end, (a, b) in enumerate(intervals, 1):
                survive = 0
                for counts in itertools.product(range(n + 1), repeat=end):
                    if all(
                        strip(t * n)[0] <= sum(counts[:t]) <= strip(t * n)[1]
                        for t in range(1, end + 1)
                    ):
                        survive += math.prod(
                            math.comb(n, x) * 3 ** (n - x) for x in counts
                        )
                total = 4 ** (end * n)
                loss = (total - survive) * denom
                self.assertTrue(total * a <= loss <= total * b)
                if bits >= 2 * n * end:
                    self.assertEqual(total * b, loss)

    def test_no_carry_on_unit_point_mass(self):
        for bits in (23, 32, 64, 80):
            field = (2 * bits + 8) // 8
            n = 1 << bits
            x = v.pack([0, n, 0, 0], field) * v.pack([0, 0, n], field)
            self.assertEqual(x, v.pack([0, 0, 0, n * n, 0, 0], field))

    def test_central_count_ranges(self):
        for t in v.TIMES:
            a, b = v.box(t)
            self.assertEqual(a + b, t // 2)
            self.assertGreater((4 * (b + 1) - t) ** 2, 96 * t)
            self.assertLessEqual((4 * b - t) ** 2, 96 * t)
        self.assertEqual(v.box(0), (0, 0))

    def test_dyadic_center_and_reflection(self):
        for n in (0, 1, 19, 127, 500, 7863, 11129, 57000):
            radius = min(n, 8 + n % 2)
            law = v.restricted(n, radius)
            self.assertEqual(law, law[::-1])
            center = v.central()[n]
            self.assertEqual(center, (math.comb(n, n // 2) << v.P) >> n)
            for j, w in enumerate(law, (n - radius) // 2):
                true = Fraction(math.comb(n, j) * v.DEN, 1 << n)
                self.assertTrue(w <= true <= w + n + 1)

    def test_small_conditionals(self):
        # For t=8 all counts are allowed. Enumerate every letter sequence.
        t = 8
        data = [[0] for _ in range(4)]
        for j, row in enumerate(data):
            for k in range(t):
                row.append(row[-1] + int((k * 7 + j) % 5 > 1))
        self.assertEqual(v.box(t), (0, t))
        for need in [3, 5, 6]:
            low, high = v.conditional(data, t, need)
            num = sum(
                sum(data[r][word.count(r)] for r in range(4)) >= need
                for word in itertools.product(range(4), repeat=t)
            )
            self.assertTrue(low * 4**t <= num * v.SCALE <= high * 4**t)
            self.assertLessEqual(high - low, 1)
