"""Serial service prelaunch controls. Never open or enroll the actual study."""

import copy
import itertools
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if os.name == "posix":
    from scripts import ingest
    from scripts import serial_clock as clk
    from scripts import serial_stats as s


def row(i, seed, targets):
    names = s.order(seed, i)
    activity = {}
    t0 = (i + 1) * 20 * 10**9
    t = t0 + 2
    for a in names:
        wall = {"overlap": 2100, "reference": 2110, "wait": 3000}[a] * s.MS
        info = targets[s.METHODS[a]]
        begin = (1400 if a == "wait" else 500) * s.MS
        init = begin + 600 * s.MS
        stage = max(1400 * s.MS, init) + 1
        activity[a] = {
            "utc": t,
            "start": t - 1,
            "cpu_ns": 10**9,
            "receipt_ns": wall,
            "utc_elapsed_ns": wall + 123,
            "fallback": False,
            "identity": info.copy(),
            "reads": [
                [stage + 10 + 2 * j, stage + 11 + 2 * j] for j in range(info["frames"])
            ],
            "stamps": {
                "entry": 1,
                "authentication": [2, 1400 * s.MS],
                "build": [2, 300 * s.MS],
                "libraries": [2, 500 * s.MS],
                "prior_start": begin,
                "prior_end": init - 1,
                "fit": init,
                "ready": stage,
                "registered": stage + 5,
                "published": wall - 2234,
            },
        }
        t += wall + 10000
    return {
        "seed": seed,
        "session": 42,
        "index": i,
        "enrolled": t0,
        "order": names,
        "services": activity,
        "settled": t,
        "interrupted": False,
    }


