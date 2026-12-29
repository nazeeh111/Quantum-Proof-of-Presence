"""Mutation tests exercise the mathematics before the separate release pin."""

import copy
import json
import runpy
import unittest
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "scripts" / "memory_independent.py"))
RAW = (ROOT / "results" / "memory-math.json").read_bytes()
RECEIPT = json.loads(RAW)


class IndependentMemoryTest(unittest.TestCase):
    def reject(self, path, value, reason):
        changed = copy.deepcopy(RECEIPT)
        field = changed
        for key in path[:-1]:
            field = field[key]
        field[path[-1]] = value
        with self.assertRaisesRegex(ValueError, reason):
            if path[0] in ("converse", "lag"):
                CHECK["check_" + path[0]](changed[path[0]])
            elif path[0] in ("factors", "endpoint"):
                row = (
                    changed["endpoint"][path[1]]
                    if path[0] == "endpoint"
                    else next(r for r in changed["endpoint"] if r["method"] == path[1])
                )
                CHECK["check_endpoint"](
                    row, changed["factors"][row["method"]], changed["threshold_ticks"]
                )
            else:
                CHECK["verify"](changed)

    def test_published_receipt(self):
        self.assertEqual(CHECK["check_release"](RAW), 986062592)

    def test_marginals_and_locality(self):
        q = list(map(F, RECEIPT["converse"]["q"]))
        for other, reason in (
            (1, "setting mass"),
            (4, "A marginal"),
            (8, "pair marginal"),
        ):
            with self.subTest(reason=reason):
                changed = q.copy()
                changed[0] += F(1, 10**10)
                changed[other] -= F(1, 10**10)
                self.reject(("converse", "q"), list(map(str, changed)), reason)
        honest = CHECK["law"](F(1173, 2048), F(0))
        self.reject(("converse", "q"), list(map(str, honest)), "comparison CHSH")
        self.reject(("converse", "tilt"), "1/400", "projection residual")

    def test_information_inequalities(self):
        for name, delta, reason in (
            ("kl_upper_1e15", -2, "divergence bound"),
            ("chi2_upper_1e15", -2, "divergence bound"),
            ("event_kl_lower_1e9", 1, "event KL"),
            ("early_any_hit_upper_ppb", -1, "early crossing"),
        ):
            with self.subTest(name=name):
                self.reject(
                    ("converse", name), RECEIPT["converse"][name] + delta, reason
                )

    def test_score_calibration(self):
        factors = RECEIPT["factors"]
        self.reject(
            ("factors", "average", 8), factors["average"][8] + 1, "exchange symmetry"
        )
        self.reject(
            ("factors", "directed", 0), factors["directed"][0] - 1, "score interaction"
        )
        self.reject(("factors", "plain", 31), 0, "positive score table")

    def test_moment_and_contraction(self):
        row = RECEIPT["endpoint"][1]
        self.reject(("endpoint", 1, "initial"), row["initial"][::-1], "initial law")
        self.reject(
            ("endpoint", 1, "matrix_1e18_up", 2, 1),
            row["matrix_1e18_up"][2][1] - 10,
            "moment majorant",
        )
        self.reject(
            ("endpoint", 1, "contraction_1e18_up"),
            row["contraction_1e18_up"] - 10,
            "vector inequality",
        )
        self.reject(
            ("endpoint", 1, "slots_including_pilot"), 637499, "endpoint schedule"
        )
        for i, method in enumerate(("plain", "directed", "average")):
            with self.subTest(method=method):
                self.reject(("endpoint", i, "miss_upper_ppb"), 1, "endpoint " + method)

    def test_selection_risk_and_pair(self):
        self.reject(("pilot_miss_upper_ppb", 1), 382859, "pilot error")
        self.reject(
            ("threshold_ticks",), RECEIPT["threshold_ticks"] - 64, "risk threshold"
        )
        self.reject(("pair_success_lower_ppb",), 986062593, "joint guarantee")
        self.reject(("minimum_paired_lead_slots",), 11362501, "paired lead")
        self.reject(("lag", "threshold"), "1/3", "lag threshold")
        self.reject(
            ("lag", "posteriors", "81/256", "extension"), None, "posterior membership"
        )

    def test_parser_and_opaque_metadata(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            CHECK["check_release"](b'{"format":"old","format":"new"}')
        changed = copy.deepcopy(RECEIPT)
        changed["converse"]["local_extension_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "release metadata"):
            CHECK["check_release"](json.dumps(changed))


if __name__ == "__main__":
    unittest.main()
