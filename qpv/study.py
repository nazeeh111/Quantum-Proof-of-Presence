"""Paired simulation, elapsed time and dependence-aware uncertainty. No physical inference."""

import argparse
import csv
import gzip
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .core import require
from .design import ROOT
from .models import day
from .policies import policies, simulate_score

SEED = 241007
DAYS = 64
GROUPS = 32
REPS = 2000
ARMS = ("basic", "bounded")
ENVIRONMENTS = ("reference", "drift", "stress")
MAIN = "range_adapt"
PAIRED = (
    "paper_endpoint",
    "paper_stop",
    "constant_adapt",
    "constant_ns",
    "constant_ns_tuned",
    "constant_ns_stop",
    "range_fixed",
)
METHODS = (
    "paper_endpoint",
    "paper_stop",
    "constant_adapt",
    "constant_ns",
    "constant_ns_tuned",
    "constant_ns_stop",
    "mean_floor",
    "range_same_menu",
    MAIN,
    "range_fixed",
    "range_endpoint",
    "no_recent_cal",
    "minute_looks",
)
TARGET = 0.97725


def score_day(task):
    arm, regime, idx, design, seed, groups = task
    entries = []
    for group, (tr, frames, faults, cal) in enumerate(
        day(seed, idx, arm, regime, groups)
    ):
        pset = policies(arm, tr, design)
        row = [arm, regime, idx, group, cal, faults, int(tr.fallback)]
        for method in METHODS:
            if method == "minute_looks":
                p = {**pset[MAIN], "block": 15_000_000}
                frame = frames.reshape(-1, 60, 32).sum(axis=1)
                i, switches, _ = simulate_score(p, frame)
                i *= 60
            else:
                i, switches, _ = simulate_score(pset[method], frames)
            row.extend([i, switches])
        entries.append(row)
    return entries


def generate(out, workers):
    """Each day is a complete independent job with its own indexed random stream."""
    design = json.loads((ROOT / "data/policy.json").read_text())
    jobs = [
        (arm, regime, j, design, SEED, GROUPS)
        for arm in ARMS
        for regime in ENVIRONMENTS
        for j in range(DAYS)
    ]
    fields = ["arm", "scenario", "day", "instance", "cal_s", "outages", "fallback"]
    for m in METHODS:
        fields.extend([m, m + "_changes"])
    out.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, rows in enumerate(pool.map(score_day, jobs)):
            name = out / ("%s-%s-%03d.csv" % tuple(jobs[i][:3]))
            with name.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(fields)
                writer.writerows(rows)
            if (i + 1) % 8 == 0:
                print(f"{i + 1}/{len(jobs)} days", flush=True)
    merge(out)


def merge(out):
    files = [
        out / f"{a}-{r}-{j:03d}.csv"
        for a in ARMS
        for r in ENVIRONMENTS
        for j in range(DAYS)
    ]
    payload = []
    for file in files:
        block = file.read_bytes().splitlines()
        require(len(block) == GROUPS + 1, "incomplete simulation")
        payload.extend(block if not payload else block[1:])
    (out / "simulation.csv.gz").write_bytes(
        gzip.compress(b"\n".join(payload) + b"\n", mtime=0)
    )


def load(path):
    with gzip.open(path, "rt") as f:
        rows = list(csv.DictReader(f))
    require(
        len(rows) == len(ARMS) * len(ENVIRONMENTS) * GROUPS * DAYS,
        "incomplete simulation",
    )
    for a in ARMS:
        for regime in ENVIRONMENTS:
            selected = [r for r in rows if r["arm"] == a and r["scenario"] == regime]
            require(
                [(int(r["day"]), int(r["instance"])) for r in selected]
                == [(i, j) for i in range(DAYS) for j in range(GROUPS)],
                "order",
            )
            yield (
                a,
                regime,
                {
                    k: np.array([int(r[k]) for r in selected]).reshape(DAYS, GROUPS)
                    for k in selected[0]
                    if k not in ("arm", "scenario")
                },
            )


