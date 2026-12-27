#!/usr/bin/env python3
"""Supervised POSIX registration and acquisition for exact-prefix Bell formats."""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_stream_job as records
from qpv.core import digest, parse, require, wire
from station import Feed, finish, lock, put, sync_folder


def valid_plan(p):
    require(type(p) is dict, "plan schema")
    if p.get("version") == "bell-ports/1":
        from scripts import ports

        ports.validate(p)
    elif p.get("version") == "bell-advance/1":
        from scripts import advance

        advance.prepare(p)
    elif p.get("version") in records.SETTINGS:
        from scripts import setting
        from scripts.ledger import require_array_decoder

        setting.rules(p)
        require_array_decoder()
    elif p.get("version") == "bell-finish/1":
        from scripts import finish as terminal

        terminal.prepare(p)
    elif p.get("version") == "bell-stake/1":
        from scripts import stake_issue

        stake_issue.prepare(p, records.table(p))
    else:
        raise ValueError("unrecognized format or base plan for station.py")


def terminal_prefix(plan, p, feed, spool):
    """Log all acquired slots, including any final pure setting digits."""
    if p["version"] == "bell-finish/1":
        from scripts import finish as terminal

        cert, raw, trace = terminal.stream(p, feed)
        tool = "finish_check.py"
        args = []
    else:
        from scripts import stake_issue

        table = records.table(p)
        policy = stake_issue.prepare(p, table)
        cert, raw, trace = stake_issue.stream(p, feed, policy)
        tool = "stake_check.py"
        args = ["--table", table]
    tape = spool / "captured.raw"
    path = spool / "trace.bin"
    pending = spool / "pending"
    for file, content in ((tape, raw), (path, trace)):
        with file.open("xb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
    put(pending, cert)
    cmd = [
        sys.executable,
        "-I",
        Path(__file__).resolve().parent / tool,
        plan,
        path,
        pending,
        "--raw",
        tape,
        "--pin",
        digest(wire(p)),
        *args,
    ]
    require(
        subprocess.run(cmd, check=False).returncode == 0, "independent terminal check"
    )
    return publish(spool, pending, cert)


def publish(spool, pending, cert):
    require(pending.read_bytes() == wire(cert), "certificate changed")
    os.link(pending, spool / "certificate.json")
    pending.unlink()
    sync_folder(spool)
    return cert


def checked_prefix(plan, p, feed, spool):
    """Registration and spending are owned by the job, never by a new ledger."""
    version = p["version"]
    if version in records.BINARY:
        return terminal_prefix(plan, p, feed, spool)
    if version == "bell-ports/1":
        from scripts import ports

        tool = "port_check.py"
    elif version in records.SETTINGS:
        from scripts import setting

        tool = "setting_check.py"
    else:
        require(version == "bell-advance/1", "unsupported protocol")
        from scripts import advance

        tool = "advance_check.py"
    trace = records.TRACES[version]
    pending = spool / "pending"
    raw = spool / "captured.raw"
    journal = spool / trace
    cmd = [
        sys.executable,
        "-I",
        Path(__file__).resolve().parent / tool,
        plan,
        journal,
        pending,
        "--raw",
        raw,
        "--pin",
        digest(wire(p)),
        "--follow",
    ]
    if version != "bell-ports/1":
        cmd.append("--exact-size")
    with (
        raw.open("xb") as copy,
        journal.open("xb") as log,
        subprocess.Popen(cmd, stdin=subprocess.PIPE) as child,
    ):
        try:
            if p["version"] == "bell-ports/1":
                cert = ports.consume(p, feed, copy, log, child.stdin)
            elif version in records.SETTINGS:
                cert = setting.consume(p, feed, log, copy, child.stdin)
            else:
                cert = advance.consume(p, feed, log, copy, child.stdin)
            put(pending, cert)
            child.stdin.close()
            require(child.wait() == 0, "independent checker failed")
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait()
    return publish(spool, pending, cert)


def template(source, starts, duration):
    with source.open("rb") as f:
        body = f.read(65537)
    require(len(body) <= 65536, "template line")
    p = parse(body)
    valid_plan(p)
    job = {
        "version": records.base.VERSION,
        "template": p,
        "starts_ps": starts,
        "duration_ms": duration,
    }
    for spec in records.plans(job):
        valid_plan(spec)
    return job


def history(reg, root, pin, index, *, pending):
    job, series = records.registration(reg, pin)
    require(1 <= index <= len(series), "attempt outside allocation")
    require(
        records.sequence(root, len(series)) == index - 1 + int(pending),
        "attempt gap or reuse",
    )
    head, _, hit = records.examine(job, series, pin, root, index - 1)
    require(not hit, "previous crossing already closed the job")
    return head, job, series[index - 1]


def reserve(reg, root, pin, head, index):
    # The directory is a local double-use guard. Register the returned digest
    # with the independent logger before making fresh settings available.
    records.registration(reg, pin)
    root.mkdir(mode=0o700, exist_ok=True)
    with lock(root):
        actual, _, p = history(reg, root, pin, index, pending=False)
        require(head == actual, "stale register head")
        valid_plan(p)
        folder = records.directory(root, index)
        folder.mkdir(mode=0o700)
        sync_folder(root)
        put(folder / "plan.json", p)
        row = records.base.start_row(index, pin, head, p)
        stamp = put(folder / "reserved.json", row)
    return {
        "reserved_sha256": stamp,
        "attempt": index,
        "plan_sha256": row["plan_sha256"],
    }


def consume(reg, root, pin, stamp, index, fd):
    """fd=None spends a reserved or crashed slot without an acceptance opportunity."""
    with lock(root):
        prev, job, p = history(reg, root, pin, index, pending=True)
        require(
            records.opening(root, index, pin, prev, p) == stamp, "reservation digest"
        )
        folder = records.directory(root, index)
        require(not (folder / "closed.json").exists(), "attempt already closed")
        if fd is None:
            return finish(folder, stamp, "ABORT", "abandoned", None)
        valid_plan(p)
        put(folder / "started.json", {"reserved_sha256": stamp})
        spool = folder / "stream"
        spool.mkdir(mode=0o700)
        start = time.monotonic_ns()
        budget = job["duration_ms"] * 10**6
        feed = Feed(fd, start + budget)

        try:
            cert = checked_prefix(folder / "plan.json", p, feed, spool)
            elapsed = time.monotonic_ns() - start
        except TimeoutError:
            return finish(
                folder, stamp, "ABORT", "deadline", time.monotonic_ns() - start
            )
        except (ValueError, OSError, EOFError, ArithmeticError, ImportError):
            return finish(
                folder, stamp, "ABORT", "invalid", time.monotonic_ns() - start
            )
        if elapsed >= budget:
            return finish(folder, stamp, "ABORT", "deadline", elapsed)
        return finish(
            folder, stamp, cert["status"], records.reason(cert), elapsed, cert
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="op", required=True)
    init = sub.add_parser(
        "register", help="create a canonical registration for prior external pinning"
    )
    init.add_argument("template", type=Path)
    init.add_argument("registration", type=Path)
    init.add_argument("--starts-ps", type=int, nargs="+", required=True)
    init.add_argument(
        "--duration-ms",
        type=int,
        required=True,
        help="upper elapsed time from collection start through local check",
    )
    for verb in ("reserve", "collect", "abandon"):
        form = sub.add_parser(verb)
        form.add_argument("registration", type=Path)
        form.add_argument("directory", type=Path)
        form.add_argument("--pin", required=True, help="external registration SHA-256")
        form.add_argument("--attempt", required=True, type=int)
        if verb == "reserve":
            form.add_argument(
                "--head",
                required=True,
                help="last external closure digest, initially the registration pin",
            )
        else:
            form.add_argument(
                "--reservation",
                required=True,
                help="externally recorded reservation SHA-256",
            )
    a = ap.parse_args()
    if a.op == "collect":
        # The isolated checker's progress goes to stderr, keeping stdout JSON.
        saved = os.dup(1)
        os.dup2(2, 1)
    if a.op == "register":
        job = template(a.template, a.starts_ps, a.duration_ms)
        result = {"registration_sha256": put(a.registration, job)}
    elif a.op == "reserve":
        result = reserve(a.registration, a.directory, a.pin, a.head, a.attempt)
    else:
        fd = sys.stdin.fileno() if a.op == "collect" else None
        result = consume(
            a.registration, a.directory, a.pin, a.reservation, a.attempt, fd
        )
    if a.op == "collect":
        os.dup2(saved, 1)
        os.close(saved)
    print(json.dumps(result, sort_keys=True), flush=True)
    if result.get("status") == "ABORT":
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except (
        subprocess.CalledProcessError,
        OSError,
        KeyError,
        ValueError,
        TypeError,
        ArithmeticError,
        IndexError,
        RecursionError,
        ImportError,
    ) as exc:
        sys.exit("STOPPED " + str(exc))
