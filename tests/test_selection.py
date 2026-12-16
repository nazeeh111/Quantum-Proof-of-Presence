"""Discriminating tests from independent pre-evaluation review."""

import io
import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import check
from qpv.core import digest, table, verify, wire
from qpv.design import DIAG, plan


class Selection(unittest.TestCase):
    def test_terminal_record(self):
        first = [0] * 32
        second = [0] * 32
        first[28] = 250000
        second[31] = 250000
        cases = [
            ("endpoint", 500000, [first, second], "TIMEOUT", "scheduled-end"),
            ("endpoint", 500000, [first], "TIMEOUT", "premature-eof"),
            ("endpoint", 250000, [first], "CROSSING", "threshold"),
            ("anytime", 500000, [first, second], "CROSSING", "threshold"),
        ]
        for kind, n, frames, status, reason in cases:
            with (
                self.subTest(kind=kind, n=n, frames=len(frames)),
                TemporaryDirectory() as d,
            ):
                a, t, c = [Path(d) / name for name in ("plan", "trace", "certificate")]
                p = plan(schedule=kind, expected_slots=n)
                a.write_bytes(wire(p))
                with t.open("wb") as f:
                    ans = verify(p, ((b, None) for b in frames), f)
                c.write_bytes(wire(ans))
                actual = check.check(a, t, c, pin=digest(wire(p)))
                self.assertEqual((actual["status"], actual["reason"]), (status, reason))
                self.assertEqual(actual["max_total_standard_robustness"], 480)
        self.assertRaises(ValueError, plan, expected_slots=60000001)
        self.assertRaises(ValueError, plan, expected_slots=0)

    def test_ns_minimum(self):
        t = table(DIAG, "constant_ns")
        self.assertEqual(t[1], 123039163800000)
        self.assertEqual(t, check.factors(DIAG, "constant_ns"))
        rng = random.Random(5525)
        for _ in range(8):
            diag = [rng.randint(5_000_000_000, 15_000_000_000) for j in range(16)]
            improved = table(diag, "constant_ns")
            calibrated = table(diag, "constant")
            self.assertEqual(improved, check.factors(diag, "constant_ns"))
            self.assertEqual(improved[0], calibrated[0])
            self.assertLessEqual(improved[1], calibrated[1])

    def test_unexpected_partial_fails(self):
        p = plan(block=250000, expected_slots=450000)
        favorable = [0] * 32
        favorable[28] = 200000
        self.assertEqual(
            verify(p, [(favorable, None)], io.BytesIO())["reason"], "premature-eof"
        )
        self.assertEqual(
            verify({**p, "expected_slots": 200000}, [(favorable, None)], io.BytesIO())[
                "reason"
            ],
            "threshold",
        )
