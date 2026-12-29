"""Purely synthetic, paced software deliveries. Default operation is offline."""

import argparse
import fcntl
import gzip
import io
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, require, wire
from scripts import memory_stream

SPEC = ROOT / "data/memory-host.sha256"
RESULT = ROOT / "results/memory-host.json.gz"
NS = 10**9
LINK = 27_000_000
PERIOD = 50_000_000
FIRST = 10000
N = 320
CLOCK = time.monotonic_ns


def pinned():
    m = SPEC.read_bytes()
    for line in m.decode("ascii").splitlines():
        h, f = line.split("  ")
        p = Path(f)
        require(
            not p.is_absolute()
            and ".." not in p.parts
            and digest((ROOT / p).read_bytes()) == h,
            "host input " + f,
        )
    return digest(m)


def plan(i):
    return memory_stream.plan("predict", f"SIMULATED.broadcast.finite.{i}")


def worker(i, start, expected):
    import numpy as np

    import memory_check
    from scripts.memory_vectors import Source

    require(np.__version__ == "2.3.5", "simulation runtime")
    spec = plan(i)
    require(digest(wire(spec)) == expected, "plan pin")
    feed = Source("finite", i)
    cost = {"wait": 0, "decode": 0}
    packets = []

    def elapsed():
        return CLOCK() - start

    class Gate:
        def read(self, n):
            before = elapsed()
            want = (len(packets) + 1) * PERIOD + LINK
            while True:
                left = want - elapsed()
                if left <= 0:
                    break
                time.sleep(left / NS)
            begin = elapsed()
            require(begin >= want, "packet before release")
            data = feed.read(n)
            end = elapsed()
            cost["wait"] += begin - before
            cost["decode"] += end - begin
            packets.append([before, begin, end])
            return data

    spool = io.BytesIO()
    ready = elapsed()
    answer = memory_stream.consume(spec, Gate(), spool)
    emitted = elapsed()
    require(feed.count == answer["consumed"], "over-read")
    blob = wire(answer)
    spool.seek(0)
    memory_check.verify(spec, expected, spool, blob)
    checked = elapsed()
    return {
        "consumed": feed.count,
        "status": answer["status"],
        "pin": expected,
        "prefix": answer["raw_sha256"],
        "certificate": digest(blob),
        "pilot": answer["pilot_mismatches"],
        "ready": ready,
        "emitted": emitted,
        "checked": checked,
        "packets": packets,
        **cost,
    }


def dispatch(i, fd=None):
    # Start before plan preparation, process dispatch and synthetic generation.
    utc = time.time_ns()
    start = CLOCK()
    expected = digest(wire(plan(i)))
    try:
        reply = subprocess.run(
            [sys.executable, "-IB", __file__, "--worker", str(i), str(start), expected],
            cwd=ROOT,
            pass_fds=(() if fd is None else (fd,)),
            timeout=1500,
            check=True,
            stdout=subprocess.PIPE,
        )
    except subprocess.TimeoutExpired:
        return {"id": i, "reason": "watchdog"}
    report = json.loads(reply.stdout)
    require(report["pin"] == expected and wire(report) == reply.stdout, "wire or pin")
    wall = CLOCK() - start
    real = time.time_ns() - utc
    return {"id": i, "service": report, "elapsed_ns": wall, "utc_ns": real}


def interval(a, b):
    hi = max(a, b)
    slack = 10**6 + (hi + 9999) // 10000
    return [max(0, min(a, b) - slack), hi + slack]


def inspect(row, i):
    require(row["id"] == i and type(row["id"]) is int, "host enrollment")
    if "reason" in row:
        require(
            set(row) == {"id", "reason"}
            and row["reason"] in ("interruption", "watchdog", "worker-error"),
            "loss",
        )
        return None
    require(set(row) == {"id", "service", "elapsed_ns", "utc_ns"}, "clock fields")
    s = row["service"]
    require(
        set(s)
        == {
            "consumed",
            "status",
            "pin",
            "prefix",
            "certificate",
            "pilot",
            "ready",
            "emitted",
            "checked",
            "packets",
            "wait",
            "decode",
        },
        "receipt fields",
    )
    for k in ("pin", "prefix", "certificate"):
        require(
            type(s[k]) is str and len(s[k]) == 64 and bytes.fromhex(s[k]).hex() == s[k],
            "commitment",
        )
    require(s["pin"] == digest(wire(plan(i))), "registration")
    a, b = row["elapsed_ns"], row["utc_ns"]
    require(
        all(
            type(x) is int and 0 <= x < 2**63
            for x in (
                a,
                b,
                s["pilot"],
                s["consumed"],
                s["wait"],
                s["decode"],
                s["ready"],
                s["emitted"],
                s["checked"],
            )
        ),
        "integer readings",
    )
    require(b > 0 and s["ready"] <= s["emitted"] <= s["checked"] <= a, "clock order")
    require(
        s["status"] in ("TIMEOUT", "CROSSING") and 0 <= s["pilot"] <= 12500,
        "receipt status",
    )
    require(
        (s["consumed"] == 60_000_000 or s["status"] == "CROSSING")
        and 25000 <= s["consumed"] <= 60_000_000
        and s["consumed"] == len(s["packets"]) * 12500,
        "packet count",
    )
    prev = s["ready"]
    wait = decode = 0
    for j, (before, begin, end) in enumerate(s["packets"], 1):
        require(
            all(type(x) is int for x in (before, begin, end))
            and prev <= before <= begin <= end <= s["emitted"]
            and begin >= j * PERIOD + LINK,
            "packet gate",
        )
        prev = end
        wait += begin - before
        decode += end - begin
    require([wait, decode] == [s["wait"], s["decode"]], "clock sums")
    return interval(a, b)


