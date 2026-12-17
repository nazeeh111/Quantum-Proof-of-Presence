"""Post-evaluation check of all main and replication simulation certificates.

The two optimization studies are frozen. Regenerate their model days, then
use the stream and standalone checker. Do not call the batch scoring routine.
"""

import argparse
import csv
import gzip
import hashlib
import json
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import verify, wire
from qpv.models import day
from qpv.policies import policies
from qpv.reproduce import verify_freeze
from qpv.study import ARMS, DAYS, ENVIRONMENTS, GROUPS, METHODS, SEED
from scripts import validation

STUDY = ROOT / "results/simulation.csv.gz"
REPEAT = ROOT / "results/validation.csv"
RECEIPT = ROOT / "results/certificates.json"
DOMAIN = b"bell-xor/all-certificates/v1\x00"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sources():
    return {
        str(p.relative_to(ROOT)): sha(p.read_bytes())
        for p in (
            STUDY,
            REPEAT,
            ROOT / "data/freeze.sha256",
            ROOT / "check.py",
            ROOT / "scripts/validation.py",
            Path(__file__).resolve(),
        )
    }


def batches():
    """Each primary batch is one model day. Replication batches span 32 fresh days."""
    with gzip.open(STUDY, "rt") as f:
        primary = iter(csv.DictReader(f))
        for arm in ARMS:
            for scenario in ENVIRONMENTS:
                for d in range(DAYS):
                    rows = [next(primary) for _ in range(GROUPS)]
                    for j, r in enumerate(rows):
                        require(
                            (r["arm"], r["scenario"], int(r["day"]), int(r["instance"]))
                            == (arm, scenario, d, j),
                            "primary order",
                        )
                    yield ("primary", arm, scenario, d), rows
        require(next(primary, None) is None, "extra primary job")
    with REPEAT.open() as f:
        other = csv.DictReader(f)
        require(tuple(other.fieldnames) == validation.FIELDS, "replication columns")
        for arm in validation.ARMS:
            for i in range(0, validation.N, GROUPS):
                rows = [next(other) for _ in range(GROUPS)]
                for j, r in enumerate(rows):
                    require(
                        (r["arm"], int(r["job"])) == (arm, i + j), "replication order"
                    )
                yield ("replication", arm, "reference", i), rows
        require(next(other, None) is None, "extra replication job")


def measures(key, rows):
    primary = key[0] == "primary"
    methods = METHODS if primary else validation.METHODS
    horizon = 120 if key[1] == "basic" else 240
    misses = frames = 0
    for r in rows:
        for m in methods:
            stop = int(r[m])
            unit = 60 if m == "minute_looks" else 1
            require(0 <= stop <= horizon and stop % unit == 0, "impossible look")
            misses += stop == 0
            frames += (stop or horizon) // unit
    return len(rows) * len(methods), misses, frames


def replay_one(plan, bins, files):
    a, t, c = files
    enrolled = check.canonical(plan)
    a.write_bytes(enrolled)
    with t.open("wb") as out:
        cert = verify(plan, ((b, None) for b in bins), out)
    c.write_bytes(wire(cert))
    checked = check.check(a, t, c, pin=sha(enrolled))
    require(checked["reason"] != "premature-eof", "short simulation")
    prev = None
    changes = 0
    with t.open("rb") as trace:
        for i, line in enumerate(trace):
            frame = json.loads(line)
            require(frame["counts"] == bins[i], "wrong source prefix")
            changes += prev is not None and frame["choice"] != prev
            prev = frame["choice"]
    step = 0
    if checked["status"] == "CROSSING":
        step, rem = divmod(checked["consumed"], 250000)
        require(rem == 0 and step > 0, "partial look")
    return step, changes, checked["frames"], sha(check.canonical(checked))