@unittest.skipUnless(os.name == "posix", "POSIX timing protocol")
class Serial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.targets = ingest.targets()
        cls.prior = row(0, s.SEED, cls.targets)

    def folder(self):
        base = clk.ROOT / "build"
        base.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=base, ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def test_balanced_orders(self):
        for first in range(0, s.N, 6):
            self.assertEqual(
                {tuple(s.order(s.SEED, i)) for i in range(first, first + 6)},
                set(itertools.permutations(s.ARMS)),
            )

    def test_delivery_control(self):
        r = self.prior
        s.check_one(r, s.SEED, 0, self.targets)
        for a, v in r["services"].items():
            totals, overlap = s.parts(a, v)
            self.assertEqual(overlap, 0 if a == "wait" else 600 * s.MS)
            self.assertEqual(sum(totals.values()), v["receipt_ns"])

    def test_no_serial_or_content_drift(self):
        for case in (
            "overlap",
            "monotone",
            "utc",
            "order",
            "wait",
            "late_auth",
            "early_read",
            "partial",
            "commitment",
            "fallback",
            "end",
            "seed",
        ):
            with self.subTest(change=case):
                r = copy.deepcopy(self.prior)
                arms = r["services"]
                a, b, _ = r["order"]
                if case == "overlap":
                    arms[a]["receipt_ns"] += 40000
                if case == "monotone":
                    arms[b]["start"] -= 90000
                if case == "utc":
                    arms[b]["utc"] -= 90000
                if case == "order":
                    r["order"].reverse()
                if case == "wait":
                    arms["wait"]["stamps"]["prior_start"] -= 1
                if case == "late_auth":
                    arms["reference"]["stamps"]["authentication"][1] += 2000
                if case == "early_read":
                    arms["overlap"]["reads"][0][0] = 2
                if case == "partial":
                    del arms[a]
                if case == "commitment":
                    arms["overlap"]["identity"]["frames"] -= 1
                if case == "fallback":
                    arms[a]["fallback"] = True
                if case == "end":
                    r["settled"] = r["enrolled"]
                if case == "seed":
                    r["seed"] = s.CONTROL
                with self.assertRaises(ValueError):
                    s.check_one(r, s.SEED, 0, self.targets)

    def test_missing_even_with_partial_receipt(self):
        out = self.folder()
        d = out / "0000"
        d.mkdir()
        c = clk.profile(True)
        r = row(0, s.CONTROL, self.targets)
        r["session"] = 1
        a = r["order"][0]
        clk.old.publish(
            d / "enrolled.json",
            {k: r[k] for k in ("session", "enrolled", "order", "seed", "index")},
        )
        clk.old.publish(d / (a + ".json"), r["services"][a])
        with self.assertRaisesRegex(ValueError, "unclosed"):
            clk.read(out, c)
        data = clk.read(out, c, True)
        self.assertEqual(len(data), 1)
        self.assertTrue(data[0]["interrupted"])
        self.assertIn(a, data[0]["services"])
        for arm in s.ARMS:
            self.assertEqual(s.old.timing(data[0], arm), (0, None))
        self.assertEqual(clk.read(out, c), data)
        clk.old.publish(d / "fault.json", {"broken": True})
        with self.assertRaises(ValueError):
            clk.read(out, c, True)

    def test_crash_or_missing_interior_settlement_cannot_be_retired(self):
        for kind in ("worker", "interior", "invalid"):
            config = clk.profile(True)
            config["control"] = False
            d = self.folder()
            job = d / "0000"
            job.mkdir()
            r = row(0, config["seed"], self.targets)
            clk.old.publish(
                job / "enrolled.json",
                {k: r[k] for k in ("session", "enrolled", "order", "seed", "index")},
            )
            if kind == "worker":
                (job / (r["order"][0] + ".log")).write_text(
                    "Traceback: rejected commitment"
                )
            elif kind == "interior":
                (d / "0001").mkdir()
            else:
                arm = r["order"][0]
                partial = r["services"][arm]
                partial["fallback"] = True
                clk.old.publish(job / (arm + ".json"), partial)
            with self.assertRaises(ValueError):
                clk.read(d, config, True)
            self.assertFalse((job / "settled.json").exists())

    def test_full_budget_and_closure(self):
        data = [row(i, s.SEED, self.targets) for i in range(s.N)]
        with self.assertRaises(ValueError):
            s.report(data[:-1], self.targets)
        report = s.report(data, self.targets)
        self.assertEqual(report["registered"]["critical"], [1145, 1100, 1143, 684])
        self.assertEqual(report["seven"]["critical"], [1146, 1098, 1144, 687])
        for name in ("registered", "seven"):
            stats = report[name]
            self.assertEqual(stats["tests"], 418)
            self.assertEqual(stats["limits_ms"]["overlap"], [2000, 2125])
            self.assertEqual(
                stats["comparisons"]["wait minus overlap"]["strict_lead_ms"], 750
            )
            self.assertIsNone(
                stats["comparisons"]["reference minus overlap"]["strict_lead_ms"]
            )
        for x in data[:10]:
            x.update(interrupted=True)
        trial = s.inference(data, 1)
        self.assertIsNone(trial["limits_ms"]["overlap"][1])
        contrast = trial["comparisons"]["wait minus overlap"]
        self.assertTrue(contrast["majority"])
        self.assertFalse(contrast["paired_target"])

    def test_no_registration_after_authentication_failure(self):
        d = self.folder()
        # The signature worker fails even though the numerical branch can succeed.
        with (
            patch.object(
                clk.stored, "authenticate", side_effect=ValueError("wrong signature")
            ),
            patch.object(clk.packed_check, "build", return_value=None),
            patch.object(clk.app, "setup", return_value=[None]),
            patch.object(clk.app, "calibration", return_value=b"test"),
            patch.object(clk.stored, "HISTORY", clk.digest(b"test")),
            patch.object(clk.c, "fit_plans", return_value=({"range_adapt": {}}, False)),
            patch.object(
                clk.app,
                "targets",
                return_value={"streamed": {"plan_sha256": clk.digest(clk.wire({}))}},
            ),
            patch.object(clk, "validate"),
            patch.object(clk, "allocate") as enroll,
            patch.object(clk.app, "Requested") as requested,
        ):
            with self.assertRaisesRegex(ValueError, "wrong signature"):
                clk.work(d, "overlap", clk.now(), d / "scratch")
            enroll.assert_not_called()
            requested.assert_not_called()
            self.assertFalse((d / "scratch/checked/certificate.json").exists())
