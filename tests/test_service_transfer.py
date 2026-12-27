"""No held-out draws. Check the coupling with atoms, clocks and causal controls."""

import itertools
import math
import unittest
from fractions import Fraction as F

from scripts import transfer_bounds as b


class Transfer(unittest.TestCase):
    def test_clock_and_missing(self):
        self.assertEqual(
            b.clock_ns(600, 118 * b.BLOCK, "cold"), (747976194800, 748127805200)
        )
        self.assertEqual(b.clock_ns(600, 1, "ready"), b.clock_ns(600, b.BLOCK, "ready"))
        self.assertNotEqual(
            b.clock_ns(600, 1, "ready"), b.clock_ns(600, 1 + b.BLOCK, "ready")
        )
        row = [600, 0, 0, [0, 0, 60, 0, 123, 0]]
        values = b.quantities(row, "cold")
        self.assertIsNone(values["vs_stop.completed"])
        self.assertIsNone(values[b.FLOOR])
        self.assertIsNotNone(values["completed"])
        self.assertEqual(len(values), 11)
        row[3][1] = 2 * b.BLOCK
        self.assertLess(b.quantities(row, "cold")["vs_stop.completed"], 0)
        self.assertIsNone(b.quantities(row, "cold")["vs_stop.range_fixed"])
        cold = b.clock_ns(600, 12, "cold")
        warm = b.clock_ns(600, 12, "ready")
        shared = b.clock_ns(600, 12, "share")
        self.assertEqual(sum(cold) - sum(warm), 32 * (sum(shared) - sum(warm)))

    def test_sharp_discrete_permutations(self):
        xs = [-7, -6, -6, -3, None]
        d = [0, 0, 2, 2, None]
        plans = [
            [b.add(a, z) for a, z in zip(xs, p, strict=True)]
            for p in set(itertools.permutations(d))
        ]
        self.assertEqual(len(plans), 30)
        ordered = [b.sorted_finite(y) for y in plans]
        v = b.sorted_finite(xs)
        for t in range(-10, 5):
            counts = [sum(y <= t for y in a) for a in ordered]
            a, m, h = b.envelopes(v, d, t, 5)
            self.assertEqual((a, h), (5 * min(counts), 5 * max(counts)))
            self.assertEqual(F(m, 25), F(sum(counts), 5 * len(counts)))
        for r, w in enumerate((-4, -4, -1, None, None), 1):
            answer = [b.point(row, r) for row in ordered]
            self.assertEqual(None if None in answer else max(answer), w)
            q = [[b.point(v, r + j)] * 3 for j in range(6 - r)]
            self.assertEqual(b.worst(q, d, 1), [w] * 3)
            independent = b.sorted_finite(b.add(x, z) for x in xs for z in d)
            self.assertEqual(
                b.independent(v, d, 5, F(r, 5)), b.point(independent, 5 * r)
            )

    def test_zero_cost_keeps_missing_group(self):
        self.assertEqual(b.worst([[0] * 3, [5] * 3], [9, None], 0), [5] * 3)
        self.assertEqual(b.worst([[0] * 3, [5] * 3], [9, None], 2), [23] * 3)
        self.assertEqual(b.worst([[0] * 3, [None] * 3], [9, None], 0), [None] * 3)
        self.assertEqual(b.independent([], [0, None], 3), None)
        self.assertEqual(b.point([12, 13], 3), None)

    def test_exact_orders(self):
        self.assertEqual(b.INVERSE, 27720)
        rows = [b.ranks(b.N, p, b.INVERSE) for p in b.LEVELS]
        self.assertEqual(
            [r[0] for r in rows], [1972, 1982, 1992, 2002, 2012, 2023, 2037]
        )
        self.assertEqual(
            [r[2] for r in rows], [2027, 2032, 2037, 2041, 2045, 2049, 2049]
        )
        for n in (1, 5, 17, 43):
            for p in (F(1, 2), F(3, 4), F(3909, 4000)):
                pmf = [
                    math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1)
                ]
                lo, mid, hi = b.ranks(n, p, 20)
                self.assertEqual(mid, math.ceil(p * n))
                self.assertEqual(
                    lo, max(i for i in range(n + 1) if sum(pmf[:i]) <= F(1, 20))
                )
                self.assertEqual(
                    hi, min(i for i in range(n + 2) if sum(pmf[i:]) <= F(1, 20))
                )

    def test_closed_pair(self):
        d = b.delays()
        for group in d.values():
            self.assertEqual(len(group), 280)
            self.assertEqual(group.count(None), 1)
        self.assertGreater(d["completed"][-2], 240 * b.NS)
        self.assertGreaterEqual(d["completed"][-3], 26_190_406_299)
        result = b.analyze([-40 * b.NS] * b.N, d["completed"])
        self.assertTrue(all(t < 0 for t in result["unit_ns"]))
        self.assertEqual(
            b.analyze([None] * b.N, d["paper_stop"])["unit_ns"], [None] * 3
        )

    def test_prior_chooses_fragment_before_reading(self):
        from unittest.mock import patch

        import numpy as np

        from qpv.design import plan
        from scripts import advance
        from scripts.service_transfer import packets

        p = plan(schedule="anytime", extension="constant")
        trace = []
        counts = np.full(32, 0, dtype=np.int64)
        counts[0] = b.BLOCK

        def blocks():
            trace.append("read")
            yield counts
            raise AssertionError("read past current release")

        real = advance.shift

        def announce(*args):
            trace.append("reserve")
            return real(*args)

        with patch.object(advance, "shift", side_effect=announce):
            first = next(packets(p, blocks(), np.random.default_rng(103)))
        self.assertEqual(trace, ["reserve", "read"])
        self.assertEqual(sum(first[0]), first[1])


if __name__ == "__main__":
    unittest.main()
