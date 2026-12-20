"""Checks on physical envelopes do not authenticate the external bounds."""

import copy
import io
import itertools
import json
import math
import subprocess
import sys
import tempfile
import unittest
import zipfile
from fractions import Fraction as F
from pathlib import Path

import check
from scripts import region as reg

ROOT = Path(__file__).resolve().parents[1]


class Projection(unittest.TestCase):
    def test_exact_example(self):
        got = reg.demonstration()
        self.assertEqual(got["evidence"], "two-party-surrogate")
        self.assertFalse(got["physical_facts_verified"])
        self.assertEqual(got["slot_count"], 5_750_000)
        self.assertEqual(got["registered"]["radius_mm"], 96761)
        self.assertEqual(got["registered"]["epoch_slack_ps"], 24000)
        horizon = got["horizon_only"]
        self.assertEqual(horizon["uniform_slack_ps"], 241000)
        self.assertEqual(horizon["prefix_window_ps"], [1441290, 22999998192760])
        # A monotone increase from zero to the full horizon-wide error by
        # the last consumed sync respects the offset at sync zero and the
        # minimum spacing, but does not respect the per-slot drift limit.
        t = F(got["joint"]["witnesses"]["local_latest"][-1])
        final = (got["slot_count"] - 1) * 4000000 + 241000 + t
        self.assertGreater(final, got["registered"]["window_ps"][1])
        self.assertGreater(final, got["joint"]["window_ps"][1])
        self.assertLessEqual(final, horizon["prefix_window_ps"][1])
        self.assertEqual(got["joint"]["radius_mm"], 94721)
        self.assertEqual(got["joint"]["axis_mm"], [76951, 157736])
        self.assertEqual(got["joint"]["window_ps"], [1681290, 22999997975760])
        r = got["joint"]["witnesses"]["radial"]
        h = F(r["radius_squared_mm2"])
        self.assertLess(94720**2, h)
        self.assertLess(h, 94721**2)
        self.assertEqual(
            check.canonical(got), (ROOT / "results/region.json").read_bytes()
        )

    def test_ellipsoid_sphere_and_corner(self):
        for d, a, b, length, name, x, height in (
            (6, 5, 5, 10, "ellipsoid", 3, 16),
            (6, 7, 8, 10, "ellipsoid", 3, 16),
            (6, 7, 8, 6, "ellipsoid", 3, 0),
            (3, 4, 5, 9, "sphere", 0, 16),
            (3, 8, 4, 10, "sphere", 3, 16),
            (6, 4, 6, 10, "intersection", F(4, 3), F(128, 9)),
        ):
            self.assertEqual(reg.radial(d, a, b, length), (name, x, height))
            reg.support(d, a, b, length, x, height)
            with self.assertRaises(ValueError):
                reg.support(d, a, b, length, x, height + F(1, 10**9))
            with self.assertRaises(ValueError):
                reg.support(d, a, b, length, x, height - F(1, 10**9))
        with self.assertRaises(ValueError):
            reg.radial(7, 8, 8, 6)

    def test_unattained_and_unsupported(self):
        # x = 3 is feasible at zero height but cannot give an upper bound.
        with self.assertRaisesRegex(ValueError, "unsupported"):
            reg.support(6, 4, 6, 10, 3, 0)
        # The spheres alone would allow (x,h)=(3,16), the path would not.
        with self.assertRaisesRegex(ValueError, "outside"):
            reg.support(6, 5, 5, 9, 3, 16)
        # Squaring the path condition without checking the residual would
        # admit a negative right hand side.
        with self.assertRaisesRegex(ValueError, "outside"):
            reg.support(4, 10, 10, 4, 6, 0)

    def test_exhaustive_small_supports(self):
        # Independently maximize over a mesh on the axis. At every x the
        # height is the minimum of three concave quadratics. The exact
        # rational answer must dominate the mesh and be feasible for D=d.
        modes = set()
        for a, b in itertools.product(range(1, 6), repeat=2):
            for length in range(1, a + b + 1):
                for d in range(1, length + 1):
                    kind, x, h = reg.radial(d, a, b, length)
                    modes.add(kind)
                    reg.support(d, a, b, length, x, h)
                    self.assertEqual(reg.radial(d, b, a, length), (kind, d - x, h))
                    for D in {d, (d + length) / 2, length}:
                        for j in range(4 * (d - b), 4 * a + 1):
                            z = F(j, 4)
                            q = F(D)
                            cap = min(
                                a * a - z * z,
                                b * b - (q - z) ** 2,
                                (1 - (2 * z - q) ** 2 / length**2)
                                * (length**2 - q * q)
                                / 4,
                            )
                            if q == length and not (0 <= z <= q):
                                continue
                            self.assertLessEqual(cap, h)
        self.assertEqual(modes, {"ellipsoid", "sphere", "intersection"})

    def test_clock_and_axis_extrema(self):
        # Independent interval intersection. At the claimed first or last
        # local instant a point on the axis is reachable from both ends.
        for sa, sb, ra, rb in itertools.product(
            range(4), range(4), range(4, 8), range(4, 8)
        ):
            v = reg.C
            L = min(ra - sb, rb - sa) * v
            d, e = L / 2, L
            gates = reg.Gates(sa, sb, ra, rb)
            axis, _, earliest, latest, w = gates.solve(d, e)
            for name in ("axis_lower", "axis_upper", "local_earliest", "local_latest"):
                D, x, t = map(F, w[name])
                self.assertTrue(d <= D <= e)
                self.assertTrue(axis[0] <= x <= axis[1])
                self.assertLessEqual(abs(x), min(t - sa, ra - t) * v)
                self.assertLessEqual(abs(D - x), min(t - sb, rb - t) * v)
            for t in (earliest - F(1, 10000), latest + F(1, 10000)):
                caps = (min(t - sa, ra - t) * v, min(t - sb, rb - t) * v)
                self.assertTrue(min(caps) < 0 or sum(caps) < d)

    def test_integer_rounding(self):
        for k in (0, 1, 10**14):
            self.assertEqual(reg.root_ceiling(F(k**2)), k)
            self.assertEqual(reg.root_ceiling(F(k**2) + F(1, 10**22)), k + 1)
        geom = json.loads((ROOT / "math/deadline-20ms.plan").read_bytes())["geometry"]
        t = reg.refine(geom, 60_000_000)
        self.assertEqual(t["window_ps"], [1681290, 239999998192760])
        shifted = copy.deepcopy(geom)
        shifted.update(t0_ps=-(10**15), window_ps=[-(10**16), 10**16], drift_ppb=3)
        for k in (1, 2, 3, 250, 251, 300, 60000000):
            got = reg.refine(shifted, k)
            first = F(got["witnesses"]["local_earliest"][-1])
            last = F(got["witnesses"]["local_latest"][-1])
            t0 = shifted["t0_ps"]
            span = (k - 1) * 4_000_000
            self.assertEqual(
                got["window_ps"],
                [
                    t0 - 1000 + math.floor(first),
                    t0 + 1000 + span + math.ceil(F(span * 3, 10**9) + last),
                ],
            )
        with self.assertRaises(ValueError):
            reg.refine(geom, 0)

    def test_timeout_pin_and_certificate(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with zipfile.ZipFile(
                io.BytesIO((ROOT / "output/checked-example.zip").read_bytes())
            ) as z:
                files = [
                    Path(tmp) / f
                    for f in ("plan.json", "trace.jsonl", "certificate.json")
                ]
                for p in files:
                    p.write_bytes(z.read(p.name))
            with self.assertRaisesRegex(ValueError, "unexpected plan digest"):
                reg.inspect(*files, "0" * 64)
            with self.assertRaisesRegex(ValueError, "registered plan digest"):
                reg.inspect(*files, None)
            altered = json.loads(files[2].read_bytes())
            altered["enclosure"]["radius_mm"] -= 1
            files[2].write_bytes(check.canonical(altered))
            with self.assertRaisesRegex(ValueError, "certificate mismatch"):
                reg.inspect(*files, reg.DEMO)
            # Produce a valid timeout with a real plan and all-zero inputs.
            import hashlib

            from qpv.core import parse, verify, wire

            original = files[0].read_bytes()
            plan = parse(original)
            plan.update(expected_slots=1, block=1, evidence="simulation")
            files[0].write_bytes(wire(plan))
            with files[1].open("wb") as out:
                cert = verify(plan, iter([([1] + [0] * 31, None)]), out)
            self.assertEqual(cert["status"], "TIMEOUT")
            files[2].write_bytes(wire(cert))
            with self.assertRaisesRegex(ValueError, "no crossing"):
                reg.inspect(*files, hashlib.sha256(wire(plan)).hexdigest())

    def test_cli(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            cmd = [
                sys.executable,
                "-I",
                str(ROOT / "scripts/region.py"),
                "--demo",
                "--check",
            ]
            path = ROOT / "results/region.json"
            p = subprocess.run([*cmd, path], capture_output=True, cwd=tmp, check=True)
            self.assertEqual(p.stdout, path.read_bytes())
            bad = Path(tmp) / "edited.json"
            bad.write_bytes(p.stdout.replace(b"94721", b"94720"))
            p = subprocess.run([*cmd, bad], capture_output=True, cwd=tmp, check=False)
            self.assertTrue(p.returncode)
            self.assertIn(b"different projection", p.stderr)
            self.assertEqual(p.stdout, b"")


if __name__ == "__main__":
    unittest.main()
