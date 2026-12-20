"""Compare early and on-demand decoder loading on three paced synthetic tapes.

Research harness only. Use a fresh named directory for each offline measurement.
The score, evidence format, tag generator and both checkers are unchanged.
"""

import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import cadence as c

STEP = 20_000_000
START = 5_000_000_000
NAMES = ("clean", "feedback", "timeout")
BOTH = ("deferred", "early")
REFERENCE = "results/cadence-shared.json.gz"
BASE_HASH = "de48fe52d2d48d766647f4cda8bc105f67ed19220c52e37bf855806aed02d586"
IDENTITY = ("status", "slots", "plan_sha256", "certificate_sha256", "trace_chain")
CLOCKS = (
    "allocated",
    "origin",
    "spawn",
    "p_load",
    "c_load",
    "checked",
    "before",
    "after",
    "exit",
)
now, need = c.now, c.require


def order(tape):
    left, right = BOTH[::-1] if tape == "feedback" else BOTH
    return (left, right) if tape == "smoke" else (left, right, right, left)


def references():
    data = (ROOT / REFERENCE).read_bytes()
    need(c.digest(data) == BASE_HASH, "reference archive")
    base = json.loads(gzip.decompress(data))
    need(c.validate(base, "shared") == base["summary"], "reference marks")
    refs = {}
    for item in base["conditions"]:
        runs = [
            {k: r[k] for k in IDENTITY} for r in item["runs"] if r["interval"] == "20ms"
        ]
        need(len(runs) == 2 and runs[0] == runs[1], "reference repeat")
        tape = item["tape"]
        refs[tape["name"]] = {"tape": tape, "decision": runs[0]}
    need(tuple(refs) == NAMES, "tape order")
    return refs


def sources():
    keys = [
        "docs/readiness-design.md",
        "docs/cadence-design.md",
        "scripts/readiness.py",
        "scripts/ready_checker.py",
        "scripts/cadence.py",
        "scripts/power.py",
        "math/deadline.json",
        "math/power.json",
        "math/deadline-20ms.plan",
        "math/deadline-1s.plan",
        "inspector/engine.js",
        "inspector/verify.cjs",
        "data/freeze.sha256",
        REFERENCE,
    ]
    # Validate every frozen byte, not just the digest of the list.
    for line in (ROOT / "data/freeze.sha256").read_text().splitlines():
        value, name = line.split("  ")
        need(
            c.digest((ROOT / name).read_bytes()) == value, "changed study input " + name
        )
    return {name: c.digest((ROOT / name).read_bytes()) for name in keys}


class Tape:
    """Read exactly one block per release and check the descriptor offset."""

    def __init__(self, path):
        self.file = path.open("rb", buffering=0)
        self.offsets = []

    def close(self):
        self.file.close()

    def position(self):
        return os.lseek(self.file.fileno(), 0, os.SEEK_CUR)

    def read(self, n):
        need(
            n == 38 * 5000 and self.position() == n * len(self.offsets), "input offset"
        )
        data = self.file.read(n)
        self.offsets.append(self.position())
        need(
            len(data) == n and self.offsets[-1] == n * len(self.offsets),
            "short or excess read",
        )
        return data


class TimedDelivery:
    def __init__(self, sink):
        self.sink = sink
        self.frame_times = []

    def write(self, frame):
        ready = now()
        self.sink.write(frame)
        self.frame_times.append([ready, now()])


