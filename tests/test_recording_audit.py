"""Exercise the low-disk historical audit on original pins and small byte fixtures."""

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qpv.core import digest, packed_frames, verify, wire
from scripts import recording_audit as audit


class RecordingChecks(unittest.TestCase):
    def test_published_march_pins(self):
        self.assertEqual(digest(audit.march.PINS.read_bytes()), audit.MARCH_PINS)
        self.assertEqual(digest(audit.march.PREFIT.read_bytes()), audit.MARCH_FIT)
        self.assertEqual(digest(audit.march.RESULT.read_bytes()), audit.MARCH_RESULT)

    def test_stream_sink_and_last_partial_packet(self):
        tape = audit.Packets(7, 3)
        for bad in ("ab", "rb", "wb"):
            with self.assertRaises(ValueError):
                tape.open(bad)
        with self.assertRaises(ValueError):
            tape.write(b"abc")
        with tape.open("xb") as out:
            for bad in (bytearray(b"abc"), b"", b"ab", b"abcd"):
                with self.assertRaises(ValueError):
                    out.write(bad)
            self.assertEqual(out.write(b"abc"), 3)
            self.assertEqual(out.write(b"def"), 3)
            with self.assertRaises(ValueError):
                out.finish()
            with self.assertRaises(ValueError):
                out.write(b"gh")
            out.write(b"g")
        self.assertEqual(tape.finish(), (b"abc", b"def", b"g"))
        with self.assertRaises(ValueError):
            tape.open("xb")
        with self.assertRaises(ValueError):
            tape.write(b"h")
        with self.assertRaises(ValueError):
            audit.Packets(True, 1)

    def test_no_implicit_source_or_workbook_only_node(self):
        for extra in ([], ["--node", "--workbook", "x"], ["--march", "missing-input"]):
            with (
                self.subTest(extra=extra),
                patch.object(sys, "argv", ["program", *extra]),
                self.assertRaises((ValueError, ImportError)),
            ):
                audit.main()

    def test_repeated_source_never_hides_a_failure(self):
        for flag in ("--colorado", "--march", "--workbook"):
            err = io.StringIO()
            with (
                self.subTest(flag=flag),
                patch.object(sys, "argv", ["audit", flag, "missing", flag + "=."]),
                patch.object(sys, "stderr", err),
                patch.object(audit.subprocess, "run") as dispatch,
                patch.object(audit, "colorado") as colorado,
                patch.object(audit, "nist") as nist,
                self.assertRaises(SystemExit) as failure,
            ):
                audit.main()
            self.assertEqual(failure.exception.code, 2)
            self.assertIn("only once", err.getvalue())
            dispatch.assert_not_called()
            colorado.assert_not_called()
            nist.assert_not_called()

    def test_substitution_rejected_before_loading_raw(self):
        with (
            patch.object(audit.march, "RESULT", Path(__file__)),
            patch.object(audit.march, "authenticate") as authenticate,
            self.assertRaises(ValueError),
        ):
            audit.nist(Path("."), Path("."), False)
        authenticate.assert_not_called()

    def test_no_incomplete_success(self):
        with self.assertRaises(ValueError):
            audit.send(
                [
                    sys.executable,
                    "-IBS",
                    "-c",
                    "import sys; sys.stdin.buffer.read(); sys.exit(3)",
                ],
                [b"abc"],
            )

    @unittest.skipUnless(
        os.name == "posix" and os.path.lexists("/dev/stdin"), "POSIX reader"
    )
    def test_independent_readers(self):
        # Reuse only the released table and geometry. This deliberately
        # short control is a timeout even on extremely favorable outcomes.
        p = dict(
            audit.signed.recorded()["plans"]["range_adapt"], block=7, expected_slots=15
        )
        data = bytes(range(15))
        chunks = [data[i : i + 7] for i in range(0, len(data), 7)]
        trace = io.BytesIO()
        c = verify(p, packed_frames(io.BytesIO(data), p), trace)
        pin = digest(wire(p))
        self.assertEqual((c["status"], c["frames"], c["consumed"]), ("TIMEOUT", 3, 15))
        node = bool(shutil.which("node"))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            base = Path(d)
            audit.packed(base, "good", chunks, trace.getvalue(), c, pin, node)
            files = [
                base / "good" / k
                for k in ("plan.json", "trace.jsonl", "certificate.json")
            ]
            self.assertEqual(set(base.rglob("*")), {*files, base / "good"})
            self.assertEqual(files[2].read_bytes(), wire(c))
            for j, bad in enumerate(
                (chunks[:-1], [*chunks[:-1], b"xy"], [data[:7], data[7:14], b"\x03"])
            ):
                with self.subTest(bad=j), self.assertRaises(ValueError):
                    audit.packed(
                        base, "bad" + str(j), bad, trace.getvalue(), c, pin, node
                    )
            for key, x in (
                ("risk_denominator", 1),
                ("max_total_standard_robustness", 0),
                ("plan_sha256", "0" * 64),
            ):
                with self.assertRaises(ValueError):
                    audit.packed(
                        base,
                        "altered",
                        chunks,
                        trace.getvalue(),
                        {**c, key: x},
                        pin,
                        node,
                    )
            with self.assertRaises(ValueError):
                audit.packed(
                    base, "unregistered", chunks, trace.getvalue(), c, "0" * 64, node
                )
            if node:
                cmd = ["node", audit.ROOT / "scripts/pipe_check.cjs", *files, pin]
                for wrong in (data[:-1], data + b"x", bytes(reversed(data))):
                    proc = subprocess.run(
                        cmd, input=wrong, capture_output=True, check=False, timeout=30
                    )
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn(b"REJECTED", proc.stderr)
