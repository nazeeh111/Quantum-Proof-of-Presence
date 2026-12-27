"""Derive empirical acceptance from the pinned receipt clocks, independently.

No producer, inference module or chart code is imported. This checks the
published data reduction, not the clocks, the controls or the Bell experiment.
The one-second sensitivity diagnostic is retrospective. It never changes a
registered test or removes an enrollment.
"""

import argparse
import gzip
import json
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECOND = 10**9
STUDIES = (
    ("paired-requests", "records", "paired", 144),
    ("fixed-requests", "rows", "fixed", 304),
    ("cold-history", "records", "cold", 544),
    ("ingest", "records", "signed", 512),
    ("serial", "records", "serial", 1152),
)


def expect(condition, label):
    if not condition:
        raise ValueError(label)


def verified_inputs():
    pins = {}
    for name in ("measurements", "grouped-results"):
        for line in (
            (ROOT / "data" / (name + ".sha256")).read_text("ascii").splitlines()
        ):
            proof, key = line.split("  ")
            expect(key not in pins, "duplicate pin")
            pins[key] = proof
    return pins


def load(pins, base):
    name = "results/" + base + ".json.gz"
    data = (ROOT / name).read_bytes()
    expect(sha256(data).hexdigest() == pins[name], "archive changed " + name)
    return json.loads(gzip.decompress(data))


def panels(pins):
    for filename, field, key, n in STUDIES:
        yield key, n, load(pins, filename)[field]
    for event in load(pins, "beacon-clock"):
        yield "archive_" + event["mode"], 1, [event]
    cases = load(pins, "packed-study")["data"]
    for name, n in (("endpoint", 608), ("cold", 8), ("stopped", 32), ("timeout", 4)):
        yield "service_" + name, n, cases[name]
    q = load(pins, "grouped-clock")["records"]
    expect(len(q) == 2056, "grouped enrollment count")
    for phase, block, size in (("warm", q[:2048], 2048), ("cold", q[2048:], 8)):
        for mode in ("paced", "stored"):
            rows = []
            for item in block:
                data = item["row"]
                if "retired" in data:
                    rows.append({"interrupted": True})
                    continue
                arms = data["arms"][mode]
                expect(
                    all(("cold" in r) == (phase == "cold") for r in arms.values()),
                    "outer clock selection",
                )
                rows.append({"arms": arms})
            yield "queues_" + phase + "_" + mode, size, rows


