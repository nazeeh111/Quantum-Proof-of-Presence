"""Paired, locally delivered, independently checked jobs. Never drives a laboratory.

The open-loop source is a simulation. Its controller releases only requested
packets, after their due times, over real local sockets. Each verifier runs
in a fresh process. No device or optical timing claims follow from this test.
"""

import argparse
import concurrent.futures
import fcntl
import hashlib
import json
import os
import platform
import resource
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, wire

NS = 1_000_000_000
LINK = 27_000_000
SIZE = 250_000
N = 144
SEED = 2026122021
SMOKE = 2026122020
ARMS = (
    "paper_endpoint",
    "paper_stop",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
)
POLICY = "a6b1f258b55ca0598aad7318df955352406855b3aee29486bfa16aa0adef25bd"
now = time.perf_counter_ns


def order(seed, index):
    return sorted(ARMS, key=lambda x: digest(wire([seed, index, x])))


def thresholds(p):
    """Seven cumulative cut points per setting, rounded once on a 2**62 grid."""
    from fractions import Fraction
    from itertools import accumulate

    import numpy as np

    cuts = []
    for xy in range(4):
        cumulative = accumulate(4 * Fraction(x) for x in p[xy + 4 :: 4])
        edges = [round(x * (1 << 62)) for x in cumulative]
        require(
            len(edges) == 7
            and edges == sorted(edges)
            and 0 <= edges[0] <= edges[-1] <= 1 << 53,
            "invalid conditional law",
        )
        cuts.append(edges)
    return np.asarray(cuts, dtype=np.int64)


def packet(g, edges):
    """Draw all settings. Only a Bernoulli(1/512) subset can have nonzero outputs."""
    import numpy as np

    data = g.integers(8, size=SIZE, dtype=np.uint8)
    k = g.binomial(SIZE, 1 / 512)
    pos = g.choice(SIZE, size=k, replace=False, shuffle=False)
    b = data[pos]
    xy = (b & 3) ^ ((b >> 1) & 2)
    mark = g.integers(1 << 53, size=(k, 1), dtype=np.int64)
    # Ranks 0..6 become the seven nonzero outputs. Rank 7 wraps to zero.
    abc = (np.count_nonzero(mark >= edges[xy], axis=1) + 1) % 8
    data[pos] |= abc.astype(np.uint8) << 3
    return data.tobytes()


def sample(seed, index, blocks):
    """Controller only. This statistical model never supplies laboratory randomness."""
    import numpy as np

    from qpv.design import law

    require(np.__version__ == "2.3.5", "use the pinned NumPy")
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, index])))
    p = law()
    history = wire(g.multinomial(150_000_000, p).tolist())
    edges = thresholds(p)
    return history, tuple(packet(g, edges) for _ in range(blocks))


def tape_hash(tape):
    h = hashlib.sha256()
    for block in tape:
        h.update(block)
    return h.hexdigest()


def fit_plans(history, job, source, blocks):
    from qpv.policies import calibrate, policies

    data = (ROOT / "data/policy.json").read_bytes()
    require(digest(data) == POLICY, "policy drift")
    counts = parse(history)
    prior = calibrate(counts, digest(history))
    plans = policies(
        "bounded",
        prior,
        json.loads(data),
        job=job,
        source=source,
        evidence="packed-replay",
    )
    if blocks != 240:
        for p in plans.values():
            p["expected_slots"] = blocks * SIZE
    return plans, prior.fallback


def save(path, obj):
    """A durable append-only completion marker on the study filesystem."""
    work = path.with_suffix(".partial")
    with work.open("xb") as f:
        f.write(wire(obj))
        f.flush()
        os.fsync(f.fileno())
    os.link(work, path)
    work.unlink()


def exact(sock, amount):
    out = bytearray()
    while len(out) < amount:
        msg = sock.recv(amount - len(out))
        if not msg:
            raise EOFError("premature socket close")
        out.extend(msg)
    return bytes(out)


