"""Checkpoint the costly, deterministic part of a Bell-XOR/2 audit.

No live attempts. A cached batch is a local consistency record, never proof
that somebody ran the code. The original all-at-once audit remains available.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import platform
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager, nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STAGES = ("development", "evaluation", "replication", "certificates")
SCHEMA = "bell-offline-audit/1"
SIZES = (64, 384, 256, 512)
BUILD = ROOT / "build"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def encode(x):
    return (
        json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def workspace(name):
    require(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name), "use a short run name"
    )
    path = BUILD / ("audit-" + name)
    require(
        not BUILD.is_symlink() and not path.is_symlink(),
        "checkpoint directory is a link",
    )
    return path


def identity():
    import numpy as np

    from scripts import all_certificates as ac

    require(np.__version__ == "2.3.5", "use NumPy 2.3.5")
    inputs = ac.sources()
    for k in (
        "scripts/resume.py",
        "results/certificates.json",
        "results/validation.json",
        "data/policy.json",
    ):
        inputs[k] = sha((ROOT / k).read_bytes())
    return {
        "schema": SCHEMA,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": sys.platform,
        "machine": platform.machine(),
        "inputs": inputs,
    }


def atomic(path, data):
    # Interruptions can leave unreferenced .tmp files. Only complete names count.
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".tmp-", delete=False
    ) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)
    if hasattr(os, "O_DIRECTORY"):
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            try:
                os.fsync(fd)
            except OSError as exc:
                import errno

                if exc.errno not in {errno.EINVAL, errno.ENOTSUP}:
                    raise
        finally:
            os.close(fd)


def read(path):
    require(
        not path.is_symlink() and path.is_file() and path.stat().st_size <= 1_000_000,
        f"invalid checkpoint {path.name}",
    )
    raw = path.read_bytes()
    value = json.loads(raw)
    require(raw == encode(value), f"noncanonical checkpoint {path.name}")
    return value


@contextmanager
def exclusive(path):
    path.mkdir(parents=True, exist_ok=True)
    key = path / "lock"
    require(not key.is_symlink(), "lock is a link")
    with key.open("a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("another process is using this run") from exc
        yield


def make_jobs():
    from qpv import study
    from scripts import all_certificates as ac
    from scripts import validation

    tune = [
        (a, r, d) for a in study.ARMS for r in ("reference", "drift") for d in range(16)
    ]
    design = json.loads((ROOT / "data/policy.json").read_bytes())
    groups = list(ac.batches())
    days = [
        (a, r, d, design, study.SEED, study.GROUPS)
        for a in study.ARMS
        for r in study.ENVIRONMENTS
        for d in range(study.DAYS)
    ]
    repeat = [(a, j) for a in validation.ARMS for j in range(0, validation.N, 16)]
    jobs = [tune, days, repeat, groups]
    require(tuple(map(len, jobs)) == SIZES, "study size")
    return dict(zip(STAGES, jobs, strict=True))


def execute(kind, task, scratch):
    if kind == "development":
        from qpv.tune import run_job

        return run_job(task)[2]
    if kind == "evaluation":
        from qpv.study import score_day

        return score_day(task)
    if kind == "replication":
        from scripts.validation import simulate

        return simulate(task)
    if kind == "certificates":
        from scripts.all_certificates import run_batch

        return run_batch((scratch, *task))
    raise ValueError(kind)


def tabulate(rows):
    s = io.StringIO()
    csv.writer(s, lineterminator="\n").writerows(rows)
    return s.getvalue().encode()


def targets():
    from scripts import all_certificates as ac

    manifest = json.loads(ac.RECEIPT.read_bytes())
    require(manifest["inputs"] == ac.sources(), "enrolled inputs")
    return {
        "evaluation": gzip.decompress(ac.STUDY.read_bytes()).splitlines(keepends=True),
        "replication": ac.REPEAT.read_bytes().splitlines(keepends=True),
        "certificates": manifest["batches"],
    }


def validate(kind, j, value, want):
    if kind == "development":
        require(
            len(value) == 16
            and all(
                len(r) == 36
                and all(
                    type(v) is int and 0 <= v <= (120 if j < 32 else 240) for v in r
                )
                for r in value
            ),
            "development shape",
        )
    elif kind in ("evaluation", "replication"):
        n = 32 if kind == "evaluation" else 16
        require(
            len(value) == n
            and tabulate(value) == b"".join(want[kind][1 + j * n : 1 + (j + 1) * n]),
            f"{kind} outcome mismatch in batch {j}",
        )
    else:
        require(
            kind == "certificates" and encode(want[kind][j]) == encode(value),
            f"certificate mismatch in batch {j}",
        )


def envelope(tag, kind, j, value):
    row = [tag, kind, j, value]
    return {"row": row, "sha256": sha(encode(row))}


def restore(path, tag, jobs, want):
    valid = {kind: {} for kind in STAGES}
    for record in sorted(path.glob("*.part")):
        item = read(record)
        prefix = record.name.removesuffix(".part")
        kind, raw = prefix.split("-")
        j = int(raw)
        require(
            kind in jobs and 0 <= j < len(jobs[kind]) and prefix == f"{kind}-{j:03}",
            "unknown checkpoint",
        )
        value = item["row"][3]
        require(
            encode(envelope(tag, kind, j, value)) == encode(item),
            f"altered checkpoint {prefix}",
        )
        validate(kind, j, value, want)
        valid[kind][j] = value
    return valid


def confirm(kind, rows, jobs):
    from scripts import all_certificates as ac

    data = [rows[j] for j in range(len(jobs))]
    if kind == "development":
        from qpv.tune import MODES, select

        hist = json.loads((ROOT / "results/tuning.json").read_bytes())
        choices = json.loads((ROOT / "data/policy.json").read_bytes())
        for arm in ("basic", "bounded"):
            subset = [
                r
                for job, group in zip(jobs, data, strict=True)
                if job[0] == arm
                for r in group
            ]
            for mode in MODES:
                best, table = select(subset, arm, mode)
                require(
                    hist[arm][mode] == table
                    and all(best[k] == v for k, v in choices[arm][mode].items()),
                    "development result",
                )
    elif kind in ("evaluation", "replication"):
        if kind == "evaluation":
            from qpv.study import METHODS

            fields = [
                "arm",
                "scenario",
                "day",
                "instance",
                "cal_s",
                "outages",
                "fallback",
            ]
            for m in METHODS:
                fields.extend([m, m + "_changes"])
            expected = gzip.decompress(ac.STUDY.read_bytes())
        else:
            from scripts.validation import FIELDS

            fields = FIELDS
            expected = ac.REPEAT.read_bytes()
        body = tabulate([fields]) + b"".join(map(tabulate, data))
        require(body == expected, f"{kind} CSV differs")
    else:
        result = ac.summary(ac.sources(), jobs, data)
        require(
            result == json.loads(ac.RECEIPT.read_bytes()),
            "aggregate certificate receipt",
        )
        return result["root_sha256"]
    return sha(encode(data))


def enrollment(path, spec, write):
    plan = path / "inputs.json"
    if not plan.exists():
        require(
            write
            and not any(path.glob("*.part"))
            and not (path / "complete.json").exists(),
            "missing enrollment",
        )
        atomic(plan, encode(spec))
    require(
        encode(read(plan)) == encode(spec),
        "different source, runtime or input. Use a new run name.",
    )
    return sha(encode(spec))


def report(saved, jobs):
    return ", ".join(f"{k} {len(saved[k])}/{len(jobs[k])}" for k in STAGES)


def run(args):
    from qpv.reproduce import verify_freeze

    verify_freeze()
    path = workspace(args.name)
    require(not args.status or path.exists(), "unknown run")
    spec = identity()
    jobs = make_jobs()
    want = targets()
    require(identity() == spec, "input changed while loading")
    with nullcontext() if args.status else exclusive(path):
        tag = enrollment(path, spec, not args.status)
        done = restore(path, tag, jobs, want)
        print("Revalidated", report(done, jobs), flush=True)
        remaining = args.limit
        digests = {}
        final = path / "complete.json"
        if final.exists():
            require(
                all(len(done[k]) == len(jobs[k]) for k in STAGES),
                "missing completed batch",
            )
        if args.status and not all(len(done[k]) == len(jobs[k]) for k in STAGES):
            print("Snapshot of incomplete offline study. No completion receipt.")
            return
        if args.status:
            require(
                final.is_file(),
                "all parts present but missing final receipt. Resume the run.",
            )
            stamp = {
                "inputs": tag,
                "digests": {k: confirm(k, done[k], jobs[k]) for k in STAGES},
            }
            require(read(final) == stamp, "receipt mismatch")
            print("Offline replay complete.", report(done, jobs))
            return
        with tempfile.TemporaryDirectory(dir=path, ignore_cleanup_errors=True) as temp:
            scratch = Path(temp)
            for kind, items in jobs.items():
                missing = [i for i in range(len(items)) if i not in done[kind]]
                if missing and remaining != 0:
                    indices = missing if remaining is None else missing[:remaining]
                    print(f"Computing {len(indices)} {kind} batches", flush=True)
                    with ProcessPoolExecutor(max_workers=args.workers) as pool:
                        futures = {
                            pool.submit(execute, kind, items[i], scratch): i
                            for i in indices
                        }
                        try:
                            for ready in as_completed(futures):
                                j = futures[ready]
                                value = ready.result()
                                validate(kind, j, value, want)
                                atomic(
                                    path / f"{kind}-{j:03}.part",
                                    encode(envelope(tag, kind, j, value)),
                                )
                                done[kind][j] = value
                                if remaining is not None:
                                    remaining -= 1
                                count = len(done[kind])
                                if (
                                    count % 8 == 0
                                    or remaining == 0
                                    or count == len(items)
                                ):
                                    print(f"{kind} {count}/{len(items)}", flush=True)
                        except BaseException:
                            for future in futures:
                                future.cancel()
                            raise
                if len(done[kind]) != len(items):
                    print("Paused after requested batch limit.", report(done, jobs))
                    return
                digests[kind] = confirm(kind, done[kind], items)
                print("Matched", kind, digests[kind], flush=True)
        verify_freeze()
        require(spec == identity(), "inputs changed during audit")
        stamp = {"inputs": tag, "digests": digests}
        if final.exists():
            require(encode(read(final)) == encode(stamp), "receipt mismatch")
        else:
            atomic(final, encode(stamp))
        print("Offline replay complete.", report(done, jobs))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    # The parent audit already verified these optional sources.
    ap.add_argument("--fetch", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--source", help=argparse.SUPPRESS)
    ap.add_argument("name", help="checkpoint name under build/audit-NAME")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit", type=int, help="pause after this many new batches")
    ap.add_argument(
        "--status", action="store_true", help="revalidate and display saved progress"
    )
    a = ap.parse_args()
    if a.workers < 1 or (a.limit is not None and (a.limit < 1 or a.status)):
        ap.error("supply positive counts and use --status separately")
    try:
        run(a)
    except (TypeError, ValueError, KeyError, OSError, IndexError, ImportError) as err:
        sys.exit("INCOMPLETE " + str(err))
