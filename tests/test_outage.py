"""Small exact walks and independent controls for uniform honest deadlines."""

import cmath
import json
import math
import unittest
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as F
from itertools import accumulate, combinations, product

from scripts import delivery, outage
from scripts import first_passage as fp


def envelope(path, k):
    """Level forced by checks bracketing each potential peak."""
    return max(
        min(
            max(path[j - a], path[j + c])
            for a in range(k + 1)
            for c in range(k + 1 - a)
        )
        for j in range(k, len(path) - k, k)
    )


def saved():
    return json.loads((outage.ROOT / "results/outage.json").read_bytes())


class Outage(unittest.TestCase):
    def test_runs_and_neighbour_pairs(self):
        # Thresholding commutes with max and min. Exhausting binary paths
        # therefore tests the identity at every level, including ties.
        for k, peaks in ((1, 6), (2, 4), (3, 2), (4, 1)):
            n = (peaks + 1) * k
            for path in product((0, 1), repeat=n + 1):
                level = max(min(path[s : s + k]) for s in range(1, n - k + 1))
                self.assertEqual(envelope(path, k), level)
        self.assertEqual(envelope((0, 0, 8, 0, 0), 2), 0)

    def test_all_interleavings(self):
        # Look every two slots. At least four active draws have arrived
        # after six slots. Extra entries on either tape may never be read.
        for active in product((-2, 1), repeat=6):
            guarantee = envelope(list(accumulate(active, initial=0)), 2)
            for interrupted in product((-1, 2), repeat=2):
                floor = guarantee + min(accumulate(interrupted, initial=0))
                for used in range(3):
                    for where in combinations(range(6), used):
                        a = u = score = 0
                        seen = []
                        for j in range(6):
                            if j in where:
                                score += interrupted[u]
                                u += 1
                            else:
                                score += active[a]
                                a += 1
                            if j % 2:
                                seen.append(score)
                        self.assertGreaterEqual(max(seen), floor)

    def test_cyclic_covariance_with_ties(self):
        x = (-3, 0, 2, 2, 2)
        mu = F(sum(x), len(x))
        var = sum((i - mu) ** 2 for i in x) / len(x)
        absolute = []
        correction = F(0)
        for n in range(1, 7):
            total = len(x) ** n
            neg = neg2 = m = m2 = mz = mag = 0
            for xs in product(x, repeat=n):
                z = sum(xs)
                w = max(0, -z)
                peak = max(accumulate(xs, initial=0))
                neg += w
                neg2 += w * w
                mag += abs(z)
                m += peak
                m2 += peak * peak
                mz += peak * z
            correction += F(neg2, n * total) + mu * F(neg, total)
            absolute.append(F(mag, total))
            extra, bound = outage.maximum(n, mu, var, absolute)
            cross = F(mz, total) - F(m, total) * n * mu
            self.assertEqual(cross, n * var - correction)
            self.assertEqual(F(m, total), n * mu + extra)
            self.assertLessEqual(F(m2, total) - F(m, total) ** 2, cross)
            self.assertLessEqual(cross, bound)
        self.assertLess(bound, n * var)

    def test_short_sum_and_exponential_arithmetic(self):
        prob = saved()["probability"]
        p, ticks, _ = fp.model()
        with localcontext() as ctx:
            ctx.prec = 65
            for exponent in (25, -18, -6, -20):
                mgf = sum(
                    D(q.numerator) / D(q.denominator) * (D(exponent * t) / 10**15).exp()
                    for q, t in zip(p, ticks, strict=True)
                )
                r = outage.rate(p, ticks, exponent)
                self.assertGreaterEqual(D(r.numerator) / D(r.denominator), mgf.ln())
        # Diagnostic floating-point comparison. The proof uses intervals.
        af = prob["extra_second"]["absolute_moment_upper_ppb_by_slot"]
        self.assertEqual([r for r, _ in af], [r for _, r in outage.anchors()])
        angles = list(range(1, 600, 2))
        phases = [
            sum(
                float(q) * cmath.exp(1j * t * odd / (4 * 10**15))
                for q, t in zip(p, ticks, strict=True)
            )
            for odd in angles
        ]
        for count, upper in [*af[::19], af[-1]]:
            part = (
                16
                / math.pi
                * sum(
                    (1 - (phase**count).real) / (odd * odd)
                    for odd, phase in zip(angles, phases, strict=True)
                )
            )
            self.assertLess(part, upper / 10**9)
            self.assertLess(upper / 10**9 - part, 0.009)
        with self.assertRaisesRegex(ValueError, "curvature"):
            outage.quadratic(F(172, 100), F(12, 100))

    def test_two_different_coarse_times(self):
        record = saved()
        prob = record["probability"]
        raw = delivery.EXAMPLE.read_bytes()
        profile = delivery.profile(raw)
        geom = delivery.plans()
        self.assertEqual(outage.delivery_bounds(prob, raw), record["delivery"])
        for grid, n, m in (
            ("seconds", 36100000, 36250000),
            ("slots", 36210000, 36500000),
        ):
            proof = record["delivery"][grid]
            for kind in ("cold", "warm"):
                self.assertTrue(proof[kind]["all_caps_earlier"])
                for b in (0, 1, 37, 75):
                    fine, lower, upper, diff = proof[kind]["rows"][b]
                    self.assertEqual(diff, lower - fine)
                    for ms, t, want in ((20, n, fine), (1000, m, upper)):
                        self.assertEqual(
                            delivery.pipeline(profile, kind, geom, ms, t + b * 250000)[
                                "finish_upper_ps"
                            ],
                            want,
                        )
                    matched = record["delivery"]["seconds"][kind]["rows"][b]
                    self.assertEqual(lower, matched[1])
                    if grid == "slots":
                        self.assertGreater(upper, matched[2])
            threshold = proof["maximum_exception_ppb"]
            for j in (0, 1):
                changed = dict(profile, bad_ppb=threshold + j)
                new = outage.delivery_bounds(prob, json.dumps(changed).encode())
                self.assertEqual(new[grid]["cold"]["all_caps_earlier"], j == 0)
        profile["checker"]["fixed"] = 25 * 10**9
        slower = outage.delivery_bounds(prob, json.dumps(profile).encode())
        self.assertFalse(slower["slots"]["warm"]["all_caps_earlier"])
        self.assertLess(slower["slots"]["warm"]["minimum_margin_ps"], 0)

    def test_limit_one_picosecond_and_backlog(self):
        record = saved()
        proof = record["delivery"]
        cfg = delivery.profile(delivery.EXAMPLE.read_bytes())
        geom = delivery.plans()
        for grid, n, kind, expected in (
            ("slots", 36210000, "warm", 19955398488),
            ("slots", 36210000, "cold", 20005039795),
            ("seconds", 36100000, "warm", 20010665066),
            ("seconds", 36100000, "cold", 20045159292),
        ):
            rows = proof[grid][kind]
            limits = rows["checker_limit_ps_by_cap"]
            self.assertEqual(min(limits), expected)
            self.assertEqual(rows["common_checker_limit_ps"], expected)
            # Run the unrolled recurrence at and just above the limiting
            # service. The lower time uses a single comparison controller.
            index = limits.index(expected)
            lower = rows["rows"][index][1]
            for extra in (0, 1):
                cfg["checker"] = {"fixed": expected + extra, "per_slot": 0}
                done = delivery.pipeline(cfg, kind, geom, 20, n + index * 250000)[
                    "finish_upper_ps"
                ]
                self.assertEqual(done < lower, extra == 0)
        self.assertEqual(
            proof["slots"]["warm"]["checker_limit_ps_by_cap"].index(19955398488), 0
        )
        cfg["close"] = 500 * 10**12
        blocked = outage.delivery_bounds(
            record["probability"], json.dumps(cfg).encode()
        )
        self.assertIsNone(blocked["slots"]["warm"]["common_checker_limit_ps"])
        self.assertFalse(blocked["slots"]["warm"]["all_caps_earlier"])


if __name__ == "__main__":
    unittest.main()
