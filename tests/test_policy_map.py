"""Check named policies against an independent transcription of the frozen design."""

import hashlib
import json
import unittest
from pathlib import Path

try:
    import numpy  # noqa: F401
except ImportError as exc:
    raise unittest.SkipTest("model generator needs NumPy") from exc

import check
from qpv.models import day
from qpv.policies import calibrate, policies

ROOT = Path(__file__).resolve().parents[1]
DESIGN = json.loads((ROOT / "data/policy.json").read_bytes())
REF = json.loads((ROOT / "data/reference.json").read_bytes())
REF_HASH = hashlib.sha256(check.canonical(REF)).hexdigest()
REFERENCE = [item for row in REF["diagonal"] for item in row]
# Entries are permille, with the prior amount in millions.
MENUS = {
    "basic": (([800, 900, 1000], 1), ([800, 900, 1000], 1), ([700, 825, 950], 15)),
    "bounded": (([400, 500, 600], 15), ([375, 475, 575], 15), ([450, 550, 650], 15)),
}
# Paper, printed-penalty family, coupling family, local-range family, design day.
ROUTES = {
    "paper_endpoint": ("constant", "endpoint", "paper"),
    "paper_stop": ("constant", "anytime", "paper"),
    "constant_ns_stop": ("constant_ns", "anytime", "paper"),
    "constant_adapt": ("constant", "adaptive", "old"),
    "constant_ns": ("constant_ns", "adaptive", "old"),
    "constant_ns_tuned": ("constant_ns", "adaptive", "coupling"),
    "mean_floor": ("floor", "adaptive", "old"),
    "range_same_menu": ("range", "adaptive", "old"),
    "range_adapt": ("range", "adaptive", "range"),
    "range_fixed": ("range", "anytime", "locked"),
    "range_endpoint": ("range", "endpoint", "locked"),
    "no_recent_cal": ("range", "adaptive", "reference"),
}


def menu_matches(d, steps, candidates):
    # Verify the entire quantization cell, including the half-up tie convention.
    return len(steps) == len(candidates) and all(
        -500 <= (x - 10**10) * w - (f - 10**10) * 1000 < 500
        for w, row in zip(steps, candidates, strict=True)
        for x, f in zip(d, row, strict=True)
    )


class PolicyNames(unittest.TestCase):
    def exercise(self, arm, train):
        recipes = policies(arm, train, DESIGN)
        self.assertEqual(set(recipes), set(ROUTES))
        template = recipes["range_adapt"]
        n, cap = (30000000, 0) if arm == "basic" else (60000000, 480)
        old, coupled, averaged = MENUS[arm]
        locked = []
        for diag in template["candidates"]:
            logs, charge = check.factors(diag, "range")
            locked.append(
                sum(
                    (n * g - cap * charge) * k
                    for g, k in zip(logs, template["prior"], strict=True)
                )
            )
        chosen = locked.index(max(locked))
        paper_menu = recipes["paper_endpoint"]["candidates"]
        # The scale itself is a planning heuristic. Check consistency, not optimality.
        valid = [
            v for v in range(1, 3001) if menu_matches(train.diagonal, [v], paper_menu)
        ]
        self.assertEqual(len(valid), 1)
        if arm == "basic":
            self.assertEqual(valid, [1000])
        for name, (extension, schedule, family) in ROUTES.items():
            p = recipes[name]
            self.assertEqual(
                (p["extension"], p["schedule"], p["arm"]), (extension, schedule, arm)
            )
            self.assertEqual(
                (p["block"], p["expected_slots"], p["slots"], p["attempt"]),
                (250000, n, 1, 1),
            )
            self.assertEqual(
                p["geometry"],
                json.loads((ROOT / "data/demo.plan").read_bytes())["geometry"],
            )
            self.assertEqual(p["evidence"], "simulation")
            scales, size = {
                "paper": (valid, 0),
                "old": old,
                "coupling": coupled,
                "range": averaged,
                "locked": ([averaged[0][chosen]], averaged[1]),
                "reference": averaged,
            }[family]
            if family == "reference":
                d = REFERENCE
                self.assertEqual(p["source"], "Kavuri-v2-reference-only")
                self.assertEqual(p["source_sha256"], REF_HASH)
                probs = []
                for i in range(32):
                    row = REF["estimate"][i % 4]
                    a, b, c = (i >> 2) & 1, (i >> 3) & 1, i >> 4
                    probs.append(
                        (1 - 2e-6) * row[a + 2 * b] / sum(row) / 4
                        if b == c
                        else 2e-6 / 16
                    )
            else:
                d = train.diagonal
                self.assertEqual(p["source_sha256"], train.sha)
                probs = train.probabilities
            self.assertEqual(p["prior"], [round(z * (size * 1000000)) for z in probs])
            self.assertTrue(menu_matches(d, scales, p["candidates"]), name)

    def test_policy_labels_both_arms(self):
        for arm in MENUS:
            tr = next(day(241007, 0, arm, "reference", 32))[0]
            self.assertFalse(tr.fallback)
            self.exercise(arm, tr)

    def test_forced_fallback(self):
        fallback = calibrate([0] * 32)
        self.assertTrue(fallback.fallback)
        for arm in MENUS:
            self.exercise(arm, fallback)
