"""Synthetic regression cases for the full calibration clock and independent replay."""

import copy
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from qpv.core import digest, wire
from scripts import cold_stats as s

S = s.S


def observed(i, mode="short"):
    header = s.design(mode, i)
    header.update(session_utc_ns=1, enroll_utc_ns=10, session_ns=1, enroll_ns=7)
    cal, test = header["calibration"], header["blocks"]
    base = 10 * S
    counts = [cal * 250000] + [0] * 31
    stamp = [
        [(k - 1) * S + s.LINK + 20 if k > 1 else 0, k * S + s.LINK, k * S + s.LINK + 10]
        for k in range(1, cal + 1)
    ]
    spawn = stamp[cal - s.MODES[mode][5] - 1][-1] + 4
    last = stamp[-1][-1]
    pair = {
        "mode": mode,
        "index": i,
        "start": header,
        "origin_ns": base,
        "origin_utc_ns": base,
        "history": counts,
        "history_sha256": digest(wire(counts)),
        "calibration_sha256": "1" * 64,
        "tape_sha256": "2" * 64,
        "generated_ns": 20,
        "preparation_ns": 20,
        "calibration_cpu_ns": 3000,
        "ticks_ns": stamp,
        "handoff_ns": last + 1,
        "arms": {},
    }
    for j, name in enumerate(header["order"]):
        t = last + 100 + j
        stop = t + s.LINK + S * test
        h = last + 30
        values = {
            "arm": name,
            "spawned_ns": spawn + j,
            "startup_ns": [spawn + 9, h, h + 1, h + 2],
            "origin_ns": t,
            "published_ns": stop + 40,
            "exited_ns": stop + 100,
            "cpu_ns": [10, 9],
            "receipt_ns": stop + 60,
            "utc_elapsed_ns": stop + 63,
            "fallback": False,
            "frames": test,
            "pull_ns": [],
            "service_ns": [],
            "status": "CROSSING",
        }
        for x in ("chain", "plan", "certificate", "trace"):
            values[x + "_sha256"] = "4" * 64
        for u in range(test):
            tick = t + u * S + s.LINK
            values["pull_ns"].append([tick + 100, tick + S + 15])
            values["service_ns"].append([tick + 101, tick + S, tick + S + 10])
        pair["arms"][name] = values
    pair.update(end_ns=base + stop + 300, end_utc_ns=base + stop + 400)
    return pair


