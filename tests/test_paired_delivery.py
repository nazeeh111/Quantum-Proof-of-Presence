"""Clock challenges for the paired comparison. Never enroll a service."""

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from qpv.core import wire
from scripts import completed_service as worker
from scripts import delivery_calendar as calendar
from scripts import paired_delivery as s

NS = 10**9
REFS, FRAMES = s.references()


def sample(i, fail=False):
    base = (i + 1) * 600 * NS
    row = {
        "index": i,
        "order": s.order(i),
        "mode": "cold",
        "enrolled": base,
        "settled": base + 500 * NS,
        "interrupted": fail,
        "arms": {},
    }
    if fail:
        return row

    def times(n, offset, start):
        return [
            [
                start if k == 0 else (k + offset) * NS + 3,
                (k + offset + 1) * NS,
                (k + offset + 1) * NS + 1,
                (k + offset + 1) * NS + 2,
            ]
            for k in range(n)
        ]

    for j, name in enumerate(row["order"]):
        ref = REFS[name]
        end = (20 + ref["packets"]) * NS
        v = {
            "spawn": 1 + j,
            "arrival": 3 + j,
            "release": 6 + j,
            "identity": ref.copy(),
            "calibration": times(20, 0, 17),
            "calibrated": 20 * NS + 3,
            "fitted": 20 * NS + 4,
            "registered": 20 * NS + 5,
            "test": times(ref["packets"], 20, 20 * NS + 8),
            "published": end + 5,
            "receipt_ns": end + 10,
            "utc_elapsed_ns": end + 11,
        }
        if name == s.OLD:
            v["build"] = [17, 20 * NS]
        row["arms"][name] = v
    return row


class Delivery(unittest.TestCase):
    def test_optional_look_risk(self):
        values = s.risk()
        self.assertEqual(values, [16655746283, 14330772718, 18287928031])
        self.assertLess(sum(values) * 20, s.RISK)
        with (
            patch.object(s, "LOOKS", (180, 280, 344)),
            self.assertRaisesRegex(ValueError, "confidence"),
        ):
            s.risk()

    def test_look_and_missing_logic(self):
        x = [sample(i) for i in range(180)]
        self.assertIsNone(s.decision(x[:179])[0])
        self.assertEqual(s.decision(x), (True, [[180, 0]]))
        with self.assertRaisesRegex(ValueError, "closure"):
            s.decision(x + [sample(180)])
        x[0]["interrupted"] = True
        self.assertFalse(s.qualified(x[0]))
        self.assertIsNone(s.decision(x)[0])
        x.extend(sample(i) for i in range(180, 280))
        self.assertEqual(s.decision(x), (True, [[180, 1], [280, 1]]))
        x[179] = sample(179, True)
        self.assertIsNone(s.decision(x)[0])
        x.extend(sample(i) for i in range(280, 348))
        report = s.report(x)
        self.assertEqual(report["misses"], [0, 179])
        self.assertEqual(report["looks_and_misses"], [[180, 2], [280, 2], [348, 2]])
        self.assertEqual(report["pairs_with_faster_candidate"], 346)
        self.assertTrue(report["qualified"])
        self.assertEqual(report["arms"][s.NEW]["unknown"], 2)
        self.assertEqual(
            report["arms"][s.NEW]["target_ns"], [137985200009, 138014800012]
        )
        x[177] = sample(177, True)
        self.assertFalse(s.report(x[:180])["qualified"])
        with self.assertRaisesRegex(ValueError, "closure"):
            s.report(x)

    def test_primary_requires_both_clocks(self):
        row = sample(0)
        self.assertTrue(s.qualified(row))
        for who, key, t in [
            (s.NEW, "utc_elapsed_ns", s.EARLY),
            (s.NEW, "receipt_ns", s.EARLY),
            (s.OLD, "receipt_ns", s.LATE),
            (s.OLD, "utc_elapsed_ns", s.FLOOR),
        ]:
            bad = deepcopy(row)
            bad["arms"][who][key] = t
            self.assertFalse(s.qualified(bad))
        row["arms"][s.OLD]["identity"]["status"] = "TIMEOUT"
        self.assertFalse(s.qualified(row))

    def test_full_packet_charged(self):
        row = sample(0)
        s.check_one(row, 0, REFS)
        for change in [
            lambda x: x["test"][-1].__setitem__(1, 138 * NS - 1),
            lambda x: x["calibration"][0].__setitem__(1, NS - 1),
            lambda x: x.update(registered=1),
            lambda x: x.update(build=[50, 200]),
            lambda x: x["identity"].update(consumed=29_500_000),
            lambda x: x.update(release=17 * NS),
        ]:
            bad = deepcopy(row)
            change(bad["arms"][s.NEW])
            with self.assertRaises(ValueError):
                s.check_one(bad, 0, REFS)
        row["order"].reverse()
        with self.assertRaisesRegex(ValueError, "enrollment"):
            s.check_one(row, 0, REFS)
        with self.assertRaisesRegex(ValueError, "pair order"):
            s.check_one(sample(1), 1, REFS, sample(2))

    def test_buffer(self):
        class Reader:
            count = 0

            def read(self, n):
                self.count += n
                return bytes(range(n))

        reader = Reader()
        with patch.object(worker.m, "SIZE", 8), patch.object(worker.m, "TEST", 11):
            src = worker.Fragments(reader)
            self.assertEqual(src.read(6), bytes(range(6)))
            self.assertEqual(reader.count, 8)
            with self.assertRaisesRegex(ValueError, "suffix"):
                src.read(1)
            self.assertEqual(src.read(2), bytes([6, 7]))
            self.assertEqual(src.read(1), b"\0")
            self.assertEqual(reader.count, 11)
            self.assertEqual(src.read(2), bytes([1, 2]))
            with self.assertRaisesRegex(ValueError, "head"):
                src.read(1)

    def test_orphan_settlement_and_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "000"
            a.mkdir()
            x = sample(0)
            header = {k: x[k] for k in ["index", "order", "mode", "enrolled"]}
            (a / "enrolled.json").write_bytes(wire(header))
            with self.assertRaisesRegex(ValueError, "unresolved"):
                calendar.load(root, None, REFS, FRAMES)
            diag = a / "completed.log"
            diag.write_bytes(b"test")
            with self.assertRaisesRegex(ValueError, "diagnostics"):
                calendar.load(root, None, REFS, FRAMES, resume=True)
            diag.write_bytes(b"")
            with (
                patch.object(
                    calendar.tools, "retired", side_effect=RuntimeError("live")
                ),
                self.assertRaisesRegex(RuntimeError, "live"),
            ):
                calendar.load(root, None, REFS, FRAMES, resume=True)
            rows = calendar.load(root, None, REFS, FRAMES, resume=True)
            self.assertTrue(rows[0]["interrupted"])
            self.assertEqual(calendar.load(root, None, REFS, FRAMES), rows)
            (a / "fault.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "failure"):
                calendar.load(root, None, REFS, FRAMES, resume=True)
