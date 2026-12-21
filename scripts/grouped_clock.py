"""Warm in-process desktop service for a preloaded, setting-stratified input.

The imposed source clock and network delay are prospective model choices.
This is a replay benchmark. Real positions and QPU speed are out of scope.
"""

import argparse
import fcntl
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, parse, require, verify, wire
from scripts import grouped as g
from scripts import grouped_stats as stats

NS = 1_000_000_000
LINK = stats.LINK
CADENCE = stats.CADENCE
HERE = Path(__file__).resolve()
PINS = ROOT / "data/grouped.sha256"
STUDY = ROOT / "build/grouped-record"


def run(parent, data, j, series, i, arm, clock):
    """Pay one release per consumed block. Clock includes setup and readback."""
    begin = time.monotonic_ns()
    utc = time.time_ns()
    cpu = time.process_time_ns()
    folder = parent / (clock + "-" + arm)
    folder.mkdir()
    queues = g.batch(data, j)
    ticket = g.source_id(data, j, series, i)
    template = parse(g.BASE.read_bytes())
    p = g.plan(template, arm, ticket, j, series, i)
    p["job"] += "-" + clock
    registered = digest(wire(p))
    plan = folder / "plan"
    trace = folder / "trace"
    cert = folder / "certificate"
    tape = folder / "packed"
    with plan.open("xb") as f:
        f.write(wire(p))
    with (folder / "used").open("xb") as f:
        f.write(wire(registered))
    reg = time.monotonic_ns()
    times = []

    def release(k):
        before = time.monotonic_ns()
        ready = reg + LINK + k * CADENCE if clock == "paced" else reg
        t = before
        while t < ready:
            time.sleep((ready - t) / NS)
            t = time.monotonic_ns()
        times.append([before - begin, t - begin])

    with trace.open("xb") as out, tape.open("xb") as raw:
        c = verify(p, g.stream(queues, series, i, raw, release), out)
    done = time.monotonic_ns()
    b = wire(c)
    with cert.open("xb") as f:
        f.write(b)
    published = time.monotonic_ns()
    checked = check.check(plan, trace, cert, tape, pin=registered)
    require(
        wire(checked) == cert.read_bytes() == b and registered == c["plan_sha256"],
        "local receipt",
    )
    cpu_end = time.process_time_ns()
    now = time.time_ns()
    end = time.monotonic_ns()
    row = g.summary(c, trace.read_bytes(), tape.read_bytes())
    row.update(
        {
            "start": begin,
            "utc": utc,
            "registration_ns": reg - begin,
            "release": times,
            "stream_ns": done - begin,
            "published_ns": published - begin,
            "receipt_ns": end - begin,
            "utc_elapsed_ns": now - utc,
            "cpu_ns": cpu_end - cpu,
        }
    )
    return row


def freeze():
    data = PINS.read_bytes()
    for line in data.decode().splitlines():
        v, rel = line.split("  ")
        require(v == digest((ROOT / rel).read_bytes()), "source changed " + rel)
    return digest(data)


def preload(source, control):
    return g.controls() if control else g.load(source)


def cold(source, control, folder, series, i, a, clock, lease):
    cmd = [
        sys.executable,
        "-I",
        str(HERE),
        "child",
        str(folder),
        series,
        str(i),
        a,
        clock,
    ]
    if not control:
        cmd.extend(["--source", str(source)])
    before = time.monotonic_ns()
    wall = time.time_ns()
    result = subprocess.run(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        pass_fds=(lease,),
        timeout=180,
        check=True,
    )
    row = parse(result.stdout)
    utc = time.time_ns()
    after = time.monotonic_ns()
    row["cold"] = {
        "start": before,
        "utc": wall,
        "receipt_ns": after - before,
        "utc_elapsed_ns": utc - wall,
    }
    return row


def save(path, obj, *, stage=None):
    with tempfile.NamedTemporaryFile(dir=stage or path.parent) as f:
        f.write(wire(obj))
        f.flush()
        os.fsync(f.fileno())
        os.link(f.name, path)


def request(folder, inputs, source, series, i, control, fresh, lease):
    batch = i % g.BATCHES
    order = stats.order(series, i)
    rows = {}
    for clock, a in order:
        if fresh:
            info = cold(source, control, folder, series, i, a, clock, lease)
        else:
            info = run(folder, inputs, batch, series, i, a, clock)
        rows.setdefault(clock, {})[a] = info
    row = {"index": i, "series": series, "batch": batch, "order": order, "arms": rows}
    stats.check_row(row, series, i)
    return row


