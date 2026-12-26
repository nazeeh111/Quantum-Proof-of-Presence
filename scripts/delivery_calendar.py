"""Launch the registered paired service or audit its complete chronological archive."""

import argparse
import csv
import fcntl
import gzip
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qpv.core import digest, parse, require, wire
from scripts import ingest_clock as io
from scripts import march_calendar as prior
from scripts import march_packets as packets
from scripts import paired_clock as tools
from scripts import paired_delivery as study

PINS = ROOT / "data/paired-delivery.sha256"
LIVE = ROOT / "build/paired-delivery"
TAPE = "paired-delivery.json.gz"
REPORT = "paired-delivery.json"
now = time.perf_counter_ns


def freeze():
    for proof in (PINS, ROOT / "data/advance.sha256", prior.PLAN):
        for line in proof.read_text(encoding="ascii").splitlines():
            pin, name = line.split("  ")
            require(
                digest((ROOT / name).read_bytes()) == pin, "changed study file " + name
            )
    packets.committed()
    study.risk()
    return digest(PINS.read_bytes())


def register(control):
    return {
        "control": control,
        "manifest": "engineering" if control else freeze(),
        "index": packets.PACKETS,
        "host": tools.host(),
    }


def spool(work, ref, frames):
    if work.name == study.OLD:
        prior.spool(work, ref, frames)
    else:
        require(
            work.name == study.NEW
            and digest((work / "plan").read_bytes()) == ref["plan_sha256"]
            and digest((work / "trace.jsonl").read_bytes()) == ref["trace_sha256"]
            and digest((work / "certificate.json").read_bytes())
            == ref["certificate_sha256"]
            and (work / "prefix.slots").stat().st_size == ref["consumed"]
            and digest((work / "prefix.slots").read_bytes()) == study.RAW_PREFIX,
            "wrong completed spool",
        )


def collect(proc, work, dispatch, start, utc, ref, mode):
    if work.name == study.OLD:
        return prior.collect(proc, work, dispatch, start, utc, ref, mode)
    reply = io.receive(proc.stdout, start)
    require(proc.wait(timeout=io.remaining(start)) == 0, "failed completed service")
    marker = b"CHECKED CROSSING 29499402 slots. Physical premises and registration remain unverified.\n"
    require(reply.startswith(marker), "missing approval")
    row = parse(reply[len(marker) :])
    cert = row.pop("response")
    content = wire(cert)
    require(
        content == (work / "certificate.json").read_bytes()
        and digest(content) == ref["certificate_sha256"]
        and digest(wire(cert["plan"])) == cert["plan_sha256"] == ref["plan_sha256"]
        and cert["status"] == "CROSSING"
        and cert["frames"] == 235
        and cert["consumed"] == ref["consumed"]
        and cert["max_total_standard_robustness"] == 480
        and cert["risk_denominator"] == 1 << 64,
        "completed receipt",
    )
    receipt = now() - start
    civil = time.time_ns() - utc
    require(
        not set(row).intersection(
            {*dispatch, "receipt_ns", "utc_elapsed_ns", "identity"}
        ),
        "receipt fields",
    )
    row.update(**dispatch, receipt_ns=receipt, utc_elapsed_ns=civil, identity=ref)
    study.check_arm(work.name, row, ref, mode)
    io.publish(work.parent / (work.name + ".json"), row)
    return row


def launch(header, folder, origin, lease, refs, frames):
    processes = {}
    order, mode = header["order"], header["mode"]
    stamps = {}
    utc = time.time_ns()
    start = now()
    try:
        for name in order:
            service = (
                ["march_service.py", mode, name]
                if name == study.OLD
                else ["completed_service.py", mode]
            )
            cmd = [
                sys.executable,
                "-I",
                ROOT / "scripts" / service[0],
                *service[1:],
                origin,
                folder / name,
                str(start),
            ]
            with (folder / (name + ".log")).open("xb") as log:
                stamps[name] = {"spawn": now() - start}
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    cwd=ROOT,
                    start_new_session=True,
                    pass_fds=(lease.fileno(),),
                )
            processes[name] = proc
            io.publish(folder / (name + ".group"), proc.pid)
        for name, proc in processes.items():
            require(io.bounded_read(proc.stdout, 1, start) == b"+", "worker barrier")
            stamps[name]["arrival"] = now() - start
        for name, proc in processes.items():
            io.remaining(start)
            stamps[name]["release"] = now() - start
            proc.stdin.write(b"!")
            proc.stdin.close()
        with ThreadPoolExecutor(2) as pool:
            tasks = {
                name: pool.submit(
                    collect,
                    proc,
                    folder / name,
                    stamps[name],
                    start,
                    utc,
                    refs[name],
                    mode,
                )
                for name, proc in processes.items()
            }
            arms = {
                name: f.result(timeout=io.remaining(start)) for name, f in tasks.items()
            }
    finally:
        io.reap(processes.values())
    for name in arms:
        spool(folder / name, refs[name], frames)
    return arms


