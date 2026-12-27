"""Custody and boundary tests for the single-attempt station formats."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_stream_job as ledger
from qpv.core import digest, wire
from scripts import finish_demo, job_demo, setting, stake_demo

if os.name == "posix":
    import stream_station as station


def registration(p):
    return {
        "version": "bell-job/1",
        "template": p,
        "duration_ms": 300000,
        "starts_ps": [p["geometry"]["t0_ps"]],
    }


class Single(unittest.TestCase):
    def test_all_setting_formats(self):
        for pairs, bits, late in [
            (3, 3, None),
            (10, 3, None),
            (10, 22, 50),
            (10, 22, 100),
        ]:
            p = setting.template(
                "job-example", "synthetic", pairs=pairs, reserve_bits=bits, late_ms=late
            )
            self.assertRaises(ValueError, ledger.plans, registration(p))
            p.update(evidence="timed-lab")
            self.assertEqual(ledger.plans(registration(p)), [p])
            for patch in (
                {"slots": 2},
                {"evidence": "laboratory"},
                {"first_grid_slot": 9999},
                {"risk_denominator": 1},
                {"version": "bell-xy/4"},
            ):
                self.assertRaises(
                    ValueError, ledger.plans, registration({**p, **patch})
                )

    def test_disallow_multiple_attempts_and_changed_protocol(self):
        for policy in ("stake", "finish"):
            p, _ = job_demo.single_control(policy)
            self.assertEqual(ledger.plans(registration(p)), [p])
            for patch in (
                {"evidence": "timed-replay"},
                {"attempt": 2},
                {"slots": 4},
                {"block": 2},
                {"expected_slots": 5000},
                {"assumptions": []},
            ):
                with self.subTest(policy=policy, patch=patch):
                    self.assertRaises(
                        ValueError, ledger.plans, registration({**p, **patch})
                    )
            self.assertRaises(
                ValueError, ledger.plans, {**registration(p), "starts_ps": [0, 1]}
            )

    def test_draw_interval_and_full_drift_after_recovery(self):
        p = setting.template(
            "synthetic-xy", "artificial", pairs=10, reserve_bits=22, late_ms=50
        )
        p["evidence"] = "timed-lab"
        g = p["geometry"]
        start = p["early_slots"] - 10

        def spans(n):
            return ledger.scored_spans(
                p, {"consumed": n, "enclosure": ledger.base.check.enclosure(g, n)}
            )

        for n in (p["first_grid_slot"], start):
            v = spans(n)
            self.assertIsNone(v["setting_range"])
            self.assertEqual((v["bell_slots"], v["setting_slots"]), (n, 0))
        self.assertRaises(ValueError, spans, start + 1)
        v = spans(start + 10)
        self.assertEqual(v["setting_range"], [start, start + 10])
        self.assertEqual(v["scored_spans"][0]["past_last"], start)
        self.assertEqual(v["bell_slots"], start)
        u = spans(p["expected_slots"])
        tail = u["scored_spans"][1]
        self.assertEqual(tail["first"], start + 10)
        self.assertEqual(tail["past_last"], 60000000)
        self.assertEqual(tail["enclosure"]["slot_count"], 60000000 - start - 10)
        a = tail["enclosure"]
        z = u["observed_enclosure"]
        self.assertEqual(a["epoch_slack_ps"], z["epoch_slack_ps"])
        self.assertEqual(
            a["window_ps"],
            [z["window_ps"][0] + (start + 10) * g["period_ps"], z["window_ps"][1]],
        )

    @unittest.skipUnless(os.name == "posix", "station")
    def test_missing_decoder_precedes_reservation(self):
        p, _ = job_demo.single_control("settings")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            home = Path(tmp)
            reg = home / "job"
            reg.write_bytes(wire(registration(p)))
            pin = digest(reg.read_bytes())
            events = home / "events"
            with mock.patch.dict("sys.modules", {"numpy": None}):
                self.assertRaisesRegex(
                    ValueError,
                    "install NumPy",
                    station.reserve,
                    reg,
                    events,
                    pin,
                    pin,
                    1,
                )
            self.assertFalse(ledger.directory(events, 1).exists())

    def test_action_and_funding(self):
        p, _ = job_demo.single_control("stake")
        for patch in (
            {"tariff": "../joint"},
            {"tariff": "peak"},
            {"action_sha256": "f" * 64},
        ):
            self.assertRaises(ValueError, ledger.plans, registration({**p, **patch}))
        q = finish_demo.plan("switch")
        q["evidence"] = "timed-lab"
        q["terminal"]["rules"] = [[2, 0, 63]]
        self.assertRaises(ValueError, ledger.plans, registration(q))


@unittest.skipUnless(os.name == "posix", "uses the POSIX collection supervisor")
class Collected(unittest.TestCase):
    def exercise(self, policy, leaf, *, tear=False):
        if policy == "finish":
            p, raw, *_ = finish_demo.construct(leaf)
        else:
            p, raw = stake_demo.control(policy, leaf)
        p["evidence"] = "timed-lab"
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        reg = base / "registration.json"
        reg.write_bytes(wire(registration(p)))
        pin = digest(reg.read_bytes())
        slots = base / "attempts"
        originals = base / "separate"
        originals.mkdir()
        data = originals / "attempt-01.raw"
        data.write_bytes(raw[:-1] if tear else raw)
        stamp = station.reserve(reg, slots, pin, pin, 1)["reserved_sha256"]
        with data.open("rb", buffering=0) as f:
            end = station.consume(reg, slots, pin, stamp, 1, f.fileno())
        args = (reg, slots, pin, end["head_sha256"])
        self.assertRaises(ValueError, station.reserve, reg, slots, pin, pin, 1)
        self.assertRaises(
            ValueError, station.reserve, reg, slots, pin, end["head_sha256"], 2
        )
        report = ledger.verify(*args, originals)
        self.assertEqual(report["attempt_risk_denominator"], 1 << 64)
        self.assertEqual(report["max_total_standard_robustness_per_attempt"], 480)
        self.assertEqual(report["spent"], 1)
        return report["attempts"][0], args, data

    def test_exact_terminal_original_and_separate_enclosures(self):
        row, args, data = self.exercise("joint", "last")
        self.assertEqual(
            (row["status"], row["bell_slots"], row["setting_slots"]),
            ("CROSSING", 5403, 6),
        )
        self.assertNotEqual(row["enclosure"], row["observed_enclosure"])
        self.assertEqual(ledger.verify(*args)["attempts"][0], row)
        tape = data.read_bytes()
        for bad in (tape[:-38], tape + bytes(38), tape[:-38] + bytes(38)):
            data.write_bytes(bad)
            self.assertRaises(ValueError, ledger.verify, *args, data.parent)
        data.write_bytes(tape)
        path = ledger.directory(args[1], 1) / "stream/trace.bin"
        path.write_bytes(path.read_bytes()[:-1] + b"\0")
        self.assertRaises(ValueError, ledger.verify, *args, data.parent)

    def test_adjacent_leaf_spends_the_allocation(self):
        row, _, _ = self.exercise("finish", "neighbor")
        self.assertEqual((row["status"], row["setting_slots"]), ("TIMEOUT", 6))

    def test_torn_terminal_record(self):
        row, _, _ = self.exercise("peak", "last", tear=True)
        self.assertEqual((row["status"], row["reason"]), ("ABORT", "invalid"))
        self.assertNotIn("enclosure", row)
