"""Causal delivery experiment with the four fixed analytical scores.

No laboratory input. Study launch and offline verification are separate.
"""

import argparse
import concurrent.futures as cf
import fcntl
import json
import resource
import socket
import subprocess
import sys
import tempfile
import time
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, table, validate, wire
from scripts import fixed_stats as f
from scripts import paired_clock as c

STUDY = ROOT / "build/fixed-host"
MANIFEST = ROOT / "data/fixed.sha256"
MODES = {
    "study": (f.SEED, 240, False),
    "timeout": (f.CONTROL, 3, False),
    "paced": (f.CONTROL, 240, False),
    "full": (f.CONTROL, 240, True),
}
D = 500_000 * 10**10
now = time.perf_counter_ns


def freeze():
    c.freeze()
    for line in MANIFEST.read_text(encoding="ascii").splitlines():
        sha, name = line.split("  ")
        require(
            digest((ROOT / name).read_bytes()) == sha, "study file changed: " + name
        )
    return digest(MANIFEST.read_bytes())


def edges():
    """Integer masses for nonzero ABC codes conditional on x + 2*(u xor v)."""
    m = json.loads((ROOT / "data/reference.json").read_bytes())["estimate"]
    m[2][0] -= 1
    m[3][3] += 1
    cuts = []
    for row in m:
        require(min(row) > 0 and sum(row) == 10**10, "row")

        def mass(k, row=row):
            a, b, d = k & 1, (k >> 1) & 1, k >> 2
            return 499999 * row[a + 2 * b] if b == d else 10**10 // 4

        nums = [mass(i) for i in range(8)]
        require(sum(nums) == D, "conditional mass")
        z = list(accumulate(512 * x for x in nums[1:]))
        require(z[-1] <= D, "insufficient mark density")
        cuts.append(z)
    return cuts


def packet(generator, bounds):
    import numpy as np

    bits = generator.integers(4096, size=c.SIZE, dtype=np.uint16)
    settings = (bits & 7).astype(np.uint8)
    where = np.flatnonzero(bits < 8)
    b = settings[where]
    xy = (b & 3) ^ ((b >> 1) & 2)
    ticket = generator.integers(D, size=(len(b), 1), dtype=np.int64)
    codes = (np.count_nonzero(ticket >= bounds[xy], axis=1) + 1) % 8
    settings[where] |= codes.astype(np.uint8) << 3
    return settings.tobytes()


def source(seed, i, blocks):
    import numpy as np

    require(np.__version__ == "2.3.5", "pinned NumPy")
    gen = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, i])))
    cuts = np.asarray(edges(), dtype=np.int64)
    return tuple(packet(gen, cuts) for _ in range(blocks))


def template(arm, seed, i, blocks):
    require(arm in f.ARMS and seed in (f.SEED, f.CONTROL), "arm")
    name = "deadline-1s" if arm == "average" else "matched-" + arm
    p = parse((ROOT / "math" / (name + ".plan")).read_bytes())
    require(
        p["schedule"] == "anytime"
        and p["expected_slots"] == 60000000
        and p["evidence"] == "simulation"
        and p["arm"] == "bounded"
        and p["slots"] == p["attempt"] == 1
        and p["block"] == c.SIZE
        and len(p["candidates"]) == 1,
        "fixed plan",
    )
    p.update(job=f"fixed-{seed}-{i}", evidence="packed-replay")
    if blocks != 240:
        require(seed == f.CONTROL and blocks == 3, "control horizon")
        p["expected_slots"] = blocks * c.SIZE
    validate(p)
    return p


def templates(seed, i, blocks):
    plans = {a: template(a, seed, i, blocks) for a in f.ARMS}
    s = plans["same_score"]
    require(
        plans["coupled"] == {**s, "extension": "constant_ns"}
        and s["extension"] == "constant",
        "same-score comparison",
    )
    x, y = (
        table(plans[a]["candidates"][0], plans[a]["extension"])
        for a in ("same_score", "coupled")
    )
    require(x[0] == y[0] and x[1] > y[1], "different raw increments or charge order")
    for p in plans.values():
        require(
            all(
                p[k] == s[k]
                for k in s.keys()
                - {"source", "source_sha256", "extension", "candidates"}
            ),
            "plan scope",
        )
    return plans


