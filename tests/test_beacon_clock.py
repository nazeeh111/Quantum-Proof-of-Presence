"""The public release calendar and the imposed continuous packet clock differ."""

import unittest

from scripts import beacon_clock as b


class Calendar(unittest.TestCase):
    def test_batch_boundaries(self):
        times = b.dates()
        self.assertEqual(
            times, [687341000000, 1468007000000, 2307934000000, 3207330000000]
        )
        for j in range(240):
            self.assertEqual(b.due("releases", 5, j + 1, times), times[j // 60])
        for bad in (0, 241):
            with self.assertRaises(ValueError):
                b.due("releases", 0, bad, times)
        self.assertTrue(
            all(r < t for r, t in zip(b.dates("result"), times, strict=True))
        )

    def test_counterfactual_starts_and_order(self):
        self.assertEqual(b.ordering("seconds"), list(reversed(b.ordering("releases"))))
        self.assertEqual(b.due("seconds", 37, 23, []), 23_027_000_037)
        self.assertEqual(b.due("seconds", 37, 31, []), 31_027_000_037)
        for j in (23, 26, 31):
            self.assertEqual(b.due("releases", 37, j, b.dates()), 687_341_000_000)
