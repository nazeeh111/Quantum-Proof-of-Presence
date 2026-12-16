"""Development-only menu search. No experimental files or final seed are used."""

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from .models import day
from .policies import prepare, simulate_score

DEV_SEED = 160919
PROFILES = {
    "basic": {
        "constant": [
            [600, 750, 900],
            [700, 825, 950],
            [800, 900, 1000],
            [850, 975, 1100],
        ],
        "range": [[600, 750, 900], [700, 825, 950], [800, 900, 1000], [850, 975, 1100]],
    },
    "bounded": {
        "constant": [
            [350, 450, 550],
            [400, 500, 600],
            [475, 575, 675],
            [500, 625, 750],
        ],
        "range": [[450, 550, 650], [500, 625, 750], [575, 675, 775], [650, 750, 850]],
    },
}
# Strong comparator suggested in independent pre-evaluation review.
PROFILES["basic"]["constant_ns"] = PROFILES["basic"]["constant"]
PROFILES["bounded"]["constant_ns"] = [
    [375, 475, 575],
    [425, 550, 675],
    [500, 625, 750],
    [575, 700, 825],
]
MODES = ("constant", "range", "constant_ns")
PSEUDO = [1000000, 15000000, 60000000]


def grid(arm, mode):
    return [(s, m) for s in PROFILES[arm][mode] for m in PSEUDO]


def run_job(job):
    arm, regime, d = job
    ans = []
    for tr, frames, _, _ in day(DEV_SEED, d, arm, regime, 16):
        times = []
        for mode in MODES:
            for stairs, m in grid(arm, mode):
                p = prepare(arm, tr, mode, "adaptive", stairs, m)
                t, _, _ = simulate_score(p, frames)
                times.append(t)
        ans.append(times)
    return arm, regime, ans


def select(rows, arm, mode):
    n = 120 if arm == "basic" else 240
    i = sum(len(grid(arm, m)) for m in MODES[: MODES.index(mode)])
    options = []
    for j, (steps, pseudo) in enumerate(grid(arm, mode)):
        values = np.array([r[i + j] for r in rows])
        # Empirical unconditional target. An unreachable target ranks behind all hits.
        times = np.where(values == 0, n + 1, values)
        q = int(sorted(times)[math.ceil(0.97725 * len(times)) - 1])
        failures = int((values == 0).sum())
        options.append(
            dict(
                steps=steps,
                pseudo=pseudo,
                fail=failures,
                target_s=q if q <= n else None,
                restricted_sum_s=int(np.minimum(times, n).sum()),
            )
        )

    def loss(x):
        return (x["target_s"] or n + 1, x["fail"], x["restricted_sum_s"])

    return min(options, key=loss), options


def train(workers, days=16):
    samples = {"basic": [], "bounded": []}
    jobs = [
        (a, r, d) for a in samples for r in ("reference", "drift") for d in range(days)
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, (arm, _, results) in enumerate(pool.map(run_job, jobs)):
            samples[arm].extend(results)
            if i % 8 == 7:
                print("development days", i + 1, "/", len(jobs), flush=True)
    config = {}
    trace = {"seed": DEV_SEED, "days_per_regime": days, "instances_per_day": 16}
    for arm, rows in samples.items():
        trace[arm], config[arm] = {}, {}
        for mode in MODES:
            item, candidates = select(rows, arm, mode)
            config[arm][mode] = {k: item[k] for k in ("steps", "pseudo")}
            trace[arm][mode] = candidates
    return config, trace


def main():
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    config, history = train(args.workers)
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out / "policy.json").write_text(json.dumps(config, indent=2) + "\n")
    (args.out / "tuning.json").write_text(json.dumps(history, indent=2) + "\n")
    print(config)


if __name__ == "__main__":
    main()
