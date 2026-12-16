import io
import tempfile
import unittest
from pathlib import Path

import check
from qpv.core import verify, wire
from qpv.design import GATES, plan
from qpv.lab import TAG, convert, timed_frames


def event(i, a=1, b=1, send=1291000, record=1874500, k=2340300, l=2207700):
    return TAG.pack(i, 1, 1, 0, 1, a, b, send, 1429100, 1738800, record, k, l)


class Timing(unittest.TestCase):
    def test_gate(self):
        self.assertEqual(TAG.size, 38)
        self.assertEqual(convert(event(0), 0, GATES), bytes([59]))
        self.assertEqual(convert(event(0, k=-1, l=2209501), 0, GATES), bytes([11]))
        self.assertEqual(convert(event(0, k=2341800, l=2209500), 0, GATES), bytes([59]))
        for bad in [
            event(0)[:-1],
            event(1),
            event(0, k=-2),
            event(0, send=1289499),
            event(0, record=1875401),
            event(0, b=3),
        ]:
            self.assertRaises(ValueError, convert, bad, 0, GATES)

    def test_captured(self):
        p = plan(block=4, evidence="timed-lab")
        raw = b"".join(
            event(i, k=-1 if i % 3 else 2341801, l=2209500 + i % 2) for i in range(13)
        )
        with tempfile.TemporaryDirectory() as d:
            a, t, c, r = [Path(d) / n for n in "atcr"]
            a.write_bytes(wire(p))
            r.write_bytes(raw)
            with t.open("wb") as trace:
                out = verify(p, timed_frames(io.BytesIO(raw), p), trace)
            c.write_bytes(wire(out))
            self.assertEqual(out, check.check(a, t, c, r))
            r.write_bytes(event(0, k=2341802) + raw[TAG.size :])
            # Even a one-ps change that leaves the binary outcome unchanged is bound.
            self.assertRaises(ValueError, check.check, a, t, c, r)
