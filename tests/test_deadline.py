"""Cross-check finite-time power against both checkers and independent arithmetic."""

import itertools
import json
import math
import unittest
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as Q
from pathlib import Path

import check
from qpv import core
from scripts import deadline as d
from scripts import edgeworth as e
from scripts import local_response as local
from scripts import power as p
from scripts import power_limits as pl
from scripts import seek

ROOT = Path(__file__).resolve().parents[1]


def dec(q):
    return D(q.numerator) / D(q.denominator)


class Deadlines(unittest.TestCase):
    def setUp(self):
        self.r = json.loads((ROOT / "results/deadline.json").read_bytes())
        self.factor = list(itertools.chain.from_iterable(d.DATA["average"]))
        self.p = [x / 4 for row in p.honest()[0] for x in row]

    def test_design_search(self):
        for k, v in seek.derive().items():
            self.assertEqual(v, d.DATA[k])

    def test_executable_plans(self):
        reference = core.parse((ROOT / "math/power.plan").read_bytes())
        for suffix, block in [("1s", 250000), ("20ms", 5000)]:
            file = ROOT / ("math/deadline-" + suffix + ".plan")
            plan = core.parse(file.read_bytes())
            self.assertEqual(
                plan["source_sha256"],
                core.digest((ROOT / "math/deadline.json").read_bytes()),
            )
            for k in (
                "arm",
                "schedule",
                "slots",
                "attempt",
                "expected_slots",
                "geometry",
                "extension",
                "assumptions",
                "prior",
                "claim",
            ):
                self.assertEqual(plan[k], reference[k])
            self.assertEqual(
                (plan["block"], plan["candidates"]), (block, [self.factor])
            )
            n, menu = core.validate(plan)
            self.assertEqual(n, 60_000_000)
            self.assertEqual(menu, [check.factors(self.factor, "range")])
            log, c = menu[0]
            stream = core.Stream(plan)
            proof = self.r["new_score"]
            self.assertEqual(stream.cut + stream.budget * c, proof["threshold_ticks"])
            for i in range(32):
                row, a, b, z = i % 4, (i >> 2) & 1, (i >> 3) & 1, i >> 4
                self.assertEqual(
                    log[i], proof["log_ticks"][6 * row + 3 * a + (2 if b != z else b)]
                )

    def test_ledger(self):
        for key, sec in [("constant_class", 165), ("general_class", 139)]:
            item = self.r[key]
            self.assertLess(item["success_upper_1e9"], 977250000)
            self.assertEqual(item["n"], 250000 * sec)
            q = list(map(Q, item["comparison"]))
            self.assertEqual(sum(q), 1)
            self.assertGreater(min(q), 0)
            pos, neg = pl.local_laws()
            if key == "constant_class":
                pos, neg = p.collapse(pos), p.collapse(neg)
                prob = p.collapse(p.honest()[0])
            else:
                pos = local.recover(
                    [(*row[:4], Q(row[-1])) for row in item["local_assignments"]]
                )
                pos, neg = [[v / 4 for r in x for v in r] for x in [pos, neg]]
                prob = self.p
            r = Q(480, item["n"])
            self.assertEqual(
                q, [(1 + r) * x - r * y for x, y in zip(pos, neg, strict=True)]
            )
            with localcontext() as ctx:
                ctx.prec = 70
                high = [
                    math.ceil(dec(x / y).ln() * p.TICK)
                    for x, y in zip(prob, q, strict=True)
                ]
                self.assertEqual(item["upper_log_ratio_ticks"], high)
        for key in ["original_score", "new_score", "feedback_1s", "feedback_20ms"]:
            self.assertGreater(self.r[key]["success_lower_1e9"], 977250000)

    def test_frequency_cover(self):
        for name, item in self.r.items():
            if not isinstance(item, dict):
                continue
            dist = self.p if name != "constant_class" else p.collapse(p.honest()[0])
            ticks = item.get(
                "log_ticks",
                item.get("upper_log_ratio_ticks", self.r["new_score"]["log_ticks"]),
            )
            n = item["n"]
            omega = 8
            for lo, hi, i, j in item["cover_start_end_i_j"]:
                self.assertTrue(lo == omega and hi > lo)
                delta = Q(abs(ticks[i] - ticks[j]), p.TICK)
                angle = min(lo * delta, 6 - hi * delta)
                self.assertTrue(angle > 0 and n * dist[i] * dist[j] * angle**2 >= 100)
                omega = hi
            self.assertEqual(omega, 18000)
        # A two-point lattice cannot use this cover.
        self.assertRaisesRegex(
            ValueError, "gap", e.cover, [Q(1, 2)] * 2, [Q(0), Q(1, 10)], 40_000_000
        )

    def test_directed_exp_and_domains(self):
        with localcontext() as ctx:
            ctx.prec = 64
            for i in range(-50, 51):
                x = Q(i, 10)
                a, b = e.exponential(x)
                self.assertLessEqual(dec(a), dec(x).exp())
                self.assertLessEqual(dec(x).exp(), dec(b))
                self.assertLessEqual(b - a, Q(2, 10**12))
        self.assertRaises(ValueError, e.exponential, Q(6))
        ticks = self.r["new_score"]["log_ticks"]
        n = 145 * 250000
        test = e.Bound(self.p, ticks, n)
        self.assertRaises(ValueError, test.cdf, test.mean, True)
        self.assertRaises(ValueError, e.Bound, self.p, [-t for t in ticks], n)
        self.assertRaises(ValueError, e.Bound, self.p, [0] * 24, n)
        self.assertRaises(ValueError, e.Bound, self.p, ticks, 100)

    def test_outage_mgf(self):
        g = self.r["new_score"]["log_ticks"]
        with localcontext() as ctx:
            ctx.prec = 64
            for key in ["feedback_1s", "feedback_20ms"]:
                obj = self.r[key]
                for mode, prob, l, theta, count in [
                    ("loss", [Q(1, 4)] * 4, g[::6], D(96), 18750000),
                    ("extra", self.p, g, dec(Q(obj["theta"])), obj["block"] - 1),
                ]:
                    mgf = sum(
                        dec(x) * (-theta * y / p.TICK).exp()
                        for x, y in zip(prob, l, strict=True)
                    )
                    shift = D(obj[mode + "_shift_upper_1e12"]) / D(10**12)
                    self.assertLessEqual(count * max(D(0), mgf.ln()), theta * shift)
                    if mode == "loss":
                        self.assertGreaterEqual(
                            theta * (D(".25") - shift), 16 * D(2).ln()
                        )

    def test_feedback_pathwise(self):
        # Exhaust all toy schedules, including choices available to feedback.
        first = 3
        for block in [2, 3]:
            total = 6
            for active in itertools.product((-4, 3), repeat=first + block - 1):
                for lost in itertools.product((-2, 1), repeat=3):
                    d0 = min(sum(lost[:i]) for i in range(4))
                    d1 = min(sum(active[first : first + i]) for i in range(block))
                    lower = sum(active[:first]) + d0 + d1
                    for flag in itertools.product((0, 1), repeat=total):
                        if sum(flag) < first:
                            continue
                        t = next(
                            k
                            for k in range(block, total + 1, block)
                            if sum(flag[:k]) >= first
                        )
                        a = sum(flag[:t])
                        self.assertLess(a, first + block)
                        self.assertGreaterEqual(
                            sum(active[:a]) + sum(lost[: t - a]), lower
                        )


if __name__ == "__main__":
    unittest.main()
