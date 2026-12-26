"""Run or audit a fixed, local service comparison on an already known recording."""

import argparse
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
from scripts import march2017 as m
from scripts import march_arrival as study
from scripts import march_packets as packets
from scripts import march_service
from scripts import paired_clock as tools

PLAN = ROOT / "data/march-arrival.sha256"
LIVE = ROOT / "build/march-calendar"
DATA = ROOT / "results"
TAPE = "march-arrival.json.gz"
SUMMARY = "march-arrival.json"
now = time.perf_counter_ns


def freeze():
    for line in PLAN.read_text(encoding="ascii").splitlines():
        expected, name = line.split("  ")
        require(
            digest((ROOT / name).read_bytes()) == expected, "different file " + name
        )
    packets.committed()
    return digest(PLAN.read_bytes())


def match(reply, work, ref):
    n = ref["consumed"]
    prefix = (
        f"CHECKED packed-replay CROSSING {n} "
        "slots. External registration and physical facts remain unverified.\n"
    ).encode("ascii")
    require(reply.startswith(prefix), "missing independent approval")
    row = parse(reply[len(prefix) :])
    cert = row.pop("response")
    raw = wire(cert)
    require(
        raw == (work / "checked/certificate.json").read_bytes()
        and digest(raw) == ref["certificate_sha256"]
        and cert["plan_sha256"] == ref["plan_sha256"] == digest(wire(cert["plan"]))
        and cert["status"] == "CROSSING"
        and cert["consumed"] == n
        and cert["frames"] == ref["packets"]
        and cert["max_total_standard_robustness"] == 480
        and cert["risk_denominator"] == 1 << 64,
        "wrong receipt",
    )
    return row


def spool(work, ref, frames):
    """Further reconciliation. Never on the observed delivery path."""
    place = work / "checked"
    require(
        digest((work / "plan").read_bytes()) == ref["plan_sha256"]
        and digest((place / "trace.jsonl").read_bytes()) == ref["trace_sha256"]
        and digest((place / "certificate.json").read_bytes())
        == ref["certificate_sha256"],
        "publication drift",
    )
    size = 0
    with (place / "captured.raw").open("rb") as f:
        for counts, h in frames[: ref["packets"]]:
            data = f.read(sum(counts))
            require(digest(data) == h, "captured packet")
            size += len(data)
        require(not f.read(1) and size == ref["consumed"], "captured extent")


def collect(process, work, dispatch, start, utc, ref, mode):
    reply = io.receive(process.stdout, start)
    require(process.wait(timeout=io.remaining(start)) == 0, "failed service")
    row = match(reply, work, ref)
    elapsed = now() - start
    civil = time.time_ns() - utc
    require(
        not set(row).intersection(
            {*dispatch, "receipt_ns", "utc_elapsed_ns", "identity"}
        ),
        "reserved fields",
    )
    row.update(
        **dispatch,
        receipt_ns=elapsed,
        utc_elapsed_ns=civil,
        identity=study.identity(ref),
    )
    study.check_arm(row, mode, ref)
    io.publish(work.parent / (work.name + ".json"), row)
    return row


