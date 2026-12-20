"""Cross-check matched analytical certificates without numerical search."""

import hashlib
import json
import tempfile
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from io import BytesIO
from pathlib import Path

import check
from qpv.core import verify, wire
from scripts import matched_power as m
from scripts import vertices


class Matched(unittest.TestCase):
    def test_same_increments_and_distinct_charges(self):
        a = m.check_policy("same_score")
        b = m.check_policy("coupled")
        self.assertEqual(a[1:3], b[1:3])
        self.assertLess(b[-1], a[-1])
        plans = m.templates()
        m.check_plans(plans)
        plans["reference"]["geometry"]["offset_ps"] += 1
        with self.assertRaises(ValueError):
            m.check_plans(plans)

    def test_vertex_extrema_and_awarded_slope(self):
        boxes = vertices.vertices()
        self.assertEqual(len(boxes), 180)
        for name in m.CHOICES:
            raw = m.proposed(name)
            d = raw["candidates"][0]
            f = [[Q(v, 10**10) for v in d[j : j + 4]] for j in range(0, 16, 4)]
            k = min(
                sum(
                    min(f[2 * y + x][a] + f[2 * y + x][a + 2] for a in (0, 1))
                    for x in (0, 1)
                )
                / 4
                for y in (0, 1)
            )
            low, high = vertices.evaluate(boxes, f, k)
            _, unit = vertices.evaluate(boxes, f)
            self.assertEqual(high, unit)
            _, charged = check.factors(d, raw["extension"])
            self.assertGreaterEqual(Q(charged, 10**15), 1 - low / high)

    def test_projected_setup_budget_boundary(self):
        saved = json.loads(m.REPORT.read_bytes())
        data = json.loads(m.delivery.EXAMPLE.read_bytes())
        for step in (0, 1):
            data["bad_ppb"] = saved["delivery"]["common_max_ppb"] + step
            outcome = m.elapsed(wire(data), saved["proofs"])
            self.assertEqual(outcome["all_probability_conditions_met"], step == 0)
            for row in outcome["clocks"].values():
                self.assertEqual(
                    all(row["strict_lead_under_profile"].values()), step == 0
                )
        for kind, row in saved["delivery"]["clocks"].items():
            t = row["envelopes_ps"]
            for pair, (a, b) in row["differences_ps"].items():
                first, second = pair.split(" minus ")
                self.assertEqual(
                    (a, b), (t[first][0] - t[second][1], t[first][1] - t[second][0])
                )
                self.assertGreater(a, 0, kind)

    def test_matched_probabilities_can_lose_strict_lead(self):
        saved = json.loads(m.REPORT.read_bytes())
        data = json.loads(m.delivery.EXAMPLE.read_bytes())
        key = "same_score minus coupled"
        for kind, cap in (("cold", 1236335245319), ("warm", 1236595360926)):
            for ps in (cap, cap + 1, 1250000000000):
                data["checker"] = {"fixed": ps, "per_slot": 0}
                outcome = m.elapsed(wire(data), saved["proofs"])
                self.assertTrue(outcome["all_probability_conditions_met"])
                row = outcome["clocks"][kind]
                self.assertEqual(
                    row["max_checker_ps_per_block_for_separation"][key], cap
                )
                self.assertEqual(row["strict_lead_under_profile"][key], ps == cap)
                self.assertEqual(row["differences_ps"][key][0] > 0, ps == cap)

    def test_each_plan_checked_on_negative_control(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            folder = Path(d)
            for p in m.templates().values():
                fp = folder / "plan"
                fp.write_bytes(wire(p))
                trace = BytesIO()
                cert = verify(p, iter([([62500] * 4 + [0] * 28, None)] * 240), trace)
                self.assertEqual(cert["status"], "TIMEOUT")
                (folder / "trace").write_bytes(trace.getvalue())
                (folder / "cert").write_bytes(wire(cert))
                result = check.check(
                    fp,
                    folder / "trace",
                    folder / "cert",
                    pin=hashlib.sha256(wire(p)).hexdigest(),
                )
                self.assertEqual(wire(cert), wire(result))

    def test_weighted_transform(self):
        # Direct Decimal Taylor sums on a small exactly specified distribution.
        with localcontext() as ctx:
            ctx.prec = 80
            ticks = [-(10**13), 3 * 10**13]
            p = [Q(1, 4), Q(3, 4)]
            for r in (1, 121, 1199):
                calculated = m.weighted_cf(p, ticks, r)
                exact = [Decimal(0)] * 4
                for y, mass in zip(ticks, p, strict=True):
                    v = Decimal(y) / m.TICK
                    angle = r * v / 4
                    a = Decimal(mass.numerator) / mass.denominator
                    for j in range(150):
                        exact[j % 2] += a
                        exact[2 + j % 2] += v * a
                        a *= (-1 if j % 2 else 1) * angle / (j + 1)
                for h, t in zip(exact, calculated[0] + calculated[1], strict=True):
                    self.assertLess(abs(h * m.U - t), 1032)
