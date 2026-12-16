"""Cross-check the supplementary controls independently of their point summaries."""

import copy
import csv
import json
import math
import unittest
from pathlib import Path

from scripts import check_paced, validation

ROOT = Path(__file__).resolve().parents[1]


class Replication(unittest.TestCase):
    def test_cost_map(self):
        try:
            from qpv.study import times
        except ImportError:
            self.skipTest("NumPy not installed")
        host = json.loads((ROOT / "results/host.json").read_text())["p50"]
        for arm, n in (("basic", 120), ("bounded", 240)):
            for policy in validation.METHODS:
                grid = times(host, arm, policy, n, 600, "warm")
                for slot in range(1, n + 1):
                    t = validation.ready(host, arm, policy, slot)
                    self.assertEqual(round(float(grid[slot]), 6), t)
                    self.assertGreater(t, grid[slot - 1])

    def test_records(self):
        path = ROOT / "results/validation.csv"
        summary = json.loads((ROOT / "results/validation.json").read_text())
        self.assertEqual(json.loads(json.dumps(validation.summary(path))), summary)
        with path.open() as f:
            rows = list(csv.DictReader(f))
        for arm, horizon in (("basic", 120), ("bounded", 240)):
            group = [r for r in rows if r["arm"] == arm]
            self.assertEqual(len(group), 2048)
            for r in group:
                self.assertLessEqual(
                    int(r["paper_stop"]) or math.inf,
                    int(r["paper_endpoint"]) or math.inf,
                )
            for policy, d in summary[arm]["methods"].items():
                counts = [int(r[policy]) for r in group]
                self.assertEqual(counts.count(0), d["timeouts"])
                hist = [0] * (horizon + 1)
                for n in counts:
                    if n:
                        hist[n] += 1
                cdf = []
                for n, freq in enumerate(hist):
                    cdf.extend([n] * freq)
                cdf.extend([None] * counts.count(0))
                self.assertEqual(
                    [cdf[k - 1] for k in [1981, 2002, 2020]], d["acquisition"]
                )

    def test_smoke(self):
        data = json.loads((ROOT / "results/clock.json").read_text())
        data.update(smoke=True, period_ns=10_000_000, transit_ns=0)
        data["runs"] = data["runs"][:4]
        for r in data["runs"]:
            r.update(
                blocks=3,
                status="TIMEOUT",
                release_lags_ns=[1] * 3,
                returned_for_next_ns=[11_000_000, 21_000_000],
                ready_to_checked_ns=30_000_000 + r["due_to_checked_ns"],
            )
            data["median_wall_seconds"][r["method"]] = r["wall_ns"] / 1e9
        check_paced.inspect(data)
        data["runs"][0]["status"] = "CROSSING"
        self.assertRaisesRegex(ValueError, "status", check_paced.inspect, data)

    def test_clock(self):
        data = json.loads((ROOT / "results/clock.json").read_text())
        out = check_paced.inspect(data)
        self.assertFalse(data["smoke"])
        self.assertEqual(len(data["runs"]), 16)
        self.assertEqual(set(out), set(validation.METHODS) - {"range_fixed"})
        for what in ("time", "status", "digest", "order"):
            bad = copy.deepcopy(data)
            r = bad["runs"][0]
            if what == "time":
                r["release_lags_ns"][1] = -1
            elif what == "status":
                r["status"] = "UNKNOWN"
            elif what == "digest":
                r["certificate_sha256"] = "0" * 64
            else:
                bad["runs"].reverse()
            self.assertRaises(ValueError, check_paced.inspect, bad)
