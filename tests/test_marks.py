"""Independent small trees for the hidden-mark overlap bound."""

import math
import shutil
import subprocess
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from scripts import conditional_marks as num
from scripts import mark_check as ref


class Overlap(unittest.TestCase):
    def setUp(self):
        self.grid = [num.STEP**i for i in range(-46, 47)]
        self.terminal = [math.floor(min(F(1), v) * num.W) for v in self.grid]

    def test_weights_and_curve(self):
        self.assertEqual(num.WIN, ref.P)
        self.assertEqual(num.START, ref.M)
        for m in (959, 960, 961, 999, 1099):
            self.assertTrue(0 < num.ratio(m) <= 1)
        rows = num.policy(960, 964)
        for i, row in enumerate(rows):
            for step in row:
                ref.validate(step, num.ratio(960 + i), i == len(rows) - 1)
        # The two comparison masses for a one-step problem are
        # w[(1-f)q+fA] on wins and w(1-f)(1-q) on losses.
        values = num.scalar(1, self.terminal, rows)
        r = num.ratio(960)
        q = F(3, 4)
        p = num.WIN
        for val, w in zip(values, self.grid, strict=True):
            points = [
                v
                for v in (0, 1, (p / w - q) / (r - q), 1 - (1 - p) / (w * (1 - q)))
                if 0 <= v <= 1
            ]
            exact = max(
                min(p, w * ((1 - x) * q + x * r)) + min(1 - p, w * (1 - x) * (1 - q))
                for x in points
            )
            self.assertLessEqual(F(val, num.W), exact)

    def test_no_marks_exact_product(self):
        rows = num.policy(960, 960)
        for n in (1, 2, 4, 7):
            values = ref.packed(n, self.terminal, rows)
            self.assertEqual(values, num.scalar(n, self.terminal, rows))
            p, r = num.WIN, F(3, 4)
            for val, w in zip(values, self.grid, strict=True):
                upper = sum(
                    math.comb(n, i)
                    * min(p**i * (1 - p) ** (n - i), w * r**i * (1 - r) ** (n - i))
                    for i in range(n + 1)
                )
                self.assertLessEqual(F(val, num.W), upper)

    def test_packed_equals_scalar(self):
        rows = num.policy(960, 966)
        for n in (0, 1, 2, 5):
            self.assertEqual(
                ref.packed(n, self.terminal, rows), num.scalar(n, self.terminal, rows)
            )

    def test_reject_invalid_submeasure(self):
        w = num.W
        zero = (0, 0, 0)
        for action, last in (
            (((0, w, 0), zero, zero), False),
            ((zero, (0, 2, 0), zero), True),
            (((120, w // 2, 0), zero, zero), False),
            (((128, 0, 0), zero, zero), False),
            (((0, 0, -1), zero, zero), False),
        ):
            self.assertRaises(ValueError, ref.validate, action, F(1), last)

    def test_masses(self):
        for n, a, b in ((3, 3, 1), (23, 7, 2), (99, 11, 7)):
            m = 1 << 60
            actual = num.masses(n, a, b, m)
            exact = [
                F(math.comb(n, j) * a ** (n - j) * b**j, (a + b) ** n)
                for j in range(n + 1)
            ]
            for v, e in zip(actual, exact, strict=True):
                self.assertLessEqual(v, e * m)
            self.assertLess(m - sum(actual), n * n + 1)

    @unittest.skipUnless(shutil.which("cc"), "C11 compiler required")
    def test_kernel_bounds_and_crosscheck(self):
        rows = num.policy(960, 964)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            exe = num.compile_kernel(Path(d))
            self.assertEqual(
                num.native(exe, 6, self.terminal, rows),
                ref.packed(6, self.terminal, rows),
            )
            for a in (
                b"-2 1 4 1\n",
                b"1 1 2 1\n1 1\n0 0 0 0 2 0 0 0 0\n",
                b"1 1 2 1\n1 1\n0 2147483648 0 0 0 0 0 0 1\n",
                num.serialize(2, self.terminal, rows) + b"extra",
            ):
                self.assertNotEqual(
                    subprocess.run([exe], input=a, check=False).returncode, 0
                )
