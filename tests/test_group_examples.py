"""The convenience export always uses schedule zero, on different queue slices."""

import io
import tempfile
import unittest
from pathlib import Path

from scripts import group_check as api
from scripts import grouped as g
from scripts import grouped_audit as clock


class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = g.controls()

    def test_shared_schedule_preserves_queue_selection(self):
        different = []
        settings = set()
        for j in range(4):
            a = api.example_tape(self.data, j)
            settings.add(bytes(b & 7 for b in a))
            out = io.BytesIO()
            list(g.stream(g.batch(self.data, j), "common", 0, out))
            self.assertEqual(a, out.getvalue())
            old = clock.full_tape(self.data, "common", j)
            different.append(old != a)
        self.assertEqual(len(settings), 1)
        self.assertEqual(different, [False, True, True, True])
        for j in (-1, 4, True):
            with self.assertRaises(ValueError):
                api.example_tape(self.data, j)

    def test_example_export_never_replaces_a_file(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
            d = Path(name) / "saved"
            d.mkdir()
            p = d / "plan"
            p.write_bytes(b"preserve")
            with self.assertRaises(FileExistsError):
                g.example(self.data, 0, d)
            self.assertEqual(p.read_bytes(), b"preserve")
