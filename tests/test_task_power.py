"""No live source. Independent numerical checks and perturbation tests."""

import copy
import itertools
import json
import math
import unittest
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as F

from scripts import task_clip as c
from scripts import task_power as p
from scripts import task_verify as v


class TaskProof(unittest.TestCase):
    def test_cap_units(self):
        # A unit here is 10^-12. Saturation must return 10^12 of them.
        with localcontext() as ctx:
            ctx.prec = 90
            for val in [-510, -40, -39, -13, -1, -0.01, -1e-16, 0, 1, 300]:
                q = F(str(val))
                z = p.upper_exp(q)
                target = min(D(1), (D(q.numerator) / q.denominator).exp()) * p.DISPLAY
                self.assertGreaterEqual(z, target)
                self.assertLess(z - target, 2)
            self.assertEqual(p.upper_exp(F(0)), p.DISPLAY)
            self.assertGreater(p.upper_exp(F(-1)), p.DISPLAY // 3)
            self.assertEqual(p.upper_exp(F(-45)), 1)
        self.assertEqual(p.early(3999, 100, 0, 1), p.DISPLAY)
        self.assertEqual(p.late(1, 100, 480, 2), p.DISPLAY)

    def test_equivalent_proofs(self):
        pwr = json.loads(p.OUT.read_bytes())
        clipped = json.loads(c.OUT.read_bytes())
        v.verify(pwr, clipped)
        for field, bad in (
            ("blend_milli", [0, 25, 53, 119, 332, 346, 754]),
            ("price", "1/2"),
            ("base", "1"),
            ("tasks", 1616),
            ("width", 100),
            ("favorable_mass", "1"),
        ):
            patched = {**pwr["optimal"]["bounded_adaptive"], field: bad}
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "adaptive rule"),
            ):
                v.strategy(patched, D(1))
        damaged = copy.deepcopy(pwr)
        damaged["optimal"]["bounded_adaptive"]["branches"][4]["margin_ticks"] += 1
        with self.assertRaises(ValueError), localcontext() as ctx:
            ctx.prec = 90
            v.strategy(damaged["optimal"]["bounded_adaptive"], D(1))
        self.assertEqual(
            [t["clipped"]["quantile"] for t in clipped["comparisons"]],
            [[160, 160], [1842, 1842], [1648, 1648]],
        )

    def test_tree_extension(self):
        # For every omitted edge, independently recover the true signed
        # parity correlations and the opposite product at that edge.
        with localcontext() as ctx:
            ctx.prec = 60
            z = 1 / D(2).sqrt()
            s = (1, 1, 1, -1)
            for omitted in range(4):
                stats = [0] * 4
                for events in itertools.product((-1, 1), repeat=3):
                    prob = math.prod((1 + z * i) / 2 for i in events)
                    edges = [0] * 4
                    for i, l in zip(
                        (k for k in range(4) if k != omitted), events, strict=True
                    ):
                        edges[i] = s[i] * l
                    edges[omitted] = math.prod(v for v in edges if v)
                    self.assertEqual(math.prod(edges), 1)
                    stats = [
                        a + prob * t * r
                        for a, t, r in zip(stats, edges, s, strict=True)
                    ]
                for i, q in enumerate(stats):
                    self.assertLess(
                        abs(q - (-(z**3) if i == omitted else z)), D("1e-55")
                    )
                self.assertLess(z**3, F(1, 2))

    def test_dual_price_and_known_paths(self):
        with localcontext() as ctx:
            ctx.prec = 70
            for y in (F(3, 7), p.LAMBDA, F(1)):
                for x in (F(0), y / 2, y, (y + 1) / 2, F(1)):

                    def dec(f):
                        return D(f.numerator) / f.denominator

                    price = p.dual_ticks(x, y)
                    optimum = max(D(0), 1 / dec(y) - 1 / dec(x)) if x else 0
                    actual = ((1 + dec(x) * optimum).ln() - dec(y) * optimum) * p.SCALE
                    self.assertEqual(price, math.ceil(actual))
                    for r in [0, 1, 2, 480]:
                        self.assertLessEqual(
                            (1 + dec(x) * r).ln() - dec(y) * r, D(price) / p.SCALE
                        )
        y = p.adaptive_certificate()
        self.assertEqual(
            min(h["margin_ticks"] for h in y["branches"][:-1]), 189827544677
        )
        self.assertEqual(y["favorable_mass"], "503/512")
        self.assertLess(y["branches"][-1]["margin_ticks"], 0)
        self.assertEqual(p.stake(2, True, 0, 0), (F(0), 0))
        self.assertEqual(p.stake(7, False, 0, 1), (F(754, 1000), 0))
        self.assertEqual(p.stake(7, False, 0, 0), (F(754, 1000), 4))

    def test_totals_and_loss_boundaries(self):
        for m in [4, 100, 512]:
            a, b = map(sum, zip(*p.masses(m), strict=True))
            self.assertLessEqual(a, p.U)
            self.assertGreaterEqual(b, p.U)
            self.assertLess((b - a) * p.DISPLAY, p.U // 10**10)
        self.assertLess(p.indicator(4)[0] * 4, 3 * p.U)
        self.assertEqual(p.debit(123, 0, F(3, 4), "max"), 0)
        for n in [1, 10, 40, 1615, 1812, 1921]:
            cost = p.debit(n, 480, F(3, 4), "exact")
            self.assertGreater(cost, 0)
            self.assertLess(cost, p.debit(n, 480, F(3, 4), "max"))


class Clipped(unittest.TestCase):
    def test_local_constraints_at_extremes(self):
        for _, _, width, r, _ in c.CASES:
            stake = F(r, 1000)
            g = [c.value(k, width, stake) for k in range(101)]
            self.assertTrue(all(1 - 3 * stake <= v <= 1 + stake for v in g))
            # Exact maximum over the larger constraint sum of wins <=300.
            best = {0: F(0)}
            for _ in range(4):
                nxt = {}
                for q, value in best.items():
                    for i, x in enumerate(g):
                        if q + i <= 300:
                            nxt[q + i] = max(nxt.get(q + i, 0), value + x)
                best = nxt
            self.assertEqual(max(best.values()), 4)

    def test_deficit_jump_against_exhaustive_paths(self):
        weights = {0: 3 * p.U // 5, 1: p.U // 4, 4: 3 * p.U // 20}
        limits = [0, 2, 3]
        step, err, _ = c.directional(weights, limits, 3, 3)
        for j in range(len(limits)):
            t = 4 + j
            exact = F(0)
            for path in itertools.product(weights, repeat=t):
                if any(sum(path[: 4 + k]) <= limits[k] for k in range(j + 1)):
                    exact += F(math.prod(weights[v] for v in path), p.U**t)
            self.assertLessEqual(step[j], p.U * exact)
            self.assertLessEqual(p.U * exact, step[j] + err)

    def test_binary_upper_bound(self):
        for a in json.loads(c.OUT.read_bytes())["comparisons"]:
            r = a["binary"]
            rebuilt = c.binary_limit(
                r["n"], r["budget"], F(r["coefficient"]), r["miss_cut"], r["pricing"]
            )
            self.assertEqual(r, rebuilt)
            self.assertGreaterEqual(
                r["required_at_least"] - a["clipped"]["quantile"][1], 31
            )
        with self.assertRaises(ValueError):
            c.upper_risk(1700, 480, F(1, 3), "exact")
