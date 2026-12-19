"""Finite CDF envelope, stochastic order and independent exponential grid checks."""

import itertools
import json
import math
import unittest
from fractions import Fraction as Q
from pathlib import Path

from scripts import deadline as d
from scripts import power as pw
from scripts import variation as v

ROOT = Path(__file__).resolve().parents[1]


class Variation(unittest.TestCase):
    def test_dominance(self):
        # Exhaust all 1/8-grid conditional laws on four levels, including ties
        # in the first pair of labels. Every dominated quantile is pointwise lower.
        ticks = [-3, -3, 0, 2]
        x = [Q(1, 4)] * 4
        eps = Q(1, 8)
        y = v.envelope(x, ticks, eps)

        def quantile(m):
            return [
                t
                for weight, t in zip(m, ticks, strict=True)
                for _ in range(int(8 * weight))
            ]

        witness = quantile(y)
        for weights in itertools.product(range(9), repeat=4):
            if sum(weights) != 8:
                continue
            p = [Q(w, 8) for w in weights]
            if any(
                sum(a - b for a, b, l in zip(p, x, ticks, strict=True) if l <= t) > eps
                for t in set(ticks)
            ):
                continue
            self.assertTrue(
                all(a <= b for a, b in zip(witness, quantile(p), strict=True))
            )
        self.assertRaises(ValueError, v.envelope, x, ticks, Q(1, 2))

    def test_convolution_grid(self):
        for m in (3, 16):
            masses = [v.survival(i - 1, m) - v.survival(i, m) for i in range(1, 97)]
            self.assertTrue(min(masses) > 0)
            self.assertEqual(sum(masses) + v.survival(96, m), 1)
            for j in (1, 5, 20, 96):
                # Integrate the joint density using a different numerical route.
                x = j * math.log(8 / 7)
                step = x / 2000
                survival = math.exp(-x) + sum(
                    math.exp(-u - m * (x - u)) * step
                    for u in [(k + 0.5) * step for k in range(2000)]
                )
                self.assertAlmostEqual(float(v.survival(j, m)), survival, delta=2e-7)

    def test_tolerance_and_horizon(self):
        obj = json.loads((ROOT / "results/variation.json").read_bytes())
        ticks, c, _ = d.average(d.DATA["average"])
        p = [x / 4 for row in pw.honest()[0] for x in row]
        for row, (eps, n, lam) in zip(obj["rows"], v.GRID, strict=True):
            self.assertEqual(row["conditional_cdf_tolerance_ppb"], eps)
            worst = v.envelope(p, ticks, Q(eps, 10**9))
            self.assertEqual(
                sum(abs(a - b) for a, b in zip(p, worst, strict=True)),
                2 * Q(eps, 10**9),
            )
            for label, sec, block in [
                ("one_second", n + 1, 250000),
                ("twenty_ms", n, 5000),
            ]:
                cert = row[label]
                self.assertEqual((cert["n"], cert["block"]), (sec * 250000, block))
                self.assertEqual(cert["max_outage_seconds"], min(75, 240 - sec))
                self.assertGreater(cert["success_lower_1e9"], 977250000)
                self.assertEqual(
                    Q(cert["theta"]), Q(lam, 10) if block == 250000 else Q(10)
                )
                for left, right, i, j in cert["cover_start_end_i_j"]:
                    gap = Q(abs(ticks[i] - ticks[j]), pw.TICK)
                    arc = min(left * gap, 6 - right * gap)
                    self.assertTrue(
                        arc > 0 and cert["n"] * worst[i] * worst[j] * arc**2 >= 100
                    )
        self.assertRaises(
            ValueError, v.compute, p, ticks, c, 166, Q(17, 10), 250000, 16, 75
        )


if __name__ == "__main__":
    unittest.main()
