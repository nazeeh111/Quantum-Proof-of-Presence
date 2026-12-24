"""Cold 150M + 60M paced study. Simulation only, each enrollment is final."""

import argparse
import concurrent.futures as cf
import fcntl
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import packed_check
from qpv.core import digest, parse, require, wire
from scripts import cold_stats as s
from scripts import fixed_clock as model
from scripts import paired_clock as c

now = time.perf_counter_ns


def sample(mode, i):
    import numpy as np

    require(np.__version__ == "2.3.5", "use pinned NumPy")
    seed, _, _, cal, test, _, _ = s.MODES[mode]
    cuts = np.array(model.edges(), dtype=np.int64)

    def draw(phase, n):
        generator = np.random.Generator(
            np.random.PCG64(np.random.SeedSequence([seed, i, phase]))
        )
        return tuple(model.packet(generator, cuts) for _ in range(n))

    return draw(0, cal), draw(1, test)


def fold(raw, counter):
    # Fast C11 counting of each six-bit input in order; verify it again offline.
    result = counter.count(raw)
    require(len(result) == 32 and sum(result) == c.SIZE, "corrupt block")
    return result


def collect(raw, counter, start, launch, prior, fast):
    total = [0] * 32
    marks = []
    cost = 0
    h = hashlib.sha256()
    for k in range(1, len(raw) + 1):
        if k == len(raw) - prior + 1:
            launch()
        prompt = now()
        if not fast:
            while (left := start + k * s.S + s.LINK - now()) > 0:
                time.sleep(left / s.S)
        ready = now()
        cpu = time.thread_time_ns()
        packet = raw[k - 1]
        require(len(packet) == c.SIZE, "slot count")
        v = fold(packet, counter)
        h.update(packet)
        total = [x + y for x, y in zip(total, v, strict=True)]
        cost += time.thread_time_ns() - cpu
        marks.append([prompt - start, ready - start, now() - start])
    return {
        "ticks_ns": marks,
        "calibration_sha256": h.hexdigest(),
        "history": total,
        "history_sha256": digest(wire(total)),
        "calibration_cpu_ns": cost,
    }


def worker(folder, fd, start, arm, job, test, lib):
    import packed_service
    import qpv.policies  # noqa: F401 - charge the calibration import in this fresh process
    from qpv.__main__ import allocate

    imported = now()
    with socket.socket(fileno=fd) as peer:
        hist = c.receive(peer)
        received = now()
        plans, fallback = c.fit_plans(hist, job, s.SOURCE, test)
        p = plans[arm]
        fitted = now()
        path = folder / "plan"
        path.write_bytes(wire(p))
        allocate(folder / "attempt.sqlite", p)
        marked = now()
        pin = digest(wire(p))
        c.send_record(peer, pin.encode("ascii"))
        source = c.Pull(peer, start)
        cert = packed_service.projected(path, p, source, folder, lib)
        published = now()
        require(
            len(source.observed) == cert["frames"] and cert["plan_sha256"] == pin,
            "receipt",
        )
        peer.sendall(b"!")
        c.send_record(peer, (folder / "certificate.json").read_bytes())
        import resource

        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        c.save(
            folder / "detail.json",
            {
                "startup_ns": [v - start for v in (imported, received, fitted, marked)],
                "published_ns": published - start,
                "fallback": fallback,
                "pull_ns": source.observed,
                "cpu_ns": [
                    time.process_time_ns(),
                    round(c.NS * (usage.ru_stime + usage.ru_utime)),
                ],
            },
        )


