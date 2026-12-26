"""Subpacket and arithmetic tests on constructed inputs only."""

import io
import random
import sqlite3
import tempfile
import unittest
from itertools import permutations
from pathlib import Path

import advance_check as audit
from qpv import core, lab
from qpv.core import digest, wire
from scripts import advance as a
from scripts import advance_archive as replay
from scripts import advance_demo as demo
from scripts import vertices


class Reader(io.BytesIO):
    def __init__(self, data, maximum):
        super().__init__(data)
        self.maximum = maximum
        self.asked = []

    def read(self, n):
        if self.tell() + n > self.maximum:
            raise AssertionError("read past committed prefix")
        self.asked.append(n)
        return super().read(min(n, 729))


class Advances(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.p, self.t, self.c, self.raw = [
            base / n for n in ["plan", "trace", "certificate", "raw"]
        ]
        self.plan, self.tape = demo.example()

    def check(self, p, data, n, exact=True):
        self.p.write_bytes(wire(p))
        reader = Reader(data, n)
        spool = io.BytesIO()
        trace = io.BytesIO()
        signal = io.BytesIO()
        cert = a.consume(p, reader, trace, spool, signal)
        self.assertEqual(reader.tell(), n)
        self.assertEqual(spool.getvalue(), data[:n])
        self.raw.write_bytes(data[:n] if exact else data)
        self.c.write_bytes(wire(cert))
        self.t.write_bytes(trace.getvalue())
        self.assertEqual(signal.getvalue(), b"\1" * cert["frames"])
        self.assertEqual(
            self.again(p, exact, signal.getvalue() if exact else None), cert
        )
        return cert

    def again(self, p, exact=True, ready=None):
        return audit.verify(
            self.p,
            self.t,
            self.c,
            self.raw,
            digest(wire(p)),
            exact,
            io.BytesIO(ready) if ready is not None else None,
        )

    def test_sharp_both_branches(self):
        for k, mode, d in (
            ("reference", "constant", 614),
            ("reference", "constant_ns", 234),
            ("printed", "constant", 625),
            ("printed", "constant_ns", 238),
        ):
            p, raw = demo.example(k, mode)
            cert = self.check(p, raw, len(raw) - d)
            self.assertEqual(cert["reference_not_before"], 250_000)
            self.assertEqual(cert["status"], "CROSSING")
            self.assertEqual(cert["frames"], 1)
            self.assertEqual(cert["max_total_standard_robustness"], 480)
            self.assertEqual(cert["risk_denominator"], 2**64)
            self.assertEqual(
                cert["reference_max_slope_ticks"],
                core.table(p["candidates"][0], mode)[1],
            )

    def test_no_unpaid_look(self):
        p = dict(self.plan, expected_slots=925, block=480, slots=4, attempt=2)
        raw = bytes(925)
        out = self.check(p, raw, 925)
        self.assertIsNone(out["reference_not_before"])
        self.assertEqual(
            (out["status"], out["frames"], out["risk_denominator"]),
            ("TIMEOUT", 4, 2**66),
        )
        with self.assertRaisesRegex(ValueError, "short"):
            a.consume(p, io.BytesIO(raw[:-1]), io.BytesIO(), io.BytesIO())
        self.raw.write_bytes(raw[:-1])
        with self.assertRaisesRegex(ValueError, "short"):
            self.again(p)
        neutral = dict(p, candidates=[[10**10] * 16])
        self.assertEqual(self.check(neutral, raw, 925)["frames"], 4)
        basic = dict(p, arm="basic")
        small = self.check(basic, raw, 925)
        self.assertEqual(
            (small["frames"], small["max_total_standard_robustness"]), (2, 0)
        )

    def test_causal_adaptive_policy(self):
        record = demo.naive()
        self.assertEqual(
            (record["original_choice"], record["reselected_choice"]), (0, 1)
        )
        self.assertLess(record["reselected_margin_ticks"], 0)
        self.assertGreater(record["original_margin_ticks"], 0)
        f = self.plan["candidates"][0]
        p = dict(
            self.plan,
            block=500,
            expected_slots=1601,
            schedule="adaptive",
            candidates=[f, [f[j ^ 4] for j in range(16)]],
        )
        data = bytes([61]) * 500 + bytes([60]) * 500 + bytes([0]) * 601
        outcome = self.check(p, data, len(data))
        self.assertEqual(outcome["status"], "TIMEOUT")
        seen = [
            core.parse(b)["choice"]
            for b in self.t.read_bytes().splitlines(keepends=True)
        ]
        self.assertEqual(len(seen), 8)
        self.assertEqual(seen[::2], seen[1::2])
        self.assertGreater(len(set(seen)), 1)

    def test_checks_against_changed_evidence(self):
        p = self.plan
        cert = self.check(p, self.tape, 249386, False)
        with self.assertRaisesRegex(ValueError, "suffix"):
            self.again(p)
        raw = self.tape[:249386]
        self.raw.write_bytes(raw)
        for change in (
            {"reference_not_before": 249386},
            {"max_total_standard_robustness": 479},
            {"status": "TIMEOUT"},
            {"debit_upper_ticks": 0},
            {"consumed": 249387},
        ):
            self.c.write_bytes(wire({**cert, **change}))
            with self.assertRaisesRegex(ValueError, "certificate"):
                self.again(p)
        self.c.write_bytes(wire(cert))
        for signal in (b"", b"\1\1", b"\2"):
            with self.assertRaises(ValueError):
                self.again(p, True, signal)
        for different in (
            {"version": "bell-xor/2"},
            {"assumptions": []},
            {"attempt": True},
            {"extra": 1},
            {"prior": [0] * 31},
            {"evidence": "simulation"},
        ):
            with self.assertRaises(ValueError):
                audit.parse({**p, **different})
        future = dict(p, job="new")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.again(future)
        row = core.parse(self.t.read_bytes())
        for different in (
            {"advance": 615},
            {"first": 100},
            {"choice": 1},
            {"extra": True},
        ):
            self.t.write_bytes(wire({**row, **different}))
            with self.assertRaisesRegex(ValueError, "causal"):
                self.again(p)
        self.t.write_bytes(wire(row) * 2)
        with self.assertRaisesRegex(ValueError, "after stop"):
            self.again(p)
        self.t.write_bytes(wire(row))
        self.raw.write_bytes(bytes([raw[0] ^ 6]) + raw[1:])
        with self.assertRaisesRegex(ValueError, "causal"):
            self.again(p)

    def test_tagged_gate_and_chronology(self):
        p = dict(self.plan, evidence="timed-replay", expected_slots=8, block=4)
        x, y, m, n, t, u = p["geometry"]["gates_ps"]

        def frame(i):
            return lab.TAG.pack(
                i, 1, 0, 1, 1, 1, 1, x, y, t, u, -1 if i % 2 else m, n + 1
            )

        raw = b"".join(frame(i) for i in range(8))
        self.assertEqual(self.check(p, raw, len(raw))["status"], "TIMEOUT")
        bins = [
            core.parse(b)["counts"]
            for b in self.t.read_bytes().splitlines(keepends=True)
        ]
        self.assertEqual(sum(v[7] for v in bins), 4)
        self.assertEqual(sum(v[15] for v in bins), 4)
        self.raw.write_bytes(frame(2) + raw[38:])
        with self.assertRaisesRegex(ValueError, "index"):
            self.again(p)

    def test_ledger_before_input(self):
        d = self.p.parent
        self.p.write_bytes(wire(self.plan))
        self.raw.write_bytes(b"")
        db = d / "ledger"
        pin = digest(wire(self.plan))
        with self.assertRaisesRegex(ValueError, "short"):
            a.run(self.p, self.raw, d / "first", db, pin)
        self.assertFalse((d / "first/certificate.json").exists())
        with self.assertRaises((ValueError, sqlite3.Error)):
            a.run(self.p, self.raw, d / "second", db, pin)
        self.assertFalse((d / "second/prefix.slots").exists())

    def test_order_bounds_and_width(self):
        ticks = [2, -8, 4, 9]
        for n in range(1, 7):
            values = [sum(x[:n]) for x in permutations([2, 2, -8, 4, 9, 9])]
            for maximize, fn in ((True, max), (False, min)):
                self.assertEqual(
                    replay.partial(ticks, [2, 1, 1, 2], n, maximize), fn(values)
                )
        for m in range(1, 11):
            for rate in (-3, 0, 2, 5):
                for credit in (0, 1, 2, 5, 10, 100):
                    d = a.shift(m, credit, 0, 0, 0, rate)
                    self.assertEqual(m - d, audit.width(m, rate, credit))
        for m in (1, 3, 8, 10):
            p = {"block": m, "schedule": "adaptive"}
            for seen in range(1, 12):
                for gap in (-2, 0, 1, 7, 9, 31):
                    want = next(
                        (
                            n
                            for n in range(seen, 12)
                            if (n == 11 or n % m == 0) and 2 * (n - seen) >= gap
                        ),
                        None,
                    )
                    self.assertEqual(audit.bound(p, seen, 11, gap, 2), want)

    def test_completed_cover_and_agreement(self):
        samples = random.Random(28100)
        boxes = vertices.vertices()
        for i in range(12):
            f = [samples.randint(50, 150) * 10**8 for j in range(16)]
            if i == 0:
                f = [10**10] * 16
            for kind in ("constant", "constant_ns", "floor", "range"):
                x, r, info = a.complete(f, kind)
                self.assertEqual((x, r), audit.normal_form(f, kind))
                demo.coverage(info)
                demo.check_vertices(boxes, info)
