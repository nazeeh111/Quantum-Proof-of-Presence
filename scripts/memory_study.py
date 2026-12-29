"""Frozen simulation of synthetic broadcasts. No clock or optical observations."""

import argparse
import gzip
import io
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import memory_check
from qpv import core, policies
from qpv.core import digest, require, wire
from qpv.design import GATES
from scripts import memory_math as law
from scripts import memory_records as checks
from scripts import memory_source as source
from scripts import memory_stream as stream
from scripts import ports

N = {"finite": 320, "cutoff": 128, "white": 32, "fog": 32, "outages": 32, "stable": 32}
FIRST = 10000
FIXED = (
    "paper_endpoint",
    "paper_stop",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
)
ARMS = stream.RULES + FIXED
DESIGN = json.loads((ROOT / "data/policy.json").read_bytes())
PINS = ROOT / "data/memory.sha256"
ARCHIVE = ROOT / "results/memory-days.json.gz"
CHECKS = (0, 1)
SIZE = law.LOOK


def freeze():
    require(np.__version__ == "2.3.5", "simulation uses NumPy 2.3.5")
    contents = PINS.read_bytes()
    for line in contents.decode("ascii").splitlines():
        expected, name = line.split("  ")
        f = Path(name)
        require(
            not f.is_absolute()
            and ".." not in f.parts
            and digest((ROOT / f).read_bytes()) == expected,
            "input changed " + name,
        )
    return digest(contents)


@cache
def menu(name):
    return ports.table(law.scores(name))


def prepared(case, i, hist):
    require(sum(hist) == SIZE, "calibration")
    selected = law.fit(sum(hist[8:24]))
    tag = f"SIMULATED.broadcast.{case}.{i}"
    fit = policies.calibrate(hist, digest(wire(hist)))
    p = policies.policies(
        "bounded",
        fit,
        DESIGN,
        source=tag,
        job=tag,
        block=SIZE,
        expected_slots=law.HORIZON - SIZE,
    )
    for k in FIXED:
        plan = p[k]
        require(
            plan["geometry"] == GATES
            and plan["source_sha256"] == fit.sha
            and plan["slots"] == plan["attempt"] == 1
            and plan["arm"] == "bounded"
            and plan["block"] == SIZE,
            "matched conditions",
        )
    require(
        p["paper_endpoint"] == dict(p["paper_stop"], schedule="endpoint"), "reference"
    )
    return selected, p, fit.fallback


def ordered(a, rows, calibrated):
    if a == "cover":
        seq = []
        for label, col, swap in (
            ("plain", 1, False),
            ("directed", 1, False),
            ("directed", 0, False),
            ("directed", 0, True),
        ):
            logs, _ = menu(label)
            if swap:
                logs = [logs[law.swap(j)] for j in range(32)]
            require(SIZE * max(map(abs, logs)) < 2**63, "cover packet overflow")
            seq.append((rows[:, col] @ np.array(logs, dtype=np.int64)).tolist())
        totals = [0] * 4
        limits = [
            66 * core.log_tick(2, 1, True) + law.BOUND * menu(name)[1]
            for name in ("plain", "directed", "directed", "directed")
        ]
        for k, inc in enumerate(zip(*seq, strict=True), 2):
            for r in range(4):
                totals[r] += inc[r]
            if any(t >= h for t, h in zip(totals, limits, strict=True)):
                return k * SIZE, totals
        return 0, totals
    which = {
        "untuned": "plain",
        "always_directed": "directed",
        "symmetric": "average",
    }.get(a, calibrated)
    col = 0 if a in ("symmetric", "locked") else 2 if a == "delayed" else 1
    ticks, slope = menu(which)
    require(SIZE * max(abs(w) for w in ticks) < 2**63, "packet overflow")
    # Only the within-packet dot product has fixed width. No future
    # packet controls any direction, calibration or earlier crossing.
    changes = (rows[:, col] @ np.array(ticks, dtype=np.int64)).tolist()
    threshold = law.TICKS + law.BOUND * slope
    total = 0
    for k, increment in enumerate(changes, 2):
        total += increment
        if total >= threshold:
            return k * SIZE, total
    return 0, total