def interval(a):
    """Arrival during [lo,hi], or infinity for a checked timeout."""
    record = a.get("cold", a)
    first, last = sorted((record["utc_elapsed_ns"], record["receipt_ns"]))
    expect(type(first) is int and type(last) is int and first >= 0, "clock format")
    outcome = a.get("identity", a)["status"]
    expect(outcome in ("TIMEOUT", "CROSSING"), "unsettled arm")
    if outcome == "TIMEOUT":
        return None, None, last - first
    padding = 10**6 - (-last // 10000)
    return max(0, first - padding), last + padding, last - first


def inverse(lo, hi, n):
    # ceil(3909*n/4000) as an index starting at zero
    k = n - (91 * n // 4000) - 1
    return [sorted(t)[k] if k < len(t) else None for t in (lo, hi)]


def check_panel(rows, n, summary):
    expect(n == summary["n"] == len(rows) and n > 0, "enrollment count")
    expect(summary["rank"] == n - 91 * n // 4000, "rank")
    schedule = {}
    flags = set()
    for i, row in enumerate(rows):
        expect(row.get("index", i) == i, "wrong order")
        missing = row.get("interrupted", False)
        expect(type(missing) is bool, "enrollment flag")
        if missing:
            continue
        obs = row["arms"] if "arms" in row else row["services"]
        expect(obs.keys() == summary["arms"].keys(), "arm set")
        schedule[i] = {k: interval(a) for k, a in obs.items()}
        if any(delta > SECOND for _, _, delta in schedule[i].values()):
            flags.add(i)
    expect(len(schedule) == summary["complete_pairs"], "completion count")
    curves, adverse = {}, {}
    for arm, claims in summary["arms"].items():
        gaps = [v[arm][2] for v in schedule.values()]
        costs = claims["complete_pair_costs"]
        expect(
            max(gaps, default=None) == costs.get("max_clock_difference_ns"),
            "clock discrepancy",
        )
        lo, hi, lo_alt, hi_alt = [], [], [], []
        stats = Counter()
        for i in range(n):
            if i not in schedule:
                stats["unresolved"] += 1
                lo.append(0)
                lo_alt.append(0)
                continue
            a, b, _ = schedule[i][arm]
            stats["timeouts" if a is None else "crossings"] += 1
            if a is not None:
                lo.append(a)
                hi.append(b)
            if i in flags:
                lo_alt.append(0)
            elif a is not None:
                lo_alt.append(a)
                hi_alt.append(b)
        for stat in ("crossings", "timeouts", "unresolved"):
            expect(stats[stat] == claims[stat], "incorrect " + stat)
        expect(inverse(lo, hi, n) == claims["target_acceptance_ns"], "wrong limits")
        adverse[arm] = inverse(lo_alt, hi_alt, n)
        lo.sort()
        hi.sort()
        # Evaluate both empirical CDFs at the union of their knots, inclusively.
        curves[arm] = [
            [t, bisect_right(hi, t), bisect_right(lo, t)] for t in sorted({0, *lo, *hi})
        ]
    return curves, sorted(flags), adverse


def serial_leads(rows, other):
    """Lower medians for complete pairs and for all assignments in nanoseconds."""
    lower, upper = [], []
    for row in rows:
        if row.get("interrupted"):
            continue
        lo, hi, _ = interval(row["services"][other])
        a, b, _ = interval(row["services"]["overlap"])
        expect(None not in (lo, hi, a, b), "nonaccepting serial service")
        lower.append(lo - b)
        upper.append(hi - a)
    lower.sort()
    upper.sort()
    n = len(rows)
    observed = len(lower)
    k = (n - 1) // 2
    i = (observed - 1) // 2
    missing = n - observed
    return {
        "observed": observed,
        "complete": [lower[i], upper[i]] if observed else None,
        "all": [
            lower[k - missing] if k >= missing else None,
            upper[k] if k < observed else None,
        ],
    }


def run(verbose=False):
    data = json.loads((ROOT / "results/measured.json").read_bytes())
    pins = verified_inputs()
    expect(pins == data["archives"] and data["target"] == "3909/4000", "source pins")
    curves = {}
    for name, n, observations in panels(pins):
        expect(name not in curves, "duplicate panel")
        paths, flagged, sensitivity = check_panel(observations, n, data["panels"][name])
        curves[name] = paths
        if name == "serial":
            for other in ("reference", "wait"):
                limits = serial_leads(observations, other)
                expected = data["serial_inference"]["comparisons"][
                    other + " minus overlap"
                ]
                expect(
                    limits["observed"] == expected["finite_pairs"]
                    and limits["complete"] == expected["paired_median_ns"],
                    "paired lower median",
                )
                if verbose:
                    print("Lower median lead (ns)", other, "minus overlap", limits)
        if flagged and verbose:
            print(name, "absolute discrepancy above one second at", flagged)
            print(
                "Whole affected groups counted as unknown, empirical rank (ns)",
                sensitivity,
            )
    expect(curves.keys() == data["panels"].keys(), "panel set")
    wire = json.dumps(curves, sort_keys=True, separators=(",", ":")) + "\n"
    stamp = sha256(wire.encode("ascii")).hexdigest()
    expect(stamp == data["cdf_sha256"], "empirical clock curves differ")
    steps = sum(len(path) for group in curves.values() for path in group.values())
    print("Independent receipt audit", len(curves), "panels,", steps, "steps,", stamp)
    return curves


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sensitivity",
        action="store_true",
        help="also widen every group with a gap above 1 s to unknown",
    )
    run(parser.parse_args().sensitivity)
