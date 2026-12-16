"""The independent checker must reconstruct decisions and fail closed on mutations."""

from copy import deepcopy
import io
from pathlib import Path
import tempfile
import unittest

import check
from qpv.__main__ import allocate, binned
from qpv.core import (
    Stream,
    parse,
    wire,
    table,
    verify,
    geometry,
    histogram,
    packed_frames,
    SCALE,
    log_tick,
    validate,
)
from qpv.design import plan, ROOT, DIAG


class Checks(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p, self.t, self.c, self.r = [Path(d.name) / k for k in "ptcr"]
        self.p.write_bytes((ROOT / "data/demo.plan").read_bytes())
        self.obj = parse(self.p.read_bytes())

    def replay(self):
        with (ROOT / "data/demo.jsonl").open("rb") as src, self.t.open("wb") as fp:
            cert = verify(self.obj, binned(src), fp)
        self.c.write_bytes(wire(cert))
        return cert

    def test_first_crossing(self):
        cert = self.replay()
        self.assertEqual(cert["status"], "CROSSING")
        self.assertLess(cert["consumed"], 60000000)
        self.assertEqual(cert, check.check(self.p, self.t, self.c))
        self.assertEqual(cert["debit_upper_ticks"], 480 * cert["max_slope_ticks"])
        self.assertEqual(cert["risk_denominator"], 2**64)
        with self.assertRaises(ValueError):
            check.check(self.p, self.t, self.c, pin="0" * 64)
        with self.t.open("ab") as f:
            f.write(self.t.read_bytes().splitlines(True)[-1])
        self.assertRaises(ValueError, check.check, self.p, self.t, self.c)

    def test_mutation(self):
        original = self.replay()
        for key, value in original.items():
            obj = deepcopy(original)
            obj[key] = False if type(value) is not int else value + 1
            self.c.write_bytes(wire(obj))
            with self.subTest(key=key), self.assertRaises(ValueError):
                check.check(self.p, self.t, self.c)
        self.c.write_bytes(wire(original))
        lines = self.t.read_bytes().splitlines(True)
        for key, mutation in [
            ("choice", lambda x: (x + 1) % 3),
            ("first", lambda x: x + 1),
            ("counts", lambda x: [x[0] - 1, x[1] + 1] + x[2:]),
            ("counts", lambda x: [True] + x[1:]),
            ("packed_sha256", lambda _: "a" * 64),
        ]:
            record = parse(lines[0])
            record[key] = mutation(record[key])
            self.t.write_bytes(wire(record) + b"".join(lines[1:]))
            self.assertRaises(ValueError, check.check, self.p, self.t, self.c)
        self.t.write_bytes(b"".join(lines[1:]))
        self.assertRaises(ValueError, check.check, self.p, self.t, self.c)
        self.t.write_bytes(b"".join(lines[:-1]))
        self.assertRaises(ValueError, check.check, self.p, self.t, self.c)

    def test_no_reencoding(self):
        for bad in (b'{"key":1,"key":2}\n', b'{"x": NaN}\n', b"[ 0 ]\n", b"[]"):
            self.assertRaises(ValueError, parse, bad)
            self.assertRaises(ValueError, check.decode, bad)

    def test_raw_and_timeout(self):
        p = plan(arm="basic", schedule="anytime", evidence="packed-replay", block=81)
        self.p.write_bytes(wire(p))
        buf = bytes(range(64)) * 500
        self.r.write_bytes(buf)
        with self.t.open("wb") as sink:
            answer = verify(p, packed_frames(io.BytesIO(buf), p), sink)
        self.c.write_bytes(wire(answer))
        self.assertEqual(
            check.check(self.p, self.t, self.c, self.r)["status"], "TIMEOUT"
        )
        self.assertEqual(answer["consumed"], len(buf))
        self.assertEqual(answer["debit_upper_ticks"], 0)
        self.assertRaises(ValueError, check.check, self.p, self.t, self.c)
        # Same histogram, different order.
        self.r.write_bytes(bytes([buf[1], buf[0]]) + buf[2:])
        self.assertRaises(ValueError, check.check, self.p, self.t, self.c, self.r)
        self.assertRaises(ValueError, histogram, b"\x40")
        self.assertEqual(histogram(bytes(range(64))), [2] * 32)

    def test_direction(self):
        self.assertEqual(log_tick(2, 1, True), 693147180559946)
        self.assertEqual(table(DIAG, "range")[1], 78959617975000)
        self.assertEqual(table(DIAG, "constant")[1], 194480790350000)
        for mode in ("floor", "range", "constant"):
            for diag in (DIAG, [SCALE] * 16, [SCALE // 2, 3 * SCALE // 2] * 8):
                self.assertEqual(table(diag, mode), check.factors(diag, mode))
        self.assertRaises(ValueError, table, [-1] + DIAG[1:], "constant")

    def test_guardrails(self):
        reg = geometry(self.obj, 60000000)
        self.assertEqual(reg, check.enclosure(self.obj["geometry"], 60000000))
        for k, x in [
            ("target_mm", [78000, 159000, 100000]),
            ("window_ps", [0, 10**12]),
            ("d_mm", [280000, 300000]),
            ("period_ps", 1000),
            ("aprime_min_mm", 1000),
            ("drift_ppb", 1000000000),
        ]:
            obj = deepcopy(self.obj)
            obj["geometry"][k] = x
            self.assertRaises(ValueError, validate, obj)
            self.assertRaises(ValueError, check.enclosure, obj["geometry"], 60000000)

    def test_spend_before_read(self):
        p = plan(slots=2)
        db = self.p.parent / "spending"
        self.assertRaises(ValueError, allocate, db, plan(slots=2, attempt=2))
        allocate(db, p)
        self.assertRaises(ValueError, allocate, db, p)
        self.assertRaises(ValueError, allocate, db, plan(slots=4, attempt=2))
        allocate(db, plan(slots=2, attempt=2))
        self.assertEqual(Stream(p).cut, 65 * 693147180559946)
        self.assertRaises(ValueError, plan, slots=3)
        self.assertRaises(ValueError, plan, attempt=2)

    def test_no_lookahead(self):
        s = Stream(self.obj)
        with self.assertRaises(ValueError):
            s.take([s.p["block"]] + [0] * 31, None, (s.next_choice() + 1) % 3)
        s.take([1] + [0] * 31, None, s.next_choice())
        self.assertRaises(ValueError, s.take, [1] + [0] * 31, None, s.next_choice())
        self.assertEqual(s.finish()["max_total_standard_robustness"], 480)
        self.assertRaises(ValueError, verify, self.obj, [], io.BytesIO())


if __name__ == "__main__":
    unittest.main()
