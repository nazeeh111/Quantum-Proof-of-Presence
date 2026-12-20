"""Check an existing crossing and bound all four cones jointly.

Only the public gate, station and clock bounds enter the refinement. No
selection on outcomes, trial times, offsets or the observed measurement tags.
"""

import argparse
import hashlib
import math
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check

C = F(299792458, 10**9)  # mm per ps
DEMO = "28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def root_ceiling(q):
    """Smallest integer whose square dominates q, including exact ties."""
    require(q >= 0, "negative squared radius")
    h = math.isqrt(math.floor(q))
    return h + int(h * h < q)


def radial(d, a, b, length):
    """Return the maximizing coordinate and squared radius at distance d."""
    d, a, b, length = map(F, (d, a, b, length))
    require(0 < d <= length <= a + b and min(a, b) > 0, "empty section")
    k = min(a, b)
    if length <= 2 * k:
        return "ellipsoid", d / 2, (length**2 - d**2) / 4
    if d**2 <= length * (length - 2 * k):
        return "sphere", 0 if a <= b else d, k**2
    near = (d**2 - length * (length - 2 * k)) / (2 * d)
    return "intersection", near if a <= b else d - near, k**2 - near**2


def support(d, a, b, length, x, h):
    """A tightness certificate using only polynomial inequalities.

    A point at squared transverse distance h must be feasible. For the upper
    bound split space at its axial distance t from the smaller sphere's
    center. This check does not solve for the optimizer.
    """
    d, a, b, length, x, h = map(F, (d, a, b, length, x, h))
    require(0 < d <= length and min(a, b) > 0 and h >= 0, "invalid support")
    u, w = x * x + h, (d - x) ** 2 + h
    residual = length**2 - u - w
    require(
        u <= a**2 and w <= b**2 and residual >= 0 and 4 * u * w <= residual**2,
        "radial witness outside the projection",
    )
    k = min(a, b)
    if k**2 <= h or length**2 - d**2 <= 4 * h:
        return
    t = x if a <= b else d - x
    require(
        0 <= 2 * t <= d
        and k**2 - t**2 <= h
        and (length**2 - d**2) * (length**2 - (d - 2 * t) ** 2) <= 4 * length**2 * h,
        "radial upper bound is unsupported",
    )


@dataclass(frozen=True)
class Gates:
    sa: int
    sb: int
    ra: int
    rb: int

    def interval(self, d, x):
        """The allowed local times at an on-axis point."""
        u, w = abs(x) / C, abs(d - x) / C
        return max(self.sa + u, self.sb + w), min(self.ra - u, self.rb - w)

    def axis_witness(self, d, x):
        lo, hi = self.interval(d, x)
        require(lo <= hi, "axial witness")
        return [str(d), str(x), str(lo)]

    def time_witness(self, d, t):
        x = max(0, d - C * min(t - self.sb, self.rb - t))
        lo, hi = self.interval(d, x)
        require(lo <= t <= hi, "time witness")
        return [str(d), str(x), str(t)]

    def solve(self, d, e):
        a = C * (self.ra - self.sa) / 2
        b = C * (self.rb - self.sb) / 2
        length = C * min(self.rb - self.sa, self.ra - self.sb)
        require(0 < d <= e <= length, "inconsistent separation")
        lo = max(-a, d - b, (d - length) / 2)
        hi = min(a, e + b, (e + length) / 2)
        first = max(self.sa, self.sb, (self.sa + self.sb + d / C) / 2)
        last = min(self.ra, self.rb, (self.ra + self.rb - d / C) / 2)
        case, x, h = radial(d, a, b, length)
        support(d, a, b, length, x, h)
        witness = {
            "axis_lower": self.axis_witness(d, lo),
            "axis_upper": self.axis_witness(e, hi),
            "local_earliest": self.time_witness(d, first),
            "local_latest": self.time_witness(d, last),
            "radial": {
                "binding": case,
                "distance_mm": str(d),
                "axial_mm": str(x),
                "radius_squared_mm2": str(h),
            },
        }
        return [math.floor(lo), math.ceil(hi)], root_ceiling(h), first, last, witness