def send_record(sock, data):
    require(1 <= len(data) <= 65536, "record length")
    sock.sendall(len(data).to_bytes(4, "big") + data)


def receive(sock):
    size = int.from_bytes(exact(sock, 4), "big")
    require(1 <= size <= 65536, "bad size")
    return exact(sock, size)


class Pull:
    def __init__(self, sock, start):
        self.sock = sock
        self.start = start
        self.observed = []

    def read(self, n):
        require(n == SIZE, "partial request")
        prompt = now()
        self.sock.sendall(b"?")
        block = exact(self.sock, n)
        self.observed.append([prompt - self.start, now() - self.start])
        return block


def child(folder, fd, start, arm, job, source, blocks):
    import fastpacked
    import qpv.policies  # noqa: F401 - load the calibration dependencies inside the launch interval
    from qpv.__main__ import allocate
    from qpv.parallel import joined

    imported = now()
    with socket.socket(fileno=fd) as sock:
        history = receive(sock)
        loaded = now()
        plans, fallback = fit_plans(history, job, source, blocks)
        p = plans[arm]
        fitted = now()
        spec = folder / "plan"
        spec.write_bytes(wire(p))
        allocate(folder / "attempt.sqlite", p)
        registered = now()
        send_record(sock, digest(wire(p)).encode("ascii"))
        pull = Pull(sock, start)
        cert = joined(spec, p, pull, lambda f: fastpacked.frames(f, p), folder)
        published = now()
        require(len(pull.observed) == cert["frames"], "position differs")
        sock.sendall(b"!")
        send_record(sock, (folder / "certificate.json").read_bytes())
        # Detail logging happens after the checked certificate has left this process.
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        save(
            folder / "detail.json",
            {
                "startup_ns": [
                    t - start for t in (imported, loaded, fitted, registered)
                ],
                "published_ns": published - start,
                "pull_ns": pull.observed,
                "fallback": fallback,
                "cpu_ns": [
                    time.process_time_ns(),
                    round(NS * (usage.ru_utime + usage.ru_stime)),
                ],
            },
        )


def serve(sock, proc, arm, folder, history, tape, start, utc, spawned, fast):
    with sock:
        send_record(sock, history)
        pin = receive(sock).decode("ascii")
        require(pin == digest((folder / "plan").read_bytes()), "plan at origin")
        origin = now()
        service = []
        while True:
            request = exact(sock, 1)
            asked = now()
            if request == b"!":
                break
            require(request == b"?" and len(service) < len(tape), "unexpected pull")
            j = len(service)
            due = origin + (0 if fast else (j + 1) * NS + LINK)
            while (delay := due - now()) > 0:
                time.sleep(delay / NS)
            sent = now()
            sock.sendall(tape[j])
            service.append([asked - start, sent - start, now() - start])
        raw = receive(sock)
        cert = parse(raw)
        require(cert["plan_sha256"] == pin == digest(wire(cert["plan"])), "receipt pin")
        require(raw == (folder / "certificate.json").read_bytes(), "receipt bytes")
        require(
            cert["frames"] == len(service) and cert["consumed"] == SIZE * len(service),
            "receipt length",
        )
        received = now()
        civil = time.time_ns()
        require(proc.wait(timeout=90) == 0, "producer failed")
        exited = now()
    row = parse((folder / "detail.json").read_bytes())
    row.update(
        arm=arm,
        spawned_ns=spawned - start,
        origin_ns=origin - start,
        service_ns=service,
        receipt_ns=received - start,
        utc_elapsed_ns=civil - utc,
        exited_ns=exited - start,
        frames=len(service),
        status=cert["status"],
        certificate_sha256=digest(raw),
        plan_sha256=pin,
        chain_sha256=cert["chain_sha256"],
        trace_sha256=digest((folder / "trace.jsonl").read_bytes()),
    )
    return row


