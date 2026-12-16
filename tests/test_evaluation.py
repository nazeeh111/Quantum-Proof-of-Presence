"""Small, artificial checks of the final pipeline before unsealing any research record."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

try:
    import numpy as np
except ImportError as e:
    raise unittest.SkipTest("scientific checks require numpy") from e

from qpv import study
from qpv.archive import surrogate
from qpv.design import RATE, ROOT, law
from qpv.policies import calibrate, policies


class Comparability(unittest.TestCase):
    def test_claim_budget_geometry(self):
        design = json.loads((ROOT / "data/policy.json").read_text())
        tr = calibrate(np.rint(np.array(law()) * 15_000_000))
        for arm in ("basic", "bounded"):
            settings = policies(arm, tr, design)
            self.assertEqual(set(settings), set(study.METHODS) - {"minute_looks"})
            for (
                key
            ) in "geometry job assumptions arm slots attempt expected_slots".split():
                self.assertEqual(len({str(p[key]) for p in settings.values()}), 1)
            for k in ("constant_adapt", "constant_ns", "mean_floor", "range_same_menu"):
                self.assertEqual(
                    settings[k]["candidates"], settings["constant_adapt"]["candidates"]
                )
            h = 120 if arm == "basic" else 240
            host = json.loads((ROOT / "results/host.json").read_text())["p50"]
            for name in study.METHODS:
                for case in (
                    "warm",
                    "cold",
                    "shared32",
                    "pipeline",
                    "slow_link",
                    "long_start",
                    "matched_cpu",
                ):
                    t = study.times(host, arm, name, h, 600, case)
                    self.assertTrue(np.all(np.diff(t) > 0))
                    self.assertGreater(t[-1], h)

    def test_summary_dry_run(self):
        with TemporaryDirectory() as td:
            folder = Path(td)
            arm = "basic"
            trace = {
                "cal_s": np.array([[600, 660], [600, 600]]),
                "outages": np.zeros((2, 2), int),
                "fallback": np.zeros((2, 2), int),
            }
            for k in study.METHODS:
                trace[k] = np.array([[12, 75], [61, 119]])
                trace[k + "_changes"] = np.zeros((2, 2), int)
            trace["paper_endpoint"][:] = 120
            trace["paper_endpoint"][1, 0] = 0
            with (
                mock.patch.multiple(study, SEED=160919, DAYS=2, GROUPS=2, REPS=100),
                mock.patch.object(study, "load", return_value=[(arm, "dry", trace)]),
            ):
                study.summarize(None, ROOT / "results/host.json", folder)
            d = json.loads((folder / "simulation.json").read_text())["basic_dry"]
            self.assertIsNone(d["methods"]["paper_endpoint"]["time"]["cold"]["q"])
            self.assertEqual(d["methods"]["range_adapt"]["target_s"], 119)
            self.assertGreater(
                d["paired_vs"]["paper_endpoint"]["warm"]["range_only"], 0
            )
            self.assertTrue((folder / "elapsed.csv.gz").is_file())

    def test_surrogate_dry_run(self):
        with TemporaryDirectory() as tmp:
            design = json.loads((ROOT / "data/policy.json").read_text())
            q = (
                np.random.default_rng(1201)
                .multinomial(RATE, law(d=0), size=300)
                .tolist()
            )
            pulses = [
                {
                    "round": 28293 + i,
                    "available": 15_000_000,
                    "seconds": q[60 * i : 60 * (i + 1)],
                }
                for i in range(5)
            ]
            out = surrogate(pulses, design, Path(tmp))
            self.assertEqual(len(out["groups"]), 3)
            for item in out["groups"]:
                self.assertEqual(item["calibration_rounds"], [28293])
                for record in item["methods"].values():
                    self.assertIn(record["status"], ["CROSSING", "TIMEOUT"])