def compare(case, i, stats):
    require(
        stats.shape[1:] == (3, 32)
        and np.all(stats[:, 0].sum(axis=1) == SIZE)
        and np.all(stats[:, 1:].sum(axis=2) <= SIZE),
        "sufficient statistics",
    )
    selected, p, fallback = prepared(case, i, stats[0, 0].tolist())
    answers = {}
    ticks = {}
    switches = {}
    for a in stream.RULES:
        answers[a], ticks[a] = ordered(a, stats[1:], selected)
    for a in FIXED:
        k, count, paid = policies.simulate_score(p[a], stats[1:, 0])
        answers[a] = (k + 1) * SIZE if k else 0
        switches[a] = count
        ticks[a] = paid
    return (
        selected,
        fallback,
        answers,
        switches,
        digest(wire([ticks, {a: p[a] for a in FIXED}])),
    )


def raw_control(case, i, stats, data, which="predict", cap=None):
    count = cap or len(data)
    require(count == len(data), "raw control length")
    p = stream.plan(which, f"SIMULATED.broadcast.{case}.{i}", cap=count)
    prefix = io.BytesIO()
    result = stream.consume(p, io.BytesIO(data), prefix)
    prefix.seek(0)
    pin = digest(wire(p))
    memory_check.verify(p, pin, prefix, wire(result))
    selection = law.fit(int(stats[0, 0, 8:24].sum()))
    hit, score = ordered(which, stats[1 : count // SIZE], selection)
    require(
        (result["consumed"] if result["status"] == "CROSSING" else 0) == hit
        and result["lower_log_ticks"] == (score if which == "cover" else [score]),
        "raw and fast paths differ",
    )
    return [pin, digest(wire(result))]


def fast_identity(api, case, i, stats, hit):
    """Check the same service as the host using a separate source engine."""
    n = hit or law.HORIZON
    if n <= 4_000_000:
        part, _, raw = source.collect(api, case, i, n, True, 60001)
        require(np.array_equal(part, stats[: n // SIZE]), "prefix disagreement")
        feed = io.BytesIO(raw.tobytes())
    else:
        from scripts.memory_vectors import Source

        feed = Source(case, i)
    p = stream.plan("predict", f"SIMULATED.broadcast.{case}.{i}")
    packed = io.BytesIO()
    result = stream.consume(p, feed, packed)
    require(
        result["consumed"] == n and (result["status"] == "CROSSING") == bool(hit),
        "service mismatch",
    )
    packed.seek(0)
    blob = wire(result)
    pin = digest(wire(p))
    memory_check.verify(p, pin, packed, blob)
    return [pin, result["raw_sha256"], digest(blob)]


def sample(api, case, i, chunk=250000):
    stats, record, _ = source.collect(api, case, i, chunk=chunk)
    selected, fallback, answers, switches, stamp = compare(case, i, stats)
    entry = {
        "id": i,
        "calibration": stats[0, 0].tolist(),
        "selected": selected,
        "fallback": bool(fallback),
        "slots": [answers[a] for a in ARMS],
        "changes": [switches[a] for a in FIXED],
        "source": record,
        "scores_and_plans_sha256": stamp,
    }
    if case == "finite":
        entry["fast_identity"] = fast_identity(api, case, i, stats, answers["predict"])
    if i - FIRST in CHECKS:
        stop = 1_000_000
        short, _, raw = source.collect(api, case, i, stop, keep=True, chunk=11307)
        require(np.array_equal(short, stats[: stop // SIZE]), "chunk boundary changes")
        entry["raw_control"] = raw_control(case, i, short, raw.tobytes())
    return entry


def suite(pin, rows):
    return wire(
        {
            "schema": "simulated-broadcast/1",
            "freeze": pin,
            "seed": source.SEED,
            "arms": list(ARMS),
            "cases": {
                name: [rows[name, i] for i in range(FIRST, FIRST + n)]
                for name, n in N.items()
            },
        }
    )


def shard(folder, case, i):
    return folder / f"{case}.{i}.json"


def generate(folder, case, ids, pin):
    with source.compiled() as api:
        for i in ids:
            path = shard(folder, case, i)
            if path.exists():
                data = core.parse(path.read_bytes())
                require(
                    data["freeze"] == pin
                    and data["case"] == case
                    and data["row"]["id"] == i,
                    "different partial input",
                )
                checks.shape(data["row"], case, i)
                require(set(data) == {"row", "case", "freeze"}, "partial fields")
                continue
            row = sample(api, case, i)
            checks.shape(row, case, i)
            payload = wire({"case": case, "freeze": pin, "row": row})
            # Complete bytes before publication. Preserve a torn file for inspection.
            tmp = path.with_suffix(f".{os.getpid()}.part")
            with tmp.open("xb") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.link(tmp, path)
            tmp.unlink()
            if (i - FIRST + 1) % 8 == 0:
                print("Completed simulation", case, i, flush=True)
    require(freeze() == pin, "inputs changed during calculation")


def read_all(folder, pin):
    rows = {}
    for case, n in N.items():
        for i in range(FIRST, FIRST + n):
            data = core.parse(shard(folder, case, i).read_bytes())
            require(
                data["freeze"] == pin
                and data["case"] == case
                and data["row"]["id"] == i,
                "partial mismatch",
            )
            checks.shape(data["row"], case, i)
            require(set(data) == {"row", "case", "freeze"}, "partial fields")
            rows[case, i] = data["row"]
    return suite(pin, rows)


def fresh(case, ids, expected):
    # Deliberately bypass every checkpoint and change buffer boundaries.
    with source.compiled() as api:
        for i in ids:
            record = sample(api, case, i, 113_303)
            require(
                wire(record) == wire(expected[i - FIRST]),
                f"different {case} history {i}",
            )
            if (i - FIRST + 1) % 16 == 0:
                print("Fresh simulation", case, i, flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--verify", type=Path, help="independently regenerate without using checkpoints"
    )
    choice.add_argument("--development", action="store_true")
    choice.add_argument(
        "--generate",
        type=Path,
        help="simulation checkpoints, no measurement or live service",
    )
    cli.add_argument("--workers", type=int, default=1, choices=range(1, 5))
    cli.add_argument("--seal", type=Path, help="new release file, otherwise compare")
    opt = cli.parse_args()
    if opt.development:
        require(not opt.seal, "cannot release a control")
        with source.compiled() as api:
            for k, case in enumerate(N):
                a = sample(api, case, 901 + k)
                print(
                    case, a["id"], a["selected"], a["fallback"], a["slots"], flush=True
                )
        return
    pin = freeze()
    require(checks.CASES == N and checks.METHODS == ARMS, "roster")
    if opt.verify:
        require(not opt.seal, "no write during regeneration")
        histories = checks.histories(opt.verify)
        with ProcessPoolExecutor(opt.workers) as pool:
            jobs = [
                pool.submit(
                    fresh,
                    case,
                    range(FIRST + k, FIRST + n, opt.workers),
                    histories[case],
                )
                for case, n in N.items()
                for k in range(opt.workers)
            ]
            for job in jobs:
                job.result()
        require(freeze() == pin, "freeze changed during regeneration")
        print(
            "Reproduced all",
            sum(N.values()),
            "histories from seeds without checkpoints.",
        )
        return
    home = opt.generate
    home.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(opt.workers) as pool:
        jobs = []
        for case, n in N.items():
            for k in range(opt.workers):
                indices = range(FIRST + k, FIRST + n, opt.workers)
                jobs.append(pool.submit(generate, home, case, indices, pin))
        for job in jobs:
            job.result()
    require(freeze() == pin, "freeze mismatch")
    raw = read_all(home, pin)
    print(len(raw), "uncompressed bytes", digest(raw), flush=True)
    if opt.seal:
        with opt.seal.open("xb") as f:
            f.write(gzip.compress(raw, mtime=0))
    else:
        require(gzip.decompress(ARCHIVE.read_bytes()) == raw, "different simulation")
        print("Reproduced", sum(N.values()), "full histories.")


if __name__ == "__main__":
    main()
