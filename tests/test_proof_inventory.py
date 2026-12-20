"""Receipt and cross-language table checks. No Lean runtime is required here."""

import copy
import importlib.util
import json
import re
import unittest
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


def script():
    spec = importlib.util.spec_from_file_location(
        "formal_checker", Path(__file__).resolve().parents[1] / "formal/check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProofInventory(unittest.TestCase):
    @patch("builtins.print")
    def test_explicit_module_and_verified_checkpoint(self, _):
        c = script()
        self.assertRaises(ValueError, c.replay, "Other")
        with TemporaryDirectory() as d:
            c.ROOT = Path(d)
            build = c.ROOT / ".lake/build/lib/lean"
            build.mkdir(parents=True)
            inputs = {"replay": ["BellStop", "Audit"]}
            for key in inputs["replay"]:
                (build / (key + ".olean")).write_bytes(b"local proof object")
            side = build / "BellStop.olean.private"
            side.write_bytes(b"private declarations")
            with patch.object(
                c, "replay", side_effect=(None, RuntimeError("interrupt"))
            ):
                self.assertRaises(
                    RuntimeError, c.replay_all, inputs, "compiler", "test"
                )
            with patch.object(c, "replay") as run:
                self.assertEqual(c.replay_all(inputs, "compiler", "test"), 1)
                run.assert_called_once_with("Audit")
                run.reset_mock()
                self.assertEqual(c.replay_all(inputs, "compiler"), 0)
                self.assertEqual(run.call_count, 2)
                for changed, version in (
                    (dict(inputs, extra=True), "compiler"),
                    (inputs, "other"),
                ):
                    self.assertRaises(
                        ValueError, c.replay_all, changed, version, "test"
                    )
                self.assertRaises(
                    ValueError, c.replay_all, inputs, "compiler", "../test"
                )
                side.write_bytes(b"changed")
                self.assertRaises(ValueError, c.replay_all, inputs, "compiler", "test")
                side.write_bytes(b"private declarations")
                (c.ROOT / ".lake/replay-test/BellStop.ok").write_bytes(b"partial")
                self.assertRaises(ValueError, c.replay_all, inputs, "compiler", "test")

    @patch("builtins.print")
    def test_success_marker_and_process_result_required(self, _):
        c = script()
        for status, message in [
            (0, b""),
            (0, b"replayed Cone"),
            (1, b"replayed BellBox"),
        ]:
            with patch.object(
                c.subprocess,
                "run",
                return_value=c.subprocess.CompletedProcess([], status, message),
            ):
                self.assertRaises(ValueError, c.replay, "BellBox")
        with patch.object(
            c.subprocess,
            "run",
            return_value=c.subprocess.CompletedProcess([], 0, b"replayed BellBox\n"),
        ) as check:
            c.replay("BellBox")
            body = check.call_args.kwargs["input"].decode()
            self.assertIn("replayFromImports `BellBox", body)
            self.assertIn(".lake/build/lib/lean/BellBox.olean", body)

    def test_table_and_receipt(self):
        c = script()
        c.match_table()
        inputs = c.manifest()
        saved = json.loads(c.RECEIPT.read_bytes())
        c.inventory(inputs, saved)
        self.assertEqual(set(inputs["replay"]), {f.stem for f in c.ROOT.glob("*.lean")})
        for k in inputs:
            changed = copy.deepcopy(saved)
            changed[k] = None
            with self.assertRaises(ValueError):
                c.inventory(inputs, changed)
        changed = copy.deepcopy(saved)
        changed["axioms"]["Audit.deployed"] = ["sorryAx"]
        with self.assertRaises(ValueError):
            c.inventory(inputs, changed)

    def test_survey_grid_and_concrete_lean_witness(self):
        from scripts import region as r

        root = script().ROOT
        clock = (root / "Clock.lean").read_text()
        fixed = (root / "FixedRegion.lean").read_text()
        self.assertIn("def v : ℝ := 299792458 / 10^9", clock)
        square = re.search(r"def radius2 : ℝ :=\s*(\d+) /\s*(\d+)", fixed)
        near = re.search(r"def fromB : ℝ := (\d+) / (\d+)", fixed)
        self.assertIsNotNone(square)
        self.assertIsNotNone(near)
        for name in script().PLANS:
            plan = json.loads((root.parent / "math" / (name + ".plan")).read_bytes())
            geom = plan["geometry"]
            a, b, c, d, t, u = geom["gates_ps"]
            lo, hi = geom["d_mm"]
            count = plan["expected_slots"]
            p = geom["period_ps"]
            e = geom["offset_ps"]
            drift = geom["drift_ppb"]
            epoch = geom["t0_ps"]
            for fragment in (
                f"def gates : Gates := ⟨{a}, {b}, {c}, {d}⟩",
                f"abbrev Point := Ray {lo} {hi} gates.A gates.B gates.L",
                f"⟨{epoch}, {e}, {drift} / 10^9, ({count} - 1) * {p},",
                f"(beginning : {t} ≤ time) (ending : time ≤ {u})",
                f"(survey : {geom['aprime_min_mm']} ≤ dist)",
                f"(ticks : {p} * (1 - grid.drift) ≤ next - start)",
                f"start + {max(c, d, u)} < next",
            ):
                self.assertIn(fragment, fixed)
            bound = r.refine(geom, count)
            point = bound["witnesses"]["radial"]
            self.assertEqual(
                F(*map(int, square.groups())), F(point["radius_squared_mm2"])
            )
            self.assertEqual(F(*map(int, near.groups())), F(lo) - F(point["axial_mm"]))
            l, h = bound["axis_mm"]
            x, y = bound["window_ps"]
            radius = bound["radius_mm"]
            self.assertIn(f"{l} ≤ p.x ∧ p.x ≤ {h}", fixed)
            self.assertIn(f"{x} ≤ origin + τ ∧ origin + τ ≤ {y}", fixed)
            self.assertIn(f"{radius - 1}^2 < radius2 ∧ radius2 ≤ {radius}^2", fixed)
            # A per-slot absolute error envelope is weaker than the separate
            # adjacent-step bound in the station profile. Even the worst
            # allowed endpoint difference still clears this fixture's gates.
            dt = F(p * drift, 10**9)
            weak = p - 2 * e - (2 * count - 3) * dt
            self.assertEqual(weak, F("3518000.012"))
            self.assertGreater(weak, max(c, d, u))
            self.assertLess(weak, p - dt)

    def test_reject_missing_duplicate_and_unapproved_dependencies(self):
        c = script()
        names = sorted(c.REQUIRED)
        lines = [
            f"'{key}' depends on axioms: [propext, Classical.choice,\n Quot.sound]"
            for key in names
        ]
        lines[0] = f"'{names[0]}' does not depend on any axioms"
        reports = c.validate("\n".join(lines))
        self.assertEqual(reports[names[0]], [])
        self.assertEqual(reports[names[1]], sorted(c.FOUNDATIONS))
        for changed in (
            [],
            lines[1:],
            lines + [lines[0]],
            lines + ["'Unexpected' does not depend on any axioms"],
            *(
                [lines[0], lines[1].replace("Quot.sound", key), *lines[2:]]
                for key in (
                    "sorryAx",
                    "Native.ofReduceBool",
                    "Assume.instrument",
                    "Quot.sound.fake",
                )
            ),
        ):
            with self.assertRaises(ValueError):
                c.validate("\n".join(changed))


if __name__ == "__main__":
    unittest.main()
