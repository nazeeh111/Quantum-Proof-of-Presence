"""Independent exercise of the finite-model separation and its scope."""

import hashlib
import itertools
import json
import math
import unittest
from fractions import Fraction as Q
from pathlib import Path

import check
from qpv import core
from scripts import power

ROOT = Path(__file__).resolve().parents[1]


class Power(unittest.TestCase):
    def test_receipt(self):
        result = json.loads((ROOT / "results/power.json").read_bytes())
        self.assertEqual(result, power.certificate())
        self.assertGreater(result["average"]["success_lower_1e6"], 977250)
        self.assertLess(result["constant_class"]["success_upper_1e6"], 977250)
        self.assertEqual(result["honest_agreement_bell_weight"], "343697/920000000")

    def test_plan_equals_both_engines(self):
        plan = core.parse((ROOT / "math/power.plan").read_bytes())
        enrolled = hashlib.sha256(
            (ROOT / "data/reference.json").read_bytes()
        ).hexdigest()
        self.assertEqual(plan["source_sha256"], enrolled)
        self.assertEqual(
            (plan["slots"], plan["schedule"], plan["block"]), (1, "anytime", 250000)
        )
        self.assertEqual(plan["extension"], "range")
        n, menu = core.validate(plan)
        self.assertEqual(n, 60000000)
        self.assertEqual(len(menu), 1)
        factor, ticks, c = power.averaged()
        self.assertEqual(plan["candidates"], [factor])
        cert = check.factors(factor, "range")
        self.assertEqual(menu[0], cert)
        self.assertEqual(cert[1], c)
        for j in range(32):
            row, a, b, d = j % 4, (j >> 2) & 1, (j >> 3) & 1, j >> 4
            self.assertEqual(cert[0][j], ticks[row * 6 + a * 3 + (b if b == d else 2)])
        self.assertEqual(64 * check.ln_bounds(Q(2))[1] + 480 * c, 68996820383220704)

    def test_projection_is_essential(self):
        a, b, _ = power.boxes(power.DATA["plus"])
        cap = Q(480, 41000000)
        self.assertLess((1 + cap) * a[2][2] - cap * b[2][2], 0)
        q = [
            (1 + cap) * x - cap * y
            for x, y in zip(power.collapse(a), power.collapse(b), strict=True)
        ]
        self.assertEqual(sum(q), 1)
        self.assertGreater(min(q), 0)
        self.assertEqual(
            list(map(str, q)),
            json.loads((ROOT / "results/power.json").read_bytes())["constant_class"][
                "projected_q"
            ],
        )
        # Uncollapse mismatches following the honest conditional. This distribution
        # cannot supply the required comparison mean for the averaged rule.
        f, _, slope = power.averaged()

        def val(i, x, y):
            return Q(f[4 * i + x + 2 * y], 10**10)

        highest = max(
            sum(val(i, r[i % 2], r[2 + i // 2]) for i in range(4)) / 4
            for r in itertools.product((0, 1), repeat=4)
        )
        joined = sum(
            q[4 * i + 2 * x + y] * val(i, x, y)
            for i in range(4)
            for x, y in itertools.product((0, 1), repeat=2)
        )
        mean = (joined + q[-1] * Q(sum(f), 16 * 10**10)) / highest
        self.assertGreater(mean - 1 - cap * Q(slope, 10**15), Q(375, 10**9))

    def test_mutations(self):
        bad = [row[:] for row in power.DATA["plus"]]
        bad[3][5] += 1
        bad[3][3] -= 1
        with self.assertRaisesRegex(ValueError, "mismatch depends on x"):
            power.boxes(bad)
        with self.assertRaises(ValueError):
            power.moment_bound([Q(1)], [5], 1000)
        for x in (Q(1, 10), Q(1), Q(337, 200), Q(23, 10), Q(3)):
            val = math.erfc(float(x) / math.sqrt(2)) / 2
            self.assertLess(float(power.normal(x, False)), val)
            self.assertGreater(float(power.normal(x, True)), val)
        for r in (Q(2), Q(1, 2), Q(12345, 14017), Q(1), Q(999999, 999000)):
            self.assertEqual(power.log_ticks(r), check.ln_bounds(r))
