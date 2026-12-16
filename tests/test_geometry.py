import math
import unittest

from qpv.geometry import MEAN, measures


class Projection(unittest.TestCase):
    def test_projection(self):
        q = measures()
        self.assertAlmostEqual(
            q["quantum_m_m2_m3"][0], sum(q["radii_m"]) - MEAN[-1], places=7
        )
        self.assertAlmostEqual(
            q["classical_union_m_m2_m3"][0], sum(q["cross_major_axes_m"]) / 2, places=7
        )
        self.assertAlmostEqual(q["ratios"][1] + 1, q["separate_lengths_ratio"])
        self.assertTrue(
            all(
                abs(a - b) < 0.012
                for a, b in zip(q["ratios"], [2.47, 3.47, 4.02, 4.53])
            )
        )
        # Independent midpoint quadrature, without assuming any breakpoint ordering.
        qa = ca = qv = cv = 0.0
        a, b = q["radii_m"]
        d = MEAN[-1]
        l, h = q["cross_major_axes_m"]
        dx = 0.01
        for i in range(60000):
            x = (i + 0.5) * dx - 200.0
            left = max(
                0,
                min(a * a - x * x, (l * l - d * d) * (1 - (2 * x - d) ** 2 / l**2) / 4),
            )
            right = max(
                0,
                min(
                    b * b - (x - d) ** 2,
                    (h * h - d * d) * (1 - (2 * x - d) ** 2 / h**2) / 4,
                ),
            )
            qa += math.sqrt(min(left, right))
            ca += math.sqrt(max(left, right))
            qv += min(left, right)
            cv += max(left, right)
        self.assertAlmostEqual(ca / qa, q["ratios"][2], places=4)
        self.assertAlmostEqual(cv / qv, q["ratios"][3], places=5)