def times(host, arm, method, horizon, cal_s, case):
    """Return elapsed time on a packed one-second streaming pipeline, indexed by acquired s.
    Event recurrences, including queueing, are deterministic sensitivity assumptions.
    """
    warm = case == "warm"
    slow = case == "slow_link"
    long_boot = case == "long_start"
    per_job = case == "shared32"
    repeats = 32 if per_job else 1
    group = (
        "paper"
        if method.startswith("paper")
        else "constant"
        if method == "constant_adapt"
        else "range"
    )
    if method.startswith("constant_ns"):
        group = "constant_ns"
    model = host[arm + "_" + group]
    if case == "matched_cpu":
        entries = [v for k, v in host.items() if k.startswith(arm + "_")]
        model = {k: max(e[k] for e in entries) for k in entries[0]}
    # Use the three-table measurement as an upper proxy for setting up fixed range.
    t0 = 0.0 if warm else (600.0 if long_boot else 30.0)
    setup = 0.0 if warm else host["startup"]["controller"]
    open_link = 0.0 if warm else 5.0
    bandwidth = 125000 if slow else 10000000
    service = 250000 / bandwidth
    latency = 0.002
    fit = 0.0 if method == "no_recent_cal" else model["fit"]
    cpu = model["per_block"]
    calibration = 0 if warm or method == "no_recent_cal" else cal_s
    # Start from the first second. The two queues can work concurrently.
    sent = open_link
    processed = setup
    if calibration:
        # Completion in a deterministic tandem queue. No exponential service assumption.
        first_sent = max(t0 + 1, open_link) + service
        sent = first_sent + (calibration - 1) * max(1.0, service)
        processed = max(
            setup + calibration * cpu,
            first_sent + latency + cpu + (calibration - 1) * max(1.0, service, cpu),
        )
    initial = max(t0 + calibration, processed) + fit
    if per_job:
        initial = fit + (initial - fit) / repeats
    # Recheck from the beginning after the stop. Cached per-block cost + fresh setup.
    checker = (0.0 if warm else host["startup"]["independent"]) + model[
        "independent_setup"
    ]
    if per_job:
        checker -= host["startup"]["independent"] * (1 - 1 / repeats)
    # A new job's link is ready at the test epoch, except possibly if no startup is charged.
    sent = initial
    processed = initial
    values = [initial]
    auditor = initial + checker
    for sec in range(1, horizon + 1):
        sent = max(initial + sec, sent) + service
        processed = max(sent + latency, processed) + cpu
        if case == "pipeline":
            auditor = max(auditor, processed) + model["independent_block"]
            values.append(auditor)
        else:
            values.append(processed + checker + sec * model["independent_block"])
    return np.array(values)


def percentile(x, p):
    """Inverted empirical CDF, including atoms at +infinity."""
    return sorted(x)[math.ceil(p * len(x)) - 1]


def finite(value):
    return round(float(value), 6) if np.isfinite(value) else None


def interval(x):
    return [finite(percentile(x, p)) for p in (0.025, 0.975)]


def quantiles(samples, weights):
    """Quantile of times for each paired resampling of whole days. Include infinities."""
    ndays, width = samples.shape
    if not weights.size:
        return np.empty(0)
    support, idx = np.unique(samples, return_inverse=True)
    freq = np.zeros((ndays, len(support)), dtype=np.int32)
    np.add.at(freq, (np.repeat(np.arange(ndays), width), idx.ravel()), 1)
    counts = weights @ np.cumsum(freq, axis=1)
    return support[(counts >= math.ceil(TARGET * width * ndays)).argmax(axis=1)]


def curve(cross, weights, horizon):
    """One point per possible acquisition look. Pointwise day-bootstrap intervals."""
    hist = np.array([np.bincount(row, minlength=horizon + 1)[1:] for row in cross])
    day_cdf = np.cumsum(hist, axis=1)
    n = cross.size
    boots = (weights @ day_cdf) / n
    limits = np.quantile(boots, [0.025, 0.975], axis=0, method="inverted_cdf")
    return day_cdf.sum(axis=0) / n, limits, boots[:, -1]


