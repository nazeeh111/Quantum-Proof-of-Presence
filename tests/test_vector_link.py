import unittest
from fractions import Fraction as F

from qpv.design import GATES
from scripts.vector_link import LIGHT, ceiling_time, link


class GeometryProjection(unittest.TestCase):
    def test_serialization_and_guards(self):
        fast = link(GATES, 512, 2500, 25000, 2000, 1000000, 118000, 150, 250)
        self.assertEqual(fast["required_rate_mbps_up"], [2150, 2206])
        self.assertEqual(fast["minimum_remaining_ps_down"], 27311)
        slow = link(GATES, 512, 1000)
        self.assertEqual(slow["status"], "insufficient even at best baseline")
        self.assertEqual(slow["required_rate_mbps_up"], [1916, 1960])
        fiber = link(GATES, 100, 1000000, speed_ppm=666667)
        self.assertEqual(fiber["required_rate_mbps_up"], [None, None])
        self.assertEqual(fiber["status"], "insufficient even at best baseline")
        for keyword in (
            {"speed_ppm": 1000001},
            {"guard_ps": -1},
            {"x_mm": 140, "axial_error_mm": 380},
        ):
            with self.assertRaises(ValueError):
                link(GATES, 512, 1000, **keyword)

    def test_corner_enclosures(self):
        for speed in (1000000, 800000, 300003):
            bound = link(GATES, 512, 2500, 0, 0, speed, 120000, 333, 3500)
            v = F(speed, 10**6) * LIGHT
            for i in range(119667, 120334):
                for d in (194200, 195100, 196000):
                    a = i**2 + 3500**2
                    b = (d - i) ** 2 + 3500**2
                    A = ceiling_time(a, v)
                    B = ceiling_time(b, v)
                    for length, t in ((a, A), (b, B)):
                        self.assertLess(((t - 1) * v) ** 2, length)
                        self.assertGreaterEqual((t * v) ** 2, length)
                    # The certificate rounds corner propagation times up in ps.
                    # For the real-valued geometry use the exact radical test.
                    margin = bound["minimum_remaining_ps_down"] + bound["span_ps_up"]
                    self.assertLessEqual(4 * a, ((2341800 - 1289500 - margin) * v) ** 2)
                    self.assertLessEqual(4 * b, ((2209500 - 1427300 - margin) * v) ** 2)
                    base = ((914500 - margin) * v) ** 2 - a - b
                    self.assertGreaterEqual(base, 0)
                    self.assertGreaterEqual(base**2, 4 * a * b)
