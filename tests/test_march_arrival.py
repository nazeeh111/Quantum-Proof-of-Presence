"""Controls for the March timing comparison. No timing evidence or originals required."""

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from qpv.core import digest, wire
from scripts import march2017 as m
from scripts import march_arrival as a
from scripts import march_calendar as driver
from scripts import march_packets as p
from scripts import march_service as s

DATA = a.record()
REFS = DATA["decisions"]


def synthetic(i):
    mode, order = a.schedule(i)
    services = {}
    for j, name in enumerate(order):
        item = REFS[name]

        def timeline(cal, n):
            rows = []
            t = 100 if cal else 20 * a.NS + 100
            for start in range(0, n, 250_000):
                release = a.earliest(mode, cal, min(n, start + 250_000))
                end = max(t, release)
                rows.append([t, end, end + 1, end + 2])
                t = end + 3
            return rows

        ar = timeline(False, item["consumed"])
        end = ar[-1][-1]
        services[name] = {
            "spawn": 1 + j,
            "arrival": 10 + j,
            "release": 20 + j,
            "build": [50, 200],
            "calibration": timeline(True, 5_000_000),
            "calibrated": 20 * a.NS + 5,
            "fitted": 20 * a.NS + 6,
            "registered": 20 * a.NS + 7,
            "test": ar,
            "published": end + 1,
            "receipt_ns": end + 30,
            "utc_elapsed_ns": end + 35,
            "identity": a.identity(item),
        }
    base = (i + 1) * 1000 * a.NS
    return {
        "arms": services,
        "index": i,
        "mode": mode,
        "order": order,
        "interrupted": False,
        "enrolled": base,
        "settled": base + 500 * a.NS,
    }


class Release(unittest.TestCase):
    def test_pins_and_releases(self):
        x = p.committed()
        self.assertEqual([len(x[k]) for k in ("calibration", "test")], [20, 221])
        self.assertEqual(s.PROFILES, a.MODES)
        for mode in s.PROFILES:
            for cal, n in ((True, m.CAL), (False, m.TEST)):
                for start in range(0, n, m.SIZE):
                    end = min(n, start + m.SIZE)
                    self.assertEqual(s.due(mode, cal, end), a.earliest(mode, cal, end))
        self.assertEqual(s.due("cold", False, m.TEST), 240_440_840_000)
        self.assertEqual(s.due("cold", False, REFS[a.REF]["consumed"]), 168 * a.NS)
        self.assertEqual(a.low_floor("cold", REFS[a.REF]), 167_982_200_000)
        self.assertEqual(s.due("ready", True, m.CAL), 0)
        self.assertEqual(s.due("ready", False, 1), 4000)

    def test_index_joins_input_files_and_detects_change(self):
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home)
            rows = []
            parts = [bytes(range(k)) for k in [8, 16, 40, 24]]
            for j, part in enumerate(parts):
                name = str(j)
                (folder / name).write_bytes(part)
                rows.append({"file": name, "sha256": digest(part), "bytes": len(part)})
            raw = b"".join(parts)
            expected = [digest(raw[j : j + 32]) for j in range(0, len(raw), 32)]
            self.assertEqual(p.packetize(folder, rows, 32), expected)
            (folder / "2").write_bytes(bytes(40))
            with self.assertRaisesRegex(ValueError, "raw file"):
                p.packetize(folder, rows, 32)
            (folder / "2").write_bytes(parts[2] + b"x")
            with self.assertRaisesRegex(ValueError, "extent"):
                p.packetize(folder, rows, 32)

    def test_first_read_barriers_include_packet_fragments(self):
        with (
            tempfile.TemporaryDirectory() as home,
            patch.object(m, "CAL", 4),
            patch.object(m, "TEST", 5),
            patch.object(m, "SIZE", 4),
        ):
            src = Path(home)
            raw = bytes(range(72))
            rows = []
            for name, block in [("file0", raw[:48]), ("file1", raw[48:])]:
                (src / name).write_bytes(block)
                rows.append({"file": name, "bytes": len(block)})
            stamp = 0
            seen = []

            def delay(seconds):
                nonlocal stamp
                # The first wakeup can be too early.
                stamp += max(1, round(seconds * 10**9) - 1)

            opening = Path.open

            def inspect(path, mode, buffering):
                self.assertEqual((mode, buffering), ("rb", 0))
                f = opening(path, mode, buffering)
                capture = f.read

                def record(n):
                    seen.append((path.name, f.tell(), n, stamp))
                    return capture(n)

                f.read = record
                return f

            pins = [digest(raw[32:64]), digest(raw[64:])]
            stream = s.Gated(src, rows, pins, 0, "cold", False)
            with (
                patch.object(s, "now", lambda: stamp),
                patch.object(s.time, "sleep", delay),
                patch.object(Path, "open", inspect),
            ):
                with self.assertRaisesRegex(ValueError, "unexpected read"):
                    stream.raw_packet(1)
                self.assertEqual(seen, [])
                packet, marks = stream.raw_packet(4)
                self.assertEqual(packet, raw[32:64])
                stream.timeline.append([*marks, stamp])
                self.assertEqual(stream.raw_packet(1)[0], raw[64:])
                with self.assertRaisesRegex(ValueError, "unexpected read"):
                    stream.raw_packet(0)
            self.assertEqual(
                seen,
                [
                    ("file0", 32, 16, 32000),
                    ("file1", 0, 16, 32000),
                    ("file1", 16, 8, 36000),
                ],
            )
            other = s.Gated(src, rows, ["0" * 64], 0, "disk", False)
            with self.assertRaisesRegex(ValueError, "identity"):
                other.raw_packet(4)
            other.raw.close()


