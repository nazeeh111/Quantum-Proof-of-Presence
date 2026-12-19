"""Independent per-port penalty and timeline checks for the user calculator."""

import itertools
import unittest

import check
from scripts import deadline as d
from scripts import power_at as a


class Calculator(unittest.TestCase):
    def test_error_cost(self):
        diag = list(itertools.chain.from_iterable(d.DATA["average"]))
        log, _ = check.factors(diag, "range")
        cost = max(log[i] - log[i ^ j] for i in range(32) for j in [8, 16])
        self.assertEqual(cost, 110224650989815)
        self.assertEqual(cost, a.maximum_drop(d.average(d.DATA["average"])[0]))
        for i in range(32):
            for flip in (0, 8, 16, 24):
                self.assertLessEqual(log[i] - log[i ^ flip], cost * flip.bit_count())

    def test_boundaries(self):
        for sec in (1, 100, 118, 119, 120, 139, 140, 145, 240):
            for ppb in (0, 1000):
                answer = a.forecast(sec, 0, ppb, 0, 1000)
                self.assertTrue(0 <= answer["success_lower_1e9"] <= 10**9)
                self.assertEqual(
                    answer["target_met_by_bound"],
                    answer["success_lower_1e9"] >= 977250000,
                )
        self.assertEqual(a.forecast(145, 0, 0, 0, 1000)["success_lower_1e9"], 977436760)
        self.assertFalse(a.forecast(1, 75, 0, 0, 20)["target_met_by_bound"])
        for args in [
            (0, 0, 0, 0, 20),
            (241, 0, 0, 0, 20),
            (150, 76, 0, 0, 20),
            (150, 1, 1001, 0, 20),
            (150, 0, 0, -1, 20),
            (150, 0, 0, 0, 5),
            (150, 0, 0, True, 20),
        ]:
            self.assertRaises(ValueError, a.forecast, *args)

    def test_tight_controls(self):
        for ppb, k, lower in [
            (0, 97, 977500470),
            (0, 98, 976899032),
            (500, 48, 978109413),
            (1000, 1, 977548491),
        ]:
            r = a.forecast(240, 75, ppb, k, 20)
            self.assertEqual(r["success_lower_1e9"], lower)
            self.assertEqual(r["target_met_by_bound"], k != 98)


if __name__ == "__main__":
    unittest.main()
