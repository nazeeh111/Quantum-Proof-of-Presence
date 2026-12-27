"""Reject mismatched catalog files and detect a target in nested metadata."""

import tempfile
import unittest
from pathlib import Path

from scripts import nist_index as inv


class Index(unittest.TestCase):
    def test_nested_identifier_and_positive_control(self):
        data = {
            "@type": "dcat:Catalog",
            "dataset": [
                {"identifier": "X", "distribution": [{"path": "10.18434/MDS2-4322"}]},
                {"identifier": "Y", "title": "A Bell test", "description": "Bell test"},
            ],
        }
        v = inv.scan(data)
        self.assertEqual(v["matches"]["mds2-4322"], ["X"])
        self.assertEqual(v["matches"]["bell test"], ["Y"])
        self.assertEqual(v["largest_mds2_number_in_text"], 4322)

    def test_unpinned_data_or_substituted_sidecar(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            p = Path(tmp) / "pin"
            p.write_bytes(inv.OLD.encode())
            self.assertRaisesRegex(ValueError, "v1.26.0", inv.sidecar, p)
            self.assertRaises(ValueError, inv.audit, p)
            p.write_text(inv.PIN + "\n")
            inv.sidecar(p)
            p.write_text(inv.PIN + "123")
            self.assertRaises(ValueError, inv.sidecar, p)
            self.assertRaises(ValueError, inv.scan, {"dataset": []})
