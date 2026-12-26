"""Combine the terminal bet, a conditional change-of-law budget and service limits.

Every clock here is hypothetical. The only eligible times for the candidate
are its registered first look and completion of the 60-million-slot tape.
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
from scripts import delivery as d
from scripts import law_link as law
from scripts import rank_budget as r
from scripts import setting

OUT = ROOT / "results/rank-delivery.json"
DEFAULT_EXTRA_MS = 100
TARGET = law.GOAL
PROFILES = ((22, 143260, (143300,)), (3, 143370, (143400, 143420)))


def comparison_inputs():
    """Recheck the rank proof. The base power and change-of-law reports are frozen inputs."""
    report = r.proof()
    require(json.loads(r.OUT.read_bytes()) == report, "rank proof")
    base = law.prove()
    require(base == law.data("results/law-link.json"), "law comparison")
    require(
        str(law.CAP) == base["path_cap"] and law.CAP == Q(3, 10**8), "change budget"
    )
    return base["bounds"]


def costs(spec, geometry, mode, slots, extra_ps=0, *, grid=0):
    """Packet path through the final rank, including optional ordinary looks."""
    require(type(slots) is int and 10 < slots < setting.SLOTS, "early length")
    d.duration(extra_ps)
    start, late, producer, checker = d.origin(spec, mode)
    earliest = start + d.last_slot(geometry, 145 * 250_000)[0] + spec["transport"][0]
    require(
        type(grid) is int
        and (grid == 0 or (slots == 35_750_000 and grid in (12_500, 25_000))),
        "late look spacing",
    )
    first = slots - 10 if not grid else 34_249_990
    full, rem = divmod(first, setting.BATCH)
    widths = [setting.BATCH] * full + ([rem] if rem else [])
    if grid:
        widths.extend([grid] * ((slots - 10 - first) // grid))
    widths.append(10)
    consumed = total_checker = 0
    for width in widths:
        consumed += width
        data = late + d.last_slot(geometry, consumed)[1] + spec["transport"][1]
        producer = max(producer, data) + d.service(spec["producer"], width)
        stage = d.service(spec["checker"], width)
        checker = max(checker, producer) + stage
        total_checker += stage
    require(consumed == slots, "packet calendar")
    # Delays caused by all price calculations, notifications and any extra
    # closure can add at most their total on any path through the two queues.
    core = checker + spec["close"]
    deferred = (
        producer + spec["checker_load"] + total_checker + spec["close"] + extra_ps
    )
    ceiling = d.pipeline(spec, mode, geometry, 1000, 145 * 250_000)["finish_upper_ps"]
    require(earliest <= ceiling and deferred >= core + extra_ps, "clock order")
    limit = earliest - core - 1
    return {
        "reference_floor_ps": earliest,
        "reference_ceiling_ps": ceiling,
        "origin_ps": [start, late],
        "candidate_packets": len(widths),
        "ordinary_tail_slots": rem,
        "last_data_upper_ps": data,
        "concurrent_ceiling_ps": core + extra_ps,
        "deferred_ceiling_ps": deferred,
        "margin_ps": earliest - core - extra_ps,
        "maximum_extra_ps": limit if limit >= 0 else None,
    }


def direction(values, key, side):
    row = values[key]
    require(
        row["side"] == side
        and row["robust_ppb"] == law.transport(row["baseline_ppb"], side),
        "event direction",
    )
    return row["robust_ppb"]


def deadlines(bits, excluded, looks, geometry):
    """The exclusion is uniform over lengths of the final setting suffix."""
    permitted = Q(0) if bits == 22 else r.RESERVE
    least = r.band(excluded * 250, permitted, None, False)[0]
    upper = law.transport(math.ceil((1 - least) * law.PPB), "upper")
    require(upper < TARGET, "rank integral upper")
    for when in looks:
        n = when * 250
        template = setting.template(
            "projection", "manufactured", n, pairs=10, reserve_bits=bits
        )
        require(
            template["geometry"] == geometry and setting.rules(template)[-1] == r.GATE,
            "geometry or gate",
        )
        most = r.band(n - 10, Q(1, 1 << bits), 10, True)[1]
        lower = math.floor((1 - most) * law.PPB)
        shifted = law.transport(lower, "lower")
        require(shifted >= TARGET, "changed-law acquisition")
        yield {
            "reserve_bits": bits,
            "slots": n,
            "excluded_through_ms": excluded,
            "any_suffix_upper_ppb": upper,
            "ordinary_law_lower_ppb": lower,
            "changed_law_lower_ppb": shifted,
            "template_sha256": digest(wire(template)),
        }


def analyze(raw, extra_ms, values):
    p = d.profile(raw)
    require(type(extra_ms) is int and 0 <= extra_ms <= 10**12, "extra milliseconds")
    g = d.plans()
    previous = direction(values, "active.whole.144s", "upper")
    final = direction(values, "active.whole.145s", "lower")
    earlier = direction(values, "active.general_class.139s", "upper")
    require(earlier < TARGET and previous < TARGET <= final, "inherited exclusion")
    full = []
    for bits, start, ends in PROFILES:
        for method in deadlines(bits, start, ends, g):
            lower = method["changed_law_lower_ppb"]
            tolerable = min(TARGET - 1 - previous, final - TARGET, lower - TARGET)
            method["max_exception_ppb"] = tolerable
            method["after_exception_lower_ppb"] = max(0, lower - p["bad_ppb"])
            method["times"] = {}
            for mode in ("cold", "warm"):
                times = costs(p, g, mode, method["slots"], extra_ms * 10**9)
                times["strict_lead"] = (
                    p["bad_ppb"] <= tolerable and times["margin_ps"] > 0
                )
                method["times"][mode] = times
            full.append(method)
    return {
        "scope": "Conditional model, illustrative clock profile, no observed latency or location.",
        "profile_sha256": digest(raw),
        "rank_extra_ms": extra_ms,
        "per_service_exception_ppb": p["bad_ppb"],
        "law_cap": str(law.CAP),
        "reference_upper_144_ppb": previous,
        "reference_lower_145_ppb": final,
        "target_ppb": TARGET,
        "methods": full,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("profile", nargs="?", type=Path, default=d.EXAMPLE)
    parser.add_argument(
        "--rank-extra-ms",
        type=int,
        default=DEFAULT_EXTRA_MS,
        help="maximum combined additional processing cost for the setting rule",
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--write", type=Path, help="save a fresh copy of the projection"
    )
    args = parser.parse_args()
    with args.profile.open("rb") as src:
        raw = src.read(65537)
    d.profile(raw)
    report = analyze(raw, args.rank_extra_ms, comparison_inputs())
    encoded = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode("ascii")
    if args.write:
        with args.write.open("xb") as out:
            out.write(encoded)
    elif args.profile == d.EXAMPLE and args.rank_extra_ms == DEFAULT_EXTRA_MS:
        require(OUT.read_bytes() == encoded, "different illustrative result")
    if args.json:
        sys.stdout.buffer.write(encoded)
        return
    print(report["scope"])
    print(
        "Exceptions per service (ppb)",
        report["per_service_exception_ppb"],
        "extra work (ms)",
        report["rank_extra_ms"],
    )
    print(
        "Bits    slots    max ppb    cold margin (ps)    warm margin (ps)    strict cold/warm"
    )
    for m in report["methods"]:
        cold, warm = [m["times"][k] for k in ("cold", "warm")]
        print(
            f"{m['reserve_bits']:>4} {m['slots']:>9} {m['max_exception_ppb']:>10} {cold['margin_ps']:>19} {warm['margin_ps']:>19}    {cold['strict_lead']} / {warm['strict_lead']}"
        )
    print(
        "A positive clock margin alone is insufficient. Both probability limits must also hold."
    )


if __name__ == "__main__":
    main()