def child(out, tape, mode, start, paced):
    from qpv.__main__ import allocate
    from qpv.core import validate, verify, wire
    from qpv.lab import timed_frames
    from qpv.parallel import Delivery, Mirror

    need(sys.flags.isolated and "numpy" not in sys.modules, "expected fresh producer")
    need(tape in (*NAMES, "smoke") and mode in BOTH, "launch selection")
    plan = c.plan(tape, "20ms")
    validate(plan)
    pb = wire(plan)
    plan_path = out / "run.plan"
    with plan_path.open("xb") as f:
        f.write(pb)
    allocate(out / "offline.sqlite", plan)
    allocated = now()
    origin = max(allocated, start + START) if paced else allocated
    raw = out / "captured.raw"
    stamp = out / "checker.stamp"
    pending = out / "unchecked.json"
    command = [
        sys.executable,
        "-I",
        str(ROOT / "scripts/ready_checker.py"),
        mode,
        str(stamp),
        str(plan_path),
        "-",
        str(pending),
        "--raw",
        str(raw),
        "--arrays",
        "--pin",
        c.digest(pb),
    ]
    with ExitStack() as stack:
        tape_file = Tape(out.parent / "input.tags")
        stack.callback(tape_file.close)
        spool = stack.enter_context(raw.open("xb"))
        trace = stack.enter_context((out / "trace.jsonl").open("xb"))
        source = c.Released(tape_file, origin, "20ms", paced)
        spawn = now()
        with subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL
        ) as checker:
            try:
                if mode == "early":
                    import numpy as np

                    need(np.__version__ == "2.3.5", "NumPy version")
                pload = now()
                sink = TimedDelivery(Delivery(trace, checker.stdin, spool))
                cert = verify(
                    plan, timed_frames(Mirror(source, spool), plan, fast=True), sink
                )
                with pending.open("xb") as f:
                    f.write(wire(cert))
                checker.stdin.close()
                need(checker.wait() == 0, "independent rejection")
                checked = now()
            finally:
                if checker.poll() is None:
                    checker.terminate()
                    checker.wait()
        need(tape_file.position() == 38 * cert["consumed"], "input consumed past stop")
    final = out / "certificate.json"
    before = now()
    pending.rename(final)
    after = now()
    cload = int(stamp.read_text())
    marks = [allocated, origin, spawn, pload, cload, checked, before, after]
    frames = [
        [*(origin + x - start for x in read), ready - start, sent - start, offset]
        for read, (ready, sent), offset in zip(
            source.reads, sink.frame_times, tape_file.offsets, strict=True
        )
    ]
    c.save(out / "clock.json", {"marks": [x - start for x in marks], "frames": frames})


def launch(folder, tape, mode, paced=True):
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as scratch:
        out = Path(scratch)
        command = [
            sys.executable,
            "-I",
            str(Path(__file__).resolve()),
            "--child",
            scratch,
            tape,
            mode,
        ]
        start = now()
        subprocess.run([*command, str(start), str(int(paced))], cwd=ROOT, check=True)
        end = now()
        # The original full tape is used only for a retrospective audit
        # of the consumed prefix. No JS run is included in the timer.
        raw = folder / "input.tags"
        plan = out / "run.plan"
        pin = c.digest(c.encode(c.plan(tape, "20ms")))
        need(c.digest(plan.read_bytes()) == pin, "plan bytes")
        result = out / "certificate.json"
        data = result.read_bytes()
        cert = json.loads(data)
        need(
            (out / "captured.raw").stat().st_size == 38 * cert["consumed"],
            "spool length",
        )
        verify = [
            shutil.which("node"),
            "inspector/verify.cjs",
            str(plan),
            str(out / "trace.jsonl"),
            str(result),
            "--raw",
            str(raw),
            "--pin",
            pin,
            "--json",
        ]
        audit = json.loads(subprocess.check_output(verify, cwd=ROOT))
        need(
            audit
            == {"arithmetic": "checked", "physical": "unverified", "certificate": cert},
            "JavaScript audit",
        )
        clock = json.loads((out / "clock.json").read_bytes())
        return {
            "mode": mode,
            "status": cert["status"],
            "slots": cert["consumed"],
            "plan_sha256": pin,
            "certificate_sha256": c.digest(data),
            "trace_chain": cert["chain_sha256"],
            "marks": dict(zip(CLOCKS, [*clock["marks"], end - start], strict=True)),
            "frames": clock["frames"],
        }


def metrics(row, expected, paced=True):
    need(
        set(row) == set(IDENTITY) | {"mode", "marks", "frames"} and row["mode"] in BOTH,
        "row schema",
    )
    need(all(row[k] == expected[k] for k in IDENTITY), "changed termination")
    frames = row["frames"]
    need(
        type(row["slots"]) is int and 5000 * len(frames) == row["slots"] > 0,
        "wrong number of frames",
    )
    m = row["marks"]
    need(
        set(m) == set(CLOCKS)
        and all(type(v) is int and 0 <= v < 10**16 for v in m.values()),
        "clock fields",
    )
    o = m["origin"]
    need(o == (max(m["allocated"], START) if paced else m["allocated"]), "origin")
    need(
        0 < m["allocated"] <= m["spawn"] <= m["c_load"] <= m["checked"], "checker clock"
    )
    need(m["checked"] <= m["before"] <= m["after"] <= m["exit"], "publication order")
    need(m["spawn"] <= m["p_load"], "producer clock")
    previous = m["p_load"]
    delay = []
    for i, record in enumerate(frames, 1):
        need(all(type(t) is int for t in record), "integer frame clock")
        request, access, done, ready, sent, offset = record
        need(offset == i * 38 * 5000, "unexpected read offset")
        release = o + i * STEP + c.DELAY
        need(
            previous <= request <= access <= done <= ready <= sent <= m["checked"],
            "pipeline order",
        )
        need(not paced or access >= release, "premature access")
        previous = sent
        delay.append(sent - release)
    need(len(delay) >= 20, "too short for registered diagnostics")
    return {
        "first_flush": delay[0],
        "initial_peak": max(delay[:19]),
        "later_peak": max(delay[19:]),
        "publication": [m["before"], m["after"]],
        "exit": m["exit"],
        "tail": m["after"] - release,
        "imports_before_first_release": [
            m["p_load"] <= o + STEP + c.DELAY,
            m["c_load"] <= o + STEP + c.DELAY,
        ]
        if row["mode"] == "early"
        else None,
    }


