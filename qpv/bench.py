"""Measure host components on a repeatable packed workload. No optical hardware."""

import argparse
import gc
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import check

from .core import Stream, _compiled, digest, histogram, log_tick, require, wire
from .design import RATE, ROOT, law
from .lab import TAG, convert
from .policies import calibrate, paper_scale, prepare


def elapsed(fn, *args, **kw):
    now = time.perf_counter_ns()
    output = fn(*args, **kw)
    return (time.perf_counter_ns() - now) / 1.0e9, output


def packed_fixture(rng):
    # One simulated second. Repeated only in throughput tests.
    counts = np.floor(np.asarray(law()) * RATE).astype(int)
    counts[0] += RATE - int(counts.sum())
    symbols = np.repeat(np.arange(32, dtype=np.uint8), counts)
    rng.shuffle(symbols)
    u = rng.integers(0, 2, size=RATE, dtype=np.uint8)
    v = u ^ ((symbols >> 1) & 1)
    return ((symbols & 1) | (u << 1) | (v << 2) | ((symbols >> 2) << 3)).tobytes()


def test_plan(trial_counts, arm, mode, choice, profile):
    tr = calibrate(trial_counts)
    if choice == "paper":
        steps = [paper_scale(tr) if arm == "bounded" else 1000]
        return prepare(
            arm, tr, "constant", "anytime", steps, 0, evidence="packed-replay"
        )
    policy = profile[arm]["constant" if mode == "constant_ns" else mode]
    return prepare(
        arm,
        tr,
        mode,
        "adaptive",
        policy["steps"],
        policy["pseudo"],
        evidence="packed-replay",
    )


def produced(plan, block, count, directory):
    state = Stream(plan)
    base = directory / "output.jsonl"
    with base.open("wb") as f:
        for _ in range(count):
            choice = state.next_choice()
            record = state.take(histogram(block), digest(block), choice)
            f.write(wire(record))
    (directory / "cert.json").write_bytes(wire(state.finish()))


def sample(folder, arm, mode, choice, profile, rng):
    payload = packed_fixture(rng)
    freq = rng.multinomial(150000000, law())
    _compiled.cache_clear()
    log_tick.cache_clear()
    fit, p = elapsed(test_plan, freq, arm, mode, choice, profile)
    (folder / "plan.json").write_bytes(wire(p))
    (folder / "bytes").write_bytes(payload * 21)
    args = (
        folder / "plan.json",
        folder / "output.jsonl",
        folder / "cert.json",
        folder / "bytes",
    )
    short, _ = elapsed(produced, p, payload, 1, folder)
    check.ln_bounds.cache_clear()
    cold, _ = elapsed(check.check, *args)
    hot, _ = elapsed(check.check, *args)
    long, _ = elapsed(produced, p, payload, 21, folder)
    more, _ = elapsed(check.check, *args)
    return dict(
        fit=fit,
        per_block=long / 21,
        first_block=short,
        independent_setup=max(0.0, cold - hot),
        independent_block=more / 21,
        independent_one=cold,
    )


def launch(module):
    subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def benchmark(repeats=7):
    profile = json.loads((ROOT / "data/policy.json").read_text())
    rng = np.random.Generator(np.random.PCG64(160919))
    entries = {}
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as name:
        base = Path(name)
        for arm in ("basic", "bounded"):
            for key, mode, choice in (
                ("paper", "constant", "paper"),
                ("constant", "constant", "adaptive"),
                ("constant_ns", "constant_ns", "adaptive"),
                ("range", "range", "adaptive"),
            ):
                measurements = []
                for j in range(repeats):
                    gc.collect()
                    measurements.append(sample(base, arm, mode, choice, profile, rng))
                entries[arm + "_" + key] = measurements
                print("host samples", arm, key, flush=True)
    boot = [
        {
            "controller": elapsed(launch, "qpv.policies")[0],
            "independent": elapsed(launch, "check")[0],
        }
        for _ in range(repeats)
    ]
    entries["startup"] = boot
    g = json.loads((ROOT / "data/demo.plan").read_text())["geometry"]
    tags = b"".join(
        TAG.pack(i, 1, 1, 0, 0, 0, 0, 1291000, 1429100, 1738800, 1874500, -1, -1)
        for i in range(RATE)
    )
    entries["unoptimized_tags"] = [
        {"per_second": elapsed(convert, tags, 0, g)[0]} for _ in range(repeats)
    ]

    def summaries(agg):
        return {
            k: {term: float(agg([v[term] for v in values])) for term in values[0]}
            for k, values in entries.items()
        }

    return dict(
        host=[platform.system(), platform.release(), platform.machine()],
        python=platform.python_version(),
        numpy=np.__version__,
        repetitions=repeats,
        units="seconds",
        scope="local replay of repeated synthetic packed blocks, no network",
        p50=summaries(statistics.median),
        p90=summaries(lambda v: np.percentile(v, 90)),
        raw=entries,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--repeats", type=int, default=7)
    a = ap.parse_args()
    require(a.repeats > 0, "repeats must be positive")
    (ROOT / "build").mkdir(exist_ok=True)
    a.out.parent.mkdir(exist_ok=True, parents=True)
    a.out.write_text(json.dumps(benchmark(a.repeats), indent=2) + "\n")