def refine(g, count):
    """Apply to geometry validated for the entire registered horizon."""
    old = check.enclosure(g, count)
    require(type(count) is int and count > 0, "slot count")
    d, e = map(F, g["d_mm"])
    axis, radius, first, last, witness = Gates(*g["gates_ps"][:4]).solve(d, e)
    t, z = g["t0_ps"], g["offset_ps"]
    elapsed = (count - 1) * g["period_ps"]
    rate = F(g["drift_ppb"], 10**9)
    require(0 <= rate < 1, "nonmonotone clock")
    # The minimum is attained at slot 0. Round only after combining terms.
    window = [
        math.floor(t - z + first),
        math.ceil(t + z + elapsed * (1 + rate) + last),
    ]
    require(
        old["axial_mm"] == axis
        and 0 <= radius <= old["radius_mm"]
        and old["window_ps"][0] <= window[0] <= window[1] <= old["window_ps"][1],
        "outside original enclosure",
    )
    return {
        "axis_mm": axis,
        "radius_mm": radius,
        "window_ps": window,
        "epoch": g["epoch"],
        "witnesses": witness,
    }


def inspect(plan, trace, certificate, pin, raw=None, arrays=False):
    require(pin is not None, "a registered plan digest is required")
    decision = check.check(plan, trace, certificate, raw, pin, arrays)
    require(decision["status"] == "CROSSING", "no crossing")
    p = decision["plan"]
    count = decision["consumed"]
    prefix = decision["enclosure"]
    full = check.enclosure(p["geometry"], decision["nominal_n"])
    pad = full["epoch_slack_ps"] - prefix["epoch_slack_ps"]
    start, end = prefix["window_ps"]
    require(
        pad >= 0
        and full["window_ps"][0] <= start - pad <= end + pad <= full["window_ps"][1],
        "horizon envelope",
    )
    return {
        "format": "bell-xor/2-projection-v1",
        "scope": "conditional cone enclosure only",
        "clock_premise": "absolute slot-origin error at most offset plus nominal elapsed time times fractional drift at each slot",
        "physical_facts_verified": False,
        "evidence": p["evidence"],
        "plan_sha256": decision["plan_sha256"],
        "certificate_sha256": hashlib.sha256(check.canonical(decision)).hexdigest(),
        "chain_sha256": decision["chain_sha256"],
        "slot_count": count,
        "registered": prefix,
        "horizon_only": {
            "scope": "geometry sensitivity only, no replacement authorization",
            "uniform_slack_ps": full["epoch_slack_ps"],
            "nominal_count": decision["nominal_n"],
            "prefix_window_ps": [start - pad, end + pad],
        },
        "joint": refine(p["geometry"], count),
    }


def demonstration():
    """Only extract data. Never import the copy of the checker in the zip."""
    files = ("plan.json", "trace.jsonl", "certificate.json")
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", prefix="region-", ignore_cleanup_errors=True
    ) as tmp:
        with zipfile.ZipFile(ROOT / "output/checked-example.zip") as z:
            for name in files:
                with z.open(name) as src:
                    b = src.read(65537)
                require(len(b) < 65537, "oversize example")
                (Path(tmp) / name).write_bytes(b)
        return inspect(*(Path(tmp) / name for name in files), DEMO)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--demo", action="store_true", help="use the two-party fixture")
    parser.add_argument("--pin", help="registered plan SHA-256")
    parser.add_argument("--raw", help="original bytes for packed or tagged input")
    parser.add_argument("--arrays", action="store_true", help="use NumPy for tags")
    parser.add_argument("--check", type=Path, help="compare an existing projection")
    parser.add_argument(
        "files", nargs="*", metavar="FILE", help="plan trace certificate"
    )
    args = parser.parse_args()
    if args.demo:
        if args.files or args.pin is not None or args.raw is not None or args.arrays:
            parser.error("the demo has a fixed input and plan pin")
    elif len(args.files) != 3 or not args.pin:
        parser.error("supply plan trace certificate --pin DIGEST, or use --demo")
    try:
        result = (
            demonstration()
            if args.demo
            else inspect(*args.files, args.pin, args.raw, args.arrays)
        )
        body = check.canonical(result)
        if args.check is not None:
            with args.check.open("rb") as f:
                require(f.read(len(body) + 1) == body, "different projection")
        sys.stdout.buffer.write(body)
    except (
        OSError,
        ValueError,
        TypeError,
        OverflowError,
        KeyError,
        RecursionError,
        zipfile.BadZipFile,
    ) as exc:
        raise SystemExit(f"REJECTED {exc}") from exc


if __name__ == "__main__":
    main()