def report_fault(root, arm, stage, error):
    save(
        root / f"{arm}-{stage}.fault",
        {
            "arm": arm,
            "stage": stage,
            "type": type(error).__name__,
            "reason": str(error)[:400],
        },
    )


def drain(root, clients):
    rows = {}
    for future in concurrent.futures.as_completed(clients):
        arm = clients[future]
        try:
            row = future.result()
            save(root / (arm + ".json"), row)
            rows[arm] = row
        except Exception as exc:  # noqa: BLE001 - preserve every defect and fail the group
            report_fault(root, arm, "receipt", exc)
    return rows


def reconcile(path, tape, count):
    with path.open("rb") as raw:
        for block in tape[:count]:
            require(raw.read(SIZE) == block, "spool differs")
        require(not raw.read(1), "spool past crossing")


def dispatch(root, history, tape, names, job, source, fast, lease):
    """One private session per producer. Checker processes share its process group."""
    clients = {}
    procs = []
    with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as td:
        utc = time.time_ns()
        start = now()
        try:
            with concurrent.futures.ThreadPoolExecutor(len(names)) as pool:
                for arm in names:
                    reader = None
                    try:
                        folder = Path(td) / arm
                        folder.mkdir()
                        reader, writer = socket.socketpair()
                        with writer:
                            reader.settimeout(90)
                            command = [
                                sys.executable,
                                "-I",
                                str(Path(__file__).resolve()),
                                str(folder),
                                "--worker",
                                str(writer.fileno()),
                                str(start),
                                arm,
                                job,
                                source,
                                str(len(tape)),
                            ]
                            spawned = now()
                            proc = subprocess.Popen(
                                command,
                                cwd=ROOT,
                                pass_fds=(writer.fileno(), lease),
                                start_new_session=True,
                                stdout=subprocess.DEVNULL,
                            )
                            procs.append(proc)
                        # No worker can launch its checker before receiving history.
                        save(root / (arm + ".group"), proc.pid)
                        future = pool.submit(
                            serve,
                            reader,
                            proc,
                            arm,
                            folder,
                            history,
                            tape,
                            start,
                            utc,
                            spawned,
                            fast,
                        )
                        clients[future] = arm
                    except Exception as exc:  # noqa: BLE001 - preserve every defect and fail the group
                        if reader is not None:
                            reader.close()
                        report_fault(root, arm, "launch", exc)
                rows = drain(root, clients)
        finally:
            for proc in procs:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=30)
        # Reconcile after delivery so this pass cannot delay another certificate.
        for arm, row in rows.items():
            try:
                reconcile(Path(td) / arm / "captured.raw", tape, row["frames"])
            except Exception as exc:  # noqa: BLE001 - preserve every defect and fail the group
                report_fault(root, arm, "reconciliation", exc)
        require(
            not any(root.glob("*.fault")) and set(rows) == set(names),
            "service defect preserved for investigation",
        )
    return rows


def retired(folder):
    """A signal of zero checks existence only. Never signal a process on resume."""
    for marker in folder.glob("*.group"):
        group = parse(marker.read_bytes())
        require(type(group) is int and group > 1, "process group")
        try:
            os.killpg(group, 0)
        except ProcessLookupError:
            continue
        raise RuntimeError("prior services still running")


def freeze():
    path = ROOT / "data/paired.sha256"
    for line in path.read_text(encoding="ascii").splitlines():
        pin, name = line.split("  ")
        require(
            digest((ROOT / name).read_bytes()) == pin, "changed campaign file " + name
        )
    return digest(path.read_bytes())


def host():
    return [
        platform.system(),
        platform.release(),
        platform.machine(),
        platform.python_version(),
    ]


def job_name(seed, index):
    return f"packed-pair-{seed}-{index}"


def metadata(seed, index, blocks, fast):
    return {
        "version": 1,
        "seed": seed,
        "index": index,
        "blocks": blocks,
        "fast": fast,
        "order": order(seed, index),
        "policy_sha256": POLICY,
        "host": host(),
    }


