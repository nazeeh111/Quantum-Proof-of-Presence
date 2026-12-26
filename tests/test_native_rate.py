"""Synthetic chronology, recovery and simultaneous decision controls."""

import copy
import tempfile
import unittest
from pathlib import Path

from scripts import native_calendar as cal
from scripts import native_rate as m


def pair(index):
    header = {
        "index": index,
        "enrolled": index * 700 * m.NS + 1,
        "mode": "cold",
        "order": m.order(index),
        "interrupted": False,
        "settled": (index + 1) * 700 * m.NS,
        "arms": {},
    }
    refs, _ = m.identities()
    for j, arm in enumerate(header["order"]):
        ref = refs[arm]
        row = {
            "identity": ref,
            "spawn": 1 + j,
            "arrival": 3 + j,
            "release": 5 + j,
            "build": [10, 40],
        }
        after = 10
        for tag, n in [("calibration", 20), ("test", ref["packets"])]:
            frames = []
            for k in range(1, n + 1):
                t = m.release(tag == "calibration", k * 250_000)
                frames.append([after, t, t + 1, t + 2])
                after = t + 3
            row[tag] = frames
            if tag == "calibration":
                row.update(calibrated=after, fitted=after + 1, registered=after + 2)
                after += 3
        row.update(published=after, receipt_ns=after + 1, utc_elapsed_ns=after + 2)
        header["arms"][arm] = row
    return header


class Native(unittest.TestCase):
    def test_plans(self):
        originals = m.parse(m.m.PREFIT.read_bytes())["plans"]
        frozen = m.parse(m.PINS.read_bytes())
        for name in m.ARMS:
            ref = originals[name]
            v = m.plan(ref)
            self.assertEqual(v, frozen[name]["plan"])
            self.assertEqual(v["geometry"]["period_ps"], 10_000_000)
            self.assertEqual(v["geometry"]["window_ps"], [0, 600 * 10**12])
            common = {k for k in ref if ref[k] != v[k]}
            self.assertEqual(common, {"job", "geometry"})
            self.assertEqual(
                frozen[name]["identity"]["consumed"],
                37000000 if name == m.OLD else 29750000,
            )

    def test_release_and_clock_errors(self):
        refs, _ = m.identities()
        self.assertEqual(m.release(True, 5_000_000), 50_027_000_000)
        self.assertEqual(m.release(False, 55_110_210), 601_129_100_000)
        row = pair(0)
        m.review(row, 0, refs)
        self.assertTrue(m.qualifies(row))
        for name in m.ARMS:
            for key in ("calibration", "test"):
                bad = copy.deepcopy(row)
                bad["arms"][name][key][-1][1] -= 1
                with self.assertRaisesRegex(ValueError, "early native"):
                    m.review(bad, 0, refs)
        for arm, field, stamp in [
            (m.NEW, "utc_elapsed_ns", 390 * m.NS),
            (m.OLD, "utc_elapsed_ns", 419_990_000_000),
            (m.OLD, "receipt_ns", 600 * m.NS),
        ]:
            bad = copy.deepcopy(row)
            bad["arms"][arm][field] = stamp
            self.assertFalse(m.qualifies(bad))

    def test_interruption_costs_a_pair(self):
        rows = [pair(i) for i in range(m.N)]
        report = m.report(rows)
        self.assertTrue(report["qualified"])
        self.assertLess(report["standalone_error_ppt"], 50_000_000_000)
        self.assertEqual(report["rank"], 137)
        rows[1]["interrupted"] = True
        rows[1]["arms"].pop(m.OLD)
        report = m.report(rows)
        self.assertFalse(report["qualified"])
        self.assertEqual(report["successful_pairs"], 139)
        self.assertEqual(report["interrupted"], [1])
        for arm in m.ARMS:
            self.assertEqual(report["panels"][arm]["unknown"], 1)
        for r in rows[2:5]:
            r["interrupted"] = True
        self.assertIsNone(m.report(rows)["panels"][m.NEW]["target_ns"][1])
        with self.assertRaisesRegex(ValueError, "complete cohort"):
            m.report(rows[:-1])

    def test_unchanged_capture_storage(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            root = Path(td)
            for i, data in enumerate((b"first", b"first", b"other")):
                folder = root / str(i)
                path = folder / m.NEW / "checked" / "captured.raw"
                path.parent.mkdir(parents=True)
                path.write_bytes(data)
                shared = root / (m.NEW + ".slots")
                if i == 2:
                    with self.assertRaisesRegex(ValueError, "different"):
                        cal.compact(folder, m.NEW)
                    self.assertFalse(path.samefile(shared))
                else:
                    cal.compact(folder, m.NEW)
                    self.assertTrue(path.samefile(shared))
                self.assertEqual(data, path.read_bytes())
            self.assertEqual(shared.read_bytes(), b"first")

    def test_order_barrier_and_nonretry(self):
        refs, frames = m.identities()
        self.assertEqual(m.order(0), [m.NEW, m.OLD])
        self.assertEqual(m.order(139), [m.OLD, m.NEW])
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            home = Path(td)
            d = home / "000"
            d.mkdir()
            header = pair(0)
            for k in ("settled", "interrupted", "arms"):
                del header[k]
            cal.io.publish(d / "enrolled.json", header)
            with self.assertRaisesRegex(ValueError, "incomplete"):
                cal.retained(home, None, refs, frames, False)
            rows = cal.retained(home, None, refs, frames, True)
            self.assertTrue(rows[0]["interrupted"])
            self.assertEqual(rows, cal.retained(home, None, refs, frames, True))
            (d / "diagnostic.log").write_bytes(b"driver problem")
            with self.assertRaisesRegex(ValueError, "diagnostic"):
                cal.retained(home, None, refs, frames, True)

    def test_excess_candidate_blocks_retirement(self):
        refs, frames = m.identities()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            home = Path(td)
            group = home / "000"
            out = group / m.NEW / "checked"
            out.mkdir(parents=True)
            header = pair(0)
            for k in ("arms", "interrupted", "settled"):
                del header[k]
            cal.io.publish(group / "enrolled.json", header)
            (out / "unchecked.json").write_bytes(b"test")
            with (out / "captured.raw").open("xb") as f:
                f.truncate(refs[m.NEW]["consumed"] + 1)
            with self.assertRaisesRegex(ValueError, "pending prefix"):
                cal.retained(home, None, refs, frames, True)
            self.assertFalse((group / "settled.json").exists())
