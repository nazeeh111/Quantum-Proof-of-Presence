"""Challenge both record definitions, the smoothing signs and the exact arithmetic."""

import cmath
import decimal
import itertools
import json
import math
import random
import unittest
from collections import Counter
from fractions import Fraction as F

from qpv.core import wire
from scripts import lag_delivery as delivery
from scripts import lag_kernel as k
from scripts import paired_lead as p


def hit(path, level):
    return next(
        (i for i, s in enumerate(itertools.accumulate(path), 1) if s >= level), math.inf
    )


def near(path, a, b, m, d):
    i, j = hit(path, a), hit(path, b)
    return i <= m and j <= i + d


class Walk(unittest.TestCase):
    def test_outward_and_inward_smoothing_including_ties(self):
        n = 4
        a, b = 4, 9
        for path in itertools.product((-2, 0, 4, 5, 10), repeat=n):
            i, j = hit(path, a), hit(path, b)
            self.assertLessEqual(i, j)
            for d in (0, 1, 2):
                bad = j <= n and j <= i + d
                self.assertEqual((j <= n and j >= i + d + 1), not bad and j <= n)
                self.assertEqual((i <= n and j >= i + d + 1), not bad and i <= n)
                for delta in itertools.product((-1, 1), repeat=n):
                    # unit perturbations in tenths. Last two slots can be arbitrary.
                    blurred = [10 * x + u for x, u in zip(path, delta, strict=True)] + [
                        100,
                        100,
                    ]
                    if near(blurred, 10 * a - n, 10 * b + n, n - d, d):
                        self.assertTrue(bad)
                    if bad:
                        self.assertTrue(near(blurred, 10 * a + n, 10 * b - n, n, d))

    def test_overshoot_aggregation_matches_exhaustive_enumeration(self):
        inc = (-2, 0, 3, 6)

        def transition(a, lo, hi):
            out = Counter()
            for x, w in a.items():
                for y in inc:
                    if lo <= x + y < hi:
                        out[x + y] += w / F(len(inc))
            return out

        for m, d in ((1, 0), (1, 2), (3, 1), (4, 2)):
            initial = Counter({0: F(1)})
            a = initial.copy()
            total = Counter()
            for _ in range(m):
                total += a
                a = transition(a, -math.inf, 3)
            survived = transition(total, 3, 6)
            for _ in range(d):
                survived = transition(survived, -math.inf, 6)
            bad = 1 - sum(a.values()) - sum(survived.values())
            direct = sum(
                near(items, 3, 6, m, d)
                for items in itertools.product(inc, repeat=m + d)
            )
            self.assertEqual(bad, F(direct, len(inc) ** (m + d)))

    def test_last_two_looks_matter_even_after_change_of_law(self):
        # The raw endpoint at 215 s is insufficient on its own.
        m = p.matched_power
        _, mass, ticks, gate, _ = m.check_policy("same_score")
        u = math.ceil(m.fp.endpoint(mass, ticks, gate, 215 * k.RATE) * p.PPB)
        self.assertEqual(u, 977076575)
        self.assertEqual(m.bridge.transport(u, "upper"), 977102497)
        proof = json.loads(m.REPORT.read_bytes())["proofs"]["same_score"]
        self.assertLess(m.bridge.transport(u, "upper"), p.GOAL)
        self.assertGreater(
            m.bridge.transport(proof["pair"]["success_lower_1e9"], "lower"), p.GOAL
        )

    def test_identical_increments_allow_equality_on_first_packet(self):
        z, x, a, b = p.model()
        self.assertGreater(min(z), 0)
        self.assertGreater(max(x) * k.RATE, b * k.TICK)
        self.assertEqual(b - a, F(21815721960, 10**9))

    def test_exact_cut_formula_for_entire_finite_horizon(self):
        # Enumerate short signed paths including both barriers and late first hits.
        inc = (-1, 0, 1, 2, 5)

        def move(measure, lo, hi):
            out = Counter()
            for x, w in measure.items():
                for y in inc:
                    if lo <= x + y < hi:
                        out[x + y] += w / F(len(inc))
            return out

        n = 5
        for d in range(n):
            a = Counter({0: F(1)})
            total = Counter()
            for _ in range(n - d):
                total += a
                a = move(a, -math.inf, 2)
            combined = a + move(total, 2, 5)
            self.assertLessEqual(sum(combined.values()), 1)
            for _ in range(d):
                combined = move(combined, -math.inf, 5)
            exact = sum(
                hit(v, 5) <= n and hit(v, 5) <= hit(v, 2) + d
                for v in itertools.product(inc, repeat=n)
            )
            self.assertEqual(F(exact, 5**n), 1 - sum(combined.values()))

    def test_actual_horizon_sandwich(self):
        n = 4

        def event(path, a, b, d):
            return hit(path, b) <= n and hit(path, b) <= hit(path, a) + d

        for path in itertools.product((-2, 0, 4, 5, 10), repeat=n):
            for delta in itertools.product((-1, 1), repeat=n):
                y = [10 * x + z for x, z in zip(path, delta, strict=True)]
                for d in range(4):
                    target = event(path, 4, 9, d)
                    self.assertLessEqual(event(y, 40 - n, 90 + n, d), target)
                    self.assertLessEqual(target, event(y, 40 + n, 90 - n, d))