def load(root, control, refs, frames, resume=False, reconcile=False):
    dirs = sorted(p for p in root.iterdir() if p.name.isdecimal())
    require(len(dirs) <= (1 if control else study.LOOKS[-1]), "extra enrollment")
    rows = []
    for i, d in enumerate(dirs):
        require(
            d.name == f"{i:03}" and d.is_dir() and not d.is_symlink(), "index order"
        )
        prior.clean_logs(d)
        marker = d / "enrolled.json"
        if not marker.exists():
            require(
                resume
                and i == len(dirs) - 1
                and all(p.name.startswith(".unpublished-") for p in d.iterdir()),
                "missing enrollment",
            )
            break
        header = parse(marker.read_bytes())
        require(set(header) == {"index", "mode", "order", "enrolled"}, "header")
        records = {}
        for p in d.glob("*.json"):
            if p.name not in ("enrolled.json", "settled.json"):
                require(
                    p.stem in study.ARMS and p.is_file() and not p.is_symlink(),
                    "unexpected receipt",
                )
                records[p.stem] = parse(p.read_bytes())
        last = d / "settled.json"
        missing = not last.exists()
        if missing:
            require(
                resume and i == len(dirs) - 1 and study.decision(rows)[0] is None,
                "unresolved enrollment",
            )
            tools.retired(d)
            prior.clean_logs(d)
            end = {"interrupted": True, "settled": time.time_ns()}
        else:
            end = parse(last.read_bytes())
        require(set(end) == {"interrupted", "settled"}, "settlement")
        row = {**header, "arms": records, **end}
        study.check_one(row, i, refs, rows[-1] if rows else None, control)
        if missing or reconcile:
            for name in records:
                spool(d / name, refs[name], frames)
        if missing:
            io.publish(last, end)
        rows.append(row)
    study.decision(rows)
    return rows


def measure(root, origin, control=None):
    require((control is None) == (root.resolve() == LIVE.resolve()), "control boundary")
    require(origin.is_dir(), "missing raw folder")
    refs, frames = study.references()
    config = register(control)
    root.mkdir(parents=True, exist_ok=True)
    with (root / "lease").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pin = root / "registration.json"
        if not pin.exists():
            require(
                not any(d.name.isdecimal() for d in root.iterdir()),
                "missing registration",
            )
            io.publish(pin, config)
        require(pin.read_bytes() == wire(config), "changed registration")
        rows = load(root, control, refs, frames, resume=True)
        print(
            "Retained",
            len(rows),
            "interrupted",
            [r["index"] for r in rows if r["interrupted"]],
            flush=True,
        )
        while study.decision(rows)[0] is None and not (control and rows):
            i = len(rows)
            folder = root / f"{i:03}"
            folder.mkdir(exist_ok=True)
            header = {
                "index": i,
                "order": study.order(i),
                "mode": control or "cold",
                "enrolled": time.time_ns(),
            }
            io.publish(folder / "enrolled.json", header)
            print("Enrolled", i, flush=True)
            try:
                arms = launch(header, folder, origin, lease, refs, frames)
                prior.clean_logs(folder)
                end = {"interrupted": False, "settled": time.time_ns()}
                row = {**header, "arms": arms, **end}
                study.check_one(row, i, refs, rows[-1] if rows else None, control)
                io.publish(folder / "settled.json", end)
                rows.append(row)
            except Exception as exc:
                io.publish(
                    folder / "fault.json",
                    {"reason": type(exc).__name__, "time": time.time_ns()},
                )
                raise
            print("Complete", i, flush=True)
        if control:
            for a, v in rows[0]["arms"].items():
                print("Control", a, v["receipt_ns"], "test packets", len(v["test"]))
        print("Closed", len(rows), flush=True)


def audit(folder):
    with gzip.open(folder / TAPE, "rb") as f:
        data = f.read(20_000_001)
    require(len(data) <= 20_000_000, "archive too large")
    obj = json.loads(data)
    require(
        wire(obj) == data and set(obj) == {"registration", "records"}, "archive format"
    )
    reg = obj["registration"]
    require(
        set(reg) == {"control", "manifest", "index", "host"}
        and reg["control"] is None
        and reg["manifest"] == freeze()
        and reg["index"] == packets.PACKETS
        and type(reg["host"]) is list
        and len(reg["host"]) == 4
        and all(type(v) is str and len(v) <= 128 for v in reg["host"]),
        "registration",
    )
    rows = obj["records"]
    result = study.report(rows)
    require(wire(result) == (folder / REPORT).read_bytes(), "statistics drift")
    return rows, result


def seal(dest):
    require(not dest.exists(), "new folder required")
    with (LIVE / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        reg = register(None)
        require(
            (LIVE / "registration.json").read_bytes() == wire(reg), "wrong registration"
        )
        rows = load(LIVE, None, *study.references(), reconcile=True)
        result = study.report(rows)
        dest.mkdir()
        with (dest / TAPE).open("xb") as f:
            f.write(
                gzip.compress(wire({"registration": reg, "records": rows}), mtime=0)
            )
        io.publish(dest / REPORT, result)
    audit(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--measure", action="store_true")
    actions.add_argument("--control", choices=("disk", "cold"))
    actions.add_argument("--seal", type=Path)
    parser.add_argument("--folder", type=Path, help="separate engineering folder")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    if bool(args.control) != bool(args.folder):
        parser.error("control requires its own folder")
    if args.control or args.measure:
        if not args.source or args.csv:
            parser.error("provide source and omit export")
        measure((args.folder or LIVE).resolve(), args.source.resolve(), args.control)
    else:
        if args.source:
            require(
                packets.generate(args.source) == packets.committed(), "source digests"
            )
        if args.seal:
            seal(args.seal)
        rows, result = audit(args.seal or ROOT / "results")
        if args.csv:
            with args.csv.open("x", newline="", encoding="ascii") as f:
                out = csv.writer(f)
                out.writerow(["arm", "ns", "certain", "possible", "enrolled"])
                for arm in study.ARMS:
                    out.writerows((arm, *r) for r in study.prior.steps(rows, arm))
        print(
            "Enrolled",
            len(rows),
            "qualified",
            result["qualified"],
            "look misses",
            result["looks_and_misses"],
        )
        print(result["scope"])
