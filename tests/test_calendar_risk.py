"""Small exact controls for adaptive service-failure bounds."""

import itertools
import math
import unittest
from fractions import Fraction as F
from importlib.util import find_spec

from scripts import calendar_risk as primary
from scripts import check_calendar_risk as check
from scripts import loss_coefficient as coeff


class Risk(unittest.TestCase):
    def test_policy(self):
        for m in range(5):
            for n in [
                1,
                7,
                44 * m + 1,
                44 * m + 14,
                primary.STARTS[m] - 1,
                primary.STARTS[m],
            ]:
                self.assertEqual(check.lower(n, m), primary.construction(n, m))
        n, k = 280, 2
        self.assertLess(primary.independent(n, k), F(1, 20))
        self.assertGreater(primary.construction(n, k), F(1, 20))
        self.assertLess(primary.construction(285, k), primary.construction(n, k))
        self.assertEqual(primary.construction(180, 0), F(3909, 4000) ** 180)

    def test_two_boundaries(self):
        for n in [45, 50, 140, 213]:
            z = n - 44
            p = (primary.RHO * n - 1) / z
            first = (1 - p) ** z
            once = z * p * (1 - p) ** (z - 1) * F(43, 44) ** 44
            self.assertEqual(primary.construction(n, 1), first + once)

    def test_strictly_lower_success(self):
        # Identical conditional exposure on every path, above 91*n/4000.
        from math import comb

        p = (F(23, 1000) * 280 - 2) / 192
        a = [comb(192, i) * p**i * (1 - p) ** (192 - i) for i in range(3)]
        b = F(43, 44) ** 44
        c = F(43, 44) ** 43
        probability = a[0] + a[1] * b * (1 + c) + a[2] * b**2
        self.assertEqual(math.floor(probability * 10**12), 51804537377)
        self.assertGreater(p * 192 + 2, primary.RHO * 280)

    def test_coefficient(self):
        a, b = coeff.inverse_e(10**9)
        self.assertEqual((a, b), (367879441, 367879442))
        wide = coeff.interval(256)
        narrow = coeff.interval(1024)
        self.assertTrue(wide[0] < narrow[0] < narrow[1] < wide[1])
        self.assertLess(wide[1], coeff.inverse_e(coeff.TICKS)[0])
        self.assertLess(narrow[0] * 10**5, 35040 * coeff.TICKS)
        self.assertGreater(narrow[1] * 10**5, 35039 * coeff.TICKS)

    @unittest.skipUnless(find_spec("numpy"), "optional independent Bernstein update")
    def test_continuous_actions(self):
        import numpy as np

        # Include a nonconvex input row. The cell lemma needs no shape condition.
        d, unit = 4, 128
        old = np.array(
            [[128, 90, 40, 20, 19, 5, 4, 0, 0], [128, 128, 121, 88, 80, 40, 9, 9, 0]],
            dtype=np.int64,
        )
        new = check.advance(old, d, unit)

        def linear(row, x):
            if row is None:
                return F(0)
            i = math.floor(x * d)
            return int(row[i]) + (x * d - i) * (int(row[min(i + 1, 8)]) - int(row[i]))

        for k, i, j in itertools.product(range(2), range(33), range(17)):
            x = F(i, 16)
            p = F(j, 16)
            if p > x:
                continue
            a = linear(old[k], x - p)
            b = linear(old[k - 1] if k else None, x - p)
            self.assertLessEqual((1 - p) * a + p * b, linear(new[k], x))

    @unittest.skipUnless(find_spec("numpy"), "optional independent Bernstein update")
    def test_explicit_tree(self):
        import numpy as np

        # Exact finite-horizon chance under the grid of allowable p.
        d = 5
        unit = 2**32
        top = np.zeros((3, 11), dtype=np.int64)
        top[:, 0] = unit
        law = [[int(i == 0) for i in range(11)] for k in range(3)]
        for step in range(1, 7):
            top = check.advance(top, d, unit)
            law = [
                [
                    max(
                        (d - j) * row[i - j] + (j * law[k - 1][i - j] if k else 0)
                        for j in range(min(d, i) + 1)
                    )
                    for i in range(11)
                ]
                for k, row in enumerate(law)
            ]
            for k, i in itertools.product(range(3), range(11)):
                self.assertLessEqual(law[k][i] * unit, int(top[k, i]) * d**step)
                self.assertGreaterEqual(int(top[k, i]), 0)
                self.assertLessEqual(int(top[k, i]), unit)


if __name__ == "__main__":
    unittest.main()
