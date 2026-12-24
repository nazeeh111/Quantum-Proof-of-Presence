"""Enumeration independent of the two-date conditional convolutions."""

import math
import random
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scripts import grouped_pair as p


def count_vectors(n):
    """Exact probability numerator per multiplicity in a four-letter word."""
    for a in range(n + 1):
        for b in range(n + 1 - a):
            for c in range(n + 1 - a - b):
                d = n - a - b - c
                yield (
                    (a, b, c, d),
                    math.comb(n, a) * math.comb(n - a, b) * math.comb(c + d, c),
                )


def exact(rows, n, d, k, h):
    total = Counter()
    for i, u in count_vectors(n):
        first = int(sum(sum(r[:j]) for r, j in zip(rows, i, strict=True)) >= k)
        for j, v in count_vectors(d):
            second = int(
                sum(sum(r[: x + y]) for r, x, y in zip(rows, i, j, strict=True)) >= h
            )
            total[first + 2 * second] += u * v
    assert sum(total.values()) == 4 ** (n + d)
    return [total[i] for i in range(4)]


@unittest.skipUnless(shutil.which("cc"), "C compiler")
class Convolution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.handle = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.exe = p.compile_program(Path(cls.handle.name))

    @classmethod
    def tearDownClass(cls):
        cls.handle.cleanup()

    def test_ordered_lists_ties_and_probability_scale(self):
        rng = random.Random(209311)
        for n, d in ((1, 1), (4, 3), (7, 2), (9, 4), (2, 12)):
            for k, h in ((0, 0), (n + 1, 0), (n, n + d + 1), (n // 2, (n + d) // 2)):
                rows = [bytes(rng.randrange(2) for _ in range(n + d)) for _ in range(4)]
                observed = p.calculate(self.exe, n, d, k, h, rows)
                ref = exact(rows, n, d, k, h)
                self.assertEqual(observed, [z * p.Q // 4 ** (n + d) for z in ref])

    def test_fractional_values_and_grouping(self):
        n, d = 39, 2
        rows = [
            bytes(int(((6 * i + j * 11) % 13) < (3 + j * 2)) for i in range(n + d))
            for j in range(4)
        ]
        wanted = exact(rows, n, d, 17, 19)
        results = []
        for order in p.SPLITS:
            found = p.calculate(self.exe, n, d, 17, 19, [rows[i] for i in order])
            results.append(found)
            self.assertLess(p.Q - sum(found), p.Q // 10**6)
            for low, real in zip(found, wanted, strict=True):
                self.assertLessEqual(low * 4 ** (n + d), real * p.Q)
                self.assertGreaterEqual(
                    (low + p.Q - sum(found)) * 4 ** (n + d), real * p.Q
                )
        for ids in ((1, 2, 3), (0,), (1, 3), (2,)):
            low, high = p.enclose(results, ids)
            num = sum(wanted[x] for x in ids) * p.PPB
            self.assertLessEqual(low * 4 ** (n + d), num)
            self.assertLessEqual(num, high * 4 ** (n + d))

    def test_first_hit_can_be_lost(self):
        # Force the first four slots to win, then require too many wins.
        got = p.calculate(self.exe, 4, 1, 4, 6, [bytes([1]) * 5] * 4)
        self.assertEqual(got, [0, p.Q, 0, 0])

    def test_invalid_payload_and_threshold(self):
        for payload in (bytes(7), bytes(9), b"\x02" * 8):
            with self.assertRaises(subprocess.CalledProcessError):
                subprocess.run(
                    [self.exe, "1", "1", "0", "2"],
                    input=payload,
                    check=True,
                    capture_output=True,
                )
        with self.assertRaises(subprocess.CalledProcessError):
            subprocess.run(
                [self.exe, "1", "22500", "1", "1"],
                input=b"",
                check=True,
                capture_output=True,
            )


class OriginalScope(unittest.TestCase):
    def test_original(self):
        r = p.registered()
        self.assertEqual(r["input"]["wins"], 321455)
        self.assertEqual([p.cutoff(t) for t in p.LOOKS], [12511, 12899])
        self.assertEqual(
            r["batches"][3]["result"]["arms"]["setting"]["first_ppb"][29][1], 351900
        )

    def test_inconsistent_partitions_do_not_narrow(self):
        with self.assertRaises(ValueError):
            p.join(p.registered(), [[p.Q, 0, 0, 0], [0, p.Q, 0, 0], [p.Q, 0, 0, 0]])
