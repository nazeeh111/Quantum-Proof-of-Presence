"""Independent checks of the forward/reverse projection and exact cut."""

import itertools
import json
import unittest
from collections import Counter
from fractions import Fraction as Q

from scripts import lag_kernel as k
from scripts import lead_curve as c


class Adjoint(unittest.TestCase):
    def test_public_intervals_and_independent_checkpoints(self):
        run = json.loads(c.OUT.read_bytes())
        self.assertEqual(c.digest(c.base.OUT.read_bytes()), run["direct_proof_sha256"])
        rows = run["points"]
        self.assertEqual([r["s"] for r in rows], list(range(1, c.END + 1)))
        # A separate computation of the cut used a single summed injection
        # and independent propagation of the survival kernel at these leads.
        for t, expected in (
            (21, [998547454, 998547477]),
            (35, [679490331, 679491192]),
            (42, [321340248, 321341035]),
            (50, [88063042, 88063373]),
            (86, [10993, 11009]),
        ):
            self.assertEqual(rows[t - 1]["both"], expected)
        self.assertEqual(rows[41]["credit"], [322006623, 322007409])
        self.assertEqual(rows[-1]["both"], [0, 0])
        self.assertGreater(rows[-1]["credit"][0], 0)
        self.assertEqual(c.summarize(rows), run["largest_seconds_with_law_budget"])
        self.assertEqual(c.transport_band(rows[25]["both"])[1], c.GOAL - 29)
        for transform in (lambda b: b, c.transport_band):
            for f in ("T", "R", "credit", "both"):
                for side in (0, 1):
                    x = [transform(r[f])[side] for r in rows]
                    self.assertEqual(x, sorted(x, reverse=f in ("both", "credit")))

    def test_rounding_is_auditable(self):
        run = json.loads(c.OUT.read_bytes())["crosscheck"]
        different = run["different_rounded_survival_bands"]
        self.assertEqual([i for i, _, _ in different], [3, 80, 81])
        for _, original, reverse in different:
            self.assertLessEqual(
                max(original[0], reverse[0]), min(original[1], reverse[1])
            )
            self.assertEqual(abs(original[0] - reverse[0]), 1)
        self.assertLessEqual(run["max_mass_difference_upper_1e21"], 640)

    def test_direct_product_with_negative_modes(self):
        transition = [(81, 0), (14, -4), (4, 6)]
        source = [(34, 0), (73, -4), (-13, 2)]
        target = [(98, 0), (5, 48), (-29, -22)]

        def frequency(v, j):
            a, b = v[abs(j)]
            return complex(a, b if j >= 0 else -b)

        total = sum(
            frequency(transition, i) * frequency(source, i) * frequency(target, -i)
            for i in range(-2, 3)
        )
        self.assertEqual(total.imag, 0)
        self.assertEqual(
            c.evaluate(transition, source, target), Q(int(total.real), k.U**3)
        )

    def test_real_mask_on_both_sides(self):
        n = 12
        transition = k.kernel([Q(1, 3), Q(2, 3)], [-(10**12), 10**11], n)
        high = 42
        right = k.Step(transition, k.LOW, high)
        left = k.Step([(x, -y) for x, y in transition], k.LOW, high)
        atom = k.atom(n)
        # Include a separate injection from the first subthreshold state.
        mixed = k.Step(transition, -1, high).apply(atom)
        x, y = atom, mixed
        g = [k.arc_mask(k.LOW, high, j) for j in range(n + 1)]
        for _ in range(5):
            x = right.apply(x)
            y = right.apply(y)
            self.assertLess(
                abs(k.mass(x) - c.evaluate(transition, atom, g)), Q(300, k.U)
            )
            self.assertLess(
                abs(k.mass(y) - c.evaluate(transition, mixed, g)), Q(300, k.U)
            )
            g = left.apply(g)

    def test_time_reversal_of_noise_not_barrier_order(self):
        inc = {-2: Q(1, 5), 1: Q(3, 10), 4: Q(1, 2)}
        lo, hi, n = 2, 6, 5

        def push(state, l, h):
            nxt = Counter()
            for x, m in state.items():
                for z, p in inc.items():
                    if l <= x + z < h:
                        nxt[x + z] += m * p
            return nxt

        cells = range(-14, hi)
        forward = Counter({0: Q(1)})
        combined = [None]
        total = Counter()
        for _ in range(n):
            total += forward
            forward = push(forward, -14, lo)
            combined.append(forward + push(total, lo, hi))
        survival = {x: Q(1) for x in cells}
        # Independently enumerate the complete pair.
        observed = Counter()
        for seq in itertools.product(inc, repeat=n):
            x = 0
            low = high = n + 1
            p = Q(1)
            for t, z in enumerate(seq, 1):
                x += z
                p *= inc[z]
                low = min(low, t) if x >= lo else low
                high = min(high, t) if x >= hi else high
            if high <= n:
                observed[high - low] += p
        for d in range(n):
            complement = sum(p * survival[y] for y, p in combined[n - d].items())
            self.assertEqual(
                1 - complement, sum(v for i, v in observed.items() if i <= d)
            )
            survival = {
                x: sum(inc[z] * survival.get(x + z, 0) for z in inc) for x in cells
            }
