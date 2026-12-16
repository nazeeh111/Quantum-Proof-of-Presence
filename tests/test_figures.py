"""Arithmetic controls for the separately sourced plot audit."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.figure_audit import HASH, estimates, get, height

ROOT = Path(__file__).resolve().parents[1]


class PlotData(unittest.TestCase):
    def test_height(self):
        for ymax in (12, 14):
            for k in range(ymax + 1):
                self.assertEqual(height(733 - 671 * k / ymax, ymax), k)
            self.assertRaises(ValueError, height, 733 - 671 * 0.5 / ymax, ymax)

    def test_reject_replaced_file(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "histogram_final.svg"
            f.write_text("<svg/>")
            self.assertRaisesRegex(
                ValueError, "source hash", get, f.parent, f.name, False
            )

    def test_snapshot(self):
        actual = json.loads((ROOT / "results/figure_audit.json").read_text())
        self.assertEqual(actual["sources"], HASH)
        ref = json.loads((ROOT / "data/reference.json").read_text())
        for day, arm, n, total, wins in ref["published_instances"]:
            rev = (day == "2024-10-07") == (arm == "basic")
            bars = actual["figure17" if rev else "figure16"][arm]
            self.assertEqual(
                (bars["total"], bars["right_of_cut"], bars["left_of_cut"]),
                (total, wins, total - wins),
            )
        a, b = estimates()
        self.assertLess(a(103 * 250000, 2), 64)
        self.assertGreater(a(104 * 250000, 2), 64)
        self.assertLess(b(195 * 250000, 2), 8e-6)
        self.assertGreater(b(196 * 250000, 2), 8e-6)
