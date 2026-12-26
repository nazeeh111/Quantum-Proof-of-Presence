"""Operator for 140 March replay pairs. The default only audits closed evidence."""

import argparse
import fcntl
import gzip
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, wire
from scripts import (
    ingest_clock as io,
)
from scripts import (
    march_calendar as earlier,
)
from scripts import (
    march_packets as packets,
)
from scripts import native_rate as study
from scripts import paired_clock as util

PINS = ROOT / "data/native-rate.sha256"
LIVE = ROOT / "build/native-calendar"
TAPE = "native-rate.json.gz"
REPORT = "native-rate.json"
now = time.perf_counter_ns


def freeze():
    earlier.freeze()
    for row in PINS.read_text("ascii").splitlines():
        expected, path = row.split("  ")
        require(digest((ROOT / path).read_bytes()) == expected, "changed input " + path)
    return digest(PINS.read_bytes())


def compact(folder, name):
    """After verification, keep a single immutable copy of identical derived bytes."""
    src = folder / name / "checked/captured.raw"
    shared = folder.parent / (name + ".slots")
    require(src.is_file() and not src.is_symlink(), "spool type")
    if not shared.exists():
        os.link(src, shared)
        return
    require(shared.is_file() and not shared.is_symlink(), "shared file")
    if shared.samefile(src):
        return
    with shared.open("rb") as a, src.open("rb") as b:
        while block := a.read(1 << 20):
            require(b.read(len(block)) == block, "different spools")
        require(b.read(1) == b"", "extra spool bytes")
    link = src.with_suffix(".compact")
    require(not link.exists(), "inspect interrupted compaction")
    os.link(shared, link)
    os.replace(link, src)


def enroll_one(header, folder, source, lease, refs, frames):
    procs = {}
    stamps = {}
    names = header["order"]
    mode = header["mode"]
    utc = time.time_ns()
    start = now()
    try:
        for arm in names:
            args = [
                sys.executable,
                "-I",
                ROOT / "scripts/native_rate.py",
                "--worker",
                mode,
                "--arm",
                arm,
                "--source",
                source,
                "--folder",
                folder / arm,
                "--start",
                str(start),
            ]
            with (folder / (arm + ".log")).open("xb") as log:
                stamps[arm] = {"spawn": now() - start}
                proc = subprocess.Popen(
                    args,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    cwd=ROOT,
                    start_new_session=True,
                    pass_fds=(lease.fileno(),),
                )
            procs[arm] = proc
            io.publish(folder / (arm + ".group"), proc.pid)
        for arm, proc in procs.items():
            require(io.bounded_read(proc.stdout, 1, start) == b"+", "launch barrier")
            stamps[arm]["arrival"] = now() - start
        for arm, proc in procs.items():
            io.remaining(start)
            stamps[arm]["release"] = now() - start
            proc.stdin.write(b"!")
            proc.stdin.close()
        with ThreadPoolExecutor(2) as pool:
            jobs = {
                k: pool.submit(
                    earlier.collect, v, folder / k, stamps[k], start, utc, refs[k], mode
                )
                for k, v in procs.items()
            }
            arms = {
                name: job.result(timeout=io.remaining(start))
                for name, job in jobs.items()
            }
    finally:
        io.reap(procs.values())
    for name in names:
        earlier.spool(folder / name, refs[name], frames)
        compact(folder, name)
    return arms


def retained(home, control, refs, frames, resume):
    dirs = sorted(d for d in home.iterdir() if d.name.isdecimal())
    require(len(dirs) <= (1 if control else study.N), "extra enrollment")
    checked = {}
    rows = []
    for i, d in enumerate(dirs):
        require(
            d.name == f"{i:03d}" and d.is_dir() and not d.is_symlink(), "ordinal gap"
        )
        earlier.clean_logs(d)
        marker = d / "enrolled.json"
        if not marker.exists():
            require(
                resume
                and i == len(dirs) - 1
                and all(q.name.startswith(".unpublished-") for q in d.iterdir()),
                "missing enrollment",
            )
            break
        header = parse(marker.read_bytes())
        require(set(header) == {"mode", "index", "enrolled", "order"}, "enrollment")
        last = d / "settled.json"
        if not last.exists():
            require(resume and i == len(dirs) - 1, "incomplete group")
            util.retired(d)
            end = {"interrupted": True, "settled": time.time_ns()}
        else:
            end = parse(last.read_bytes())
        require(set(end) == {"settled", "interrupted"}, "settlement fields")
        arms = {}
        for file in d.glob("*.json"):
            if file.name in ("enrolled.json", "settled.json"):
                continue
            require(file.stem in refs and not file.is_symlink(), "receipt name")
            arms[file.stem] = parse(file.read_bytes())
        for name in study.ARMS:
            out = d / name / "checked"
            if (out / "unchecked.json").exists():
                raw = out / "captured.raw"
                require(
                    raw.is_file()
                    and not raw.is_symlink()
                    and raw.stat().st_size == refs[name]["consumed"],
                    "incomplete or excess pending prefix",
                )
                require(
                    end["interrupted"]
                    and name not in arms
                    and not (out / "certificate.json").exists()
                    and digest((out / "unchecked.json").read_bytes())
                    == refs[name]["certificate_sha256"]
                    and digest((d / name / "plan").read_bytes())
                    == refs[name]["plan_sha256"]
                    and digest((out / "trace.jsonl").read_bytes())
                    == refs[name]["trace_sha256"],
                    "uncertain candidate",
                )
                # An incomplete delivery is still unknown even if the mathematical
                # checker succeeds independently during recovery.
                import check

                check.check(
                    d / name / "plan",
                    out / "trace.jsonl",
                    out / "unchecked.json",
                    out / "captured.raw",
                    refs[name]["plan_sha256"],
                )
            if name in arms or (out / "certificate.json").exists():
                raw = out / "captured.raw"
                require(raw.is_file() and not raw.is_symlink(), "spool path")
                if name not in checked or not raw.samefile(checked[name]):
                    earlier.spool(d / name, refs[name], frames)
                    checked[name] = raw
                else:
                    for path, key in (
                        (d / name / "plan", "plan_sha256"),
                        (out / "trace.jsonl", "trace_sha256"),
                        (out / "certificate.json", "certificate_sha256"),
                    ):
                        require(
                            digest(path.read_bytes()) == refs[name][key],
                            "changed service",
                        )
        row = {**header, "arms": arms, **end}
        study.review(row, i, refs, rows[-1]["settled"] if rows else 0, control)
        if not last.exists():
            io.publish(last, end)
        rows.append(row)
    return rows


