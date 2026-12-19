"""Sharp first-hit bounds if only ordered bin totals survive.

This sensitivity calculation returns times, never a synthetic transcript.
Changing a within-bin order is not an observation or an authorized playback.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from scripts import look_replay as lr

OUTPUT = ROOT / "results/bin-bounds.json"


def extremes(bins, weights, gate, width):
    """Min and max slot of first authorized hit across unconstrained permutations.

    The score and gate are fixed. Order matters only inside each retained bin.
    None stands for no hit even at the final scheduled (possibly short) block.
    """
    need = check.ensure
    need(type(width) is int and width > 0 and type(gate) is int, "schedule")
    need(bool(weights) and all(type(q) is int for q in weights), "fixed increments")
    need(
        bool(bins)
        and all(
            len(row) == len(weights)
            and sum(row) > 0
            and all(type(n) is int and n >= 0 for n in row)
            for row in bins
        ),
        "positive integer histograms",
    )
    size = sum(map(sum, bins))

    def first(descending):
        order = sorted(range(len(weights)), key=weights.__getitem__, reverse=descending)
        consumed = score = 0
        next_look = min(width, size)
        for row in bins:
            for k in order:
                left = row[k]
                while left:
                    length = min(left, next_look - consumed)
                    score += length * weights[k]
                    consumed += length
                    left -= length
                    if consumed == next_look:
                        if score >= gate:
                            return consumed
                        next_look = min(consumed + width, size)
        return None

    return first(True), first(False)


def proof():
    earlier = lr.pinned("curby-bins.json", lr.OLD)[1:]
    fine, pin = lr.read()
    coarse = [r[:8] + r[24:] for group in earlier for r in group["seconds"]]
    observed = json.loads(lr.REPORT.read_bytes())
    check.ensure(observed["counts_sha256"] == pin, "wrong transfer")
    out = []
    for (ms, plan), record in zip(
        lr.plans(pin).items(), observed["calendars"], strict=True
    ):
        check.ensure(
            plan["schedule"] == "anytime"
            and len(plan["candidates"]) == 1
            and plan["arm"] == "bounded"
            and plan["slots"] == 1,
            "fixed proof only",
        )
        scores, cost = check.factors(plan["candidates"][0], plan["extension"])
        weights = scores[:8] + scores[24:]
        gate = 480 * cost + 64 * check.ln_bounds(check.F(2))[1]
        a, b = extremes(coarse, weights, gate, plan["block"])
        left, right = extremes(fine, weights, gate, plan["block"])
        actual = record["slots"]
        check.ensure(
            record["interval_ms"] == ms
            and record["status"] == "CROSSING"
            and a <= actual <= b
            and left == right == actual,
            "different first-hit bounds",
        )
        out.append(
            {
                "interval_ms": ms,
                "earliest": a,
                "observed": actual,
                "latest": b,
                "resolved_by_union": left,
            }
        )
    return {
        "scope": "Information retained by the histograms only. Unconstrained mathematical orderings of a fixed additive score. No new observations.",
        "coarse_slots_per_row": lr.RATE,
        "ordered_rows": len(coarse),
        "refined_digest": pin,
        "cases": out,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    data = proof()
    if args.check:
        check.ensure(data == json.loads(OUTPUT.read_bytes()), "changed order bounds")
        print(
            "Verified sharp order bounds before and after subdivision on all four grids"
        )
    else:
        print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
