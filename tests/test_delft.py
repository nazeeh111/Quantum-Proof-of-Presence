"""Independent finite tests for the two-party sample-size diagnostic."""

import itertools
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as F
from math import comb

from scripts import delft as d


class Trial(unittest.TestCase):
    def test_detector_periods(self):
        # No setting or output is an argument of the event-ready filter.
        for i, (x, y, width) in enumerate(d.GATES):
            self.assertEqual(d.herald(i, x, 0, y + 250000, 1, 0, 0, 0, 0), "minus")
            self.assertEqual(
                d.herald(i, x + width, 0, y + 250000, 1, 0, 0, 0, 0), "first"
            )
            self.assertEqual(
                d.herald(i, x, 0, y + 250000 + width, 1, 0, 0, 0, 0), "second"
            )
            self.assertEqual(d.herald(i, x, 0, y + 250000, 1, 0, 0, 0, 250), "invalid")
            self.assertEqual(
                d.herald(i, x, 0, y + 250000, 1, 1, 0, 0, 251), "excitation"
            )
            for c, t, z in ((0, x, 4000), (1, y, 2500)):
                a = d.herald(i, t, c, t + 250000 + z - 1, c, 0, 0, 0, 0)
                b = d.herald(i, t, c, t + 250000 + z, c, 0, 0, 0, 0)
                self.assertEqual((a, b), ("plus", "second") if i else ("same", "same"))
        self.assertEqual(
            [d.output(t) for t in [0, 10620, 10621, 14320, 14321]], [0, 0, 1, 1, 0]
        )

    def test_rational_likelihood_optimum(self):
        for n in range(1, 9):
            size = d.ALPHA
            law = F(6, 7)
            upper = F(0)
            masses = []
            for trials in itertools.product([False, True], repeat=n):
                k = sum(trials)
                p = law**k * (1 - law) ** (n - k)
                q = F(3**k, 4**n)
                masses.append((p / q, p, q))
            for ratio, _, q in sorted(masses, reverse=True):
                take = min(size, q)
                upper += take * ratio
                size -= take
            self.assertEqual(d.optimal_power(n, law), upper)
        # Nontrivial cut with exact binomial atoms on both sides.
        for n in (200, 300, 543):
            k, r = d.np_cut(n)
            used = sum(comb(n, j) * 3**j for j in range(k + 1, n + 1))
            self.assertEqual((used + r * comb(n, k) * 3**k) / 4**n, d.ALPHA)
            self.assertLessEqual(r, 1)
            self.assertGreater(r, 0)

    def test_effect_size_inversion_by_direct_binomial_sum(self):
        # Independent criterion using high precision, no rational bisection.
        with localcontext() as ctx:
            ctx.prec = 65
            p = (2 + Decimal(2).sqrt()) / 4
            for n in (1865, 1866):
                q = Decimal(2) ** -64
                power = Decimal(0)
                for w in range(n, -1, -1):
                    k = comb(n, w)
                    size = Decimal(k * 3**w) / 4**n
                    power += min(1, q / size) * k * p**w * (1 - p) ** (n - w)
                    if q <= size:
                        break
                    q -= size
                self.assertEqual(power >= Decimal("0.97725"), n == 1866)
                row = d.power_row(n)
                self.assertLessEqual(row["power_floor_1e21"], power * 10**21)
                self.assertGreaterEqual(row["power_ceiling_1e21"], power * 10**21)

    def test_sign_in_quadratic_field(self):
        for n in (245, 300, 401, 480, 666):
            for w in (0, n // 2, n - 25, n - 5, n):
                self.assertEqual(d.beats(n, w), d.bits(n, w) >= 64)


if __name__ == "__main__":
    unittest.main()
