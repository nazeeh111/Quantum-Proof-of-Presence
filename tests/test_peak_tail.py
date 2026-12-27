"""Reduced controls for the peak-charge witness, with no timed workload."""

import math
import shutil
import tempfile
import unittest
from fractions import Fraction as F

from scripts import check_peak_tail as reader
from scripts import peak_tail as source


class PeakTail(unittest.TestCase):
    def test_price_and_tail_limits(self):
        source.law()
        self.assertLessEqual(2316 * source.K, 960)
        self.assertGreater(2318 * source.K, 960)
        intervals = list(reader.ranges())
        self.assertEqual(len(intervals), 509)
        self.assertEqual(intervals[0][0], F(503, 500))
        self.assertEqual(intervals[-1][1], F(23, 20))
        for j, (left, right) in enumerate(intervals):
            self.assertLess(left, right)
            if j:
                self.assertEqual(left, intervals[j - 1][1])
            s = source.slope(left, right)
            self.assertLessEqual(s, reader.certified_price(left, right))
            self.assertLessEqual(
                source.D * (reader.rate(right) / s - 1),
                (960 - source.MARKS / left) * (right - left),
            )

    def test_rounding_directions(self):
        for n in (0, 1, 2, 17, 31):
            for x in (F(0), F(1, 7), F(9, 8)):
                self.assertLessEqual(F(source.down_power(x, n), source.PREC), x**n)
                self.assertGreaterEqual(F(reader.up(x, n), reader.N), x**n)
        for t in (F(503, 500), F(107, 100), F(23, 20)):
            y = 960 * (t - 1) / 256
            # An upper bound from the first omitted term with a geometric tail.
            a = sum(y**i / math.factorial(i) for i in range(22))
            upper = (a + y**22 / math.factorial(22) / (1 - y / 23)) ** 256
            s = reader.rate(t)
            target = upper / (t**605 * s**2316)
            for b in (
                F(reader.coeff(t, s), reader.N),
                F(source.budget(t, s), source.PREC),
            ):
                self.assertLessEqual(b, target)
                self.assertGreater(b * 1000000000, target * 999999999)

    def test_direct_atoms(self):
        p = F(3, 4)
        for n in range(15):
            bins = reader.binomial(n, p, 0, n)
            for i, old in enumerate(source.masses(n, p)):
                exact = math.comb(n, i) * (1 - p) ** i * p ** (n - i)
                self.assertEqual(bins[i], math.floor(exact * reader.N))
                self.assertLessEqual(F(old, source.PREC), exact)

    def test_untrusted_actions(self):
        data, schedule = reader.checked_rows()
        self.assertEqual(len(schedule), 509)
        lines = data.splitlines()
        rule = lines[2].split()
        # A larger payout on the same honest mass is also prohibited.
        self.assertEqual(len(rule), 6)
        for i, value in ((0, b"1"), (1, b"-1"), (4, b"2147483648"), (3, b"129")):
            bad = rule[:]
            bad[i] = value
            with self.assertRaises(ValueError):
                reader.check_input(
                    b"\n".join([*lines[:2], b" ".join(bad), *lines[3:]]) + b"\n"
                )
        with self.assertRaises(ValueError):
            reader.check_input(data + b"0\n")
        with self.assertRaises(ValueError):
            reader.check_input(data.replace(b"509 2316", b"509 2318", 1))

    def test_adjacent_knots_and_limits(self):
        self.assertEqual(source.interpolate([2, 4, 8], [3, 5, 9], 1), 0)
        self.assertEqual(source.interpolate([2, 4, 8], [3, 5, 9], 3), 4)
        self.assertEqual(source.interpolate([2, 4, 8], [3, 5, 9], 10), 9)
        self.assertEqual(reader.put(7, 22, [2, 4, 8], [3, 5, 9]), 29)
        self.assertEqual(reader.put(7, 12, [2, 4, 8], [3, 5, 9]), 0)
        self.assertEqual(reader.put(7, 66, [2, 4, 8], [3, 5, 9]), 63)

    def test_changed_result_or_incomplete_pricing(self):
        actions, limits = reader.checked_rows()
        data = reader.REPORT.read_bytes()
        report = reader.statement(data, actions, limits)
        for value in (b"977225574770", b"977250000000"):
            with self.assertRaisesRegex(ValueError, "changed published statement"):
                reader.statement(data.replace(b"977225574771", value), actions, limits)
        bounds = report["bounds"]
        equal = {r["slots"]: r["upper_ppt"] for r in bounds}
        reader.compare(bounds, equal)
        for value in (False, 0, equal[5406] + 1, reader.TARGET):
            with self.assertRaisesRegex(ValueError, "upper bound"):
                reader.compare(bounds, {**equal, 5406: value})
        del equal[5407]
        with self.assertRaisesRegex(ValueError, "incomplete"):
            reader.compare(bounds, equal)

    @unittest.skipUnless(shutil.which("cc"), "requires C11")
    def test_two_integer_loops_against_scalar(self):
        powers = [source.STEP**i for i in range(-128, 129)]
        rates = [source.slope(a, b) for a, b in list(reader.ranges())[::81]]
        rules = [source.moves(s, powers) for s in rates]
        # Include exact clipping, zero padding, a moving edge and a tiny grid.
        with tempfile.TemporaryDirectory() as path:
            exe = source.binary_at(path)
            for d, base in (
                (0, [13]),
                (4, [reader.L]),
                (12, [0] * 153 + [104, reader.L]),
                (7, source.knots(120)[0]),
            ):
                data = source.encode(d, base, rules)
                fast = source.propagate(exe, data)
                self.assertEqual(reader.run_kernel(data), fast)
                self.assertEqual(
                    [list(map(int, s.split())) for s in fast.splitlines()],
                    [source.scalar(d, base, row) for row in rules],
                )


if __name__ == "__main__":
    unittest.main()
