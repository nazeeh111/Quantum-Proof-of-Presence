"""Independent finite product checks of the capped resource calculation."""

import itertools
import json
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from math import prod

from scripts import prefix_cost as p


def val(groups, xs):
    return prod(
        min(t.cap, 1 + t.c * x) ** t.count for t, x in zip(groups, xs, strict=True)
    )


class Capped(unittest.TestCase):
    def test_exact_grid(self):
        options = [
            p.Rate(n, s, c)
            for n in (1, 2)
            for s in [Q(0), Q(1, 4), Q(1, 2), Q(1)]
            for c in [Q(1), Q(5, 4), Q(2)]
        ]
        for x, y in itertools.combinations_with_replacement(options, 2):
            for b in map(Q, [0, 1, 3]):
                groups = [x, y]
                price, chosen = p.solve(groups, b)
                p.support(groups, b, price, chosen)
                best = val(groups, chosen)
                # Finite check on each pair, one quarter-unit resolution.
                for u in range(int(4 * b) // x.count + 1):
                    v = (4 * b - x.count * u) // y.count
                    self.assertGreaterEqual(best, val(groups, [Q(u, 4), Q(v, 4)]))
                self.assertGreaterEqual(
                    best, val(groups, [b / (x.count + y.count)] * 2)
                )

    def test_support_rejects_false_optima(self):
        high = p.Rate(1, Q(1), Q(2))
        low = p.Rate(1, Q(1, 4), Q(2))
        # Spending an arbitrary 1/2 on each underestimates the joint supremum.
        self.assertLess(val([high, low], [Q(1, 2)] * 2), 2)
        with self.assertRaises(ValueError):
            p.support([high, low], Q(1), Q(1, 2), [Q(1, 2)] * 2)
        with self.assertRaisesRegex(ValueError, "budget"):
            p.support([high], Q(2), Q(1, 2), [Q(1)])
        cap = p.Rate(1, Q(1), Q(1))
        p.support([cap], Q(480), Q(0), [Q(0)])

    def test_reports_by_decimal(self):
        data = json.loads((p.ROOT / "results/prefix-cost.json").read_bytes())
        with localcontext() as ctx:
            ctx.prec = 90
            for name, groups, _ in p.examples():
                row = data[name]
                log = Decimal(0)
                for item, x in zip(groups, map(Q, row["per_slot"]), strict=True):
                    u = 1 + item.c * x
                    log += item.count * (Decimal(u.numerator) / u.denominator).ln()
                lo, hi = row["optimal_ticks"]
                self.assertLessEqual(lo, log * p.TICK)
                self.assertGreaterEqual(hi, log * p.TICK)
                self.assertLessEqual(hi - lo, 1)
        data["active_deadline"]["price"] = "0"
        with self.assertRaises(ValueError):
            p.audit(data)
