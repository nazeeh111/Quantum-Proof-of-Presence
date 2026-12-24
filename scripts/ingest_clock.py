"""Measure from cold compressed-source request to checked receipt and process exit."""

import argparse
import fcntl
import gzip
import json
import os
import select
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, wire
from scripts import (
    ingest as app,
)
from scripts import (
    ingest_stats as s,
)
from scripts import (
    paired_clock as c,
)
from scripts import (
    service_study as original,
)

DEST = ROOT / "build/ingest-record"
PROOF = ROOT / "data/ingest.sha256"
ARCHIVE = ROOT / "results/ingest.json.gz"
SUMMARY = ROOT / "results/ingest-summary.json"
clock = time.perf_counter_ns


def freeze():
    for line in PROOF.read_text("ascii").splitlines():
        h, path = line.split("  ")
        require(original.hashfile(ROOT / path) == h, "input changed " + path)
    original.verify_files()
    return original.hashfile(PROOF)


def publish(path, record):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".unpublished-") as f:
        f.write(wire(record))
        f.flush()
        os.fsync(f.fileno())
        os.link(f.name, path)


def checked_response(reply, target):
    marker = (
        f"CHECKED packed-replay {target['status']} {c.SIZE * target['frames']} "
        "slots. External registration and physical facts remain unverified.\n"
    ).encode("ascii")
    require(len(reply) <= 65536 and reply.startswith(marker), "checker receipt missing")
    return parse(reply[len(marker) :])


def remaining(start):
    budget = s.LIMIT * s.NS - (clock() - start)
    require(budget > 0, "group exceeded deadline")
    return budget / s.NS


def bounded_read(pipe, count, start):
    ready, _, _ = select.select([pipe], [], [], remaining(start))
    require(bool(ready), "pipe timeout")
    return os.read(pipe.fileno(), count)


def receive(pipe, start):
    """Apply the watchdog on every read including a truncated reply."""
    data = bytearray()
    while len(data) <= 65536:
        block = bounded_read(pipe, 65537 - len(data), start)
        if not block:
            return bytes(data)
        data.extend(block)
    raise ValueError("excess worker output")


def collect(process, scratch, dispatch, start, utc, target):
    reply = receive(process.stdout, start)
    rc = process.wait(timeout=remaining(start))
    require(rc == 0, "worker failure")
    received = checked_response(reply, target)
    cert = received.pop("response")
    response = wire(cert)
    require(
        (scratch / "checked/certificate.json").read_bytes() == response
        and digest(response) == target["certificate_sha256"]
        and cert["plan_sha256"] == target["plan_sha256"]
        and digest(wire(cert["plan"])) == target["plan_sha256"],
        "delivery",
    )
    elapsed = clock() - start
    civil = time.time_ns() - utc
    require(0 < elapsed <= s.LIMIT * s.NS, "service exceeded deadline")
    require(
        cert["consumed"] == cert["frames"] * c.SIZE
        and cert["risk_denominator"] == 2**64
        and cert["max_total_standard_robustness"] == 480,
        "changed delivery",
    )
    return {
        **received,
        **dispatch,
        "receipt_ns": elapsed,
        "utc_elapsed_ns": civil,
    }, cert


def verify_spool(scratch, received, cert, target):
    """Research checks run only after every arm's service clock has ended."""
    place = scratch / "checked"
    actual = {
        "plan_sha256": original.hashfile(scratch / "plan"),
        "trace_sha256": original.hashfile(place / "trace.jsonl"),
        "raw_sha256": original.hashfile(place / "captured.raw"),
        "certificate_sha256": digest(wire(cert)),
        "chain_sha256": cert["chain_sha256"],
        "frames": cert["frames"],
        "status": cert["status"],
    }
    require(wire(actual) == wire(target), "spool drift")
    return {**received, "identity": actual}


def reap(processes):
    # Only unreaped, isolated children of this exact controller, after all
    # collection threads return. Never send a signal based on a stored PID.
    for proc in processes:
        if proc.returncode is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    for proc in processes:
        proc.wait(timeout=15)
        for f in (proc.stdin, proc.stdout):
            if not f.closed:
                f.close()