def pair(first, second):
    if first is None or second is None:
        return None
    left, right = first["publication"], second["publication"]
    return {
        "publication_saving_ns": [left[0] - right[1], left[1] - right[0]],
        "exit_saving_ns": first["exit"] - second["exit"],
        "first_flush_saving_ns": first["first_flush"] - second["first_flush"],
        "tail_saving_ns": first["tail"] - second["tail"],
    }


def summarize(rows, tape, expected):
    schedule = order(tape)
    need(len(rows) == len(schedule), "incomplete schedule")
    stats = []
    pairs = []
    for row, mode in zip(rows, schedule, strict=True):
        need(row["mode"] == mode, "launch order")
        stats.append(
            None
            if set(row) == {"mode", "incomplete"} and row["incomplete"] is True
            else metrics(row, expected)
        )
    for j in range(0, len(stats), 2):
        group = dict(zip(schedule[j : j + 2], stats[j : j + 2], strict=True))
        pairs.append(pair(group["deferred"], group["early"]))
    return {"runs": stats, "pairs": pairs}


def root_dir():
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    return build


def pack(path, obj):
    # Publish a whole gzip member or leave only the start marker.
    with tempfile.NamedTemporaryFile(dir=path.parent) as f:
        f.write(gzip.compress(c.encode(obj), mtime=0))
        f.flush()
        os.fsync(f.fileno())
        os.link(f.name, path)


def unpack(path):
    body = gzip.decompress(path.read_bytes())
    obj = json.loads(body)
    need(c.encode(obj) == body, "noncanonical archive")
    return obj


