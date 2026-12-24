"""Optimistic serialization screen for vector replies, in picoseconds and mm.

This geometry projection is conditional on the stated link model. A
nonnegative margin does not certify an instrument or operational timing.
"""

import argparse
import json
import sys
from fractions import Fraction as Q
from math import ceil, isqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import geometry, require
from qpv.design import GATES

# Speed in mm per picosecond.
LIGHT = Q(299792458, 10**9)


def ceiling_time(squared, v):
    require(squared >= 0 and v > 0, "travel time")
    a = squared * v.denominator**2
    b = v.numerator**2
    d = isqrt(a // b)
    return d + (d * d * b < a)


def link(
    g,
    width,
    mbps,
    proc_ps=0,
    guard_ps=0,
    speed_ppm=10**6,
    x_mm=118000,
    axial_error_mm=0,
    radius_mm=0,
):
    """One fixed axial installation with simultaneous outward channels.

    Use a preannounced local wait measured from receipt of the later
    challenge. Apply launch and deadline guards once each. x can vary by
    axial_error_mm, and transverse displacement can be up to radius_mm.
    """
    require(
        all(
            type(t) is int and 0 <= t <= 10**12
            for t in (
                width,
                mbps,
                proc_ps,
                guard_ps,
                speed_ppm,
                x_mm,
                axial_error_mm,
                radius_mm,
            )
        )
        and width >= 2
        and mbps > 0
        and 0 < speed_ppm <= 10**6,
        "nonphysical option",
    )
    geometry({"geometry": g}, 4000)
    a, b, A, B, _, _ = g["gates_ps"]
    low, high = g["d_mm"]
    left, right = x_mm - axial_error_mm, x_mm + axial_error_mm
    require(0 <= left <= right <= low, "installation must lie between the stations")
    v = LIGHT * Q(speed_ppm, 10**6)

    # Optimistic necessary bound at even the best possible placement.
    def maximum(d):
        return min(A - b, B - a) - Q(d) / v

    def min_rate(d):
        room = maximum(d) - proc_ps - 2 * guard_ps
        return None if room <= 0 else ceil((width - 1) * 10**6 / room)

    span = ceil(Q((width - 1) * 10**6, mbps))
    overhead = 2 * guard_ps + proc_ps + span
    margins = []
    for x in sorted({left, right}):
        r = ceiling_time(x * x + radius_mm**2, v)
        s = ceiling_time((high - x) ** 2 + radius_mm**2, v)
        avail = min(A - r, B - s) - max(a + r, b + s)
        margins.append(
            {"x_mm": x, "outward_legs_ps": [r, s], "margin_ps_down": avail - overhead}
        )
    # Each relevant sum of distances is convex in x, increasing in
    # transverse radius and nondecreasing in the baseline on this interval.
    bottom = min(z["margin_ps_down"] for z in margins)
    return {
        "width": width,
        "payload_mbps": mbps,
        "speed_ppm_of_c": speed_ppm,
        "turnaround_ps": proc_ps,
        "guard_each_ps": guard_ps,
        "span_ps_up": span,
        "installation_mm": [left, right, radius_mm],
        "optimistic_available_ps_down": [maximum(d) // 1 for d in (low, high)],
        "required_rate_mbps_up": [min_rate(d) for d in (low, high)],
        "worst_baseline_corners": margins,
        "minimum_remaining_ps_down": bottom,
        "status": "fits specified projection"
        if bottom >= 0
        else (
            "insufficient even at best baseline"
            if maximum(low) < 2 * guard_ps + proc_ps + Q((width - 1) * 10**6, mbps)
            else "no conservative margin for this installation"
        ),
        "physical": "unverified",
    }


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument(
        "--plan",
        type=Path,
        help="use the geometry and coordinate count of a registered vector plan",
    )
    a.add_argument("--width", type=int, default=512)
    a.add_argument(
        "--mbps", type=int, default=2500, help="net data rate per reply channel"
    )
    a.add_argument("--turnaround-ps", type=int, default=25000)
    a.add_argument("--guard-ps", type=int, default=2000)
    a.add_argument("--speed-ppm", type=int, default=1000000)
    a.add_argument("--x-mm", type=int, default=118000)
    a.add_argument("--axial-error-mm", type=int, default=150)
    a.add_argument("--radius-mm", type=int, default=250)
    args = a.parse_args()
    g = GATES
    if args.plan:
        from qpv.core import parse
        from vector_run import validate

        plan = parse(args.plan.read_bytes())
        validate(plan)
        g = plan["geometry"]
        args.width = plan["rule"]["width"]
    print(
        json.dumps(
            link(
                g,
                args.width,
                args.mbps,
                args.turnaround_ps,
                args.guard_ps,
                args.speed_ppm,
                args.x_mm,
                args.axial_error_mm,
                args.radius_mm,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