def launch(group, folder, source, lease, data):
    processes = {}
    dispatch = {}
    names = group["order"]
    mode = group["mode"]
    utc = time.time_ns()
    start = now()
    try:
        for arm in names:
            args = [
                sys.executable,
                "-I",
                str(ROOT / "scripts/march_service.py"),
                mode,
                arm,
                str(source),
                str(folder / arm),
                str(start),
            ]
            with (folder / (arm + ".log")).open("xb") as output:
                dispatch[arm] = {"spawn": now() - start}
                proc = subprocess.Popen(
                    args,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=output,
                    cwd=ROOT,
                    start_new_session=True,
                    pass_fds=(lease.fileno(),),
                )
            processes[arm] = proc
            io.publish(folder / (arm + ".group"), proc.pid)
        for arm, proc in processes.items():
            require(
                io.bounded_read(proc.stdout, 1, start) == b"+", "missing launch barrier"
            )
            dispatch[arm]["arrival"] = now() - start
        # Complete the dispatch barrier before awaiting any one worker's result.
        for arm, proc in processes.items():
            io.remaining(start)
            dispatch[arm]["release"] = now() - start
            proc.stdin.write(b"!")
            proc.stdin.close()
        with ThreadPoolExecutor(len(names)) as pool:
            tasks = {
                arm: pool.submit(
                    collect,
                    proc,
                    folder / arm,
                    dispatch[arm],
                    start,
                    utc,
                    data["decisions"][arm],
                    mode,
                )
                for arm, proc in processes.items()
            }
            rows = {a: f.result(timeout=io.remaining(start)) for a, f in tasks.items()}
    finally:
        io.reap(processes.values())
    for arm in rows:
        spool(folder / arm, data["decisions"][arm], data["frames"])
    return rows


def clean_logs(path):
    require(not (path / "fault.json").exists(), "recorded failure")
    require(
        not any(f.stat().st_size for f in path.glob("*.log")), "service diagnostics"
    )


def read(folder, config, data, resume=False, reconcile=False):
    files = sorted(d for d in folder.iterdir() if d.name.isdecimal())
    control = config["control"]
    require(len(files) <= (1 if control else study.N), "extra group")
    rows = []
    for i, d in enumerate(files):
        require(d.name == f"{i:02}" and d.is_dir() and not d.is_symlink(), "index gap")
        clean_logs(d)
        marker = d / "enrolled.json"
        if not marker.exists():
            require(
                i == len(files) - 1
                and all(f.name.startswith(".unpublished-") for f in d.iterdir()),
                "lost enrollment",
            )
            break
        meta = parse(marker.read_bytes())
        require(set(meta) == {"index", "mode", "order", "enrolled"}, "bad enrollment")
        arms = {}
        for rec in d.glob("*.json"):
            if rec.name in ("enrolled.json", "settled.json"):
                continue
            require(
                rec.stem in study.METHODS and rec.is_file() and not rec.is_symlink(),
                "unexpected arm",
            )
            arms[rec.stem] = parse(rec.read_bytes())
        final = d / "settled.json"
        missing = not final.exists()
        if missing:
            require(resume and i == len(files) - 1, "unsettled group")
            tools.retired(d)
            clean_logs(d)
            end = {"interrupted": True, "settled": time.time_ns()}
        else:
            end = parse(final.read_bytes())
        require(set(end) == {"interrupted", "settled"}, "bad settlement")
        row = {**meta, "arms": arms, **end}
        study.check_one(row, i, data["decisions"], rows[-1] if rows else None, control)
        if missing or reconcile:
            for arm in arms:
                spool(d / arm, data["decisions"][arm], data["frames"])
        if missing:
            io.publish(final, end)
        rows.append(row)
    return rows


def config_for(control):
    return {
        "control": control,
        "manifest": "engineering" if control else freeze(),
        "index": packets.PACKETS,
        "host": tools.host(),
    }


