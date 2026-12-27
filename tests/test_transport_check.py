"""Exact transport witnesses, with deliberately unequal discrete marginals."""

import itertools
import math
import unittest

from scripts import transport_check as solver


class Transport(unittest.TestCase):
    def test_canonical_timing(self):
        self.assertEqual(solver.canonical(b'{"t":[0,null]}\n'), {"t": [0, None]})
        for raw in (b'{"t":0,"t":1}\n', b"[true]\n", b"[1.0]\n", b"[NaN]\n", b"{} "):
            with self.assertRaises(ValueError):
                solver.canonical(raw)

    def test_summary_retains_misses(self):
        def day(a, b):
            return [600, 0, 0, [60000000, 250000, 249386, 250000, a, b], 0, 1, ""]

        rows = [day(0, 250000), day(500000, 0), day(0, 0)]
        data = solver.counts(rows, 2)
        self.assertEqual(data["adaptive_earlier_equal_later"], [1, 1, 1])
        self.assertEqual(data["methods"]["completed"]["charged_packets"], 3)
        self.assertEqual(data["methods"]["range_adapt"]["charged_packets"], 482)
        self.assertIsNone(data["methods"]["range_fixed"]["target_slots"])

    def test_unequal_masses(self):
        for x, d in [
            ([0, 2, None], [-3, 3]),
            ([1, 1], [2, 4, None]),
            ([-5, 0, 0], [1, 1, None]),
        ]:
            scale = math.lcm(len(x), len(d))
            small_x = x * (scale // len(x))
            large_d = d * (scale // len(d))
            for t in range(-3, 10):
                want = min(
                    sum(
                        not solver.late(a, b, t)
                        for a, b in zip(small_x, ds, strict=True)
                    )
                    for ds in set(itertools.permutations(large_d))
                )
                actual = solver.count(x, d, t, solver.pairing(x, d, t))
                self.assertEqual(want, actual)

    def test_missing_matters(self):
        x = [0, 0, 5]
        d = [0, None]
        got = solver.challenge(x, d, None)
        self.assertEqual(got["unit_denominator"], 6)
        self.assertEqual(got["on_time_units"], 3)
        rows = got["day_delay_rank_mass_zero_based"]
        with self.assertRaisesRegex(ValueError, "marginals"):
            solver.count(x, d, 5, rows[1:])

    def test_costs_from_aggregate_only(self):
        ref, alt = solver.from_steps()
        self.assertEqual((len(ref), len(alt)), (280, 280))
        self.assertEqual(ref.count(None), 1)
        self.assertEqual(alt.count(None), 1)
        self.assertEqual(alt[-3], 26_190_406_299)
        self.assertEqual(len(list(solver.levels())), 7)

    def test_finite_threshold(self):
        x = [-3] * 8
        d = [1, 2, 3]
        self.assertEqual(solver.challenge(x, d, 0)["deadline_ns"], -1)
        with self.assertRaisesRegex(ValueError, "earlier"):
            solver.challenge(x, d, 1)


if __name__ == "__main__":
    unittest.main()
