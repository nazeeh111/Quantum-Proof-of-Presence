import random
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import check
from qpv.core import packed_frames, verify, wire
from qpv.design import GATES, plan
from qpv.lab import TAG, convert, fast_convert, timed_frames
from qpv.parallel import joined


class Pair(unittest.TestCase):
    def test_dual(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            p = plan(block=271, expected_slots=12800, evidence="packed-replay")
            a = d / "plan"
            a.write_bytes(wire(p))
            raw = bytes(range(64)) * 200
            computed = joined(a, p, BytesIO(raw), lambda s: packed_frames(s, p), d)
            self.assertEqual((d / "captured.raw").read_bytes(), raw)
            self.assertEqual(
                computed,
                check.check(
                    a, d / "trace.jsonl", d / "certificate.json", d / "captured.raw"
                ),
            )
            self.assertEqual(computed["reason"], "scheduled-end")

    def test_equivalent_time_decoders(self):
        try:
            __import__("numpy")
        except ImportError:
            self.skipTest("NumPy acceleration not installed")
        rng = random.Random(43)
        records = b"".join(
            TAG.pack(
                i,
                *[rng.randrange(2) for j in range(6)],
                1291000,
                1429100,
                1738800,
                1874500,
                rng.choice([-1, 2341799, 2341800, 2341801]),
                rng.choice([-1, 2209499, 2209500, 2209501]),
            )
            for i in range(513)
        )
        self.assertEqual(convert(records, 0, GATES), fast_convert(records, 0, GATES))
        with TemporaryDirectory() as td:
            d = Path(td)
            p = plan(block=250, expected_slots=513, evidence="timed-lab")
            path = d / "plan"
            path.write_bytes(wire(p))
            res = joined(
                path, p, BytesIO(records), lambda f: timed_frames(f, p, True), d, True
            )
            cert = check.check(
                path, d / "trace.jsonl", d / "certificate.json", d / "captured.raw"
            )
            self.assertEqual(res, cert)
            self.assertEqual(
                cert, verify(p, timed_frames(BytesIO(records), p), BytesIO())
            )
        for data in [
            records[38:],
            records + records[:38],
            records[:8] + bytes([2]) + records[9:],
        ]:
            self.assertRaises(ValueError, fast_convert, data, 0, GATES)
            self.assertRaises(
                ValueError, check.array_symbols, data, 0, GATES["gates_ps"]
            )