def worker_command(source, arm, d, start):
    return [
        sys.executable,
        "-I",
        str(ROOT / "scripts/ingest.py"),
        str(source),
        "--method",
        arm,
        "--worker",
        str(d),
        "--start",
        str(start),
    ]


def launch(group, folder, session, source, lease, targets):
    processes = {}
    dispatch = {}
    utc = time.time_ns()
    start = clock()
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as work:
        wd = Path(work)
        try:
            for arm in group["order"]:
                args = worker_command(source, arm, wd / arm, start)
                with (folder / (arm + ".log")).open("xb") as log:
                    dispatch[arm] = {"spawn_ns": clock() - start}
                    process = subprocess.Popen(
                        args,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=log,
                        pass_fds=(lease.fileno(),),
                        start_new_session=True,
                        cwd=ROOT,
                    )
                processes[arm] = process
                publish(folder / (arm + ".group"), process.pid)
            # No service may proceed until all fresh workers have arrived.
            for arm, process in processes.items():
                require(bounded_read(process.stdout, 1, start) == b"+", "barrier")
                dispatch[arm]["arrival_ns"] = clock() - start
            for arm, process in processes.items():
                remaining(start)
                dispatch[arm]["release_ns"] = clock() - start
                process.stdin.write(b"!")
                process.stdin.close()
            with ThreadPoolExecutor(4) as pool:
                tasks = {
                    arm: pool.submit(
                        collect,
                        process,
                        wd / arm,
                        dispatch[arm],
                        start,
                        utc,
                        targets[arm],
                    )
                    for arm, process in processes.items()
                }
                deliveries = {
                    arm: f.result(timeout=remaining(start)) for arm, f in tasks.items()
                }
        finally:
            reap(processes.values())
        replies = {
            arm: verify_spool(wd / arm, *deliveries[arm], targets[arm])
            for arm in group["order"]
        }
        return {
            **group,
            "start": start,
            "utc": utc,
            "services": replies,
            "session": session,
            "settled": time.time_ns(),
        }


def read(folder, seed, resume=False):
    data = []
    maximum = s.N if seed == s.SEED else 1
    for f in folder.iterdir():
        if f.name.isdecimal():
            require(
                int(f.name) < maximum
                and f.name == f"{int(f.name):03d}"
                and f.is_dir()
                and not f.is_symlink(),
                "unexpected index",
            )
    for i in range(maximum):
        base = folder / f"{i:03d}"
        entered = base / "enrolled.json"
        if not entered.is_file():
            require(
                not base.exists()
                or all(x.name.startswith(".unpublished-") for x in base.iterdir()),
                "state without enrollment",
            )
            require(
                not any(
                    f.name.isdecimal() and int(f.name) > i for f in folder.iterdir()
                ),
                "gap",
            )
            break
        group = parse(entered.read_bytes())
        require(
            group
            == {
                "index": i,
                "seed": seed,
                "order": s.order(seed, i),
                "enrolled": group["enrolled"],
            },
            "enrollment",
        )
        require(
            not (base / "fault.json").exists(), "recorded fault requires investigation"
        )
        done = base / "settled.json"
        if not done.is_file():
            fallback = base / "interrupted.json"
            if not fallback.exists():
                require(resume, "unfinished enrollment")
                c.retired(base)
                publish(
                    fallback, {**group, "interrupted": True, "settled": time.time_ns()}
                )
            done = fallback
        else:
            require(not (base / "interrupted.json").exists(), "conflicting endings")
        row = parse(done.read_bytes())
        require(
            (done.name == "interrupted.json") == ("interrupted" in row),
            "wrong terminal marker",
        )
        require(wire({k: row[k] for k in group}) == wire(group), "changed enrollment")
        data.append(row)
    return data


def profile(folder, control):
    return {
        "control": control,
        "seed": s.CONTROL if control else s.SEED,
        "targets": app.targets(),
        "host": c.host(),
        "registration": "control" if control else freeze(),
    }