class Delivery(unittest.TestCase):
    def test_exact_primary_cutoff(self):
        g = synthetic(0)
        v = g["arms"][a.TARGET]
        v["receipt_ns"] = 162_964_903_509
        self.assertTrue(a.primary(g, REFS))
        v["utc_elapsed_ns"] = 162_964_903_510
        self.assertFalse(a.primary(g, REFS))
        v["utc_elapsed_ns"] -= 1
        other = g["arms"][a.REF]
        other["utc_elapsed_ns"] = 167_999_999_999
        self.assertFalse(a.primary(g, REFS))
        v["receipt_ns"] = v["utc_elapsed_ns"] = 150 * a.NS
        other["identity"]["status"] = "TIMEOUT"
        self.assertFalse(a.primary(g, REFS))

    def test_per_packet_order_and_presence(self):
        g = synthetic(0)
        a.check_one(g, 0, REFS)
        v = g["arms"][a.TARGET]
        ref = REFS[a.TARGET]
        for change, reason in (
            (lambda x: x["test"][72].__setitem__(1, 93 * a.NS - 1), "premature read"),
            (
                lambda x: x["calibration"][12].__setitem__(1, 13 * a.NS - 1),
                "premature read",
            ),
            (lambda x: x["test"].pop(), "packet total"),
            (lambda x: x["test"][22].__setitem__(0, 0), "chronology"),
            (lambda x: x["build"].__setitem__(1, True), "chronology"),
            (lambda x: x.update(registered=x["published"]), "chronology"),
            (lambda x: x["identity"].update(trace_sha256="0" * 64), "decision differs"),
            (lambda x: x.update(utc_elapsed_ns=-5), "UTC clock"),
            (lambda x: x.update(receipt_ns=1500 * a.NS + 1), "chronology"),
        ):
            y = deepcopy(v)
            change(y)
            with self.assertRaisesRegex(ValueError, reason):
                a.check_arm(y, "cold", ref)
        g["arms"][a.METHODS[-1]]["arrival"] = 22
        with self.assertRaisesRegex(ValueError, "barrier"):
            a.check_one(g, 0, REFS)

    def test_coverage_and_missing(self):
        rows = [synthetic(i) for i in range(a.N)]
        for mode in a.MODES:
            chosen = [g for g in rows if g["mode"] == mode]
            self.assertEqual(len(chosen), 10)
            for j in range(5):
                for name in a.METHODS:
                    self.assertEqual(sum(g["order"][j] == name for g in chosen), 2)
            for g in chosen:
                for v in g["arms"].values():
                    self.assertEqual(sum(a.series(v).values()), v["receipt_ns"])
        self.assertEqual(a.report(rows)["primary_successes"], 10)
        rows[0]["arms"].pop("paper_endpoint")
        with self.assertRaisesRegex(ValueError, "missing"):
            a.report(rows)
        rows[0]["interrupted"] = True
        report = a.report(rows)
        self.assertEqual(report["primary_successes"], 9)
        self.assertFalse(report["all_ten_lower_mean_exceeds_half"])
        for v in report["cold"]["arms"].values():
            self.assertEqual(v["unknown"], 1)
            self.assertEqual(v["crossings"], 9)
            self.assertIsNone(v["target_ns"][1])
            self.assertEqual(tuple(v["empirical_cdf"][0]), (0, 0, 1, 10))
            self.assertEqual(tuple(v["empirical_cdf"][-1][1:]), (9, 10, 10))
        with self.assertRaisesRegex(ValueError, "not closed"):
            a.report(rows[:-1])

    def test_no_retirement_without_prior_checks(self):
        with tempfile.TemporaryDirectory() as home:
            base = Path(home)
            folder = base / "00"
            folder.mkdir()
            row = synthetic(0)
            marker = {k: row[k] for k in ("index", "mode", "order", "enrolled")}
            (folder / "enrolled.json").write_bytes(wire(marker))
            cfg = {"control": None}

            def resume():
                return driver.read(base, cfg, DATA, resume=True)

            (folder / "fault.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "recorded failure"):
                resume()
            (folder / "fault.json").rename(folder / "worker.log")
            with self.assertRaisesRegex(ValueError, "diagnostics"):
                resume()
            (folder / "worker.log").write_bytes(b"")
            (base / "01").mkdir()
            with self.assertRaisesRegex(ValueError, "unsettled"):
                resume()
            (base / "01").rmdir()
            with patch.object(
                driver.tools, "retired", side_effect=RuntimeError("running")
            ), self.assertRaisesRegex(RuntimeError, "running"):
                resume()
            self.assertFalse((folder / "settled.json").exists())
            self.assertTrue(resume()[0]["interrupted"])
            self.assertEqual(len(resume()), 1)
