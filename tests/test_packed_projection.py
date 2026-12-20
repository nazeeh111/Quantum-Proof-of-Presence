"""Differential checks for the optional packed verifier and count kernel."""

import hashlib
import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check
import packed_check
from qpv.core import digest, packed_frames, parse, verify, wire
from qpv.design import plan


@unittest.skipUnless(os.name == "posix" and shutil.which("cc"), "needs POSIX cc")
class Projection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.lib = packed_check.build(Path(cls.home.name))
        cls.kernel = packed_check.Kernel(cls.lib)

    @classmethod
    def tearDownClass(cls):
        cls.home.cleanup()

    def test_exhaustive_bytes_and_interior_zeroes(self):
        for i in range(256):
            if i >= 64:
                with self.assertRaisesRegex(ValueError, "invalid packed slot"):
                    self.kernel.count(bytes([0, i, 0]))
            else:
                expected = [0] * 32
                expected[(i & 1) + 2 * (((i >> 1) ^ (i >> 2)) & 1) + 4 * (i >> 3)] = 1
                self.assertEqual(self.kernel.count(bytes([i])), expected)
        self.assertEqual(self.kernel.count(bytes(range(64)) * 4000), [8000] * 32)
        self.assertEqual(self.kernel.count(bytes(15000000)), [15000000] + [0] * 31)
        for bad in (b"", bytes(15000001), bytearray([0])):
            with self.assertRaisesRegex(ValueError, "invalid byte block"):
                self.kernel.count(bad)

    def fixture(self, raw, **options):
        td = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)
        spec, trace, cert, source = [
            self.tmp / name for name in ("plan", "trace", "certificate", "raw")
        ]
        source.write_bytes(raw)
        p = plan(
            **{
                "evidence": "packed-replay",
                "block": 1024,
                "expected_slots": 4096,
                **options,
            }
        )
        spec.write_bytes(wire(p))
        with source.open("rb") as f, trace.open("xb") as out:
            value = verify(p, packed_frames(f, p), out)
        cert.write_bytes(wire(value))
        self.args = (spec, trace, cert, source, digest(wire(p)))
        return self.args

    def projected(self):
        with tempfile.TemporaryDirectory(dir=self.tmp, ignore_cleanup_errors=True) as d:
            return packed_check.validate(*self.args, self.kernel, Path(d))

    def rejected(self):
        with self.assertRaises(ValueError):
            self.projected()
        with self.assertRaises(ValueError):
            check.check(*self.args)

    def test_timeout_short_or_crossing(self):
        for arm in ("basic", "bounded"):
            for kind in ("laboratory", "packed-replay"):
                for data in (
                    bytes(range(64)) * 64,
                    b"\x38" * 4096,
                    b"\x38" * 513,
                    bytes(4096),
                ):
                    self.fixture(data, arm=arm, evidence=kind)
                    self.assertEqual(self.projected(), check.check(*self.args))

    def test_chained_but_wrong_counts(self):
        spec, trace, cert, _, _ = self.fixture(bytes(4096))
        rows = trace.read_bytes().splitlines(keepends=True)
        first = parse(rows[0])
        first["counts"][:2] = [1023, 1]
        rows[0] = wire(first)
        trace.write_bytes(b"".join(rows))
        c = parse(cert.read_bytes())
        c["chain_sha256"] = hashlib.sha256(
            b"bell-xor/2\0" + spec.read_bytes() + trace.read_bytes()
        ).hexdigest()
        cert.write_bytes(wire(c))
        self.rejected()

    def test_omissions_and_modified_commitments(self):
        for field in (
            "plan_sha256",
            "chain_sha256",
            "risk_denominator",
            "log_lower_ticks",
            "plan",
        ):
            _, _, cert, _, _ = self.fixture(bytes(4096))
            c = parse(cert.read_bytes())
            if field == "plan":
                c["plan"]["attempt"] = True
            else:
                c[field] = "x"
            cert.write_bytes(wire(c))
            self.rejected()
        for data in (bytes(30), b"\x03" + bytes(4095), b"\x80" + bytes(4095)):
            _, _, _, source, _ = self.fixture(bytes(4096))
            source.write_bytes(data)
            self.rejected()
        _, trace, _, _, _ = self.fixture(bytes(4096))
        trace.write_bytes(trace.read_bytes().replace(b'"first":0', b'"first":false', 1))
        self.rejected()

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "needs science packages")
    def test_full_service_bytes_and_retry(self):
        import packed_service

        spec, trace, cert, source, pin = self.fixture(
            b"\x38" * 4096, arm="basic", evidence="laboratory"
        )
        for backend in ("reference", "projected"):
            ledger = self.tmp / (backend + ".sqlite")
            lib = self.lib if backend == "projected" else None
            out = self.tmp / backend
            c = packed_service.run(spec, pin, source, out, ledger, backend, lib)
            self.assertEqual(c["status"], "CROSSING")
            self.assertLess(c["consumed"], 4096)
            self.assertEqual((out / "trace.jsonl").read_bytes(), trace.read_bytes())
            self.assertEqual((out / "certificate.json").read_bytes(), cert.read_bytes())
            self.assertEqual((out / "captured.raw").stat().st_size, c["consumed"])
            with self.assertRaisesRegex(ValueError, "reuse"):
                packed_service.run(
                    spec, pin, source, self.tmp / (backend + "2"), ledger, backend, lib
                )

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "needs science packages")
    def test_redirected_input_position_and_publication(self):
        import packed_service

        spec, _, _, source, pin = self.fixture(b"\x38" * 4096, arm="basic")
        for backend in ("projected", "reference"):
            lib = self.lib if backend == "projected" else None
            ledger = self.tmp / (backend + ".sqlite")
            with source.open("rb", buffering=0) as stdin, patch("sys.stdin", stdin):
                stdin.seek(1)
                failed = self.tmp / (backend + "-failed")
                with self.assertRaisesRegex(ValueError, "offset zero"):
                    packed_service.run(
                        spec, pin, Path("-"), failed, ledger, backend, lib
                    )
                self.assertFalse((failed / "certificate.json").exists())
                self.assertFalse(ledger.exists())
                stdin.seek(0)
                out = self.tmp / (backend + "-good")
                c = packed_service.run(spec, pin, Path("-"), out, ledger, backend, lib)
                self.assertEqual(c["status"], "CROSSING")
                self.assertEqual(stdin.tell(), 1024)
                self.assertTrue((out / "certificate.json").exists())

    def test_fault_after_valid_check_never_publishes(self):
        import packed_service

        spec, _, cert, source, pin = self.fixture(b"\x38" * 4096, arm="basic")

        def fake(spec, plan, stream, *args):
            staging = args[-1]
            (staging / "certificate.json").write_bytes(cert.read_bytes())
            stream.read()
            return parse(cert.read_bytes())

        out = self.tmp / "injected"
        with (
            patch.object(packed_service, "joined", fake),
            self.assertRaisesRegex(ValueError, "overshot"),
        ):
            packed_service.run(
                spec, pin, source, out, self.tmp / "test.sqlite", "reference"
            )
        self.assertFalse((out / "certificate.json").exists())
