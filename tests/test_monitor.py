"""Link the finite proof's inequalities to the registered service grid."""

from fractions import Fraction
from pathlib import Path
from unittest import TestCase

from scripts import grouped_stats as design

ROOT = Path(__file__).resolve().parents[1]


class Monitoring(TestCase):
    def test_integer_clearance(self):
        q = Fraction(3909, 4000)
        self.assertEqual(q, design.ps.Q)
        audit = (ROOT / "formal/Audit.lean").read_text()
        alpha = design.ALPHA
        self.assertEqual(alpha, Fraction(1, 13920))
        self.assertEqual(
            2 * len(design.g.ARMS) * len(design.MODES) * len(design.GRID), 696
        )
        self.assertEqual(design.N, 2048)
        lower, upper = design.limits(design.N)
        for bet, small, crit in (
            (design.LOWER, True, lower),
            (design.UPPER, False, upper),
        ):
            z, risk = bet
            self.assertEqual(risk, alpha)
            self.assertTrue((z < 1) == small)
            size = z.denominator * q.denominator
            d = (q + z * (1 - q)) * size
            self.assertEqual((size, d.denominator), (20000, 1))
            for n, good in [(crit, True), (crit + (-1 if small else 1), False)]:
                k = design.N - n
                lhs = f"{alpha.denominator} * {z.denominator}^{k} * {d.numerator}^{design.N}"
                rhs = f"{z.numerator}^{k} * {size}^{design.N}"
                fragment = (lhs + " ≤ " + rhs) if good else (rhs + " < " + lhs)
                normalized = (
                    audit.replace("(5:ℕ)", "5")
                    .replace("(2:ℕ)", "2")
                    .replace("(9:ℕ)", "9")
                )
                self.assertIn(fragment, normalized)
                self.assertEqual(alpha * z**k >= (d / size) ** design.N, good)
        for name in ("Monitor.adaptive", "Audit.queue_budget", "Audit.grouped_counts"):
            self.assertIn("#print axioms " + name, audit)

    def test_wealth_for_mixed_censoring(self):
        # Probabilities given a visible record may be in the open interval.
        means = (Fraction(0), Fraction(2, 9), Fraction(6, 7), Fraction(1))
        weights = (Fraction(1, 7), Fraction(3, 7), Fraction(2, 7), Fraction(1, 7))
        for z, _ in (design.LOWER, design.UPPER):
            actual = sum(a * b for a, b in zip(weights, means, strict=True))
            factors = [int(p == 1 if z < 1 else p > 0) for p in means]
            observed = sum(
                a * (b + z * (1 - b)) for a, b in zip(weights, factors, strict=True)
            )
            self.assertLess(observed, actual + z * (1 - actual))
