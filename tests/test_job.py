"""Job-level verification and failure controls. All patterns are artificial."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check_job as check
from qpv.core import wire
from scripts.job_demo import STARTS, example, tape

if os.name == "posix":
    import station

ROOT = Path(__file__).resolve().parents[1]


class JobSchema(unittest.TestCase):
    def test_registration(self):
        j = {
            "version": "bell-job/1",
            "duration_ms": 300_000,
            "starts_ps": STARTS,
            "template": example(),
        }
        self.assertEqual([p["attempt"] for p in check.plans(j)], [1, 2, 3, 4])
        for k, v in [
            ("slots", 3),
            ("attempt", 2),
            ("version", "bell-xor/1"),
            ("prior", []),
            ("expected_slots", True),
            ("arm", "other"),
            ("evidence", "simulation"),
            ("job", "../file"),
        ]:
            with self.subTest(k=k):
                self.assertRaises(
                    ValueError, check.plans, {**j, "template": {**j["template"], k: v}}
                )
        for starts in [
            STARTS[1:],
            [0, 1, *STARTS[2:]],
            [1, *STARTS[1:]],
            STARTS[:3] + [10**30],
        ]:
            self.assertRaises(ValueError, check.plans, {**j, "starts_ps": starts})
        for ms in [True, 0, -1]:
            self.assertRaises(ValueError, check.plans, {**j, "duration_ms": ms})

    def test_protocol_separation(self):
        import check_stream_job as extended
        from scripts.job_demo import variant_plan

        for label in ("advance", "ordered", "original"):
            p, _ = variant_plan(label)
            job = {
                "version": "bell-job/1",
                "duration_ms": 300000,
                "starts_ps": STARTS,
                "template": p,
            }
            active, other = (
                (check, extended) if label == "original" else (extended, check)
            )
            self.assertRaises(ValueError, other.plans, job)
            series = active.plans(job)
            self.assertEqual([x["attempt"] for x in series], [1, 2, 3, 4])
            self.assertTrue(
                all(
                    x["version"] == p["version"] and x["candidates"] == p["candidates"]
                    for x in series
                )
            )
            self.assertRaises(
                ValueError, active.plans, dict(job, starts_ps=[0, 1, *STARTS[2:]])
            )

    def test_tagger_range(self):
        p = example()
        p.update(slots=2, expected_slots=2, block=2)
        g = p["geometry"]
        g.update(
            d_mm=[1, 1],
            period_ps=4 * 10**9,
            aprime_min_mm=100,
            offset_ps=0,
            drift_ppb=0,
            target_mm=[-30, 30, 30],
            window_ps=[-100, 10**18],
        )
        j = {
            "version": "bell-job/1",
            "duration_ms": 300000,
            "starts_ps": [0, 8 * 10**9],
            "template": p,
        }
        for t in (3 * 10**9, 2**31, 2**31 - 1):
            g["gates_ps"] = [t, t, t + 100, t + 100, t, t + 100]
            if t >= 2**31:
                self.assertRaisesRegex(ValueError, "time-tag minimum", check.plans, j)
            else:
                self.assertEqual(len(check.plans(j)), 2)

    def test_return_at_sync(self):
        p = example()
        p.update(slots=2, expected_slots=2, block=2)
        g = p["geometry"]
        g.update(
            gates_ps=[100, 100, 200, 200, 100, 200],
            d_mm=[1, 1],
            period_ps=101,
            aprime_min_mm=100,
            offset_ps=0,
            drift_ppb=0,
            target_mm=[-30, 30, 30],
        )
        j = {
            "version": "bell-job/1",
            "duration_ms": 300000,
            "starts_ps": [0, 202],
            "template": p,
        }
        self.assertRaisesRegex(ValueError, "sync-to-gate", check.plans, j)
        g["period_ps"] = 200
        self.assertRaisesRegex(ValueError, "sync-to-gate", check.plans, j)
        g["period_ps"] = 201
        j["starts_ps"][1] = 401
        self.assertRaisesRegex(ValueError, "attempt envelopes", check.plans, j)
        j["starts_ps"][1] = 402
        self.assertEqual(len(check.plans(j)), 2)

    def test_uncertainty_touches_next_attempt(self):
        p = example()
        p["slots"] = 2
        g = p["geometry"]
        dt = (p["expected_slots"] - 1) * g["period_ps"]
        edge = (
            dt
            + 2 * g["offset_ps"]
            + (dt * g["drift_ppb"] + 999999999) // 10**9
            + max(g["gates_ps"])
        )
        j = {
            "version": "bell-job/1",
            "duration_ms": 300000,
            "starts_ps": [0, edge],
            "template": p,
        }
        self.assertRaisesRegex(ValueError, "overlapping", check.plans, j)
        j["starts_ps"][1] += 1
        self.assertEqual(len(check.plans(j)), 2)


@unittest.skipUnless(os.name == "posix", "POSIX collection")
class Jobs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.reg, self.folder, self.raw = [
            self.d / k for k in ("bind", "register", "raw")
        ]
        self.raw.mkdir()
        self.control, self.reader = station, check

    def enroll(self, evidence="timed-lab", duration=300000):
        source = self.d / "first"
        p = example()
        p["evidence"] = evidence
        source.write_bytes(wire(p))
        j = station.template(source, STARTS, duration)
        self.pin = station.put(self.reg, j)
        self.head = self.pin

    def reserve(self, n):
        return self.control.reserve(self.reg, self.folder, self.pin, self.head, n)[
            "reserved_sha256"
        ]

    def consume(self, n, stamp, fd=None):
        result = self.control.consume(self.reg, self.folder, self.pin, stamp, n, fd)
        self.head = result["head_sha256"]
        return result["status"]

    def feed(self, n, stamp, body):
        original = self.raw / f"attempt-{n:02}.raw"
        original.write_bytes(body)
        with original.open("rb") as f:
            state = self.consume(n, stamp, f.fileno())
            return state, f.tell()

    def audit(self, independent=True):
        return self.reader.verify(
            self.reg,
            self.folder,
            self.pin,
            self.head,
            self.raw if independent else None,
        )

    def test_bad_profile_spends_nothing(self):
        first = self.d / "first"
        p = example()
        p.update(slots=2, expected_slots=2, block=2)
        g = p["geometry"]
        g.update(
            gates_ps=[100, 100, 200, 200, 100, 200],
            d_mm=[1, 1],
            period_ps=101,
            aprime_min_mm=100,
            offset_ps=0,
            drift_ppb=0,
            target_mm=[-30, 30, 30],
        )
        first.write_bytes(wire(p))
        self.assertRaisesRegex(
            ValueError, "sync-to-gate", station.template, first, [0, 202], 300000
        )
        # Reject the same externally assembled manifest before looking at the spool.
        j = {
            "version": "bell-job/1",
            "duration_ms": 300000,
            "starts_ps": [0, 202],
            "template": p,
        }
        self.pin = self.head = station.put(self.reg, j)
        self.assertRaisesRegex(ValueError, "sync-to-gate", self.reserve, 1)
        self.assertRaisesRegex(ValueError, "sync-to-gate", self.audit)
        self.assertFalse(self.folder.exists())

    def test_rollover_and_custody(self):
        self.enroll()
        first = self.reserve(1)
        self.assertRaises(ValueError, self.reserve, 1)
        self.assertRaises(ValueError, self.audit)
        self.assertRaises(ValueError, self.consume, 1, "0" * 64)
        self.assertEqual(self.consume(1, first), "ABORT")
        self.assertRaises(ValueError, self.consume, 1, first)
        self.assertRaises(ValueError, self.reserve, 3)
        aborted = self.head
        self.assertEqual(
            self.feed(2, self.reserve(2), tape(False)), ("TIMEOUT", 152000)
        )
        self.assertEqual(self.audit()["status"], "NO-CROSSING")
        self.assertRaises(
            ValueError, station.reserve, self.reg, self.folder, self.pin, aborted, 3
        )
        self.assertEqual(self.feed(3, self.reserve(3), tape(True)), ("CROSSING", 76000))
        self.assertRaises(ValueError, self.reserve, 4)
        r = self.audit()
        self.assertEqual(r["spent"], 3)
        self.assertEqual(r["attempt_risk_denominator"], 4 * r["job_risk_denominator"])
        self.assertEqual(r["max_total_standard_robustness_per_attempt"], 480)
        self.assertEqual(r["attempts"][2]["enclosure"]["slot_count"], 2000)
        self.assertRaises(
            ValueError, check.verify, self.reg, self.folder, self.pin, aborted, self.raw
        )
        # A standalone directory with no producer must verify the job.
        target = self.d / "independent"
        target.mkdir()
        for fn in ("check.py", "check_job.py"):
            shutil.copyfile(ROOT / fn, target / fn)
        text = subprocess.check_output(
            [
                sys.executable,
                "-I",
                "check_job.py",
                str(self.reg),
                str(self.folder),
                "--pin",
                self.pin,
                "--head",
                self.head,
                "--raw",
                str(self.raw),
                "--require-crossing",
            ],
            cwd=target,
        )
        self.assertEqual(json.loads(text), r)
        # Alter a timestamp by one ps in an earlier timeout, leaving every bit unchanged.
        a = self.raw / "attempt-02.raw"
        changed = bytearray(a.read_bytes())
        changed[14] ^= 1
        a.write_bytes(changed)
        self.assertRaises(ValueError, self.audit)
        self.assertEqual(self.audit(False)["status"], "CROSSING")

    def test_crash_and_gap(self):
        self.enroll()
        stamp = self.reserve(1)
        folder = self.folder / "attempt-01"
        station.put(folder / "started.json", {"reserved_sha256": stamp})
        self.assertRaises(FileExistsError, self.consume, 1, stamp, 0)
        self.assertEqual(self.consume(1, stamp), "ABORT")
        self.assertEqual(self.consume(2, self.reserve(2)), "ABORT")
        self.assertEqual(self.audit()["spent"], 2)
        moved = self.d / "detached"
        folder.rename(moved)
        self.assertRaises(ValueError, self.audit)
        moved.rename(folder)
        p = folder / "closed.json"
        content = json.loads(p.read_text())
        content["elapsed_ns"] = 30
        p.write_bytes(wire(content))
        self.assertRaises(ValueError, self.audit)

    def test_stalled_reader(self):
        self.enroll(duration=10)
        begin = self.reserve(1)
        read, write = os.pipe()
        try:
            self.assertEqual(self.consume(1, begin, read), "ABORT")
        finally:
            os.close(write)
            os.close(read)
        self.assertEqual(self.audit()["attempts"][0]["reason"], "deadline")
        self.assertRaises(ValueError, self.reserve, 1)

    def test_bad_record_and_packed_eof(self):
        self.enroll("laboratory")
        self.assertEqual(self.feed(1, self.reserve(1), b"\x80" * 2000)[0], "ABORT")
        self.assertEqual(self.feed(2, self.reserve(2), bytes(1999)), ("TIMEOUT", 1999))
        status = self.audit()
        self.assertEqual(
            [r["reason"] for r in status["attempts"]], ["invalid", "premature-eof"]
        )
        self.assertEqual(status["status"], "NO-CROSSING")

    def check_extended(self, variant):
        import check_stream_job
        import stream_station
        from scripts.job_demo import variant_plan

        self.control, self.reader = stream_station, check_stream_job
        p, expected = variant_plan(variant)
        first = self.d / "first"
        first.write_bytes(wire(p))
        registration = self.control.template(first, STARTS, 300000)
        self.head = self.pin = station.put(self.reg, registration)
        stamp = self.reserve(1)
        # A torn final record can never add an unplanned look.
        self.assertEqual(self.feed(1, stamp, tape(False)[:-1])[0], "ABORT")
        self.assertRaises(ValueError, self.reserve, 1)
        self.assertEqual(
            self.feed(2, self.reserve(2), tape(True)), ("CROSSING", 38 * expected)
        )
        result = self.audit()
        self.assertEqual(result["status"], "CROSSING")
        self.assertEqual(result["attempts"][-1]["reason"], "threshold")
        self.assertEqual(result["attempts"][-1]["consumed"], expected)
        self.assertEqual(result["attempt_risk_denominator"], 2**66)
        self.assertEqual(result["max_total_standard_robustness_per_attempt"], 480)
        self.assertRaises(ValueError, self.reserve, 3)
        # The independently saved recording may extend beyond the stopping point.
        # A replaced prefix, different choice sequence or oversized issuer spool may not.
        spool = check.directory(self.folder, 2) / "stream"
        saved = spool / "captured.raw"
        original = self.raw / "attempt-02.raw"
        self.assertEqual(saved.read_bytes(), original.read_bytes()[: 38 * expected])
        original.write_bytes(tape(False))
        self.assertRaises(ValueError, self.audit)
        original.write_bytes(tape(True))
        self.assertEqual(self.audit(False)["status"], "CROSSING")
        with saved.open("ab") as f:
            f.write(b"\0")
        self.assertRaises(ValueError, self.audit, False)
        trace = spool / ("choices.bin" if variant == "ordered" else "trace.jsonl")
        with trace.open("ab") as f:
            f.write(b"\0")
        self.assertRaises(ValueError, self.audit)

    def test_ordered_job(self):
        self.check_extended("ordered")

    def test_advance_job(self):
        self.check_extended("advance")

    def test_active_writer(self):
        self.enroll()
        s = self.reserve(1)
        with station.lock(self.folder):
            self.assertRaises(BlockingIOError, self.consume, 1, s)
        self.assertEqual(self.consume(1, s), "ABORT")


if __name__ == "__main__":
    unittest.main()