def boot(folder, control, source):
    start = time.monotonic_ns()
    utc = time.time_ns()
    stamp = "control" if control else freeze()
    data = preload(source, control)
    read = time.monotonic_ns()
    g.gates()
    for clock, a in stats.order("setup", 0):
        # Precompile templates and scoring constants. No outcomes are accessed.
        p = g.plan(
            parse(g.BASE.read_bytes()),
            a,
            g.source_id(data, 0, "setup", 0),
            0,
            "setup",
            0,
        )
        require(p["arm"] == "bounded", "input preflight")
    setup = time.monotonic_ns()
    record = {
        "start": start,
        "utc": utc,
        "source_ns": read - start,
        "ready_ns": setup - start,
        "environment": [
            platform.system(),
            platform.release(),
            platform.machine(),
            platform.python_version(),
        ],
    }
    config = {
        "control": control,
        "inputs": data[0],
        "pins": stamp,
        "calendar": stats.calendar(control),
    }
    registration = folder / "registered"
    if registration.exists():
        require(registration.read_bytes() == wire(config), "different study")
    else:
        require(
            not any(p.name != "lease" for p in folder.iterdir()), "unregistered events"
        )
        save(registration, config, stage=folder.parent)
    return data, record


def launch(folder, source, control):
    require((folder.resolve() == STUDY.resolve()) != control, "wrong enrollment root")
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "lease").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        inputs, ready = boot(folder, control, source)
        schedule = stats.calendar(control)
        require(not list(folder.glob("*/fault")), "earlier fault under investigation")
        expected = {f"{i:04d}" for i in range(len(schedule))}
        require(
            {x.name for x in folder.iterdir()} <= expected | {"lease", "registered"},
            "unknown event",
        )
        started = False
        for k, (series, i, fresh) in enumerate(schedule):
            path = folder / f"{k:04d}"
            if (path / "enroll").is_file():
                require(
                    not started and not path.is_symlink(),
                    "missing or linked enrollment",
                )
                if not (path / "complete").exists() and not (path / "retired").exists():
                    save(
                        path / "retired",
                        {"index": i, "series": series, "retired": time.time_ns()},
                    )
                    print("Interrupted group kept", series, i, flush=True)
                stats.status(path, series, i)
                continue
            require(
                not any(
                    (folder / f"{m:04d}").exists() for m in range(k + 1, len(schedule))
                )
                if not started
                else True,
                "skipped index",
            )
            # The exclusive file link is the point of enrollment. An empty
            # trailing directory cannot have authorized any work. Never
            # re-enroll an index that already has a marker.
            path.mkdir(exist_ok=True)
            require(
                not path.is_symlink() and not any(path.iterdir()), "unmarked material"
            )
            save(
                path / "enroll",
                {
                    "index": i,
                    "series": series,
                    "enrolled": time.time_ns(),
                    "ready": None if started else ready,
                },
                stage=folder.parent,
            )
            started = True
            print("enrolled", k, series, i, flush=True)
            try:
                row = request(
                    path, inputs, source, series, i, control, fresh, lease.fileno()
                )
                save(path / "complete", row)
            except BaseException as exc:
                save(path / "fault", {"at": time.time_ns(), "name": type(exc).__name__})
                raise
            print("resolved", k, flush=True)
        print("Enrollment complete", len(schedule))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("child", "control", "study"))
    cli.add_argument("folder", type=Path)
    cli.add_argument("child", nargs="*")
    cli.add_argument("--source", type=Path)
    a = cli.parse_args()
    d = a.folder.resolve()
    if a.mode == "child":
        series, n, arm, clock = a.child
        i = int(n)
        t = time.monotonic_ns()
        data = preload(a.source, a.source is None)
        elapsed = time.monotonic_ns() - t
        x = run(d, data, i % g.BATCHES, series, i, arm, clock)
        x["load_ns"] = elapsed
        sys.stdout.buffer.write(wire(x))
        return
    require(
        not a.child and ((a.mode == "study") == (a.source is not None)), "clock source"
    )
    launch(d, a.source.resolve() if a.source else None, a.mode == "control")


if __name__ == "__main__":
    main()
