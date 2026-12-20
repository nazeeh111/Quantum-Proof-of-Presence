"""One signed two-party transfer with two different release clocks."""

import argparse
import base64
import concurrent.futures as cf
import fcntl
import gzip
import hashlib
import io
import json
import socket
import subprocess
import sys
import time
import zlib
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, verify, wire
from scripts import paired_audit as audit
from scripts import paired_clock as c
from scripts.paired_stats import bracket

SEED = 2026122042
JOB = "CURBy-28294-28297-two-party"
SOURCE = "CURBy-28293-history-duplicated-B-synthetic-U"
PINS = {
    "data/curby.json": "86575e2450afbda426556ce48e0952fe740cc17f9f11f4eac23d0b49537959ee",
    "data/curby-bins.json": "f816977e52334223365a899c73417e7e4324d98c150d59120bd69ae0592c8eee",
    "results/beacon.json": "cef664919bdcd76c8205eb45dea5278b424fef62408a117a458faf82fb9e5124",
    "results/surrogate.json": "1e470dfeff8f1f36395df2fa884849b61e9004fdb8a7e8fc0424e1cffed5f749",
}
MODES = ("seconds", "releases", "ungated")


def original(path):
    raw = (ROOT / path).read_bytes()
    require(digest(raw) == PINS[path], "source commitment")
    return json.loads(raw)


def dates(field="release"):
    pins = original("data/curby.json")["records"]
    signed = original("results/beacon.json")["rows"]
    events = []
    start = datetime.fromisoformat(pins[1]["requested_utc"].replace("Z", "+00:00"))
    for i, (p, r) in enumerate(zip(pins, signed, strict=True)):
        require(p["round"] == r["round"] == 28293 + i, "order")
        stamp = datetime.fromisoformat(p["requested_utc"].replace("Z", "+00:00"))
        dt = stamp - start
        ms = (dt.days * 86400 + dt.seconds) * 1000 + dt.microseconds // 1000
        require(dt.microseconds % 1000 == 0, "timestamp precision")
        events.append((ms + r[f"request_to_{field}_ms"]) * 1_000_000)
    require(
        events[0] < 0 < events[1]
        and events == sorted(set(events))
        and len(events) == 5,
        "unavailable calibration or wrong file order",
    )
    return events[1:]