def save(p, data):
    with p.open("xb") as f:
        f.write(wire(data))
        f.flush()
        os.fsync(f.fileno())


def run(home, resume):
    # Each receipt is write-once. The lock is inherited by the worker. If the
    # controller dies the ordinal is spent even when a worker has finished.
    spec = pinned()
    if not resume:
        home.mkdir(mode=0o700)
    info = {
        "design": spec,
        "runtime": [platform.system(), platform.machine(), platform.python_version()],
    }
    header = home / "registration.json"
    if resume:
        require(header.read_bytes() == wire(info), "different registration")
    else:
        save(header, info)
    with (home / "lease").open("a+b") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        records = []
        intents = sorted(home.glob("intent-*.json"))
        require(
            len(intents) <= N
            and [p.name for p in intents]
            == [f"intent-{FIRST + j}.json" for j in range(len(intents))],
            "missing ordinal",
        )
        require(
            all(
                (home / p.name.replace("done-", "intent-")).exists()
                for p in home.glob("done-*.json")
            ),
            "unregistered closure",
        )
        for i in range(FIRST, FIRST + N):
            intent = home / f"intent-{i}.json"
            answer = home / f"done-{i}.json"
            stamp = {
                "id": i,
                "pin": digest(wire(plan(i))),
                "registration": digest(wire(info)),
            }
            if intent.exists():
                require(intent.read_bytes() == wire(stamp), "changed enrollment")
                if answer.exists():
                    data = answer.read_bytes()
                    row = json.loads(data)
                    require(
                        wire(row) == data and row["id"] == i, "damaged completed record"
                    )
                else:
                    require(i == FIRST + len(intents) - 1, "interior gap")
                    row = {"id": i, "reason": "interruption"}
                    save(answer, row)
                    print("Interrupted", i, flush=True)
            else:
                require(not answer.exists(), "unregistered")
                save(intent, stamp)
                print("Enrolled", i, flush=True)
                try:
                    row = dispatch(i, lease.fileno())
                    inspect(row, i)
                except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                    save(answer, {"id": i, "reason": "worker-error"})
                    raise
                save(answer, row)
                print("Resolved", i, flush=True)
            records.append(row)
        require(pinned() == spec, "implementation changed")
        for j, row in enumerate(records):
            inspect(row, FIRST + j)
        archive = wire({"header": info, "rows": records})
        sealed = home / "closed.json.gz"
        if sealed.exists():
            require(
                gzip.decompress(sealed.read_bytes()) == archive, "closed data changed"
            )
        else:
            with sealed.open("xb") as handle:
                handle.write(gzip.compress(archive, mtime=0))
        print("Closed host schedule", len(records), digest(archive))


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = ap.add_mutually_exclusive_group()
    actions.add_argument(
        "--control", type=int, help="one development request with ID 0 to 9999"
    )
    actions.add_argument("--worker", nargs=3, help=argparse.SUPPRESS)
    actions.add_argument("--measure", type=Path, help="start a NEW synthetic calendar")
    actions.add_argument(
        "--resume",
        type=Path,
        help="continue an existing calendar, never repeat a measured ordinal",
    )
    args = ap.parse_args()
    if args.worker:
        i, start, p = args.worker
        sys.stdout.buffer.write(wire(worker(int(i), int(start), p)))
    elif args.control is not None:
        require(0 <= args.control < FIRST, "control ID")
        sample = dispatch(args.control)
        span = inspect(sample, args.control)
        require(span is not None, "control interrupted")
        print(
            "Development only",
            sample["service"]["consumed"],
            span,
            sample["service"]["certificate"],
        )
    elif args.measure or args.resume:
        run(args.measure or args.resume, bool(args.resume))
    else:
        with gzip.open(RESULT, "rb") as f:
            raw = f.read(110_000_001)
        item = json.loads(raw)
        require(
            len(raw) <= 110_000_000
            and wire(item) == raw
            and len(item["rows"]) == N
            and item["header"]["design"] == pinned(),
            "archive",
        )
        for i, row in enumerate(item["rows"], FIRST):
            inspect(row, i)
        print(
            "Rechecked",
            N,
            "scheduled host records including missing responses. No dispatch.",
        )


if __name__ == "__main__":
    main()
