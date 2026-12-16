import random
import sqlite3
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import check
import fastpacked
from qpv.core import digest, histogram, packed_frames, verify, wire
from qpv.design import plan


class Fragmented(BytesIO):
    def read(self, n):
        return super().read(min(n, 113))


class Packed(unittest.TestCase):
    def setUp(self):
        try:
            __import__("numpy")
        except ImportError:
            self.skipTest("NumPy not installed")

    def test_symbols(self):
        for code in range(64):
            self.assertEqual(
                histogram(bytes([code])), fastpacked.histogram(bytes([code]))
            )
        for b in range(64, 256):
            self.assertRaises(ValueError, fastpacked.histogram, b"\x00" + bytes([b]))

    def test_fragmented(self):
        rng = random.Random(600)
        p = plan(evidence="packed-replay", expected_slots=46321, block=1024)
        data = bytes(rng.randrange(64) for _ in range(46322))
        for n in (46210, 46321, 46322):
            stream = Fragmented(data[:n])
            a = verify(p, fastpacked.frames(stream, p), BytesIO())
            b = verify(p, packed_frames(BytesIO(data[:n]), p), BytesIO())
            self.assertEqual(a, b)
            self.assertEqual(stream.tell(), min(46321, n))

    def test_attempts_and_crossing(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            p = plan(evidence="laboratory", block=4096, expected_slots=8192)
            path = d / "plan"
            path.write_bytes(wire(p))
            raw = d / "bytes"
            raw.write_bytes(bytes([56]) * 4096 + b"\xff" * 4096)
            pin = digest(wire(p))
            call = fastpacked.run
            self.assertRaises(ValueError, call, path, pin, raw, d / "no-reservation")
            self.assertRaises(
                ValueError, call, path, "0" * 64, raw, d / "mismatch", d / "ledger"
            )
            result = call(path, pin, raw, d / "ok", d / "ledger")
            self.assertEqual(result["status"], "CROSSING")
            self.assertEqual(result["consumed"], 4096)
            self.assertEqual((d / "ok/captured.raw").stat().st_size, 4096)
            self.assertEqual(
                result,
                check.check(
                    path, d / "ok/trace.jsonl", d / "ok/certificate.json", raw, pin
                ),
            )
            self.assertRaises(
                ValueError, call, path, pin, raw, d / "again", d / "ledger"
            )
            # Even a malformed acquisition must spend an attempt.
            raw.write_bytes(b"\xff" * 4096)
            self.assertRaises(
                ValueError, call, path, pin, raw, d / "bad", d / "ledger2"
            )
            self.assertFalse((d / "bad/certificate.json").exists())
            with sqlite3.connect(d / "ledger2") as con:
                self.assertEqual(
                    con.execute("select count(*) from spent").fetchone()[0], 1
                )