def run_batch(task):
    folder, key, rows = task
    section, arm, scenario, offset = key
    primary = section == "primary"
    design = json.loads((ROOT / "data/policy.json").read_bytes())
    files = [folder / f"{os.getpid()}.{s}" for s in ("plan", "trace", "cert")]
    if primary:
        experiments = day(SEED, offset, arm, scenario, GROUPS)
    else:
        experiments = (
            next(day(validation.SEED, offset + j, arm, scenario, 1))
            for j in range(len(rows))
        )
    root = hashlib.sha256(DOMAIN + check.canonical(key))
    count = missed = frames = 0
    for j, (r, (tr, bins, faults, duration)) in enumerate(
        zip(rows, experiments, strict=True)
    ):
        require(int(r["fallback"]) == int(tr.fallback), "calibration fallback")
        if primary:
            require(
                (int(r["cal_s"]), int(r["outages"])) == (duration, faults),
                "calibration time or outage",
            )
        else:
            require(
                (r["calibration_digest"], duration, faults) == (tr.sha, 600, 0),
                "replication history",
            )
        plans = policies(arm, tr, design)
        methods = METHODS if primary else validation.METHODS
        seconds = bins.tolist()
        if primary:
            plans["minute_looks"] = {**plans["range_adapt"], "block": 15000000}
            minutes = bins.reshape(-1, 60, 32).sum(axis=1).tolist()
        for name in methods:
            data = minutes if name == "minute_looks" else seconds
            stop, switches, consumed, digest = replay_one(plans[name], data, files)
            require(stop == int(r[name]), f"stop mismatch {key} {j} {name}")
            if primary:
                require(
                    switches == int(r[name + "_changes"]),
                    f"choices mismatch {key} {j} {name}",
                )
            root.update(check.canonical([j, name, stop, switches, digest]))
            count += 1
            missed += stop == 0
            frames += consumed
    require((count, missed, frames) == measures(key, rows), "wrong batch totals")
    return [*key, count, missed, frames, root.hexdigest()]


def summary(inputs, groups, receipts):
    stats = {}
    aggregate = hashlib.sha256(DOMAIN + check.canonical(inputs))
    for (key, rows), r in zip(groups, receipts, strict=True):
        count, missed, frames = measures(key, rows)
        require(
            r[:-1] == [*key, count, missed, frames]
            and len(r[-1]) == 64
            and bytes.fromhex(r[-1]).hex() == r[-1],
            "invalid receipt",
        )
        aggregate.update(check.canonical(r))
        s = stats.setdefault(
            key[0], {"jobs": 0, "checks": 0, "timeouts": 0, "frames": 0}
        )
        s["jobs"] += len(rows)
        s["checks"] += count
        s["timeouts"] += missed
        s["frames"] += frames
    return {
        "scope": "Post-evaluation consistency of simulated streams. No physical or security inference.",
        "inputs": inputs,
        "totals": stats,
        "root_sha256": aggregate.hexdigest(),
        "columns": [
            "sample",
            "arm",
            "scenario",
            "day_or_first_job",
            "checks",
            "timeouts",
            "frames",
            "root_sha256",
        ],
        "batches": receipts,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=2)
    how = ap.add_mutually_exclusive_group()
    how.add_argument(
        "--summary-only",
        action="store_true",
        help="verify counts and receipt structure only",
    )
    how.add_argument("--batch", type=int, help="replay one zero-based batch")
    how.add_argument(
        "--write", type=Path, help="create a new receipt after a complete replay"
    )
    args = ap.parse_args()
    verify_freeze()
    inputs = sources()
    groups = list(batches())
    want = json.loads(RECEIPT.read_bytes()) if not args.write else None
    if want is not None:
        require(inputs == want["inputs"], "inputs differ from enrolled versions")
    if args.summary_only:
        results = want["batches"]
    else:
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(
            dir=ROOT / "build", ignore_cleanup_errors=True
        ) as tmp:
            folder = Path(tmp)
            if args.batch is not None:
                require(0 <= args.batch < len(groups), "batch index")
                result = run_batch((folder, *groups[args.batch]))
                require(
                    result == want["batches"][args.batch], "certificate batch differs"
                )
                print(result)
                return
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                results = []
                for j, r in enumerate(
                    pool.map(run_batch, ((folder, *g) for g in groups)), 1
                ):
                    results.append(r)
                    if want is not None:
                        require(
                            r == want["batches"][j - 1],
                            f"certificate batch {j - 1} differs",
                        )
                    print(j, "/", len(groups), *r, flush=True)
    require(inputs == sources(), "changed input")
    report = summary(inputs, groups, results)
    if args.write:
        with args.write.open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
    else:
        require(report == want, "certificate manifest differs")
    print(
        "Receipt only" if args.summary_only else "Independently checked streams",
        report["totals"],
        report["root_sha256"],
    )


if __name__ == "__main__":
    main()
