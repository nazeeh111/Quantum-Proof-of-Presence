"""Exercise the documented clock rejection and preserve existing local sources."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import optical, optical_epoch, recorded


class CounterEpoch(unittest.TestCase):
    def test_integer_origin(self):
        base = 172950 * optical.TICKS
        self.assertEqual(
            optical_epoch.base_tick([base + 123, base + 5 * optical.TICKS]), base
        )
        with self.assertRaises(ValueError):
            optical_epoch.base_tick([-2])

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "science environment")
    def test_no_discard_no_wrapping(self):
        import numpy as np

        base = 172950 * optical.TICKS
        x = np.array([base + 7, base + 60 * optical.TICKS], dtype=np.uint64)
        self.assertEqual(
            optical_epoch.rebase(x, base).tolist(), [7, 60 * optical.TICKS]
        )
        for bad in (base + 8, 0):
            with self.assertRaisesRegex(ValueError, "relative timebase"):
                optical_epoch.rebase(x, bad)

    def test_local_file_preservation(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "delft1.zip"
            f.write_bytes(b"other")
            with patch.object(
                recorded, "urlopen", side_effect=AssertionError("network")
            ):
                with self.assertRaisesRegex(ValueError, "size"):
                    recorded.acquire(f.parent, f.name, True)
                self.assertEqual(f.read_bytes(), b"other")

    def test_modified_archive_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            obj = recorded.saved("optical")
            obj["click_export_03_43"]["station"]["alice"]["pps_gaps_over_1_5s"] = 0
            (here / "optical.json").write_text(
                json.dumps(obj, sort_keys=True, indent=2) + "\n"
            )
            with self.assertRaisesRegex(ValueError, "different archived summary"):
                recorded.saved("optical", here)
            obj = recorded.saved("delft")
            obj["series"][1]["peak_prefix"] = [0, 0]
            obj["series"][1]["peak_bits_rounded"] = "0.00000000"
            (here / "delft.json").write_text(
                json.dumps(obj, sort_keys=True, indent=2) + "\n"
            )
            with self.assertRaisesRegex(ValueError, "different archived summary"):
                recorded.saved("delft", here)