def transfer(d, row, prior, tape, library, counter, lease):
    mode = row["mode"]
    seed, _, _, _, blocks, overlap, fast = s.MODES[mode]
    job = s.name(row["index"], seed)
    children = []
    utc = time.time_ns()
    start = now()
    row.update(origin_ns=start, origin_utc_ns=utc)

    def launch():
        for arm in row["start"]["order"]:
            target = work / arm
            target.mkdir()
            left, right = socket.socketpair()
            left.settimeout(90)
            try:
                with right:
                    args = [
                        sys.executable,
                        "-I",
                        str(Path(__file__).resolve()),
                        "worker",
                        str(target),
                        str(right.fileno()),
                        str(start),
                        arm,
                        job,
                        str(blocks),
                        str(library),
                    ]
                    when = now()
                    proc = subprocess.Popen(
                        args,
                        pass_fds=(right.fileno(), lease),
                        cwd=ROOT,
                        stdout=subprocess.DEVNULL,
                        start_new_session=True,
                    )
            except BaseException:
                left.close()
                raise
            children.append((left, proc, arm, target, when))
            c.save(d / (arm + ".group"), proc.pid)

    with tempfile.TemporaryDirectory(dir=d, ignore_cleanup_errors=True) as temp:
        work = Path(temp)
        try:
            row.update(collect(prior, counter, start, launch, overlap, fast))
            hist = wire(row["history"])
            row["handoff_ns"] = now() - start
            with cf.ThreadPoolExecutor(max_workers=len(children)) as pool:
                clients = {
                    pool.submit(
                        c.serve,
                        conn,
                        proc,
                        arm,
                        folder,
                        hist,
                        tape,
                        start,
                        utc,
                        spawn,
                        fast,
                    ): arm
                    for conn, proc, arm, folder, spawn in children
                }
                rows = c.drain(d, clients)
        finally:
            for sock, proc, *_ in children:
                sock.close()
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=30)
        require(
            set(rows) == set(s.ARMS) and not list(d.glob("*.fault")), "service failure"
        )
        for arm, receipt in rows.items():
            c.reconcile(work / arm / "captured.raw", tape, receipt["frames"])
        row.update(arms=rows, end_ns=now(), end_utc_ns=time.time_ns())


def publish(path, json_object):
    """The marker is made visible by one link, with no replacing write."""
    with tempfile.NamedTemporaryFile(dir=path.parent.parent) as file:
        file.write(wire(json_object))
        file.flush()
        os.fsync(file.fileno())
        os.link(file.name, path)


def enroll(folder, mode, i, session, base):
    path = folder / f"{i:04d}"
    path.mkdir(exist_ok=True)
    require(not path.is_symlink() and not any(path.iterdir()), "duplicate enrollment")
    header = {
        **s.design(mode, i),
        "session_utc_ns": session,
        "session_ns": base,
        "enroll_ns": now(),
        "enroll_utc_ns": time.time_ns(),
    }
    s.valid_start(mode, i, header)
    publish(path / "start", header)
    print("enroll", i, flush=True)
    return path, header


def measure(folder, mode, i, library, counter, lease, session, base):
    d, header = enroll(folder, mode, i, session, base)
    try:
        before = now()
        cal, tape = sample(mode, i)
        tag = c.tape_hash(tape)
        elapsed = now() - before
        row = {
            "start": header,
            "index": i,
            "mode": mode,
            "generated_ns": elapsed,
            "tape_sha256": tag,
            "preparation_ns": before,
        }
        transfer(d, row, cal, tape, library, counter, lease)
        s.validate_row(mode, i, row)
        publish(d / "record", row)
    except BaseException as error:
        c.report_fault(d, "request", "controller", error)
        raise
    print("resolved", i, flush=True)


def read(folder, mode, retire=False):
    _, lanes, n, *_ = s.MODES[mode]
    rows = []
    for d in sorted(folder.iterdir()):
        if not d.is_dir():
            continue
        i = int(d.name)
        require(
            0 <= i < n * lanes and d.name == f"{i:04d}" and not d.is_symlink(),
            "unexpected index",
        )
        require(not any(d.glob("*.fault")), "preserved defect")
        if not (d / "start").exists():
            require(retire and not any(d.iterdir()), "missing enrollment")
            continue
        header = parse((d / "start").read_bytes())
        s.valid_start(mode, i, header)
        arms = {
            a: parse((d / (a + ".json")).read_bytes())
            for a in s.ARMS
            if (d / (a + ".json")).is_file()
        }
        stop = d / "retired"
        if (d / "record").is_file():
            raw = (d / "record").read_bytes()
            record = json.loads(raw)
            require(
                not stop.exists()
                and wire(record) == raw
                and record["start"] == header
                and wire(record["arms"]) == wire(arms)
                and record["index"] == i,
                "changed receipt",
            )
        else:
            if not stop.exists():
                require(retire, "unresolved attempt")
                c.retired(d)
                publish(stop, {"index": i, "retired_utc_ns": time.time_ns()})
            lost = parse(stop.read_bytes())
            require(lost["index"] == i, "retirement order")
            record = {
                **lost,
                "interrupted": True,
                "partial": arms,
                "mode": mode,
                "start": header,
            }
        rows.append(record)
    s.validate(mode, rows, not retire)
    return rows


