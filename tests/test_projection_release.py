"""Regression checks on the frozen first sample, with an explicit delay witness."""

import gzip
import hashlib
import json
import math
import unittest
from pathlib import Path

from scripts import transport_check as tc

ROOT = Path(__file__).resolve().parents[1]


class ReleasedProjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(ROOT / "results/service-transfer.json.gz", "rb") as f:
            cls.days = f.read(2000001)
        cls.summary = (ROOT / "results/service-transfer.json").read_bytes()

    def test_frozen_sample(self):
        self.assertEqual(
            hashlib.sha256(self.days).hexdigest(),
            "91699f2b6ef2f3004ff36b12e11dfd32d575c389d3b00a44756a1b998d3ed083",
        )
        self.assertEqual(
            hashlib.sha256(self.summary).hexdigest(),
            "35582ada3eadefdf61e10d895a12c9d06dfc197132e5d9643e9621ecda59d49a",
        )
        d = json.loads(self.days)
        self.assertEqual(sum(map(len, d["controls"].values())), 63)
        for case, both in zip(tc.CASES, (2048, 1898, 862), strict=True):
            jobs = d["cases"][case]
            self.assertEqual(len(jobs), 2048)
            self.assertEqual(sum(all(r[3][1:3]) for r in jobs), both)
            self.assertTrue(all(0 < r[3][2] <= r[3][1] for r in jobs if r[3][1]))
        self.assertEqual(
            json.loads(self.summary)["cases"]["stress"]["adaptive_earlier_equal_later"],
            [6, 2034, 8],
        )

    def test_at_and_before_primary(self):
        x = [
            tc.recreate("vs_stop.completed", 1, r)
            for r in json.loads(self.days)["cases"]["reference"]
        ]
        _, d = tc.from_steps()
        rank = (math.lcm(len(x), len(d)) * 3909 + 3999) // 4000
        self.assertEqual(rank, 70050)
        t = -28_590_896_823
        for z, expected in ((t - 1, 70015), (t, rank)):
            self.assertEqual(tc.count(x, d, z, tc.pairing(x, d, z)), expected)
        row = json.loads(self.summary)["cases"]["reference"]["cold"][
            "vs_stop.completed"
        ]
        self.assertEqual(row["unit_ns"], [-30_589_896_823, t, -25_446_983_203])
        tc.check_row(x, d, row, list(tc.levels()))
        row["unit_ns"][1] -= 1
        with self.assertRaisesRegex(ValueError, "no covering cut"):
            tc.check_row(x, d, row, list(tc.levels()))


if __name__ == "__main__":
    unittest.main()