def check(data, refs, smoke=False):
    need(
        set(data) == {"version", "inputs", "runtime", "conditions"}
        and data["version"] == "loading-1",
        "archive version",
    )
    need(data["inputs"] == sources(), "changed program or reference")
    runtime = data["runtime"]
    need(
        set(runtime) == {"python", "numpy", "node", "platform", "machine", "inputs"}
        and runtime["python"].startswith("3.12.")
        and runtime["numpy"] == "2.3.5"
        and int(runtime["node"].split(".")[0].lstrip("v")) >= 18
        and runtime["inputs"]
        == {
            k: v
            for k, v in data["inputs"].items()
            if k
            not in (
                "docs/readiness-design.md",
                "scripts/readiness.py",
                "scripts/ready_checker.py",
                REFERENCE,
            )
        },
        "runtime or study identity",
    )
    tapes = ("smoke",) if smoke else NAMES
    need([d["name"] for d in data["conditions"]] == list(tapes), "missing tape")
    for item in data["conditions"]:
        need(set(item) == {"name", "tape", "rows", "summary"}, "condition schema")
        name = item["name"]
        need(
            c.encode(item["tape"]) == c.encode(refs[name]["tape"]),
            "different recording",
        )
        s = summarize(item["rows"], name, refs[name]["decision"])
        need(c.encode(s) == c.encode(item["summary"]), "timing summary")
        print(
            name,
            refs[name]["decision"]["status"],
            "publication savings in ms (outward brackets)",
        )
        for p in s["pairs"]:
            if p is None:
                print("unavailable")
            else:
                a, b = p["publication_saving_ns"]
                print(a // 1000 / 1000, -((-b) // 1000) / 1000)


def collect(base, smoke, ack):
    import fcntl

    lock = (base / "writer.lock").open("a+")
    with lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        enroll = c.specification()
        need(
            enroll["numpy"] == "2.3.5" and enroll["python"].startswith("3.12."),
            "runtime",
        )
        need(int(enroll["node"].split(".")[0].lstrip("v")) >= 18, "Node 18+ required")
        identity = {"version": "loading-1", "inputs": sources(), "runtime": enroll}
        spec = base / "inputs.json"
        if spec.exists():
            need(spec.read_bytes() == c.encode(identity), "measurement inputs changed")
        else:
            need(
                all(p.name == "writer.lock" for p in base.iterdir()),
                "unclear measurement history",
            )
            c.save(spec, identity)
        result = base / "observations.json.gz"
        refs = references()
        sets = ("smoke",) if smoke else NAMES
        items = []
        for name in sets:
            launches = order(name)
            with tempfile.TemporaryDirectory(
                dir=base, ignore_cleanup_errors=True
            ) as tmp:
                folder = Path(tmp)
                generated = False
                rows = []
                for i, mode in enumerate(launches):
                    token = {"tape": name, "index": i, "mode": mode}
                    marker = base / f"{name}-{i}.started"
                    completed = base / f"{name}-{i}.json.gz"
                    need(not completed.exists() or marker.exists(), "missing marker")
                    if marker.exists():
                        need(marker.read_bytes() == c.encode(token), "wrong marker")
                        if not completed.exists():
                            need(
                                ack,
                                "unresolved start, preserve original and check no process is running",
                            )
                            pack(completed, {"mode": mode, "incomplete": True})
                        row = unpack(completed)
                    else:
                        need(
                            not result.exists(),
                            "incomplete measurement with existing final archive",
                        )
                        if not generated:
                            need(
                                shutil.disk_usage(base).free
                                > (100_000_000 if smoke else 5_000_000_000),
                                "disk for tape and spool",
                            )
                            print("Generating", name, flush=True)
                            tape = c.generate(folder, name)
                            generated = True
                            if smoke:
                                refs[name] = {"tape": tape}
                            need(
                                tape == refs[name]["tape"], "different regenerated tape"
                            )
                        print("Starting", name, i, mode, flush=True)
                        c.save(marker, token)
                        row = launch(folder, name, mode)
                        if smoke and not i:
                            refs[name]["decision"] = {k: row[k] for k in IDENTITY}
                            need(
                                row["status"] == "TIMEOUT" and row["slots"] == 500_000,
                                "smoke control",
                            )
                        metrics(row, refs[name]["decision"])
                        pack(completed, row)
                        print(
                            "Verified",
                            name,
                            i,
                            mode,
                            row["status"],
                            row["slots"],
                            flush=True,
                        )
                    rows.append(row)
                    need(row["mode"] == mode, "wrong arm")
                    if "incomplete" not in row:
                        metrics(row, refs[name]["decision"])
                items.append(
                    {
                        "name": name,
                        "tape": refs[name]["tape"],
                        "rows": rows,
                        "summary": summarize(rows, name, refs[name]["decision"]),
                    }
                )
        data = dict(identity, conditions=items)
        check(data, refs, smoke)
        if not result.exists():
            pack(result, data)
        need(unpack(result) == data, "different final record")
        print("Checked", result.relative_to(ROOT))


def replay(refs):
    for name in NAMES:
        with tempfile.TemporaryDirectory(
            dir=root_dir(), ignore_cleanup_errors=True
        ) as tmp:
            folder = Path(tmp)
            need(
                c.generate(folder, name) == refs[name]["tape"], "tape did not reproduce"
            )
            for mode in BOTH:
                run = launch(folder, name, mode, False)
                metrics(run, refs[name]["decision"], False)
                print(
                    "Regenerated decision",
                    name,
                    mode,
                    run["status"],
                    run["slots"],
                    flush=True,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_mutually_exclusive_group(required=True)
    cmd.add_argument("--smoke", action="store_true")
    cmd.add_argument("--measure", metavar="NAME")
    cmd.add_argument("--check", type=Path)
    parser.add_argument(
        "--replay",
        action="store_true",
        help="also regenerate inputs and rerun without pacing",
    )
    parser.add_argument(
        "--acknowledge-ended",
        action="store_true",
        help="seal prior interrupted offline launches as incomplete, never repeat them",
    )
    args = parser.parse_args()
    if args.replay and not args.check or args.acknowledge_ended and not args.measure:
        parser.error("use --replay with --check or --acknowledge-ended with --measure")
    if args.check:
        refs = references()
        check(unpack(args.check), refs)
        if args.replay:
            replay(refs)
        return
    if args.smoke:
        base = Path(tempfile.mkdtemp(dir=root_dir(), prefix="ready-control-"))
    else:
        if re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,47}", args.measure) is None:
            parser.error("use a short alphanumeric run name")
        base = root_dir() / ("ready-series-" + args.measure)
        base.mkdir(exist_ok=True)
        need(not base.is_symlink(), "measurement directory")
    collect(base, args.smoke, args.acknowledge_ended)


if __name__ == "__main__":
    if len(sys.argv) == 7 and sys.argv[1] == "--child":
        child(
            Path(sys.argv[2]),
            sys.argv[3],
            sys.argv[4],
            int(sys.argv[5]),
            bool(int(sys.argv[6])),
        )
    else:
        main()
