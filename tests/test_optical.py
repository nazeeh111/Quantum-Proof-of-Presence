"""Archive boundaries, timing marks and integrity. No experiment files needed."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from scripts import optical as o


class Optical(unittest.TestCase):
    def test_wrong_source_before_parsing(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "recording"
            p.write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, "size"):
                o.pinned(p, o.TRAIN, 123)
            with self.assertRaisesRegex(ValueError, "digest"):
                o.pinned(p, o.EVENTS, 1)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "science environment")
    def test_mark_boundaries_and_no_sort(self):
        import numpy as np

        t = np.array(
            [0, 0, 2 * o.TICKS, 2 * o.TICKS - 1, 60 * o.TICKS, 60 * o.TICKS + 1],
            dtype=np.uint64,
        )
        settings = np.array([0, 0, 1, 2, 0, 1], dtype=np.uint8)
        r = o.ranges(t, settings, t, 0, 60 * o.TICKS)
        self.assertEqual(
            [r[k] for k in ("events", "backwards", "ties", "other_marks")], [4, 1, 1, 1]
        )
        self.assertEqual(r["peak_per_millisecond"], 2)
        late = o.ranges(t, settings, t, 60 * o.TICKS, 3601 * o.TICKS)
        self.assertEqual(late["settings"], [1, 1])
        self.assertEqual(late["per_minute"], [2])

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "science environment")
    def test_true_empty_bins(self):
        import numpy as np

        ticks = np.array([2 * o.TICKS, 4 * o.TICKS], dtype=np.uint64)
        r = o.ranges(ticks, ticks, ticks, 0, 60 * o.TICKS)
        self.assertEqual(r["clock_bins"], 5)
        self.assertEqual(r["empty_seconds"], 3)
        self.assertEqual(r["other_marks"], 2)
