"""Operational controls for the new, separate post-commitment draw."""

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import terminal as t
import terminal_check as c
import width_check as independent
from scripts import terminal_demo as fixture
from scripts import terminal_power as power


class Draw(unittest.TestCase):
    def setUp(self):
        root = t.ROOT / "build"
        root.mkdir(exist_ok=True)
        wd = tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True)
        self.addCleanup(wd.cleanup)
        self.base = Path(wd.name)
        self.src = self.base / "input"
        self.target = self.base / "out"
        self.ledger = self.base / "spent"
        self.plan = self.base / "registered"
        self.plan.write_bytes(t.wire(fixture.plan()))
        self.pin = t.digest(self.plan.read_bytes())

    def spent(self):
        db = sqlite3.connect(self.ledger)
        try:
            return db.execute("SELECT i,k,plan FROM spent").fetchall()
        finally:
            db.close()

    def station(self, provider):
        return t.run(self.plan, self.src, self.target, self.ledger, self.pin, provider)

    def test_eleven_bit_rounding(self):
        self.assertEqual(power.audit(), json.loads(power.OUT.read_bytes()))
        for j in range(11):
            f = [0] * 11
            f[10] += 1614
            f[j] += 1
            self.assertEqual(t.cutoff(f), (power.TOP * 2048 * j / 10) // 1)
        self.assertEqual(t.cutoff([0] * 10 + [1615]), 2031)
        mass = independent.task_mass(237, range(59))
        interval = power.audit()["continuous"]
        self.assertGreater(interval[0] * 2048, power.UNITS * (1 + power.GOAL * 2048))
        # A second polynomial recurrence, then count only the all-top loss.
        upper = interval[1] - power.UNITS * mass**1615 * (
            power.TOP - (power.TOP * 1024 // 1) / power.F(1024)
        )
        self.assertLess(upper, power.UNITS * power.GOAL)

    def test_single_request_using_actual_cli(self):
        fixture.observation(self.src)
        with subprocess.Popen(
            [
                sys.executable,
                "-I",
                str(t.ROOT / "terminal.py"),
                str(self.plan),
                str(self.src),
                str(self.target),
                "--ledger",
                str(self.ledger),
                "--pin",
                self.pin,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as client:
            request = client.stdout.readline(65001)
            # The full observation is committed, the ordinal is spent, but
            # the terminal result cannot have been published yet.
            self.assertEqual(self.spent(), [(1, 1, self.pin)])
            self.assertEqual(list(self.target.iterdir()), [])
            response = t.wire({**t.parse(fixture.response(request)), "draw": 2031})
            out, err = client.communicate(response, timeout=80)
            self.assertEqual(client.returncode, 0, err)
            self.assertEqual(out, b"")
        pin = t.digest(response)
        cert = c.verify(self.target, self.pin, pin)
        self.assertEqual(cert["status"], "NO_ACCEPT")
        self.assertEqual(cert["cut_exclusive"], 2031)
        with self.assertRaises(ValueError):
            c.verify(self.target, self.pin, pin, True)
        # Editing the draw, even with a consistent local certificate, must
        # disagree with the externally registered response.
        alt = t.wire({**t.parse(response), "draw": 2030})
        (self.target / "response.json").write_bytes(alt)
        fake = {
            **cert,
            "draw": 2030,
            "status": "RANDOMIZED_ACCEPT",
            "draw_response_sha256": t.digest(alt),
        }
        (self.target / "certificate.json").write_bytes(t.wire(fake))
        with self.assertRaisesRegex(ValueError, "external draw"):
            c.verify(self.target, self.pin, pin)
        self.assertEqual(c.verify(self.target, self.pin, t.digest(alt), True), fake)

    def test_invalid_stream_never_consults_sampler(self):
        self.src.write_bytes(bytes(148))
        oracle = Mock()
        with self.assertRaises(ValueError):
            self.station(oracle)
        oracle.assert_not_called()
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertEqual(self.spent(), [(1, 1, self.pin)])

    def test_approval_failure_precedes_draw(self):
        fixture.observation(self.src)
        oracle = Mock()
        with (
            patch.object(t.subprocess, "check_output", return_value=b"not sealed"),
            self.assertRaises(ValueError),
        ):
            self.station(oracle)
        oracle.assert_not_called()
        self.assertEqual(list(self.target.iterdir()), [])

    def test_fault_requires_new_authorized_job(self):
        fixture.observation(self.src)
        oracle = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            self.station(oracle)
        self.assertEqual(oracle.call_count, 1)
        self.assertEqual(list(self.target.iterdir()), [])
        self.target = self.base / "second"
        with self.assertRaisesRegex(ValueError, "attempt reuse"):
            self.station(oracle)
        self.assertEqual(oracle.call_count, 1)

    def test_reject_unbound_or_ambiguous_response(self):
        p = fixture.plan()
        req = {"sampler_sha256": p["sampler_sha256"]}
        answer = t.parse(fixture.response(t.wire(req)))
        for field, value in (
            ("draw", True),
            ("draw", -1),
            ("draw", 2048),
            ("request_sha256", "0" * 64),
            ("extra", 1),
            ("sampler_sha256", "0" * 64),
        ):
            with self.assertRaises(ValueError):
                t.finish(p, req, 2031, t.wire({**answer, field: value}))
        for key, value in (
            ("slots", 2),
            ("allowance", 0),
            ("width", 238),
            ("horizon", 1614),
            ("uniform_size", 1024),
            ("assumptions", p["assumptions"][:-1]),
        ):
            with self.assertRaises(ValueError):
                t.validate({**p, key: value})

    def test_tape_and_issued_charge_bound_together(self):
        fixture.observation(self.src)
        result = self.station(fixture.response)
        key = result["draw_response_sha256"]
        self.assertEqual(c.verify(self.target, self.pin, key, True), result)
        for name in ("trace.jsonl", "request.json", "capture.raw", "certificate.json"):
            path = self.target / name
            good = path.read_bytes()
            if name == "certificate.json":
                path.write_bytes(t.wire({**result, "charge": {}}))
            elif name == "capture.raw":
                # Flip a remote response with the same valid record size.
                corrupted = bytearray(good)
                corrupted[120] ^= 1
                path.write_bytes(corrupted)
            else:
                path.write_bytes(good + b"\n")
            with self.assertRaises(ValueError):
                c.verify(self.target, self.pin, key)
            path.write_bytes(good)