def due(mode, origin, j, releases):
    require(1 <= j <= 240 and mode in MODES, "packet calendar")
    if mode == "seconds":
        return origin + j * c.NS + c.LINK
    if mode == "releases":
        return releases[(j - 1) // 60]
    return 0


def decode(path, pin, signed):
    import numpy as np

    require(path.stat().st_size == pin["bytes"], "input size")
    b = path.read_bytes()
    require(
        digest(b) == pin["sha256"]
        and hashlib.sha3_512(b).hexdigest() == signed["data_sha3_512"],
        "archive hash or signed commitment",
    )
    d = zlib.decompressobj()
    plain = d.decompress(
        base64.b64decode(b"".join(b.split()), validate=True), 100_000_000
    )
    require(d.eof and not d.unused_data and len(plain) % 4 == 0, "format")
    return np.frombuffer(plain, dtype=np.uint8).reshape(-1, 4)


def material(folder):
    import numpy as np

    require(np.__version__ == "2.3.5", "pinned generator")
    prior = original("data/curby-bins.json")
    pins = original("data/curby.json")["records"]
    signed = original("results/beacon.json")["rows"]
    tape = []
    tails = []
    g = np.random.Generator(np.random.PCG64(SEED))
    for k, (pin, old, meta) in enumerate(zip(pins, prior, signed, strict=True)):
        require(pin["round"] == old["round"] == meta["round"] == 28293 + k, "pulse")
        rows = decode(folder / "curby" / (str(pin["round"]) + ".bin"), pin, meta)
        require(
            len(rows) == old["available"] and len(old["seconds"]) == 60, "pulse length"
        )
        for j, row in enumerate(old["seconds"]):
            x, y, a, b = rows[j * c.SIZE : (j + 1) * c.SIZE].T
            require(
                1 <= min(x.min(), y.min()) and max(x.max(), y.max()) <= 2, "setting"
            )
            code = (x - 1) + 2 * (y - 1) + 4 * (a > 0) + 24 * (b > 0)
            require(np.bincount(code, minlength=32).tolist() == row, "changed second")
            if k:
                u = g.integers(0, 2, c.SIZE, dtype=np.uint8)
                v = u ^ (y - 1)
                tape.append(
                    ((x - 1) + 2 * u + 4 * v + 8 * (a > 0) + 48 * (b > 0))
                    .astype(np.uint8)
                    .tobytes()
                )
        x, y, a, b = rows[15_000_000:].T
        valid = (x >= 1) & (x <= 2) & (y >= 1) & (y <= 2)
        tails.append(
            {
                "round": pin["round"],
                "unused": len(x),
                "invalid_setting": int((~valid).sum()),
                "clicks_a": int((a > 0).sum()),
                "clicks_b": int((b > 0).sum()),
                "both": int(((a > 0) & (b > 0)).sum()),
            }
        )
    require(len(tape) == 240, "record count")
    ordered = [row for p in prior[1:] for row in p["seconds"]]
    require([v for v, _ in audit.folded(tape)] == ordered, "packed count disagreement")
    history = wire([sum(b) for b in zip(*prior[0]["seconds"], strict=True)])
    return history, tape, tails


def launch(folder, arm, start, lock):
    reader, writer = socket.socketpair()
    reader.settimeout(90)
    with writer:
        spawned = c.now()
        proc = subprocess.Popen(
            [
                sys.executable,
                "-I",
                str(ROOT / "scripts/paired_clock.py"),
                str(folder),
                "--worker",
                str(writer.fileno()),
                str(start),
                arm,
                JOB,
                SOURCE,
                "240",
            ],
            pass_fds=(writer.fileno(), lock),
            start_new_session=True,
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
        )
    return reader, proc, spawned


def service(
    root, folder, mode, arm, history, tape, start, utc, releases, reader, proc, spawned
):
    try:
        c.save(root / (arm + ".group"), proc.pid)
        with reader:
            c.send_record(reader, history)
            pin = c.receive(reader).decode("ascii")
            require(pin == digest((folder / "plan").read_bytes()), "pre-test pin")
            origin = c.now() - start
            service_times = []
            while True:
                signal = c.exact(reader, 1)
                asked = c.now() - start
                if signal == b"!":
                    break
                require(
                    signal == b"?" and len(service_times) < len(tape),
                    "unexpected demand",
                )
                j = len(service_times) + 1
                eligible = due(mode, origin, j, releases)
                while (wait := eligible + start - c.now()) > 0:
                    time.sleep(wait / c.NS)
                sent = c.now() - start
                reader.sendall(tape[j - 1])
                service_times.append([asked, sent, c.now() - start])
            raw = c.receive(reader)
            cert = parse(raw)
            require(
                raw == (folder / "certificate.json").read_bytes()
                and cert["plan_sha256"] == pin == digest(wire(cert["plan"])),
                "returned certificate",
            )
            require(
                cert["frames"] == len(service_times)
                and cert["consumed"] == c.SIZE * len(service_times),
                "delivered size",
            )
            receipt = c.now() - start
            civil = time.time_ns() - utc
            require(proc.wait(timeout=90) == 0, "checker or worker")
            exited = c.now() - start
        result = parse((folder / "detail.json").read_bytes())
        result.update(
            arm=arm,
            spawned_ns=spawned - start,
            origin_ns=origin,
            service_ns=service_times,
            receipt_ns=receipt,
            utc_elapsed_ns=civil,
            exited_ns=exited,
            frames=len(service_times),
            status=cert["status"],
            certificate_sha256=digest(raw),
            plan_sha256=pin,
            chain_sha256=cert["chain_sha256"],
            trace_sha256=digest((folder / "trace.jsonl").read_bytes()),
        )
        return result
    finally:
        reader.close()
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=30)


def ordering(mode):
    names = c.order(SEED, 0)
    return names[::-1] if mode == "releases" else names


