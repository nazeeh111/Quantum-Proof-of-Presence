"""Fresh fixed-size reference check. Exact simultaneous rank intervals, including ties."""

import argparse
import csv
import hashlib
import io
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SEED = 2026121681
N = 2048
ARMS = ("basic", "bounded")
METHODS = (
    "paper_endpoint",
    "paper_stop",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
)
FIELDS = ("arm", "job", "calibration_digest", "fallback", *METHODS)
P, Q = 3909, 4000
INVERSE_TAIL = 400


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def ranks(n=N, p=P, q=Q, inverse=INVERSE_TAIL):
    """All comparisons are against the common denominator q**n."""
    total = q**n
    mass = (q - p) ** n
    cumulative = lower = 0
    upper = n + 1
    for k in range(n + 1):
        cumulative += mass
        if inverse * cumulative <= total:
            lower = k + 1
        if inverse * (total - cumulative) <= total:
            upper = min(upper, k + 1)
        mass, rem = divmod(mass * (n - k) * p, (k + 1) * (q - p))
        require(rem == 0, "binomial recurrence")
    require(cumulative == total, "mass")
    return lower, (n * p + q - 1) // q, upper


def simulate(inputs):
    from qpv.models import day
    from qpv.policies import policies, simulate_score

    arm, first = inputs
    design = json.loads((ROOT / "data/policy.json").read_bytes())
    result = []
    for ix in range(first, first + 16):
        tr, frames, faults, cal = next(day(SEED, ix, arm, "reference", 1))
        require(faults == 0 and cal == 600, "unexpected model")
        choices = policies(arm, tr, design)
        stops = [simulate_score(choices[k], frames)[0] for k in METHODS]
        result.append((arm, ix, tr.sha, int(tr.fallback), *stops))
    return result


def generate(out, workers):
    from qpv.reproduce import verify_freeze

    verify_freeze()
    jobs = [(arm, first) for arm in ARMS for first in range(0, N, 16)]
    with (
        out.open("x", newline="") as dest,
        ProcessPoolExecutor(max_workers=workers) as pool,
    ):
        w = csv.writer(dest, lineterminator="\n")
        w.writerow(FIELDS)
        for j, group in enumerate(pool.map(simulate, jobs), 1):
            w.writerows(group)
            if j % 8 == 0:
                dest.flush()
                print(j * 16, "/", len(ARMS) * N, "jobs", file=sys.stderr, flush=True)


def ready(host, arm, policy, t):
    if t is None:
        return None
    key = (
        "paper"
        if policy.startswith("paper")
        else "constant_ns"
        if policy == "constant_ns_tuned"
        else "range"
    )
    h = host[arm + "_" + key]
    require(0 < h["per_block"] < 1, "clock model requires queue")
    return round(
        h["fit"]
        + t
        + 0.027
        + h["per_block"]
        + h["independent_setup"]
        + t * h["independent_block"],
        6,
    )


def interval_difference(b, a):
    if None in b or None in a:
        return None
    return [round(b[i] - a[2 - i], 6) for i in range(3)]


def summary(path):
    contents = path.read_bytes()
    data = list(csv.DictReader(io.StringIO(contents.decode("ascii"))))
    require(len(data) == N * len(ARMS) and tuple(data[0]) == FIELDS, "structure")
    require(
        len({r["calibration_digest"] for r in data}) == len(data), "duplicate history"
    )
    host = json.loads((ROOT / "results/host.json").read_bytes())["p50"]
    ri = ranks()
    out = {
        "scope": "Monte Carlo only, stationary reference model. Intervals cover all ten target quantiles simultaneously under independent histories.",
        "root": SEED,
        "n_per_arm": N,
        "one_based_ranks": ri,
        "interval_order": ["lower", "point", "upper"],
        "sha256": hashlib.sha256(contents).hexdigest(),
    }
    for arm, n in zip(ARMS, (120, 240), strict=True):
        jobs = [r for r in data if r["arm"] == arm]
        require([int(r["job"]) for r in jobs] == list(range(N)), "order")
        require(all(r["fallback"] in ("0", "1") for r in jobs), "fallback")
        out[arm] = {"fallback": sum(int(r["fallback"]) for r in jobs), "methods": {}}
        results = out[arm]["methods"]
        for k in METHODS:
            values = [int(r[k]) for r in jobs]
            require(
                all(0 <= t <= n and (k != METHODS[0] or t in (0, n)) for t in values),
                "stop",
            )
            ordered = sorted((t or math.inf) for t in values)
            points = [
                ordered[idx - 1]
                if idx <= N and math.isfinite(ordered[idx - 1])
                else None
                for idx in ri
            ]
            results[k] = {
                "timeouts": values.count(0),
                "acquisition": points,
                "ready": [ready(host, arm, k, t) for t in points],
            }
        for k in METHODS:
            if k != "range_adapt":
                results[k]["ready_minus_average"] = interval_difference(
                    results[k]["ready"], results["range_adapt"]["ready"]
                )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "trace", type=Path, nargs="?", default=ROOT / "results/validation.csv"
    )
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    if args.generate:
        generate(args.trace, args.workers)
    print(json.dumps(summary(args.trace), indent=2, allow_nan=False))