def measure(folder, source, control):
    config = profile(folder, control)
    seed = config["seed"]
    require((folder.resolve() != DEST.resolve()) == control, "wrong scope")
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "lease").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        p = folder / "registration.json"
        if not p.exists():
            require(not list(folder.glob("*/enrolled.json")), "lost registration")
            publish(p, config)
        require(p.read_bytes() == wire(config), "different host or registration")
        data = read(folder, seed, True)
        s.check(data, seed, config["targets"], False)
        print(
            "Retained",
            len(data),
            "retired",
            [row["index"] for row in data if row.get("interrupted")],
            flush=True,
        )
        session = time.time_ns()
        for i in range(len(data), 1 if control else s.N):
            d = folder / f"{i:03d}"
            d.mkdir(exist_ok=True)
            group = {
                "index": i,
                "seed": seed,
                "order": s.order(seed, i),
                "enrolled": time.time_ns(),
            }
            publish(d / "enrolled.json", group)
            print("Enrolled", i, flush=True)
            try:
                row = launch(group, d, session, source, lease, config["targets"])
                data.append(row)
                s.check(data, seed, config["targets"], False, appended=True)
                publish(d / "settled.json", row)
            except Exception as e:
                publish(
                    d / "fault.json", {"type": type(e).__name__, "time": time.time_ns()}
                )
                raise
            print("Complete", i, flush=True)
        s.check(data, seed, config["targets"], True)
        if control and not data[0].get("interrupted"):
            print(
                "Engineering timing only",
                {k: v["receipt_ns"] for k, v in data[0]["services"].items()},
            )
        print("Calendar closed", len(data), flush=True)


def seal(path):
    require(not path.exists(), "seal under a new path")
    with (DEST / "lease").open("rb") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prior = parse((DEST / "registration.json").read_bytes())
        require(wire(profile(DEST, False)) == wire(prior), "changed conditions")
        rows = read(DEST, s.SEED)
        s.check(rows, s.SEED, prior["targets"], True)
    data = wire({"setup": prior, "records": rows})
    path.mkdir()
    with (
        (path / ARCHIVE.name).open("xb") as f,
        gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as out,
    ):
        out.write(data)
    summary = audit(path / ARCHIVE.name)
    with (path / SUMMARY.name).open("xb") as f:
        f.write(wire(summary))


def audit(path):
    with gzip.open(path, "rb") as f:
        block = f.read(40_000_001)
    require(len(block) <= 40_000_000, "archive size")
    body = json.loads(block)
    require(set(body) == {"setup", "records"} and wire(body) == block, "archive shape")
    meta = body["setup"]
    require(
        wire({**profile(DEST, False), "host": meta["host"]}) == wire(meta),
        "study scope",
    )
    report = s.report(body["records"], meta["targets"])
    report.update(archive_sha256=original.hashfile(path), host=meta["host"])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--control", type=Path, help="one engineering workload under a separate root"
    )
    mode.add_argument(
        "--enroll",
        action="store_true",
        help="reserved study only, consumes new primary positions",
    )
    mode.add_argument("--seal", type=Path)
    a = parser.parse_args()
    if a.enroll or a.control:
        if not a.source:
            parser.error("supply original signed source")
        measure((a.control or DEST).resolve(), a.source.resolve(), bool(a.control))
    elif a.seal:
        require(a.source is not None, "seal needs signed files")
        require(wire(app.pinned(a.source)) == wire(app.targets()), "different source")
        seal(a.seal)
        print("Sealed", a.seal)
    else:
        d = audit(ARCHIVE)
        require(wire(d) == SUMMARY.read_bytes(), "analysis drift")
        if a.source:
            require(wire(app.pinned(a.source)) == wire(app.targets()), "source drift")
        print("Complete signed-input clock groups", d["n"], "retired", d["retired"])
        for method, v in d["arms"].items():
            print(method, v["limits_s"], "s, open left.")
        print("Single tape. Replay timing only.")


if __name__ == "__main__":
    main()