def measure(folder, mode, source):
    require(mode in MODES, "clock mode")
    folder.mkdir(parents=True, exist_ok=False)
    c.save(folder / "start.json", {"mode": mode, "order": ordering(mode), "seed": SEED})
    before = c.now()
    history, tape, tails = material(source)
    rec = {
        "mode": mode,
        "source": SOURCE,
        "job": JOB,
        "host": c.host(),
        "order": ordering(mode),
        "history_sha256": digest(history),
        "tape_sha256": c.tape_hash(tape),
        "tails": tails,
        "result_ns": dates("result"),
        "release_ns": dates(),
    }
    rec["preparation_ns"] = c.now() - before
    print("ready", mode, "file preparation", rec["preparation_ns"] / c.NS, flush=True)
    td = folder / "evidence"
    td.mkdir()
    with (folder / "active.lock").open("xb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fs = {}
        utc = time.time_ns()
        start = c.now()
        with cf.ThreadPoolExecutor(len(c.ARMS)) as pool:
            for arm in rec["order"]:
                d = Path(td) / arm
                d.mkdir()
                try:
                    worker = launch(d, arm, start, lock.fileno())
                    fs[
                        pool.submit(
                            service,
                            folder,
                            d,
                            mode,
                            arm,
                            history,
                            tape,
                            start,
                            utc,
                            rec["release_ns"],
                            *worker,
                        )
                    ] = arm
                except (OSError, RuntimeError, ValueError) as exc:
                    c.report_fault(folder, arm, "launch", exc)
            rec["arms"] = c.drain(folder, fs)
        require(set(rec["arms"]) == set(c.ARMS), "preserved worker defect")
        for arm, row in rec["arms"].items():
            c.reconcile(Path(td) / arm / "captured.raw", tape, row["frames"])
    c.save(folder / "complete.json", rec)
    inspect(rec, mode, (history, tape, tails))
    return rec


def inspect(rec, mode, restore=None):
    ref = original("results/surrogate.json")["groups"][-1]
    require(
        rec["release_ns"] == dates() and rec["result_ns"] == dates("result"),
        "signed times",
    )
    require(
        rec["source"] == SOURCE
        and rec["job"] == JOB
        and rec["mode"] == mode
        and rec["order"] == ordering(mode)
        and set(rec["arms"]) == set(c.ARMS),
        "study arms",
    )
    old = original("data/curby-bins.json")
    require(len(rec["tails"]) == len(old), "number of pulses")
    for raw, extra in zip(old, rec["tails"], strict=True):
        require(
            extra["unused"] == raw["available"] - 15_000_000
            and extra["round"] == raw["round"],
            "suffix",
        )
        require(
            0 <= extra["both"] <= min(extra["clicks_a"], extra["clicks_b"])
            and max(extra["clicks_a"], extra["clicks_b"], extra["invalid_setting"])
            <= extra["unused"],
            "suffix counts",
        )
    audit.ordered(*(rec["arms"][a]["spawned_ns"] for a in rec["order"]))
    if restore:
        history, tape, tails = restore
        require(
            digest(history) == rec["history_sha256"]
            and c.tape_hash(tape) == rec["tape_sha256"]
            and tails == rec["tails"],
            "changed archive",
        )
        plans, fallback = c.fit_plans(history, JOB, SOURCE, 240)
        folded = audit.folded(tape)
    for arm, row in rec["arms"].items():
        audit.timing(arm, row, 240, mode != "seconds")
        for j, (_, sent, _) in enumerate(row["service_ns"], 1):
            require(
                sent >= due(mode, row["origin_ns"], j, rec["release_ns"]),
                "before file available",
            )
        original_result = ref["methods"][arm]
        require(
            row["status"] == original_result["status"]
            and row["frames"] * c.SIZE == original_result["prefix"],
            "decision changed",
        )
        if restore:
            trace = io.BytesIO()
            cert = verify(plans[arm], iter(folded), trace)
            require(
                row["fallback"] == fallback
                and row["trace_sha256"] == digest(trace.getvalue())
                and row["certificate_sha256"] == digest(wire(cert)),
                "prefix changed",
            )
            for k in ("plan_sha256", "chain_sha256", "frames", "status"):
                require(row[k] == cert[k], "certificate field " + k)
        lo, hi = bracket(row)
        print(
            mode,
            arm,
            row["frames"],
            "receipt interval",
            lo / c.NS,
            hi / c.NS,
            flush=True,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path)
    p.add_argument("--launch", choices=MODES)
    p.add_argument("--folder", type=Path)
    p.add_argument("--seal", type=Path, help="combine the two complete measured runs")
    a = p.parse_args()
    if a.launch:
        require(
            a.source and a.folder and not a.seal, "provide --source and a new --folder"
        )
        measure(a.folder, a.launch, a.source)
        return
    restore = material(a.source) if a.source else None
    if a.seal:
        require(a.source and a.folder, "raw source and study directory required")
        rows = [
            json.loads((a.folder / m / "complete.json").read_bytes()) for m in MODES[:2]
        ]
    else:
        require(not a.folder, "specify --seal with --folder")
        rows = json.loads(
            gzip.decompress((ROOT / "results/beacon-clock.json.gz").read_bytes())
        )
    for row, mode in zip(rows, MODES[:2], strict=True):
        inspect(row, mode, restore)
    for name in c.ARMS:
        require(
            rows[0]["arms"][name]["certificate_sha256"]
            == rows[1]["arms"][name]["certificate_sha256"],
            "clock changed evidence",
        )
    if a.seal:
        with (
            a.seal.open("xb") as f,
            gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z,
        ):
            z.write(wire(rows))


if __name__ == "__main__":
    main()