def measure(root, source, control=None):
    require((control is None) == (root.resolve() == LIVE.resolve()), "control boundary")
    require(source.is_dir(), "raw source missing")
    data = study.record()
    root.mkdir(parents=True, exist_ok=True)
    with (root / "lease").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config = config_for(control)
        registration = root / "registration.json"
        if not registration.exists():
            require(
                not any(d.name.isdecimal() for d in root.iterdir()),
                "missing registration",
            )
            io.publish(registration, config)
        require(registration.read_bytes() == wire(config), "changed registration")
        rows = read(root, config, data, resume=True)
        print(
            "Retained",
            len(rows),
            "interrupted",
            [x["index"] for x in rows if x["interrupted"]],
            flush=True,
        )
        for i in range(len(rows), 1 if control else study.N):
            mode, order = study.schedule(i)
            d = root / f"{i:02}"
            d.mkdir(exist_ok=True)
            header = {
                "index": i,
                "mode": control or mode,
                "order": order,
                "enrolled": time.time_ns(),
            }
            io.publish(d / "enrolled.json", header)
            print("Enrolled", i, flush=True)
            try:
                arms = launch(header, d, source, lease, data)
                clean_logs(d)
                end = {"settled": time.time_ns(), "interrupted": False}
                row = {**header, "arms": arms, **end}
                study.check_one(
                    row, i, data["decisions"], rows[-1] if rows else None, control
                )
                io.publish(d / "settled.json", end)
                rows.append(row)
            except Exception as exc:
                io.publish(
                    d / "fault.json",
                    {"reason": type(exc).__name__, "time": time.time_ns()},
                )
                raise
            print("Complete", i, flush=True)
        if control:
            for arm, v in rows[0]["arms"].items():
                print("Control", arm, v["receipt_ns"], "test packets", len(v["test"]))
        print("Closed", len(rows), flush=True)


def audit(folder):
    with gzip.open(folder / TAPE, "rb") as f:
        raw = f.read(8_000_001)
        require(len(raw) <= 8_000_000, "archive size")
    obj = json.loads(raw)
    require(
        wire(obj) == raw and set(obj) == {"registration", "records"}, "archive format"
    )
    reg = obj["registration"]
    require(
        set(reg) == {"manifest", "index", "control", "host"}
        and reg["manifest"] == freeze()
        and reg["index"] == packets.PACKETS
        and reg["control"] is None
        and type(reg["host"]) is list
        and len(reg["host"]) == 4
        and all(type(v) is str and len(v) <= 128 for v in reg["host"]),
        "archive binding",
    )
    rows = obj["records"]
    summary = study.report(rows)
    require((folder / SUMMARY).read_bytes() == wire(summary), "summary drift")
    return rows, summary


def seal(folder):
    require(not folder.exists(), "new output directory required")
    with (LIVE / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config = config_for(None)
        require(
            wire(config) == (LIVE / "registration.json").read_bytes(),
            "wrong experiment",
        )
        rows = read(LIVE, config, study.record(), reconcile=True)
        report = study.report(rows)
        folder.mkdir()
        with (folder / TAPE).open("xb") as f:
            f.write(
                gzip.compress(wire({"registration": config, "records": rows}), mtime=0)
            )
        io.publish(folder / SUMMARY, report)
    audit(folder)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = p.add_mutually_exclusive_group()
    action.add_argument("--measure", action="store_true")
    action.add_argument("--control", choices=march_service.PROFILES)
    action.add_argument("--seal", type=Path)
    p.add_argument("--source", type=Path, help="8 March 2017 directory")
    p.add_argument(
        "--folder",
        type=Path,
        help="required separate directory for an engineering group",
    )
    p.add_argument("--csv", type=Path, help="export the recomputed CDF steps")
    a = p.parse_args()
    if bool(a.control) != bool(a.folder):
        p.error("a control and its directory must be specified together")
    if a.measure or a.control:
        if not a.source or a.csv:
            p.error("provide a local source and no export for timing")
        measure((a.folder or LIVE).resolve(), a.source.resolve(), a.control)
        return
    if a.source:
        require(
            packets.generate(a.source) == packets.committed(),
            "original digest mismatch",
        )
    if a.seal:
        seal(a.seal)
    rows, report = audit(a.seal or DATA)
    if a.csv:
        study.export_csv(rows, a.csv)
    print(
        "Audited",
        len(rows),
        "groups. Cold primary successes",
        report["primary_successes"],
        "of 10.",
    )
    for mode in study.MODES:
        print(mode, "unknown", report[mode]["unknown"])
        for arm, r in report[mode]["arms"].items():
            print(
                arm,
                r["crossings"],
                "crossings",
                r["timeouts"],
                "timeouts, empirical rank 10 ns",
                r["target_ns"],
            )
    print(m.SCOPE)


if __name__ == "__main__":
    main()
