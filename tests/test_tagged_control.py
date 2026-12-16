"""Confirm the synthetic tag layout by unpacking every record in one full frame."""

import json
import struct
import unittest
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(np is None, "NumPy required for the tag generator")
class TagControl(unittest.TestCase):
    def test_fixture(self):
        from scripts.tagged_control import encode

        p = json.loads((ROOT / "data/demo.plan").read_bytes())
        bins = json.loads((ROOT / "data/demo.jsonl").read_text().splitlines()[0])
        gen = np.random.Generator(np.random.PCG64(301204))
        data = encode(bins, 0, gen, p["geometry"]["gates_ps"])
        self.assertEqual(len(data), 250000 * 38)
        rebuilt = [0] * 32
        timestamps = [set(), set()]
        limits = p["geometry"]["gates_ps"][2:4]
        for j, row in enumerate(struct.iter_unpack("<Q6B6i", data)):
            ix, x, u, v, a, b, c, start, end, lo, hi, left, right = row
            if not (
                ix == j
                and start == 1291000
                and end == 1429100
                and lo == 1738800
                and hi == 1874500
            ):
                self.fail("unexpected generator times")
            timestamps[0].add(left)
            timestamps[1].add(right)
            b = b if 0 <= left <= limits[0] else 0
            c = c if 0 <= right <= limits[1] else 0
            rebuilt[x + 2 * (u ^ v) + 4 * a + 8 * b + 16 * c] += 1
        self.assertEqual(bins, rebuilt)
        for measured, due in zip(timestamps, limits, strict=True):
            self.assertEqual(measured, {-1, due, due + 1})
