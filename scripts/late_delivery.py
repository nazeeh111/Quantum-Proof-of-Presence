"""Quantile comparison for extra ordinary decisions before the terminal setting test.

Clocks and completion probabilities are conditional projections. No archive
clock enters any of the bounds here.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, require, wire
from scripts import late_grid as grid
from scripts import matched_power as ref
from scripts import rank_delivery as service

OUT = ROOT / "results/late-delivery.json"
PROOF = "e574d923e752a11be8a39da8df17fd5aba3ab217d866f8ebf3a4b6d06d1dc4a6"
EXAMPLE = service.d.EXAMPLE
TARGET = service.TARGET
PPB = service.law.PPB


def continuation():
    """Use the unrounded moment inequality before changing the input law."""
    r = grid.rank
    a = r.c.finish
    loss = a.logarithm(r.LIGHT)[0]
    moment = sum(
        p * a.exponential(-Q(x, 2 * r.TICK))[1]
        for p, x in zip(r.c.P, a.TICKS, strict=True)
    )
    exponent = Q(r.GATE - loss, 2 * r.TICK) + (60_000_000 - grid.B) * (moment - 1)
    x = Q(318, 25)
    require(
        exponent < -x
        and sum(x**i / math.factorial(i) for i in range(37)) > Q(10**6, 3),
        "joint miss",
    )
    upper = service.law.transport(3000, "upper")
    require((1 << 18) * upper < PPB, "both deadlines")
    return upper


def reference(raw):
    source = ref.REPORT.read_bytes()
    require(digest(source) == PROOF, "matched comparison")
    report = json.loads(source)
    plans = ref.templates()
    ref.check_plans(plans)
    for name, p in plans.items():
        require(
            digest(wire(p)) == report["plans"][name]
            and wire(p) == (ROOT / "math" / ("matched-" + name + ".plan")).read_bytes(),
            "plan changed",
        )
    require(
        {k: list(v) for k, v in ref.active_bounds(report["proofs"]).items()}
        == report["quantiles"],
        "reference bounds",
    )
    return ref.elapsed(raw, report["proofs"])


def analyze(raw, extra_ms, summary):
    spec = service.d.profile(raw)
    require(type(extra_ms) is int and 0 <= extra_ms <= 10**12, "additional service")
    require(
        summary == json.loads(grid.OUT.read_bytes())
        and summary["last_slot"] == 35_750_000
        and summary["gate_ticks"] == grid.rank.GATE
        and summary["reserve_bits"] == 22
        and summary["suffix_pairs"] == 10,
        "power record",
    )
    require(
        service.law.CAP == Q(3, 10**8)
        and service.law.prove() == service.law.data("results/law-link.json"),
        "law envelope",
    )
    clock = reference(raw)
    geometry = service.d.plans()
    out = {}
    for ms in (50, 100):
        key = str(ms)
        result = summary["grids_ms"][key]
        plan = service.setting.template(
            "projection", "manufactured", pairs=10, reserve_bits=22, late_ms=ms
        )
        require(
            plan["grid_slots"] == result["step_slots"]
            and plan["first_grid_slot"] == grid.START
            and plan["geometry"] == geometry
            and service.setting.rules(plan)[-1] == summary["gate_ticks"],
            "timed design",
        )
        nominal = result["success_lower"] * PPB // summary["scale"]
        shifted = service.law.transport(nominal, "lower")
        tolerance = min(shifted - TARGET, clock["common_max_ppb"])
        times = {}
        for mode in ("cold", "warm"):
            path = service.costs(
                spec, geometry, mode, grid.N, extra_ms * 10**9, grid=plan["grid_slots"]
            )
            require(
                path["candidate_packets"] == 137 + result["ordinary_looks"]
                and path["ordinary_tail_slots"] == 249990,
                "processing widths",
            )
            intervals = clock["clocks"][mode]["envelopes_ps"]
            require(
                intervals["average"]
                == [path["reference_floor_ps"], path["reference_ceiling_ps"]],
                "average clocks",
            )
            gains = {
                k: v[0] - path["concurrent_ceiling_ps"] for k, v in intervals.items()
            }
            times[mode] = {
                "packet_count": path["candidate_packets"],
                "latest_completion_ps": path["concurrent_ceiling_ps"],
                "deferred_upper_ps": path["deferred_ceiling_ps"],
                "reference_intervals_ps": intervals,
                "margins_ps": gains,
                "max_additional_ps": path["maximum_extra_ps"],
                "all_leads_certified": spec["bad_ppb"] <= tolerance
                and min(gains.values()) > 0,
            }
        out[key] = {
            "template_sha256": digest(wire(plan)),
            "nominal_ppb": nominal,
            "shifted_lower_ppb": shifted,
            "max_exception_ppb": tolerance,
            "after_exception_lower_ppb": max(0, shifted - spec["bad_ppb"]),
            "times": times,
        }
    return {
        "scope": "Conditional service projection. No measured timing claim.",
        "target_ppb": TARGET,
        "profile_sha256": digest(raw),
        "change_budget": str(service.law.CAP),
        "additional_ms": extra_ms,
        "exception_ppb": spec["bad_ppb"],
        "joint_miss_upper_ppb_before_service": continuation(),
        "grids_ms": out,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("profile", type=Path, nargs="?", default=EXAMPLE)
    p.add_argument(
        "--extra-ms",
        type=int,
        default=100,
        help="upper bound for all extra work across both stages",
    )
    p.add_argument("--json", action="store_true")
    p.add_argument("--write", type=Path)
    a = p.parse_args()
    with a.profile.open("rb") as f:
        raw = f.read(65537)
    service.d.profile(raw)
    result = analyze(raw, a.extra_ms, grid.proof())
    payload = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as dst:
            dst.write(payload)
    elif a.profile == EXAMPLE and a.extra_ms == 100:
        require(payload == OUT.read_bytes(), "different projection")
    if a.json:
        sys.stdout.buffer.write(payload)
        return
    print(result["scope"])
    for key, r in result["grids_ms"].items():
        print(
            key,
            "ms, adjusted lower",
            r["after_exception_lower_ppb"],
            "ppb, target",
            TARGET,
        )
        for name, h in r["times"].items():
            print(
                name,
                "clock cap ps",
                h["latest_completion_ps"],
                "verified leads",
                h["all_leads_certified"],
                h["margins_ps"],
            )


if __name__ == "__main__":
    main()