def worker(folder, fd, start, arm, seed, i, blocks, lib):
    import packed_service
    from qpv.__main__ import allocate

    imported = now()
    with socket.socket(fileno=fd) as peer:
        pin = c.receive(peer)
        loaded = now()
        p = template(arm, seed, i, blocks)
        require(digest(wire(p)).encode("ascii") == pin, "wrong controller registration")
        ready = now()
        plan = folder / "plan"
        plan.write_bytes(wire(p))
        allocate(folder / "attempt.sqlite", p)
        registered = now()
        c.send_record(peer, pin)
        pull = c.Pull(peer, start)
        cert = packed_service.projected(plan, p, pull, folder, lib)
        published = now()
        require(len(pull.observed) == cert["frames"], "pull count")
        peer.sendall(b"!")
        c.send_record(peer, (folder / "certificate.json").read_bytes())
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        c.save(
            folder / "detail.json",
            {
                "startup_ns": [
                    x - start for x in (imported, loaded, ready, registered)
                ],
                "published_ns": published - start,
                "pull_ns": pull.observed,
                "fallback": False,
                "cpu_ns": [
                    time.process_time_ns(),
                    round(c.NS * (usage.ru_utime + usage.ru_stime)),
                ],
            },
        )


def header(i, mode):
    seed, blocks, fast = MODES[mode]
    order = sorted(f.ARMS, key=lambda a: digest(wire([seed, i, a])))
    return {"index": i, "seed": seed, "blocks": blocks, "fast": fast, "order": order}


def dispatch(root, record, tape, lib, lease):
    seed, i, blocks = record["seed"], record["index"], record["blocks"]
    pins = {
        a: digest(wire(p)).encode("ascii")
        for a, p in templates(seed, i, blocks).items()
    }
    clients = {}
    processes = []
    with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as td:
        utc = time.time_ns()
        start = now()
        record.update(launch_utc_ns=utc, launch_ns=start)
        try:
            with cf.ThreadPoolExecutor(len(f.ARMS)) as pool:
                for a in record["order"]:
                    read = None
                    try:
                        d = Path(td) / a
                        d.mkdir()
                        read, write = socket.socketpair()
                        with write:
                            read.settimeout(90)
                            command = [
                                sys.executable,
                                "-I",
                                str(Path(__file__).resolve()),
                                str(d),
                                "--worker",
                                str(write.fileno()),
                                str(start),
                                a,
                                str(seed),
                                str(i),
                                str(blocks),
                                str(lib),
                            ]
                            begin = now()
                            child = subprocess.Popen(
                                command,
                                cwd=ROOT,
                                pass_fds=(write.fileno(), lease),
                                start_new_session=True,
                                stdout=subprocess.DEVNULL,
                            )
                            processes.append(child)
                        c.save(root / (a + ".group"), child.pid)
                        clients[
                            pool.submit(
                                c.serve,
                                read,
                                child,
                                a,
                                d,
                                pins[a],
                                tape,
                                start,
                                utc,
                                begin,
                                record["fast"],
                            )
                        ] = a
                    except Exception as exc:  # noqa: BLE001 - preserve the failure and prevent timing claims
                        if read is not None:
                            read.close()
                        c.report_fault(root, a, "spawn", exc)
                rows = c.drain(root, clients)
        finally:
            for proc in processes:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=30)
        for arm, row in rows.items():
            try:
                require(
                    row["plan_sha256"].encode("ascii") == pins[arm],
                    "registration changed",
                )
                c.reconcile(Path(td) / arm / "captured.raw", tape, row["frames"])
            except Exception as exc:  # noqa: BLE001 - preserve the failure and prevent timing claims
                c.report_fault(root, arm, "evidence", exc)
        require(
            not any(root.glob("*.fault")) and set(rows) == set(f.ARMS),
            "preserved defect",
        )
    record["arms"] = rows
    record["end_ns"] = now()
    record["end_utc_ns"] = time.time_ns()


def measure(root, i, mode, lib, lease, session):
    d = root / f"{i:03}"
    row = header(i, mode)
    d.mkdir()
    row.update(session_utc_ns=session, enroll_utc_ns=time.time_ns())
    c.save(d / "enroll.json", row)
    print("enrolled", i, flush=True)
    try:
        then = now()
        tape = source(row["seed"], i, row["blocks"])
        row["tape_sha256"] = c.tape_hash(tape)
        row["generation_ns"] = now() - then
        dispatch(d, row, tape, lib, lease)
        c.save(d / "complete.json", row)
    except Exception as exc:
        c.report_fault(d, "controller", "job", exc)
        raise
    print("resolved", i, "ordered and checked", flush=True)
    return row


