"""Compatibility and negative controls for NIST's released HDF5 format."""

import copy
import hashlib
import importlib.util
import json
import unittest
from unittest.mock import patch

from scripts import nist_columns as n


class Summary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(n.REPORT.read_bytes())
        cls.records = json.loads(n.PINS.read_bytes())

    def test_measurement(self):
        n.audit(self.payload, self.records)
        stations = self.payload["files"]["measure.hdf5"]["stations"]
        self.assertEqual(
            [j for j, r in enumerate(stations["alice"]["settings_blocks"], 1) if r[1]],
            [13, 15],
        )
        self.assertEqual(
            [
                stations[s]["totals"]["reported_sync_anomalies"]
                for s in ("alice", "bob")
            ],
            [10, 8],
        )

    def test_damaged_summaries(self):
        for case in (
            "missing",
            "zero",
            "repair",
            "index",
            "mask",
            "position",
            "order",
            "digest",
        ):
            with self.subTest(case=case):
                r = copy.deepcopy(self.payload)
                f = r["files"]["measure.hdf5"]
                s = f["stations"]["alice"]
                if case == "missing":
                    s["click_blocks"].pop()
                elif case == "zero":
                    s["click_blocks"][0][1] = 0
                elif case == "repair":
                    s["settings_blocks"][12][1] = 0
                elif case == "index":
                    s["totals"]["first_invalid_setting"] = 0
                elif case == "mask":
                    s["click_blocks"][-1][-1] += 1
                elif case == "position":
                    f["eligible_for_qpv"] = True
                elif case == "order":
                    r["files"] = dict(reversed(list(r["files"].items())))
                else:
                    s["invalid_index_sha256"] = hashlib.sha256().hexdigest()
                with self.assertRaises(ValueError):
                    n.audit(r, self.records)


@unittest.skipUnless(importlib.util.find_spec("h5py"), "h5py and NumPy required")
class Raw(unittest.TestCase):
    def test_boundary_masks_and_repeated_anomalies(self):
        import h5py
        import numpy as np

        with (
            h5py.File("fixture.hdf5", "w", driver="core", backing_store=False) as f,
            patch.object(n, "ROWS", 3),
        ):
            g = f.create_group("fixture")
            g.create_dataset("settings", data=[1, 2, 2, 3, 0, 1, 2], dtype="u1")
            g.create_dataset("clicks", data=[0, 16, 32, 64, 128, 1024], dtype="<u2")
            c = np.zeros((4, 3), dtype="<i8")
            c[0] = [4, 1, 4]
            g.create_dataset("badSyncInfo", data=c)
            ref = n.frozen.health(g)
            stats = n.remeasure(n.layout(g), ref)
            n.totals(stats)
            self.assertEqual(stats["settings_blocks"], [[3, 0], [3, 2], [1, 0]])
            self.assertEqual(
                stats["totals"]["pulse_masks"], {"32": 1, "112": 3, "248": 4, "508": 4}
            )
            self.assertEqual(stats["totals"]["minimum_reported_sync_index"], 1)
            self.assertEqual(
                stats["sync_index_sha256"], hashlib.sha256(c[0].tobytes()).hexdigest()
            )
            self.assertEqual(
                stats["invalid_index_sha256"],
                hashlib.sha256(np.asarray([3, 4], dtype="<i8").tobytes()).hexdigest(),
            )
            self.assertEqual(
                n.reasons({"alice": stats, "bob": stats}),
                ["unequal-column-lengths", "unresolved-setting", "sync-anomalies"],
            )
            with self.assertRaisesRegex(ValueError, "independent station"):
                n.remeasure(n.layout(g), dict(ref, nonzero_words=0))

    def test_unsigned_indices_keep_high_bit_repetition_and_order(self):
        import h5py
        import numpy as np

        with h5py.File("fixture.hdf5", "w", driver="core", backing_store=False) as f:
            f.create_dataset("settings", data=[1, 2, 2, 3], dtype="u1")
            f.create_dataset("clicks", data=[16, 32, 64, 128], dtype="<u2")
            words = np.zeros((4, 4), dtype="<u8")
            words[0] = [2**64 - 1, 3, 1, 3]
            f.create_dataset("badSyncInfo", data=words)
            with self.assertRaisesRegex(ValueError, "unrecognized data"):
                n.layout(f)
            ref = n.frozen.health(f)
            stats = n.remeasure(n.layout(f, blind=True), ref)
            n.totals(stats)
            self.assertEqual(stats["totals"]["minimum_reported_sync_index"], 1)
            self.assertEqual(stats["totals"]["reported_sync_anomalies"], 4)
            self.assertEqual(
                stats["sync_index_sha256"],
                hashlib.sha256(words[0].tobytes()).hexdigest(),
            )
            self.assertEqual(stats["totals"]["first_invalid_setting"], 3)

    def test_layout_before_payload(self):
        import h5py

        with h5py.File("fixture.hdf5", "w", driver="core", backing_store=False) as f:
            f["soft"] = h5py.SoftLink("/absent")
            f["link"] = h5py.ExternalLink("absent.hdf5", "/absent")
            for k in ("soft", "link", "missing"):
                self.assertRaisesRegex(
                    ValueError, "unsafe link", n.checked, f, k, "group"
                )
            f.create_dataset("complex", shape=(3,), dtype="c16")
            self.assertRaisesRegex(
                ValueError, "unrecognized data", n.checked, f, "complex", "|u1"
            )
