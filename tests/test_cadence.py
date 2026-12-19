"""Timing accounting, causal release and loss controls for synthetic tag replay."""

import copy
import unittest
from io import BytesIO
from unittest.mock import patch

from scripts import cadence as c


class Timing(unittest.TestCase):
    def test_grid_alignment(self):
        for name in c.SEEDS:
            p = c.plan(name, "1s")
            q = c.plan(name, "20ms")
            self.assertEqual(p.pop("block"), 250000)
            self.assertEqual(q.pop("block"), 5000)
            self.assertIn("synthetic", p.pop("job"))
            self.assertIn("synthetic", q.pop("job"))
            self.assertEqual(p, q)
            if name != "smoke":
                for context in c.SERIES:
                    modes = c.order(context, name)
                    self.assertEqual(modes, modes[::-1])
                    self.assertEqual(set(modes[:2]), set(c.PERIOD))
                self.assertEqual(
                    c.order("shared", name)[:2], c.order("after", name)[1::-1]
                )

    def test_outage_budget(self):
        for model in ("clean", "feedback", "timeout"):
            for previous in (False, True):
                left = 75
                prev = False
                for j in range(240):
                    lost = c.missing(model, j, left, prev)
                    left -= int(lost)
                    prev = not lost and previous
                if model == "feedback":
                    self.assertGreaterEqual(left, 0)
                if model == "clean":
                    self.assertEqual(left, 75)
                if model == "timeout":
                    self.assertEqual(left, -165)

    def test_gate(self):
        size = 38 * 5000
        raw = bytes(size)
        tape = c.Released(BytesIO(raw), 0, "20ms", True)
        release = c.DELAY + c.PERIOD["20ms"]
        with (
            patch.object(
                c, "now", side_effect=[0, 0, release, release + 1, release + 2]
            ),
            patch.object(c.time, "sleep") as clock,
        ):
            self.assertEqual(tape.read(size), raw)
            clock.assert_called_once_with(release / c.NS)
        self.assertEqual(tape.reads, [[0, release + 1, release + 2]])
        self.assertRaisesRegex(ValueError, "size", tape.read, 1)

    def test_intervals(self):
        src = {"name": "smoke", "decision": {"1s": None, "20ms": None}}
        row = {
            "interval": "1s",
            "status": "TIMEOUT",
            "slots": 500000,
            "plan_sha256": c.digest(c.encode(c.plan("smoke", "1s"))),
            "reads": [
                [1, c.NS + c.DELAY, c.NS + c.DELAY + 1],
                [
                    2 * c.NS + c.DELAY + 15,
                    2 * c.NS + c.DELAY + 16,
                    2 * c.NS + c.DELAY + 18,
                ],
            ],
            "start_ns": 21,
            "elapsed_ns": 2 * c.NS + c.DELAY + 101,
            "finish_ns": 2 * c.NS + c.DELAY + 70,
            "retrospective_ns": 5,
        }
        perf = c.performance(row, src)
        self.assertEqual(perf["tail_ns"], 80)
        self.assertEqual(perf["reading_ns"], 3)
        self.assertEqual(perf["late_requests"], 1)
        self.assertEqual(perf["p99_late_ns"], 15)
        self.assertEqual(
            sum(
                perf[k]
                for k in ("startup_ns", "reading_ns", "waiting_ns", "other_pipeline_ns")
            ),
            perf["elapsed_ns"],
        )
        for key, value in (
            ("elapsed_ns", 1),
            ("finish_ns", 33),
            ("start_ns", -1),
            ("status", "CROSSING"),
            ("slots", 1),
            ("plan_sha256", "0" * 64),
        ):
            self.assertRaises(ValueError, c.performance, {**row, key: value}, src)
        altered = copy.deepcopy(row)
        altered["reads"][0][1] -= 1
        self.assertRaises(ValueError, c.performance, altered, src)