def consume(folder, seed, index, blocks, fast, lease):
    record = metadata(seed, index, blocks, fast)
    folder.mkdir()
    save(folder / "start.json", record)
    print("enrolled", index, flush=True)
    then = now()
    history, tape = sample(seed, index, blocks)
    record.update(history_sha256=digest(history), tape_sha256=tape_hash(tape))
    record["generation_ns"] = now() - then
    record["arms"] = dispatch(
        folder,
        history,
        tape,
        record["order"],
        job_name(seed, index),
        "synthetic-150M-prior",
        fast,
        lease,
    )
    save(folder / "record.json", record)
    print(
        "resolved",
        index,
        " ".join(
            f"{a} {v['status']} {v['frames']} {v['receipt_ns'] / NS:.3f}s"
            for a, v in record["arms"].items()
        ),
        flush=True,
    )


def records(root, count, seed, blocks, fast):
    result = []
    for i in range(count):
        d = root / f"{i:03}"
        if not d.is_dir():
            break
        require(not any(d.glob("*.fault")), "preserved service defect")
        start = d / "start.json"
        if start.exists():
            m = parse(start.read_bytes())
            expected = metadata(seed, i, blocks, fast)
            require(
                m.keys() == expected.keys()
                and all(m[k] == v for k, v in expected.items() if k != "host"),
                "inconsistent enrollment",
            )
        else:
            m = metadata(seed, i, blocks, fast)
            m["host"] = None
        path = d / "record.json"
        if path.exists():
            record = json.loads(path.read_bytes())
            require(
                start.is_file() and all(m[k] == record[k] for k in m),
                "row differs from start",
            )
            require(set(record["arms"]) == set(ARMS), "missing arm")
            for arm in ARMS:
                require(
                    wire(record["arms"][arm]) == (d / (arm + ".json")).read_bytes(),
                    "receipt drift",
                )
        else:
            retired(d)
            record = dict(
                m,
                interrupted=True,
                partial={
                    a: parse((d / (a + ".json")).read_bytes())
                    for a in ARMS
                    if (d / (a + ".json")).is_file()
                },
            )
        result.append(record)
    require(
        {p.name for p in root.iterdir() if p.is_dir()}
        == {f"{j:03}" for j in range(len(result))},
        "missing, extra or disordered request",
    )
    return result


def conduct(root, mode):
    count, seed, blocks, fast = {
        "study": (N, SEED, 240, False),
        "timeout": (1, SMOKE, 3, False),
        "full-control": (1, SMOKE, 240, True),
        "paced-control": (1, SMOKE, 240, False),
    }[mode]
    protocol = {"mode": mode}
    if mode == "study":
        require(
            root.resolve() == ROOT / "build/host-pairs",
            "one study directory per checkout",
        )
        protocol.update(freeze=freeze(), runtime=host())
    root.mkdir(parents=True, exist_ok=True)
    with (root / "campaign.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        header = root / "mode.json"
        if not header.exists():
            require(not any(p.is_dir() for p in root.iterdir()), "missing header")
            save(header, protocol)
        require(parse(header.read_bytes()) == protocol, "different campaign")
        previous = records(root, count, seed, blocks, fast)
        print(
            "prior enrollments",
            len(previous),
            "interrupted",
            [r["index"] for r in previous if r.get("interrupted")],
            flush=True,
        )
        for i in range(len(previous), count):
            consume(root / f"{i:03}", seed, i, blocks, fast, lock.fileno())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument(
        "--mode",
        choices=["study", "timeout", "full-control", "paced-control"],
        default="timeout",
    )
    cli.add_argument("--worker", nargs=6, help=argparse.SUPPRESS)
    args = cli.parse_args()
    if args.worker:
        fd, start, arm, job, source, blocks = args.worker
        child(args.directory, int(fd), int(start), arm, job, source, int(blocks))
    else:
        conduct(args.directory, args.mode)