def enrolled(root, mode):
    limit = f.CHECKS[-1] if mode == "study" else 1
    seen = {d.name for d in root.iterdir() if d.is_dir()}
    require(
        len(seen) <= limit and seen == {f"{i:03}" for i in range(len(seen))}, "indexes"
    )
    rows = []
    for i in range(len(seen)):
        d = root / f"{i:03}"
        require(not any(d.glob("*.fault")), "unresolved worker problem")
        first = d / "enroll.json"
        h = header(i, mode)
        if first.exists():
            data = parse(first.read_bytes())
            require(
                set(data) == set(h) | {"session_utc_ns", "enroll_utc_ns"}
                and all(data[k] == v for k, v in h.items()),
                "enrollment",
            )
            h = data
        dest = d / "complete.json"
        if not dest.exists():
            c.retired(d)
            rows.append(
                {
                    **h,
                    "interrupted": True,
                    "partial": {
                        a: parse((d / (a + ".json")).read_bytes())
                        for a in f.ARMS
                        if (d / (a + ".json")).is_file()
                    },
                }
            )
            continue
        raw = dest.read_bytes()
        row = json.loads(raw)
        require(
            first.is_file()
            and wire(row) == raw
            and all(row[k] == v for k, v in h.items()),
            "record",
        )
        require(set(row["arms"]) == set(f.ARMS), "receipt count")
        for a, r in row["arms"].items():
            require((d / (a + ".json")).read_bytes() == wire(r), "receipt drift")
        rows.append(row)
    return rows


def prepare(root, mode):
    import packed_check

    path = root / "profile.json"
    h = {"mode": mode, "host": c.host(), "manifest": freeze()}
    if not path.exists():
        require(not any(d.is_dir() for d in root.iterdir()), "missing header")
        then = now()
        lib = packed_check.build(root)
        c.save(
            path,
            {
                **h,
                "compile_ns": now() - then,
                "kernel": lib.name,
                "kernel_sha256": digest(lib.read_bytes()),
            },
        )
    obj = parse(path.read_bytes())
    require(
        all(obj[k] == v for k, v in h.items())
        and obj["kernel"] in ("packed.dylib", "packed.so"),
        "profile changed",
    )
    lib = root / obj["kernel"]
    require(digest(lib.read_bytes()) == obj["kernel_sha256"], "operator binary changed")
    return lib


def preflight(mode):
    # Verify the interpreter, generator and plan schema before any enrollment.
    # This draws no source, including a control source.
    import numpy as np

    require(np.__version__ == "2.3.5", "pinned NumPy")
    seed, blocks, _ = MODES[mode]
    edges()
    templates(seed, 0, blocks)
    freeze()


def conduct(root, mode):
    preflight(mode)
    root = root.resolve()
    require((root == STUDY) == (mode == "study"), "study directory")
    root.mkdir(parents=True, exist_ok=True)
    with (root / "lock").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        session = time.time_ns()
        lib = prepare(root, mode)
        rows = enrolled(root, mode)
        print(
            "retained",
            len(rows),
            "interrupted",
            [r["index"] for r in rows if r.get("interrupted")],
            flush=True,
        )
        if mode == "study":
            f.review(rows, False)
        limit = f.CHECKS[-1] if mode == "study" else 1
        while len(rows) < limit and not f.stop(rows):
            rows.append(measure(root, len(rows), mode, lib, lease.fileno(), session))
            if len(rows) in f.CHECKS:
                print(
                    "inspection",
                    json.dumps(f.inspect(rows), sort_keys=True),
                    flush=True,
                )
        if mode == "study":
            f.review(rows, True)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("directory", type=Path)
    p.add_argument("--mode", choices=list(MODES), default="timeout")
    p.add_argument("--worker", nargs=7, help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.worker:
        fd, start, arm, seed, i, blocks, lib = a.worker
        worker(
            a.directory,
            int(fd),
            int(start),
            arm,
            int(seed),
            int(i),
            int(blocks),
            Path(lib),
        )
    else:
        conduct(a.directory, a.mode)


if __name__ == "__main__":
    main()
