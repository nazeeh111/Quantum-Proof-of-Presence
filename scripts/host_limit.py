"""Check necessary read times against the example service envelope.

A retrospective diagnostic. Fixed per-block limits include extra waits. Read
completion precedes frame publication in this implementation. Compatibility
of a read time alone is insufficient to prove timely delivery.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import cadence, delivery, host_tables

require = cadence.require
PS = 10**12
SCALE = 1000  # ps per ns
FILE = ROOT / "results/host-limit.json"


def necessary(done, ready, first, arrival, i):
    """Least nonnegative p with max(ready+ip, first+ip, arrival+p) >= done."""
    require(i >= 1 and 0 <= first <= arrival and min(done, ready) >= 0, "read times")
    return max(0, min((done - max(ready, first) + i - 1) // i, done - arrival))


def generous(profile):
    """Remove startup cost and give both stages the full readiness interval again."""
    candidates = []
    for kind in ("cold", "warm"):
        lo, hi, p, c = delivery.origin(profile, kind)
        candidates.append((hi - lo, p, c))
    return tuple(max(x) for x in zip(*candidates, strict=True))


def inspect(row, profile, geom, tape, optimistic):
    mode = row["interval"]
    width = {"1s": 250_000, "20ms": 5000}[mode]
    require(len(row["reads"]) * width == row["slots"] > 0, "consumed reads")
    require(
        width * geom["period_ps"] * geom["drift_ppb"] % 10**9 == 0, "nonlinear rounding"
    )
    stretch, prod, check = generous(profile)
    ready = prod
    relaxed_ready = 0
    p = delivery.service(profile["producer"], width)
    q = delivery.service(profile["checker"], width)
    need, binding, late, peak = 0, None, 0, -(10**30)
    for i, (_, access, completion) in enumerate(row["reads"], 1):
        done = SCALE * completion
        release = SCALE * (i * cadence.PERIOD[mode] + cadence.DELAY)
        arrival = (
            stretch + delivery.last_slot(geom, i * width)[1] + profile["transport"][1]
        )
        require(
            0 <= release <= arrival and release <= SCALE * access <= done, "release"
        )
        if i == 1:
            first = arrival
        # Sensitivity only. Increasing readiness also changes the deadline.
        if done > max(first + i * optimistic, arrival + optimistic):
            relaxed_ready = max(relaxed_ready, done - i * optimistic)
        prod = max(prod, arrival) + p
        check = max(check, prod) + q
        require(
            prod == max(max(ready, first) + i * p, arrival + p), "upper producer time"
        )
        late += int(done > prod)
        peak = max(peak, done - prod)
        bound = necessary(done, ready, first, arrival, i)
        require((bound > p) == (done > prod), "inverse")
        if bound > need:
            need = bound
            binding = {"index": i, "read_end_ps": done, "latest_input_ps": arrival}
    upper = check + profile["close"]
    joined = SCALE * row["finish_ns"]
    process = SCALE * (row["elapsed_ns"] - row["start_ns"])
    require(done <= joined <= process, "clock order")
    return {
        "tape": tape,
        "checks": mode,
        "status": row["status"],
        "blocks": i,
        "producer_example_ps": p,
        "checker_example_ps": q,
        "begin_ps": ready,
        "first_upper_arrival_ps": first,
        "producer_needed_ps": need,
        "first_binding_mark": binding,
        "necessary_readiness_at_optimistic_ps": relaxed_ready
        if mode == "20ms"
        else None,
        "read_marks_outside": late,
        "largest_read_excess_ps": peak,
        "upper_completion_ps": upper,
        "join_excess_ps": joined - upper,
        "exit_excess_ps": process - upper,
    }


def ceiling(profile, geom, probability):
    """Optimistic outer bound for the two uniform fine deadlines.

    Remove all processing except the K serialized producer steps. L can
    be no later than the low origin + 145+b seconds + 27 ms. The first
    upper arrival is at least the low origin. A strict lead needs K*p
    smaller than this difference. The optional checker cost is set to zero.
    """
    t = profile["transport"][0]
    require(t == 27 * 10**9 and geom["period_ps"] == 4_000_000, "timing profile")
    least = 10**30
    largest = 0
    for grid, n in (("seconds", 36_100_000), ("slots", 36_210_000)):
        require(probability[grid]["fine"]["active_slots"] == n, "comparison")
        for b in range(76):
            blocks, rem = divmod(n + b * 250000, 5000)
            require(rem == 0, "fine calendar")
            optimistic = (145 + b) * PS + t
            require(
                delivery.last_slot(geom, (145 + b) * 250000)[0] + t <= optimistic,
                "coarse release",
            )
            largest = max(largest, (optimistic - 1) // blocks)
            least = min(least, blocks)
    require(least == 7220 and largest < 20_087_000_000, "service comparison")
    return largest


def report():
    profile = delivery.profile(delivery.EXAMPLE.read_bytes())
    geom = delivery.plans()
    bound = ROOT / "results/outage.json"
    data = json.loads(bound.read_bytes())
    require(
        data["delivery"]["profile_sha256"]
        == delivery.sha(delivery.EXAMPLE.read_bytes()),
        "profile digest",
    )
    optimistic = ceiling(profile, geom, data["probability"])
    inputs = [delivery.EXAMPLE, bound]
    rows = []
    for name in ("shared", "after"):
        archive = ROOT / f"results/cadence-{name}.json.gz"
        inputs.append(archive)
        dataset = host_tables.read_clock(name)
        for case in dataset["conditions"]:
            tape = case["tape"]["name"]
            for j, row in enumerate(case["runs"]):
                rows.append(
                    {
                        "series": name,
                        "launch": j,
                        **inspect(row, profile, geom, tape, optimistic),
                    }
                )
    fine = [r for r in rows if r["checks"] == "20ms" and r["status"] == "CROSSING"]
    require(len(rows) == 24 and len(fine) == 8, "timed study")
    for r in fine:
        b = {"clean": 0, "feedback": 75}[r["tape"]]
        require(r["blocks"] <= 7220 + 50 * b, "read after studied deadline")
    minimum = min(r["producer_needed_ps"] for r in fine)
    require(minimum > optimistic, "inconclusive read bound")
    return {
        "scope": "Retrospective timing check on three synthetic tapes. No estimate of a failure rate.",
        "inputs": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in inputs
        },
        "origin_slack_and_readiness_ps": list(generous(profile)),
        "optimistic_producer_ceiling_ps": optimistic,
        "minimum_needed_among_fine_crossings_ps": minimum,
        "latest_first_binding_index_fine_crossings": max(
            r["first_binding_mark"]["index"] for r in fine
        ),
        "marks": sum(r["blocks"] for r in rows),
        "marks_outside": sum(r["read_marks_outside"] for r in rows),
        "runs_outside_at_read": sum(r["read_marks_outside"] > 0 for r in rows),
        "runs_outside_at_join": sum(r["join_excess_ps"] > 0 for r in rows),
        "runs_outside_at_exit": sum(r["exit_excess_ps"] > 0 for r in rows),
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = report()
    body = json.dumps(result, indent=2) + "\n"
    if args.check:
        require(body.encode() == FILE.read_bytes(), "changed host timing bound")
        print(
            f"Checked {result['marks']} read marks. The example cap fails in {result['runs_outside_at_read']} of 24 launches."
        )
    else:
        print(body, end="")
