"""Compare the projected-vertex and primal/dual calculations, including a PR score."""

import random
import unittest
from fractions import Fraction as Q

from scripts import diagonal_lp as lp
from scripts import verify_diagonal as certificate
from scripts import vertices as enumerator


class Projected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.verts = enumerator.vertices()

    def extrema(self, f, h):
        score = [
            f[x, y, a, z] if z < 2 else h[x, y, a] for x, y, a, z in enumerator.COLS
        ]
        vals = [Q(enumerator.dot(score, v), 4 * den) for den, v in self.verts]
        t = [
            [f[x, y, a, b] for b in range(2) for a in range(2)]
            for y in range(2)
            for x in range(2)
        ]
        u = [[h[x, y, a] for a in range(2)] for y in range(2) for x in range(2)]
        for sign, expected in [(1, min(vals)), (-1, max(vals))]:
            w = lp.extreme(f, h, sign)
            self.assertEqual(certificate.verify(t, u, w, sign), expected)
        return min(vals), max(vals)

    def test_enumeration(self):
        denom = {d: sum(k == d for k, v in self.verts) for d, _ in self.verts}
        self.assertEqual(denom, {1: 36, 2: 32, 3: 96, 4: 16})
        sizes = [sum(x > 0 for x in v) for d, v in self.verts]
        self.assertEqual(
            {k: sizes.count(k) for k in set(sizes)}, {4: 36, 8: 32, 9: 64, 10: 48}
        )
        for d, v in self.verts:
            self.assertEqual(
                [enumerator.dot(v, r) for r in enumerator.EQ], [d] * 4 + [0] * 6
            )
            self.assertTrue(min(v) >= 0)
            self.assertTrue(all(enumerator.dot(v, r) <= 2 * d for r in enumerator.CUTS))

    def test_nonlocal_parity(self):
        f = {(x, y, a, b): int(a == x * y) for x, y, a, b in lp.CELLS}
        h = {(x, y, a): int(a != x * y) for x, y, a in lp.PAIRS}
        self.assertEqual(self.extrema(f, h), (0, 1))
        probe = tuple(
            int(z == (0 if a == x * y else 2)) for x, y, a, z in enumerator.COLS
        )
        self.assertIn((2, probe), self.verts)

    def test_challenging_scores(self):
        rng = random.Random(18434)
        for _ in range(12):
            f = {c: rng.randint(-180, 180) for c in lp.CELLS}
            h = {c: rng.randint(-180, 180) for c in lp.PAIRS}
            self.extrema(f, h)