class ColdStudy(unittest.TestCase):
    def test_overlapped_lanes_include_every_assignment(self):
        rows = [observed(i) for i in range(2)]
        s.validate("short", rows, True)
        with self.assertRaises(ValueError):
            s.validate("short", rows[:1], True)
        with self.assertRaises(ValueError):
            s.validate("short", [rows[0], rows[0]], True)
        with self.assertRaises(ValueError):
            s.conclusion(rows)
        sample = [observed(0, "study"), observed(8, "study")]
        with self.assertRaises(ValueError):
            s.validate("study", sample, False)
        sample[1]["start"]["enroll_utc_ns"] = sample[0]["end_utc_ns"] + 1
        sample[1]["origin_utc_ns"] += 1000 * S
        sample[1]["end_utc_ns"] += 1000 * S
        with self.assertRaises(ValueError):
            s.validate("study", sample, False)
        sample[1]["start"]["enroll_ns"] += 1000 * S
        sample[1]["preparation_ns"] += 1000 * S
        sample[1]["origin_ns"] += 1000 * S
        sample[1]["end_ns"] += 1000 * S
        s.validate("study", sample, False)

    def test_release_shift_and_loss_of_calibration(self):
        row = observed(0)
        s.validate_row("short", 0, row)
        for key in [
            "early",
            "short",
            "changed",
            "early_worker",
            "test",
            "bad",
            "fit",
            "exit",
            "unobserved",
        ]:
            v = copy.deepcopy(row)
            z = v["arms"][s.CANDIDATE]
            if key == "early":
                v["ticks_ns"][1][1] -= 1
            elif key == "short":
                v["ticks_ns"].pop()
            elif key == "changed":
                v["history"][1] += 1
            elif key == "fit":
                v["handoff_ns"] += 100
            elif key == "early_worker":
                z["spawned_ns"] = 1
            elif key == "test":
                z["service_ns"][0][1] -= 1
            elif key == "exit":
                z["exited_ns"] = z["receipt_ns"] - 1
            elif key == "bad":
                v["start"]["order"].reverse()
            elif key == "unobserved":
                del v["arms"][s.STOP]
            with self.assertRaises(ValueError, msg=key):
                s.validate_row("short", 0, v)

    def test_visible_bounds_at_both_directions(self):
        row = observed(0)
        for key, secs in [(s.CANDIDATE, 772), (s.STOP, 806), (s.END, 840)]:
            r = row["arms"][key]
            r["receipt_ns"] = r["utc_elapsed_ns"] = secs * S
        self.assertEqual(s.flags(row), (1, 0))
        r = row["arms"][s.STOP]
        r["utc_elapsed_ns"] = 805 * S
        self.assertEqual(s.flags(row), (1, 1))
        r["status"] = "TIMEOUT"
        self.assertEqual(s.flags(row), (0, 0))
        missing = {
            "mode": "study",
            "index": 0,
            "interrupted": True,
            "partial": row["arms"],
        }
        self.assertEqual(s.flags(missing), (0, 1))
        self.assertTrue(all(t == (0, None) for t in s.windows(missing).values()))

    def test_registered_inequalities(self):
        self.assertEqual(s.LOW[1] + s.HIGH[1], Fraction(1, 20))
        self.assertEqual((s.LANES, s.COUNT, s.N), (8, 68, 544))
        self.assertEqual((3909 * s.N + 3999) // 4000, 532)
        for misses, bet, passage in (
            (4, s.LOW, True),
            (5, s.LOW, False),
            (24, s.HIGH, False),
            (25, s.HIGH, True),
        ):
            z, a = bet
            self.assertEqual(a * z**misses >= ((3909 + 91 * z) / 4000) ** 544, passage)
            self.assertEqual(s.ps.reaches(544, 544 - misses, bet), passage)
        for k in range(8):
            self.assertEqual(
                [s.design("study", 8 * i + k)["ordinal"] for i in range(68)],
                list(range(68)),
            )

    def test_all_unknown_cannot_win(self):
        r = [
            {"mode": "study", "index": i, "interrupted": True, "partial": {}}
            for i in range(s.N)
        ]
        result = s.conclusion(r)
        self.assertFalse(result["qualifies"])
        self.assertEqual(result["joint_timely"], 0)
        self.assertEqual(result["possible_early"], 544)
        self.assertEqual(result["target_ns"][s.CANDIDATE], [0, None])
        with self.assertRaises(ValueError):
            s.conclusion(r[::-1])

    @unittest.skipIf(sys.platform == "win32", "POSIX controller")
    def test_recovery_without_resampling(self):
        from scripts import cold_clock as clock

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as path:
            folder = Path(path) / "control"
            folder.mkdir()
            d, _ = clock.enroll(folder, "short", 0, 1, 1)
            with self.assertRaises(ValueError):
                clock.read(folder, "short")
            row = clock.read(folder, "short", retire=True)[0]
            self.assertEqual(s.flags(row), (0, 1))
            self.assertEqual(row, clock.read(folder, "short", retire=True)[0])
            with self.assertRaises(ValueError):
                clock.enroll(folder, "short", 0, 1, 1)
            (d / "disagreement.fault").write_text("failure")
            with self.assertRaises(ValueError):
                clock.read(folder, "short", retire=True)
            with self.assertRaises(ValueError):
                clock.conduct(folder, "study")

    def test_stagger_is_observable(self):
        row = observed(7, "study")
        with self.assertRaises(ValueError):
            s.validate_row("study", 7, row)
        row["start"]["enroll_ns"] = 630 * S + 1
        row["preparation_ns"] += 630 * S
        row["origin_ns"] += 630 * S
        row["end_ns"] += 630 * S
        s.validate_row("study", 7, row)
        before = copy.deepcopy(row)
        before["start"]["enroll_ns"] -= 1
        with self.assertRaises(ValueError):
            s.validate_row("study", 7, before)
        row["generated_ns"] = 10**17
        with self.assertRaises(ValueError):
            s.validate_row("study", 7, row)
        q = [observed(i) for i in range(2)]
        q[1]["start"]["session_ns"] += 1
        with self.assertRaises(ValueError):
            s.validate("short", q, True)
        z = observed(0)
        z["origin_ns"] = -2
        with self.assertRaises(ValueError):
            s.validate_row("short", 0, z)

    def test_both_inequalities_match_all_counts(self):
        for z, a in (s.LOW, s.HIGH):
            num = z.numerator
            den = z.denominator
            gate = (3909 * den + 91 * num) ** s.N * a.denominator
            factor = (4000 * den) ** s.N * a.numerator
            for hits in range(s.N + 1):
                k = s.N - hits
                self.assertEqual(
                    factor * num**k >= gate * den**k, s.ps.reaches(s.N, hits, (z, a))
                )
