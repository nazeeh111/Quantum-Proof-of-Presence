"""Functional equivalence of the optional fused tag decoder."""

import io
import itertools
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import check
from native_gate import compiled
from qpv.core import digest, histogram, wire
from qpv.design import GATES
from qpv.lab import TAG, convert, timed_frames
from scripts.job_demo import example, invoke, tape

S, T, R, U, L, H = GATES["gates_ps"]


def record(i=0, bits=(0, 0, 1, 0, 1, 1), send=S, send_b=T, start=L, end=H, x=R, y=U):
    return TAG.pack(i, *bits, send, send_b, start, end, x, y)


@unittest.skipUnless(
    os.name == "posix" and shutil.which("cc"), "optional native C11 support"
)
class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gate = compiled()
        cls.decoder = gate.__enter__()
        cls.addClassCleanup(gate.__exit__, None, None, None)

    def test_bits_and_ports(self):
        outputs = itertools.product(
            itertools.product((0, 1), repeat=6),
            (-1, 0, R - 1, R, R + 1, 2**31 - 1),
            (-1, 0, U - 1, U, U + 1, 2**31 - 1),
        )
        for i, (bits, x, y) in enumerate(outputs):
            at = 60_000_000 - i - 1
            body = record(at, bits, x=x, y=y)
            self.assertEqual(
                self.decoder.histogram(body, at, GATES["gates_ps"]),
                histogram(convert(body, at, GATES)),
            )

    def test_malformed(self):
        invalid = [
            record(i=2**32),
            record(i=1),
            record(send=S - 1),
            record(send=R + 1),
            record(send_b=T - 1),
            record(send_b=U + 1),
            record(start=L - 1),
            record(end=H + 1),
            record(start=H, end=L),
            record(x=-2),
            record(y=-(2**31)),
            record()[:-1],
        ]
        for offset in range(6):
            bits = [1] * 6
            bits[offset] = 2
            invalid.append(record(bits=bits))
        for raw in invalid:
            self.assertRaises(ValueError, convert, raw, 0, GATES)
            self.assertRaises(
                ValueError, self.decoder.histogram, raw, 0, GATES["gates_ps"]
            )
        self.assertRaises(ValueError, self.decoder.histogram, b"", 0, GATES["gates_ps"])
        self.assertRaises(
            ValueError,
            self.decoder.histogram,
            record(59_999_999) + record(60_000_000),
            59_999_999,
            GATES["gates_ps"],
        )

    def test_fragments(self):
        class Fragments(io.BytesIO):
            def read(self, n):
                return super().read(min(n, 83))

        p = example()
        for count in (1, 1999, 2000, 2001, 4000):
            body = tape(True)[: count * 38]
            got = list(self.decoder.frames(Fragments(body), p))
            want = list(timed_frames(io.BytesIO(body), p))
            self.assertEqual(got, want)
        self.assertRaises(
            ValueError, list, self.decoder.frames(Fragments(record()[:-1]), p)
        )

    def test_separate_check(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            base = Path(td)
            p = example()
            p["slots"] = 1
            template, events, reg, original = [
                base / k for k in ("plan", "events", "registration", "input")
            ]
            template.write_bytes(wire(p))
            result = invoke(
                "station.py",
                "register",
                template,
                reg,
                "--starts-ps",
                0,
                "--duration-ms",
                300000,
            )
            pin = result["registration_sha256"]
            args = [reg, events, "--pin", pin, "--attempt", 1]
            start = invoke("station.py", "reserve", *args, "--head", pin)
            body = tape(True)
            original.write_bytes(body)
            out = invoke(
                "station.py",
                "collect",
                *args,
                "--reservation",
                start["reserved_sha256"],
                "--native",
                source=body,
            )
            self.assertEqual(out["status"], "CROSSING")
            path = events / "attempt-01" / "stream"
            c = check.check(
                template,
                path / "trace.jsonl",
                path / "certificate.json",
                original,
                pin=digest(wire(p)),
            )
            self.assertEqual(c["consumed"], 2000)
            self.assertEqual((path / "captured.raw").read_bytes(), body[: 2000 * 38])


if __name__ == "__main__":
    unittest.main()
