"""Regression tests for all registered arms, calibration, clocks and one replay."""

import copy
import io
import math
import unittest
from fractions import Fraction as F

import memory_check
from qpv.core import digest, wire
from scripts import broadcast_replay as replay
from scripts import broadcast_report as study
from scripts import memory_records as records
from scripts import memory_stream


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study.inputs()
        cls.report = study.summary(cls.data)

    def test_enrollment_and_physical_release(self):
        cases, rows, misses, bounds, _ = self.data
        self.assertEqual(sum(map(len, cases.values())), 576)
        self.assertEqual(misses, [])
        self.assertEqual(self.report["primary_hits"], 320)
        self.assertEqual(self.report["cover_hits"], 320)
        host = self.report["host"]
        self.assertEqual(host["risk_upper_ppb"], 30364965)
        self.assertEqual(host["rank"], 313)
        self.assertEqual(host["curves_ns"]["hi"]["target"], 20650348729)
        self.assertEqual(host["curves_ns"]["oracle_lo"]["target"], 191429855000)
        self.assertEqual(host["curves_ns"]["gap_lower"]["steps"][0][0], 71342400505)
        self.assertEqual(host["returned"], 320)
        self.assertEqual(
            sum(host["sum_stage_ns"].values()), sum(r["elapsed_ns"] for r in rows)
        )
        for pair, t, day, r in zip(
            host["pairs_ns"], bounds, cases["finite"], rows, strict=True
        ):
            self.assertEqual(pair["hi"], t[1])
            self.assertLessEqual(t[1], 64 * study.SEC)
            self.assertGreaterEqual(pair["oracle_lo"], 80 * study.SEC)
            self.assertGreaterEqual(pair["warm"], day["slots"][0] * 4000 + 27000000)
            self.assertLessEqual(pair["warm"], pair["share20"])
            self.assertLessEqual(pair["share20"], pair["cold"])
            self.assertEqual(sum(pair["stages"].values()), r["elapsed_ns"])

    def test_every_acquisition_step(self):
        for case, day in self.data[0].items():
            s = self.report["cases"][case]
            for j, name in enumerate(records.METHODS):
                r = s["arms"][name]
                stops = [d["slots"][j] for d in day]
                self.assertEqual(r["hits"] + r["misses"], len(day))
                self.assertEqual(r["misses"], stops.count(0))
                observed = sorted(x for x in stops if x)
                self.assertEqual([t for t, _ in r["steps"]], sorted(set(observed)))
                for t, cnt in r["steps"]:
                    self.assertEqual(cnt, sum(0 < x <= t for x in stops))
                    self.assertEqual(study.by(t - 1, r), sum(0 < x < t for x in stops))
                k = math.ceil(F(3909, 4000) * len(day))
                self.assertEqual(
                    r["target"], observed[k - 1] if len(observed) >= k else None
                )
                self.assertEqual(
                    F(r["restricted_mean_slots"]) * len(day),
                    sum(x or 60000000 for x in stops),
                )
        fog = self.report["cases"]["fog"]["arms"]
        self.assertEqual(fog["cover"]["hits"], 28)
        self.assertEqual(fog["predict"]["hits"], 0)
        self.assertIsNone(fog["cover"]["target"])
        self.assertTrue(
            all(not r["hits"] for r in self.report["cases"]["white"]["arms"].values())
        )

    def test_precision(self):
        self.assertEqual(study.interval(320, 320), [988538, 1000000])
        self.assertEqual(study.interval(0, 320), [0, 11462])
        for n in range(1, 16):
            for k in range(1, n + 1):
                m = study.cp_lower(k, n)

                def tail(t, k=k, n=n):
                    p = F(t, 10**6)
                    return sum(
                        math.comb(n, j) * p**j * (1 - p) ** (n - j)
                        for j in range(k, n + 1)
                    )

                self.assertLessEqual(tail(m), F(1, 40))
                self.assertGreater(tail(m + 1), F(1, 40))
        for n in (32, 128, 320):
            v = study.band(n)
            self.assertLess(2 * n * (v - 1) ** 2, 7967 * 10**9)
            self.assertGreaterEqual(2 * n * v**2, 7967 * 10**9)

    def test_clock_and_archive_mutations(self):
        cases, rows, _, _, _ = self.data
        days = cases["finite"]
        for change in ("prefix", "certificate", "pin", "premature"):
            r = copy.deepcopy(rows[0])
            if change == "premature":
                r["service"]["packets"][0][1] = 76999999
            else:
                r["service"][change] = "0" * 64
            with self.assertRaises(ValueError):
                records.check_pair(r, days[0])
        # Lost service and widened endpoints remain failures in the denominator.
        alt = copy.deepcopy(rows)
        alt[0] = {"id": 10000, "reason": "interruption"}
        alt[1]["utc_ns"] = 64 * study.SEC
        misses, bounds = records.decision(alt, days)
        self.assertEqual(misses, [10000, 10001])
        info = study.timing(days, alt, misses, bounds)
        self.assertTrue(info["qualified"])
        self.assertEqual(info["assigned"], 320)
        self.assertEqual(study.by(64 * study.SEC, info["curves_ns"]["hi"]), 318)
        change = copy.deepcopy(days)
        change[2]["slots"][2] = 20_000_000
        misses, bounds = records.decision(alt, change)
        self.assertEqual(misses, [10000, 10001, 10002])
        self.assertFalse(study.timing(change, alt, misses, bounds)["qualified"])
        with self.assertRaises(ValueError):
            study.verify_archive(study.DAYS, "0" * 64, 3000000)

    def test_terminal_on_last_look_and_timeout(self):
        r = study.steps([None, study.SEC, study.SEC, 240 * study.SEC])
        self.assertEqual(r["steps"], [[study.SEC, 2], [240 * study.SEC, 3]])
        self.assertIsNone(r["target"])
        self.assertEqual(study.by(0, r), 0)
        self.assertEqual(study.primary([{"slots": [637500, 0, 12012500]}]), 1)
        for x, y in (
            (0, 12500000),
            (637500, 0),
            (650000, 60000000),
            (637500, 12000000),
        ):
            self.assertEqual(study.primary([{"slots": [x, 0, y]}]), 0)

    def test_pcg_and_prefix_checker(self):
        cases, _, _, _, states = self.data
        first = cases["finite"][0]
        answer = replay.replay(first, states[0])
        self.assertEqual(answer["consumed"], 375000)
        self.assertEqual(answer["status"], "CROSSING")
        plan = memory_stream.plan("predict", "SIMULATED.broadcast.finite.10000")
        self.assertEqual(answer["pin"], digest(wire(plan)))
        raw = replay.Tape(states[0])
        trace = b"".join(raw.read(12500) for _ in range(30))
        self.assertEqual(digest(trace), first["fast_identity"][1])
        with self.assertRaises(ValueError):
            memory_check.verify(
                plan, answer["pin"], io.BytesIO(trace + b"\0"), wire(answer)
            )
        with self.assertRaises(ValueError):
            replay.replay(first, states[1])