class Arithmetic(unittest.TestCase):
    def test_exact_signed_middle_product(self):
        g = random.Random(421)
        with decimal.localcontext() as ctx:
            ctx.prec = 5  # global precision is irrelevant
            for j in (1, 3, 14, 77, k.TERMS):
                a = [g.randrange(-4 * k.U, 4 * k.U + 1) for _ in range(3 * j + 1)]
                b = [g.randrange(-4 * k.U, 4 * k.U + 1) for _ in range(2 * j + 1)]
                expected = k.Toeplitz(a, j).apply(b)
                for i in range(j + 1) if j < k.TERMS else (0, 1, j - 1, j):
                    acc = sum(x * a[i + 2 * j - l] for l, x in enumerate(b))
                    self.assertEqual(expected[i], acc)
                v = [4 * k.U] * (3 * j + 1)
                r = [-4 * k.U] * (2 * j + 1)
                self.assertEqual(
                    k.Toeplitz(v, j).apply(r), [-16 * k.U * k.U * (2 * j + 1)] * (j + 1)
                )
        with self.assertRaises(ValueError):
            k.Toeplitz([0, 1, 2, 4 * k.U + 1], 1)

    def test_codebook_and_masks(self):
        k.verify_constants()
        for n, expect in enumerate(((1, 0), (0, -1), (-1, 0), (0, 1))):
            a, b = k.phase(n, 4)
            self.assertLess(abs(a - k.V * expect[0]) + abs(b - k.V * expect[1]), 100)
            self.assertEqual(k.phase(n, 4), k.phase(n - 400, 4))
        for lower, upper in ((-32, 79), (F(4, 3), F(27, 5)), (0, 96)):
            for j in (1, 9, 713, 1280):
                x, y = k.arc_mask(lower, upper, j)
                h = 2j * math.pi * j
                ref = (
                    cmath.exp(-h * float(lower) / k.PERIOD)
                    - cmath.exp(-h * float(upper) / k.PERIOD)
                ) / h
                self.assertLess(abs(ref - complex(x, y) / k.U), 1e-14)

    def test_complex_projection_by_direct_summation(self):
        # A small calculation using every negative mode explicitly.
        n = 13
        transition = k.kernel([F(1, 2)] * 2, [10**12, -11 * 10**11], n)
        l, h = F(-3), F(43, 2)
        step = k.Step(transition, l, h)
        current = k.atom(n)
        for _ in range(5):
            terms = []
            for (u, v), (s, t) in zip(transition, current, strict=True):
                terms.append(((u * s - v * t) // k.U, (u * t + v * s) // k.U))
            expected = []
            for j in range(n + 1):
                x = y = 0
                for q in range(-n, n + 1):
                    r, w = terms[abs(q)]
                    z = j - q
                    a, b = k.arc_mask(l, h, abs(z))
                    w = w if q >= 0 else -w
                    b = b if z >= 0 else -b
                    x += r * a - w * b
                    y += r * b + w * a
                expected.append((x // k.U, y // k.U))
            current = step.apply(current)
            self.assertEqual(current, expected)


class Service(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(p.OUT.read_bytes())
        cls.profile = json.loads(delivery.pipeline.EXAMPLE.read_bytes())

    def test_qualifying_lags_and_timeouts(self):
        rows = self.data["lead_seconds"]
        for mode, lag in (("both_return", 25), ("allow_slower_timeout", 26)):
            for tail in ("", "_shift"):
                self.assertGreaterEqual(rows[str(lag)][mode + tail][0], p.GOAL)
                self.assertLess(rows[str(lag + 1)][mode + tail][1], p.GOAL)
        for d, row in rows.items():
            self.assertLess(row["both_return"][1], row["allow_slower_timeout"][0], d)
            self.assertLess(row["both_return"][1] - row["both_return"][0], 250)
        self.assertIn(p.GOAL - rows["26"]["both_return_shift"][1], range(1, 100))

    def test_two_delivery_failures_can_change_an_upper_claim(self):
        r = delivery.calculate(self.data, wire(self.profile))
        cold = r["clocks"]["cold"]
        self.assertTrue(cold["strict_lead_under_profile"])
        self.assertLess(cold["target_lead_ps"][0], 25 * 10**12)
        self.assertGreater(cold["target_lead_ps"][0], 24 * 10**12)
        self.assertGreater(cold["target_lead_ps"][1], 26 * 10**12)
        limit = cold["cases"]["26"]["max_bad_ppb_for_upper"]
        for e in (limit, limit + 1):
            x = delivery.bounds(
                self.data["lead_seconds"], wire({**self.profile, "bad_ppb": e}), "cold"
            )
            self.assertEqual(e == limit, x["target_lead_ps"][1] < 26 * 10**12)
        slow = {**self.profile, "checker": {"fixed": 2 * 10**12, "per_slot": 0}}
        c = delivery.bounds(self.data["lead_seconds"], wire(slow), "cold")
        self.assertFalse(c["strict_lead_under_profile"])
        self.assertLess(c["target_lead_ps"][0], 0)
        no = {**self.profile, "bad_ppb": 10**9}
        self.assertEqual(
            delivery.bounds(self.data["lead_seconds"], wire(no), "warm")[
                "target_lead_ps"
            ],
            [None, None],
        )