def preflight(folder, mode):
    import numpy as np

    require(np.__version__ == "2.3.5", "use pinned NumPy")
    signature = s.freeze() if mode == "study" else "engineering"
    design = {"mode": mode, "pin": signature, "host": c.host(), "numpy": np.__version__}
    m = folder / "profile"
    if not m.is_file():
        require(not any(x.is_dir() for x in folder.iterdir()), "missing profile")
        with tempfile.TemporaryDirectory(
            dir=folder.parent, ignore_cleanup_errors=True
        ) as tmp:
            before = now()
            native = packed_check.build(Path(tmp))
            duration = now() - before
            library = folder / native.name
            if not library.exists():
                os.link(native, library)
            else:
                require(
                    digest(library.read_bytes()) == digest(native.read_bytes()),
                    "incomplete operator installation",
                )
        publish(
            m,
            {
                **design,
                "kernel": library.name,
                "kernel_sha256": digest(library.read_bytes()),
                "build_ns": duration,
            },
        )
    config = parse(m.read_bytes())
    require(
        all(config[k] == v for k, v in design.items())
        and config["kernel"] in {"packed.dylib", "packed.so"},
        "profile changed",
    )
    library = folder / config["kernel"]
    require(
        digest(library.read_bytes()) == config["kernel_sha256"], "operator kernel drift"
    )
    counter = packed_check.Kernel(library)
    require(fold(bytes(c.SIZE), counter) == [c.SIZE] + 31 * [0], "C reader preflight")
    model.edges()
    # Exercise the import path and policy on a deterministic calibration control.
    plans, _ = c.fit_plans(
        wire([37500000] * 4 + [0] * 28), "preflight", s.SOURCE, s.TEST
    )
    require(set(s.ARMS) <= plans.keys(), "policy preflight")
    return library, counter


def conduct(folder, mode):
    require(
        folder.is_absolute() and (mode == "study") == (folder == s.STUDY.resolve()),
        "wrong study directory",
    )
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "lease").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        library, counter = preflight(folder, mode)
        previous = read(folder, mode, retire=True)
        _, lanes, n, *_ = s.MODES[mode]
        counts = [sum(r["start"]["lane"] == j for r in previous) for j in range(lanes)]
        print(
            "retained",
            len(previous),
            "interrupted",
            [r["index"] for r in previous if r.get("interrupted")],
            flush=True,
        )
        session = time.time_ns()
        base = now()
        fail = threading.Event()

        def lane(j):
            if counts[j] == n:
                return
            delayed = base + (90 * j * s.S if mode == "study" else 0)
            while (left := delayed - now()) > 0:
                if fail.wait(left / s.S):
                    return
            for k in range(counts[j], n):
                if fail.is_set():
                    return
                try:
                    measure(
                        folder,
                        mode,
                        j + lanes * k,
                        library,
                        counter,
                        lock.fileno(),
                        session,
                        base,
                    )
                except BaseException:
                    fail.set()
                    raise

        with cf.ThreadPoolExecutor(max_workers=lanes) as pool:
            jobs = [pool.submit(lane, j) for j in range(lanes)]
            for job in cf.as_completed(jobs):
                job.result()
        rows = read(folder, mode)
        print("Complete", len(rows), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=[*s.MODES, "worker"])
    p.add_argument("folder", type=Path)
    p.add_argument("values", nargs="*")
    opt = p.parse_args()
    if opt.mode == "worker":
        fd, time0, arm, label, test, lib = opt.values
        worker(opt.folder, int(fd), int(time0), arm, label, int(test), Path(lib))
    else:
        require(not opt.values, "extra inputs")
        conduct(opt.folder.resolve(), opt.mode)


if __name__ == "__main__":
    main()