def cost_table(host, arm, method, horizon, cal, cross, case):
    endtime = np.empty(cross.shape, float)
    used = np.empty(cross.shape, float)
    for seconds in np.unique(cal):
        mask = cal == seconds
        t = times(host, arm, method, horizon, int(seconds), case)
        endtime[mask] = t[np.where(cross[mask] > 0, cross[mask], horizon)]
        used[mask] = t[horizon]
    hitting = np.where(cross > 0, endtime, np.inf)
    return hitting, endtime, used


def elapsed_curve(times, weights):
    """Exact support of the unconditional projected CDF for heterogeneous calibrations."""
    bins, indices = np.unique(times, return_inverse=True)
    ndays, width = times.shape
    freq = np.zeros((ndays, len(bins)), dtype=np.int32)
    np.add.at(freq, (np.repeat(np.arange(ndays), width), indices.ravel()), 1)
    by_day = np.cumsum(freq, axis=1)
    bootstrap = weights @ by_day
    low, high = np.quantile(bootstrap, [0.025, 0.975], axis=0, method="inverted_cdf")
    yield [0, 0, 0, 0, 0]
    for sec, n, l, h in zip(bins, by_day.sum(axis=0), low, high, strict=True):
        if np.isfinite(sec):
            yield [
                round(float(sec), 6),
                int(n),
                n / times.size,
                l / times.size,
                h / times.size,
            ]


