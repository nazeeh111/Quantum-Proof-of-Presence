"""Check the resource counterexamples and independent handling of a forged debit."""

import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import check
from qpv.core import UNIT, digest, verify, wire
from qpv.design import plan
from scripts import budget_examples as controls

ROOT = Path(__file__).resolve().parents[1]


class Premises(unittest.TestCase):
    def test_values(self):
        self.assertEqual(
            json.loads((ROOT / "results/budget_examples.json").read_text()),
            controls.report(),
        )

    def test_early_budget(self):
        p = plan(
            block=480,
            expected_slots=480,
            candidates=[controls.factor()],
            schedule="anytime",
        )
        bins = [0] * 32
        bins[0] = 461
        bins[4] = 19
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            a, t, c = [base / i for i in "atc"]
            a.write_bytes(wire(p))
            with t.open("wb") as f:
                cert = verify(p, [(bins, None)], f)
            c.write_bytes(wire(cert))
            actual = check.check(a, t, c, pin=digest(wire(p)))
            self.assertEqual(actual["reason"], "scheduled-end")
            self.assertEqual(actual["debit_upper_ticks"], 120 * UNIT)
            actual["debit_upper_ticks"] = 120 * UNIT * 480 // 60_000_000
            self.assertGreater(
                actual["log_lower_ticks"] - actual["debit_upper_ticks"],
                actual["threshold_upper_ticks"],
            )
            actual.update(status="CROSSING", reason="threshold")
            c.write_bytes(wire(actual))
            self.assertRaisesRegex(
                ValueError, "certificate mismatch", check.check, a, t, c
            )

    def test_no_oracle_or_filter(self):
        # Each fair local setting x alone can support an expectation-one bet.
        # Choosing its favorable bet AFTER observing x would make every slot win.
        a = [
            (15 if x == 0 else 5) * 10**9
            for y in range(2)
            for x in range(2)
            for _ in range(4)
        ]
        b = [2 * 10**10 - v for v in a]
        p = plan(
            arm="basic",
            candidates=[a, b],
            schedule="adaptive",
            prior=[0] * 32,
            block=1,
            expected_slots=256,
        )
        stream = [([int(k == j % 2) for k in range(32)], None) for j in range(256)]
        valid = verify(p, stream, io.BytesIO())
        self.assertEqual(valid["status"], "TIMEOUT")
        self.assertGreater(3**256, 2 ** (256 + 64))
        # Hiding every loss and keeping only the 128 favorable settings
        # would pass the fixed table. Complete authentic logging is needed.
        t = {**p, "candidates": [a], "schedule": "anytime"}
        self.assertEqual(verify(t, stream, io.BytesIO())["status"], "TIMEOUT")
        self.assertEqual(verify(t, stream[::2], io.BytesIO())["status"], "CROSSING")
