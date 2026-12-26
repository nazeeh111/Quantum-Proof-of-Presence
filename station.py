#!/usr/bin/env python3
"""Optional POSIX controller for a predeclared job with a bounded number of attempts.

Never use the local event directory as a substitute for a trusted registry.
Only collect reads standard input. No command arms an instrument.
"""

import argparse
import errno
import fcntl
import json
import os
import select
import subprocess
import sys
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_job as records
from qpv.core import digest, packed_frames, parse, require, validate, wire
from qpv.lab import timed_frames
from qpv.parallel import joined


def sync_folder(folder):
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError as exc:
        if exc.errno not in (errno.EINVAL, errno.ENOTSUP):
            raise
    finally:
        os.close(fd)


def put(path, value):
    """Never replace a spent slot or silently rewrite a torn event."""
    raw = wire(value)
    require(len(raw) <= 65536, "oversize job or receipt")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_folder(path.parent)
    return digest(raw)


def valid_plan(p):
    require(type(p) is dict, "plan schema")
    if p.get("version") == "bell-ports/1":
        from scripts import ports

        ports.validate(p)
    elif p.get("version") == "bell-advance/1":
        from scripts import advance

        advance.prepare(p)
    else:
        validate(p)


def checked_prefix(plan, p, feed, spool):
    """Registration and spending are owned by the job, never by a new ledger."""
    if p["version"] == "bell-ports/1":
        from scripts import ports

        tool, trace = "port_check.py", "choices.bin"
    else:
        from scripts import advance

        tool, trace = "advance_check.py", "trace.jsonl"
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
    if p["version"] == "bell-advance/1":
        cmd.append("--exact-size")
    with (
        raw.open("xb") as copy,
        journal.open("xb") as log,
        subprocess.Popen(cmd, stdin=subprocess.PIPE) as child,
    ):
        try:
            if p["version"] == "bell-ports/1":
                cert = ports.consume(p, feed, copy, log, child.stdin)
            else:
                cert = advance.consume(p, feed, log, copy, child.stdin)
            put(pending, cert)
            child.stdin.close()
            require(child.wait() == 0, "independent checker failed")
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait()
    require(pending.read_bytes() == wire(cert), "certificate changed")
    os.link(pending, spool / "certificate.json")
    pending.unlink()
    sync_folder(spool)
    return cert


def template(source, starts, duration):
    with source.open("rb") as f:
        body = f.read(65537)
    require(len(body) <= 65536, "template line")
    p = parse(body)
    valid_plan(p)
    job = {
        "version": records.VERSION,
        "template": p,
        "starts_ps": starts,
        "duration_ms": duration,
    }
    for spec in records.plans(job):
        valid_plan(spec)
    return job


@contextmanager
def lock(folder):
    require(folder.is_dir() and not folder.is_symlink(), "invalid job directory")
    fd = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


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
        row = records.start_row(index, pin, head, p)
        stamp = put(folder / "reserved.json", row)
    return {
        "reserved_sha256": stamp,
        "attempt": index,
        "plan_sha256": row["plan_sha256"],
    }


class Feed:
    def __init__(self, descriptor, deadline):
        self.fd = descriptor
        self.deadline = deadline

    def read(self, n):
        # One trusted reader owns the descriptor. No buffered look-ahead.
        while True:
            left = self.deadline - time.monotonic_ns()
            if left <= 0:
                raise TimeoutError("input deadline")
            readable, _, _ = select.select([self.fd], [], [], min(1, left / 10**9))
            if readable:
                break
        if time.monotonic_ns() >= self.deadline:
            raise TimeoutError("input deadline")
        buf = os.read(self.fd, n)
        if time.monotonic_ns() >= self.deadline:
            raise TimeoutError("input deadline")
        return buf


def finish(folder, stamp, status, reason, elapsed, cert=None):
    record = {
        "version": "bell-close/1",
        "reserved_sha256": stamp,
        "elapsed_ns": elapsed,
        "status": status,
        "reason": reason,
        "certificate_sha256": None if cert is None else digest(wire(cert)),
    }
    head = put(folder / "closed.json", record)
    return {**record, "head_sha256": head}


def consume(reg, root, pin, stamp, index, fd, *, arrays=False, native=None):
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
        tagged = p["evidence"] == "timed-lab"
        require(
            tagged or (not arrays and native is None), "fast decoders require time tags"
        )
        require(
            p["version"] == "bell-xor/2" or (not arrays and native is None),
            "fast decoders unsupported on this format",
        )
        put(folder / "started.json", {"reserved_sha256": stamp})
        spool = folder / "stream"
        spool.mkdir(mode=0o700)
        start = time.monotonic_ns()
        budget = job["duration_ms"] * 10**6
        feed = Feed(fd, start + budget)

        def frames(source):
            if native is not None:
                return native.frames(source, p)
            return (
                timed_frames(source, p, fast=arrays)
                if tagged
                else packed_frames(source, p)
            )

        try:
            if p["version"] == "bell-xor/2":
                cert = joined(folder / "plan.json", p, feed, frames, spool, arrays)
            else:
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
        if verb == "collect":
            form.add_argument(
                "--arrays",
                action="store_true",
                help="NumPy timing checks, and producer unless native",
            )
            form.add_argument(
                "--native",
                action="store_true",
                help="compile the bundled C11 decoder for the producer only",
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
        decoder = nullcontext()
        if getattr(a, "native", False):
            from native_gate import compiled

            decoder = compiled()
        with decoder as native:
            result = consume(
                a.registration,
                a.directory,
                a.pin,
                a.reservation,
                a.attempt,
                fd,
                arrays=getattr(a, "arrays", False),
                native=native,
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
