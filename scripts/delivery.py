"""Conditional quantile comparison on a two-stage pipeline.

No simulated clocks, field data or device performance are inferred here.
Every service bound in the example profile is hypothetical. Use picoseconds.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import first_passage as fp
from scripts import two_looks
from scripts.look_grids import RULES

PPB = 1_000_000_000
TARGET = 977_250_000
PS = 10**12
EXAMPLE = ROOT / "math/delivery-example.json"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def unique(items):
    obj = dict(items)
    need(len(obj) == len(items), "duplicate keys")
    return obj


def fields(obj, names):
    need(
        type(obj) is dict and set(obj) == set(names.split()), "expected fields " + names
    )


def duration(x):
    need(type(x) is int and 0 <= x <= 10**21, "nonnegative integer duration in ps")


def interval(x):
    need(type(x) is list and len(x) == 2, "closed duration interval")
    for a in x:
        duration(a)
    need(x[0] <= x[1], "reversed duration interval")


def profile(raw):
    need(0 < len(raw) <= 65536, "profile size")
    p = json.loads(raw, object_pairs_hook=unique)
    fields(
        p,
        "version unit bad_ppb detector_ready prepare_fixed_score reserve producer_load checker_load transport producer checker close",
    )
    need(
        p["version"] == "bell-delivery/1" and p["unit"] == "ps", "unknown clock format"
    )
    need(
        type(p["bad_ppb"]) is int and 0 <= p["bad_ppb"] <= PPB,
        "per-job exception probability",
    )
    fields(p["detector_ready"], "cold warm")
    for x in p["detector_ready"].values():
        interval(x)
    for key in ("prepare_fixed_score", "reserve", "transport"):
        interval(p[key])
    for key in ("close", "producer_load", "checker_load"):
        duration(p[key])
    for spec in ("producer", "checker"):
        fields(p[spec], "fixed per_slot")
        for x in p[spec].values():
            duration(x)
    return p


def proof_tables(recompute):
    a, b = [
        json.loads((ROOT / "results" / (name + ".json")).read_bytes())
        for name in ("first_passage", "two_looks")
    ]
    if recompute:
        need(a == fp.proof() and b == two_looks.proof(), "regenerate analytical bounds")
    need(
        a["gate_ticks"] == b["gate"] == 69_819_562_211_836_544,
        "different fixed score gates",
    )
    need(
        a["coarse"]["slots"] == 144 * 250000 and a["terminal_145_lower_1e9"] >= TARGET,
        "reference schedule",
    )
    rows = {20: (a["fine"]["slots"], a["fine"]["success_lower_1e9"])}
    for v in b["pairs"]:
        need(
            v["first"] + v["gap"] == v["second"] and v["gap"] % 250 == 0,
            "unaligned pair",
        )
        rows[v["gap"] // 250] = (v["second"], v["success_lower_1e9"])
    need(set(rows) == {20, 800, 2415}, "missing calendar")
    return rows, a["coarse"]["success_upper_1e9"], a["terminal_145_lower_1e9"]


def plans():
    profiles = {}
    for ms, (name, pin) in RULES.items():
        raw = (ROOT / "math" / (name + ".plan")).read_bytes()
        need(sha(raw) == pin, "registered template mismatch")
        x = json.loads(raw)
        need(x.pop("block") == ms * 250 and type(x.pop("job")) is str, "interval")
        profiles[ms] = x
    p = profiles[1000]
    need(all(x == p for x in profiles.values()), "unmatched assumptions")
    need(
        p["arm"] == "bounded" and p["schedule"] == "anytime" and p["slots"] == 1,
        "scope",
    )
    g = p["geometry"]
    need(g["period_ps"] == 4_000_000, "rate")
    return g


def origin(spec, kind):
    # Preparation followed by reservation overlaps detector readiness.
    ready = [
        a + b for a, b in zip(spec["prepare_fixed_score"], spec["reserve"], strict=True)
    ]
    lo, hi = [
        max(a, b) for a, b in zip(ready, spec["detector_ready"][kind], strict=True)
    ]
    return lo, hi, ready[1] + spec["producer_load"], ready[1] + spec["checker_load"]


def last_slot(g, slots):
    need(type(slots) is int and 1 <= slots <= 60_000_000, "slot count")
    x = (slots - 1) * g["period_ps"]
    slack = g["offset_ps"] + (x * g["drift_ppb"] + PPB - 1) // PPB
    return x - slack, x + slack + max(g["gates_ps"])


def service(spec, b):
    return spec["fixed"] + spec["per_slot"] * b


def pipeline(spec, kind, g, ms, slots):
    """Recurrence and its exact inverse at the earlier-than-reference boundary."""
    width = ms * 250
    blocks, rem = divmod(slots, width)
    need(ms in RULES and 0 < slots <= 60_000_000 and not rem, "unauthorized look")
    low, high, prod, checker = origin(spec, kind)
    floor = low + last_slot(g, 145 * 250000)[0] + spec["transport"][0]
    prod_cap = service(spec["producer"], width)
    checker_cap = service(spec["checker"], width)
    # A strict lead means ending at or before floor-1 on this integer clock.
    room = floor - 1 - spec["close"]
    limit = (room - checker) // blocks
    tight = 0
    for i in range(1, blocks + 1):
        arrival = high + last_slot(g, i * width)[1] + spec["transport"][1]
        prod = max(prod, arrival) + prod_cap
        checker = max(checker, prod) + checker_cap
        bound = (room - prod) // (blocks - i + 1)
        if bound < limit:
            limit, tight = bound, i
    done = checker + spec["close"]
    need((checker_cap <= limit) == (done < floor), "service inversion")
    return {
        "origin_ps": [low, high],
        "look_count": blocks,
        "block_slots": width,
        "last_data_upper_ps": arrival,
        "producer_per_block_ps": prod_cap,
        "checker_per_block_ps": checker_cap,
        "finish_upper_ps": done,
        "whole_second_floor_ps": floor,
        "signed_margin_ps": floor - done,
        "largest_checker_cap_for_strict_lead_ps": limit if limit >= 0 else None,
        "binding_block": tight,
    }


def comparison(raw, recompute=True):
    spec = profile(raw)
    g = plans()
    inputs, reference, achieved = proof_tables(recompute)
    bad = spec["bad_ppb"]
    result = {
        "scope": "Conditional service calculation. All times are assumptions. No timing risk is added to the false-acceptance allowance.",
        "profile_sha256": sha(raw),
        "templates_sha256": {str(ms): v[1] for ms, v in RULES.items()},
        "target_ppb": TARGET,
        "exception_ppb": bad,
        "reference_early_upper_ppb": min(PPB, reference + bad),
        "reference_success_by_cap_lower_ppb": max(0, achieved - bad),
        "reference_cap_ps": {},
        "rows": [],
    }
    for kind in ("cold", "warm"):
        benchmark = pipeline(spec, kind, g, 1000, 145 * 250_000)
        result["reference_cap_ps"][kind] = benchmark["finish_upper_ps"]
        for ms, (slots, lower) in inputs.items():
            row = pipeline(spec, kind, g, ms, slots)
            qualified = (
                min(lower, achieved) - bad >= TARGET and reference + bad < TARGET
            )
            maximum = min(lower - TARGET, achieved - TARGET, TARGET - reference - 1)
            need(qualified == (bad <= maximum), "probability inversion")
            result["rows"].append(
                {
                    "mode": kind,
                    "look_ms": ms,
                    "timely_success_lower_ppb": max(0, lower - bad),
                    "largest_common_exception_ppb": maximum,
                    "probability_conditions_met": qualified,
                    "strict_lead_established": qualified
                    and row["signed_margin_ps"] > 0,
                    **row,
                }
            )
    return result


def fixed(units, digits):
    integer, remainder = divmod(abs(units), 10**digits)
    return ("-" if units < 0 else "") + f"{integer}.{remainder:0{digits}d}"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("profile", nargs="?", type=Path, default=EXAMPLE)
    ap.add_argument(
        "--json", action="store_true", help="print the complete integer calculation"
    )
    args = ap.parse_args()
    with args.profile.open("rb") as stream:
        result = comparison(stream.read(65537))
    if args.json:
        print(json.dumps(result, indent=2))
        return
    print("Conditional engineering calculation at 97.725% success. No measured clocks.")
    print("Mode  Look ms   Finish cap (s)  Ref floor (s)   Gap (ms)  Strict lead")
    for r in result["rows"]:
        # The full integer output controls the decision. Display times are rounded outward.
        cap = (r["finish_upper_ps"] + 999999) // 1000000
        ref = r["whole_second_floor_ps"] // 1000000
        gap = r["signed_margin_ps"] // 1000000
        label = "yes" if r["strict_lead_established"] else "unproved"
        print(
            f"{r['mode']:>4}  {r['look_ms']:>7}   {fixed(cap, 6):>14}  {fixed(ref, 6):>13}  {fixed(gap, 3):>9}  {label}"
        )
    print("A strict lead uses both probability bounds and a positive timing margin.")
    print("See --json for exact picoseconds and the largest admissible checker cost.")


if __name__ == "__main__":
    main()