def summarize(trace, bench, out):
    host = json.loads(bench.read_text())["p50"]
    out.mkdir(exist_ok=True, parents=True)
    final = {}
    with (
        (out / "curves.csv").open("w", newline="") as f,
        (out / "elapsed.csv").open("w", newline="") as timed,
    ):
        cw = csv.writer(timed)
        cw.writerow(
            [
                "arm",
                "regime",
                "method",
                "case",
                "elapsed_s",
                "accepted",
                "fraction",
                "cluster_lo",
                "cluster_hi",
            ]
        )
        writer = csv.writer(f)
        writer.writerow(
            [
                "arm",
                "regime",
                "method",
                "acquired_s",
                "warm_s",
                "cold_600cal_s",
                "amortized_32_s",
                "accepted",
                "fraction",
                "cluster_lo",
                "cluster_hi",
            ]
        )
        for j, (arm, regime, data) in enumerate(load(trace)):
            h = 120 if arm == "basic" else 240
            rng = np.random.default_rng(np.random.SeedSequence([SEED, 701, j]))
            weights = rng.multinomial(DAYS, np.ones(DAYS) / DAYS, size=REPS)
            results = {}
            cached = {}
            for m in METHODS:
                hits = data[m]
                require(hits.min() >= 0 and hits.max() <= h, "duration out of range")
                fhat, ci, boots = curve(hits, weights, h)
                axes = [
                    times(host, arm, m, h, 600, case)
                    for case in ("warm", "cold", "shared32")
                ]
                for i in range(h):
                    writer.writerow(
                        [
                            arm,
                            regime,
                            m,
                            i + 1,
                            *[round(axis[i + 1], 6) for axis in axes],
                            int(round(fhat[i] * hits.size)),
                            fhat[i],
                            ci[0, i],
                            ci[1, i],
                        ]
                    )
                hz = np.where(hits > 0, hits, np.inf)
                qt = quantiles(hz, weights)
                window = {
                    "target_s": finite(percentile(hz.ravel(), TARGET)),
                    "target_ci": interval(qt),
                    "timeout": int((hits == 0).sum()),
                    "days_with_failure": int(np.any(hits == 0, axis=1).sum()),
                    "zero_failures_95pct_upper_day_failure": 1 - 0.05 ** (1 / DAYS)
                    if np.all(hits > 0)
                    else None,
                    "accepted": int((hits > 0).sum()),
                    "success": float(fhat[-1]),
                    "success_ci": interval(boots),
                    "mean_changes": float(data[m + "_changes"].mean()),
                    "changed": int((data[m + "_changes"] > 0).sum()),
                }
                costs = {}
                for case in (
                    "warm",
                    "cold",
                    "shared32",
                    "slow_link",
                    "long_start",
                    "pipeline",
                    "matched_cpu",
                ):
                    arrival, spent, limit = cost_table(
                        host, arm, m, h, data["cal_s"], hits, case
                    )
                    costs[case] = {
                        "q": finite(percentile(arrival.ravel(), TARGET)),
                        "mean_spent": round(float(spent.mean()), 6),
                        "mean_deadline": round(float(limit.mean()), 6),
                    }
                    if case in ("cold", "warm", "pipeline", "shared32"):
                        for record in elapsed_curve(arrival, weights):
                            cw.writerow([arm, regime, m, case, *record])
                    if case in ("cold", "warm"):
                        boot_q = quantiles(arrival, weights)
                        costs[case]["ci"] = interval(boot_q)
                        cached[m, case] = (
                            boot_q,
                            weights @ spent.mean(axis=1) / DAYS,
                            boots,
                        )
                results[m] = {**window, "time": costs}
            paired = {}
            for ref in PAIRED:
                paired[ref] = {}
                for case in ("cold", "warm"):
                    u, t, b = cached[MAIN, case]
                    v, s, d = cached[ref, case]
                    both = np.isfinite(u) & np.isfinite(v)
                    # Never discard nonattainers for a headline estimate.
                    gain = None
                    q0 = results[ref]["time"][case]["q"]
                    q1 = results[MAIN]["time"][case]["q"]
                    if q0 is not None and q1 is not None:
                        gain = round(q0 - q1, 6)
                    paired[ref][case] = {
                        "gain_s": gain,
                        "both_finite_draws": int(both.sum()),
                        "range_only": int((np.isfinite(u) & ~np.isfinite(v)).sum()),
                        "other_only": int((~np.isfinite(u) & np.isfinite(v)).sum()),
                        "neither": int((~np.isfinite(u) & ~np.isfinite(v)).sum()),
                        "gain_interval_if_all_finite": interval(v - u)
                        if both.all()
                        else None,
                        "spent_reduction_ci": interval(s - t),
                        "success_difference_ci": interval(b - d),
                    }
            final[arm + "_" + regime] = {
                "instances": DAYS * GROUPS,
                "days": DAYS,
                "outage_minutes": int(data["outages"].sum()),
                "fallbacks": int(data["fallback"].sum()),
                "methods": results,
                "paired_vs": paired,
            }
    for label in ("curves", "elapsed"):
        (out / (label + ".csv.gz")).write_bytes(
            gzip.compress((out / (label + ".csv")).read_bytes(), mtime=0)
        )
    (out / "simulation.json").write_text(
        json.dumps(final, indent=2, allow_nan=False) + "\n"
    )


def empirical(endpoint_report):
    """Uncertainty conditional on the one available sequence, not IID trials."""
    results = {}
    for arm, step in zip(ARMS, (2, 4)):
        stats = endpoint_report[arm]
        indicators = np.ones(stats["n"], dtype=int)
        indicators[np.array(stats["failure_ordinals_1based"], dtype=int) - 1] = 0
        n = len(indicators)
        require(
            int(indicators.sum()) == stats["accepted"], "endpoint table inconsistent"
        )
        length = math.ceil(10 / step) + 1
        record = {"rate": float(indicators.mean()), "n": n, "nominal_s": step * 60}
        for ell in (length, 2 * length):
            rng = np.random.default_rng(np.random.SeedSequence([SEED, n, ell]))
            starts = rng.integers(n, size=(REPS, math.ceil(n / ell)))
            indices = (starts[:, :, None] + np.arange(ell)) % n
            means = indicators[indices.reshape(REPS, -1)[:, :n]].mean(axis=1)
            record[f"circular_{ell}_ci"] = interval(means)
        results[arm] = record
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--bench", type=Path, default=ROOT / "results/host.json")
    ap.add_argument("--trace", type=Path)
    args = ap.parse_args()
    if args.generate:
        generate(args.folder, args.workers)
    summarize(args.trace or args.folder / "simulation.csv.gz", args.bench, args.folder)