def operator(source, home, control, seal):
    pin = freeze() if not control else "engineering"
    refs, frames = study.identities()
    if not control:
        require(
            home.resolve() == LIVE.resolve() and not home.is_symlink(), "study location"
        )
    else:
        require(home.resolve() != LIVE.resolve() and not seal, "separate control")
    home.mkdir(parents=True, exist_ok=True)
    with (home / "lease").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        record = home / "registration.json"
        if not record.exists():
            require(
                not seal and not any(p.name.isdecimal() for p in home.iterdir()),
                "missing profile",
            )
            first, utc = now(), time.time_ns()
            require(packets.generate(source) == packets.committed(), "original inputs")
            registration = {
                "host": util.host(),
                "manifest": pin,
                "mode": control,
                "index": packets.PACKETS,
                "preparation": [now() - first, time.time_ns() - utc],
            }
            io.publish(record, registration)
        reg = parse(record.read_bytes())
        require(
            reg["host"] == util.host()
            and reg["manifest"] == pin
            and reg["mode"] == control
            and reg["index"] == packets.PACKETS,
            "wrong profile",
        )
        keys = retained(home, control, refs, frames, not seal)
        if seal:
            require(
                not seal.exists() and len(keys) == study.N,
                "require fresh destination and complete calendar",
            )
            require(
                packets.generate(source) == packets.committed(), "changed originals"
            )
            result = study.report(keys)
            seal.mkdir()
            with (seal / TAPE).open("xb") as out:
                out.write(
                    gzip.compress(wire({"registration": reg, "rows": keys}), mtime=0)
                )
            io.publish(seal / REPORT, result)
            return
        total = 1 if control else study.N
        while len(keys) < total:
            i = len(keys)
            folder = home / f"{i:03d}"
            folder.mkdir(exist_ok=True)
            header = {
                "index": i,
                "enrolled": time.time_ns(),
                "mode": control or "cold",
                "order": study.order(i),
            }
            io.publish(folder / "enrolled.json", header)
            print("Enrolled", i, flush=True)
            try:
                arms = enroll_one(header, folder, source, lease, refs, frames)
                earlier.clean_logs(folder)
                end = {"interrupted": False, "settled": time.time_ns()}
                row = {**header, **end, "arms": arms}
                study.review(row, i, refs, keys[-1]["settled"] if i else 0, control)
                io.publish(folder / "settled.json", end)
                keys.append(row)
            except Exception as exc:
                io.publish(folder / "fault.json", {"kind": type(exc).__name__})
                raise
            print("Complete", i, flush=True)
        if control:
            require(not keys[0]["interrupted"], "interrupted engineering control")
            for name, v in keys[0]["arms"].items():
                print("Excluded engineering control", name, v["receipt_ns"])
        print("Closed", len(keys), flush=True)


def audit(folder):
    with gzip.open(folder / TAPE, "rb") as src:
        raw = src.read(10_000_001)
    require(len(raw) <= 10_000_000, "large archive")
    data = json.loads(raw)
    require(wire(data) == raw and set(data) == {"registration", "rows"}, "archive")
    reg = data["registration"]
    require(
        set(reg) == {"host", "index", "mode", "manifest", "preparation"}
        and reg["manifest"] == freeze()
        and reg["index"] == packets.PACKETS
        and reg["mode"] is None
        and len(reg["host"]) == 4
        and all(type(s) is str and len(s) < 120 for s in reg["host"])
        and type(reg["preparation"]) is list
        and len(reg["preparation"]) == 2
        and all(type(v) is int and v > 0 for v in reg["preparation"]),
        "registration",
    )
    result = study.report(data["rows"])
    require((folder / REPORT).read_bytes() == wire(result), "statistics")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    op = cli.add_mutually_exclusive_group()
    op.add_argument("--measure", action="store_true")
    op.add_argument("--control", choices=("cold", "disk"))
    op.add_argument("--seal", type=Path)
    cli.add_argument("--folder", type=Path)
    cli.add_argument("--source", type=Path)
    cli.add_argument("--csv", type=Path)
    x = cli.parse_args()
    if bool(x.control) != bool(x.folder):
        cli.error("engineering requires --control and --folder")
    if x.measure or x.seal or x.control:
        if not x.source or (x.csv and not x.seal):
            cli.error("missing --source or incompatible export")
        operator(x.source.resolve(), (x.folder or LIVE).resolve(), x.control, x.seal)
    elif x.source:
        require(
            packets.generate(x.source) == packets.committed(), "changed original files"
        )
    if not (x.measure or x.control):
        report = audit(x.seal or ROOT / "results")
        if x.csv:
            study.export_csv(report, x.csv)
        print(
            "Enrolled",
            report["n"],
            "successes",
            report["successful_pairs"],
            "qualified",
            report["qualified"],
        )
        print(report["scope"])
