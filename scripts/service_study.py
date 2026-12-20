"""Ordered service-time comparisons. Registered estimand is one stored two-party path."""

import argparse
import fcntl
import gzip
import hashlib
import io
import json
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import packed_check
import packed_service
from qpv.core import digest, parse, require, verify, wire
from scripts import beacon_clock as b
from scripts import paired_audit as audit
from scripts import paired_clock as c
from scripts import service_stats as stats

STUDY = ROOT / "build/packed-study"
CASES = ("endpoint", *stats.SECTIONS)
POSITIVES = {
    "endpoint": "992200f053ab97561945cc5c854375d1017c78d1e7d6580b07d254d4f98a16a6",
    "stopped": "31a0eec0818d3dfa4bd9b371047ea38853c4a1f798e1123f9bd040b81d30ed7c",
}
TAPE = "174b31a23ce1f2d64d6f8f83fff769e810f8d578872a1690be12f0b4cfcbada1"
HISTORY = "3b0e9484d3d80809b64de6daa5842d257aa5c3db423f02cbb080416600b9c25d"
now = time.perf_counter_ns
SESSION_UTC = time.time_ns()
SESSION_ZERO = now()


def hashfile(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def verify_files():
    c.freeze()
    manifest = ROOT / "data/service.sha256"
    for line in manifest.read_text().splitlines():
        pin, name = line.split("  ")
        require(hashfile(ROOT / name) == pin, "different executable or protocol")
    return hashfile(manifest)


def authenticate(source):
    checked = subprocess.check_output(
        [sys.executable, "-I", str(ROOT / "scripts/beacon_proof.py"), str(source)],
        cwd=ROOT,
    )
    require(digest(checked) == b.PINS["results/beacon.json"], "provenance")


def signed(source):
    authenticate(source)
    return b.material(source)


def policy(history, case):
    job = b.JOB
    label = b.SOURCE
    if case == "timeout":
        job += "-control"
        label = "CURBy-settings-all-outputs-zero"
    plans, _ = c.fit_plans(history, job, label, 240)
    return plans["paper_endpoint" if case in ("endpoint", "cold") else "range_adapt"]


def source_summary(history, tape):
    require(digest(history) == HISTORY and c.tape_hash(tape) == TAPE, "input drift")
    zero = [x.translate(bytes(v & 7 for v in range(256))) for x in tape]
    clean = audit.folded(tape)
    empty = audit.folded(zero)
    expected = {}
    for case in CASES:
        live = case != "timeout"
        plan = policy(history, case)
        trace = io.BytesIO()
        cert = verify(plan, iter(clean if live else empty), trace)
        entry = {
            "plan_sha256": digest(wire(plan)),
            "trace_sha256": digest(trace.getvalue()),
            "raw_sha256": c.tape_hash((tape if live else zero)[: cert["frames"]]),
            "certificate_sha256": digest(wire(cert)),
            "status": cert["status"],
            "frames": cert["frames"],
        }
        if live:
            require(
                entry["certificate_sha256"]
                == POSITIVES["endpoint" if case == "cold" else case]
                and entry["status"] == "CROSSING",
                "reference differs from signed transfer",
            )
        else:
            require(
                entry["frames"] == 240 and entry["status"] == "TIMEOUT", "loss control"
            )
        expected[case] = entry
    return expected, zero


def write_tape(path, tape):
    with path.open("xb") as f:
        for chunk in tape:
            f.write(chunk)


def initialize(base, source, control):
    header = base / "profile.json"
    profile = {
        "version": 1,
        "control": control,
        "manifest": verify_files(),
        "host": c.host(),
    }
    if not header.is_file():
        prep = now()
        authenticate(source)
        verified = now()
        history, tape, _ = b.material(source)
        decoded = now()
        write_tape(base / "source.slots", tape)
        (base / "prior.json").write_bytes(history)
        stored = now()
        expected, zero = source_summary(history, tape)
        write_tape(base / "loss.slots", zero)
        begin = now()
        lib = packed_check.build(base)
        obj = dict(
            profile,
            setup_ns=begin - prep,
            preparation_ns=[
                verified - prep,
                decoded - verified,
                stored - decoded,
                begin - stored,
            ],
            compile_ns=now() - begin,
            kernel=lib.name,
            kernel_sha256=hashfile(lib),
            expected=expected,
        )
        c.save(header, obj)
    obj = parse(header.read_bytes())
    require(all(obj[k] == v for k, v in profile.items()), "study header mismatch")
    require(
        obj["kernel"] in ("packed.dylib", "packed.so")
        and hashfile(base / obj["kernel"]) == obj["kernel_sha256"],
        "changed binary",
    )
    require(
        hashfile(base / "source.slots") == TAPE
        and hashfile(base / "prior.json") == HISTORY
        and hashfile(base / "loss.slots") == obj["expected"]["timeout"]["raw_sha256"],
        "source drift",
    )
    return obj


def worker(base, scratch, source, case, method, kernel, start):
    require(sys.stdin.buffer.read(1) == b"!", "unregistered worker")
    prepared = now()
    if case == "cold":
        history, tape, _ = signed(source)
        raw = scratch / "cold.slots"
        write_tape(raw, tape)
        del tape
        require(
            digest(history) == HISTORY and hashfile(raw) == TAPE,
            "cold recording differs",
        )
    else:
        history = (base / "prior.json").read_bytes()
        require(digest(history) == HISTORY, "wrong calibration history")
        raw = base / ("loss.slots" if case == "timeout" else "source.slots")
    available = now()
    spec = wire(policy(history, case))
    plan = scratch / "plan"
    plan.write_bytes(spec)
    fitted = now()
    lib = base / kernel if case != "cold" and method == "projected" else None
    result = packed_service.run(
        plan,
        digest(spec),
        raw,
        scratch / "job",
        scratch / "registry.sqlite",
        method,
        lib,
    )
    publish = now()
    print(
        wire(
            {
                "receipt": result,
                "milestones_ns": [
                    t - start for t in (prepared, available, fitted, publish)
                ],
            }
        ).decode("ascii"),
        end="",
        flush=True,
    )


def children_ns():
    totals = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((totals.ru_utime + totals.ru_stime) * c.NS)


def launch(base, source, folder, case, method, profile, lease):
    target = profile["expected"][case]
    usage = children_ns()
    utc = time.time_ns()
    start = now()
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as td:
        scratch = Path(td)
        args = [
            sys.executable,
            "-I",
            str(Path(__file__).resolve()),
            "--worker",
            str(base),
            td,
            str(source),
            case,
            method,
            profile["kernel"],
            str(start),
        ]
        with subprocess.Popen(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            start_new_session=True,
            pass_fds=(lease,),
            cwd=ROOT,
        ) as process:
            try:
                c.save(folder / (method + ".group"), process.pid)
                raw, _ = process.communicate(b"!", timeout=1500)
                require(process.returncode == 0, "worker or independent checker failed")
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=30)
        received = parse(raw.splitlines(keepends=True)[-1])
        job = scratch / "job"
        cert = received["receipt"]
        reply = wire(cert)
        require(
            reply == (job / "certificate.json").read_bytes()
            and digest(reply) == target["certificate_sha256"],
            "wrong returned bytes",
        )
        elapsed = now() - start
        civil = time.time_ns() - utc
        cpu = children_ns() - usage
        # Custody checks after receipt cannot shorten the recorded call.
        actual = {
            "plan_sha256": hashfile(scratch / "plan"),
            "trace_sha256": hashfile(job / "trace.jsonl"),
            "raw_sha256": hashfile(job / "captured.raw"),
            "certificate_sha256": digest(reply),
            "status": cert["status"],
            "frames": cert["frames"],
        }
        require(actual == target, "post-delivery reconciliation")
        return dict(
            actual,
            session_utc_ns=SESSION_UTC,
            launch_ns=start - SESSION_ZERO,
            launch_utc_ns=utc,
            receipt_ns=elapsed,
            utc_elapsed_ns=civil,
            child_cpu_ns=cpu,
            milestones_ns=received["milestones_ns"],
        )


def validate_service(row, wanted):
    require(
        set(row)
        == set(wanted)
        | {
            "session_utc_ns",
            "launch_ns",
            "launch_utc_ns",
            "receipt_ns",
            "utc_elapsed_ns",
            "child_cpu_ns",
            "milestones_ns",
        },
        "unexpected service fields",
    )
    require(wire({k: row[k] for k in wanted}) == wire(wanted), "different evidence")
    require(len(row["milestones_ns"]) == 4, "missing stages")
    audit.ordered(*row["milestones_ns"], row["receipt_ns"])
    audit.natural(row["utc_elapsed_ns"], row["child_cpu_ns"], row["launch_ns"])
    audit.ordered(row["session_utc_ns"], row["launch_utc_ns"])


def chronology(rows):
    last = None
    for row in rows:
        for method in row["order"]:
            if method not in row["services"]:
                continue
            t = row["services"][method]
            if last is not None:
                require(
                    t["launch_utc_ns"]
                    >= last["launch_utc_ns"] + last["utc_elapsed_ns"],
                    "UTC overlap or clock step",
                )
                if last["session_utc_ns"] == t["session_utc_ns"]:
                    require(
                        t["launch_ns"] >= last["launch_ns"] + last["receipt_ns"],
                        "monotone overlap",
                    )
                else:
                    require(
                        t["session_utc_ns"]
                        >= last["launch_utc_ns"] + last["utc_elapsed_ns"],
                        "session overlap",
                    )
            last = t


def replay_row(row, profile, case, i):
    require(
        set(row) == {"case", "index", "interrupted", "order", "services"}
        and (row["case"], row["index"], row["order"])
        == (case, i, stats.order(case, i)),
        "wrong study order",
    )
    require(
        type(row["interrupted"]) is bool
        and set(row["services"]) <= set(stats.CHANNELS),
        "service names",
    )
    if not row["interrupted"]:
        require(set(row["services"]) == set(stats.CHANNELS), "unmatched comparison")
    for r in row["services"].values():
        validate_service(r, profile["expected"][case])
    chronology([row])


def load_phase(base, profile, case):
    dirs = sorted(p for p in base.glob(case + "-*") if p.is_dir())
    result = []
    for i, d in enumerate(dirs):
        require(
            d.name == f"{case}-{i:03}" and not any(d.glob("*.fault")),
            "missing row or study defect",
        )
        partial = {
            m: parse((d / (m + ".json")).read_bytes())
            for m in stats.CHANNELS
            if (d / (m + ".json")).exists()
        }
        row = {"case": case, "index": i, "order": stats.order(case, i)}
        marker = d / "enrolled.json"
        if marker.exists():
            require(parse(marker.read_bytes()) == row, "enrollment drift")
        record = d / "complete.json"
        if record.exists():
            row.update(interrupted=False, services=partial)
            require(
                marker.is_file() and record.read_bytes() == wire(row), "receipt drift"
            )
        else:
            c.retired(d)
            row.update(interrupted=True, services=partial)
        replay_row(row, profile, case, i)
        result.append(row)
    return result


def measure(base, case, i, source, profile, lease):
    folder = base / f"{case}-{i:03}"
    folder.mkdir()
    row = {"case": case, "index": i, "order": stats.order(case, i)}
    c.save(folder / "enrolled.json", row)
    print("pair", case, i, *row["order"], flush=True)
    row.update(interrupted=False, services={})
    for method in row["order"]:
        try:
            v = launch(base, source, folder, case, method, profile, lease)
            validate_service(v, profile["expected"][case])
            c.save(folder / (method + ".json"), v)
            row["services"][method] = v
        except Exception as exc:
            c.report_fault(folder, method, "request", exc)
            raise
    replay_row(row, profile, case, i)
    c.save(folder / "complete.json", row)
    print(
        "resolved",
        case,
        i,
        *(
            f"{m} {row['services'][m]['receipt_ns'] / c.NS:.4f}s"
            for m in stats.CHANNELS
        ),
        flush=True,
    )
    return row


def conduct(base, source, control):
    require(
        control or base.resolve() == STUDY,
        "one registered study directory per checkout",
    )
    base.mkdir(parents=True, exist_ok=True)
    with (base / "lock").open("ab") as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        profile = initialize(base, source, control)
        print(
            "prepared",
            profile["setup_ns"] / c.NS,
            "compiled",
            profile["compile_ns"] / c.NS,
            flush=True,
        )
        for label in CASES:
            rows = load_phase(base, profile, label)
            maximum = 1 if control else stats.SECTIONS.get(label, stats.LAST)
            require(len(rows) <= maximum, "extra requests")
            while len(rows) < maximum:
                if not control and label == "endpoint" and stats.completed(rows):
                    break
                rows.append(
                    measure(base, label, len(rows), source, profile, fd.fileno())
                )
                if (
                    not control
                    and label == "endpoint"
                    and len(rows) >= stats.FIRST
                    and len(rows) % stats.STEP == 0
                ):
                    print("inspection", stats.gate(rows), flush=True)
            if not control and label == "endpoint":
                stats.audit_stop(rows)
    return profile


def inspect(archive, source=None):
    m = archive["profile"]
    require(
        m["manifest"] == verify_files() and not m["control"], "wrong study manifest"
    )
    require(set(archive["data"]) == set(CASES), "missing workloads")
    if source:
        hist, tape, _ = signed(source)
        expected, _ = source_summary(hist, tape)
        require(expected == m["expected"], "different source or certificates")
    require(m["expected"]["endpoint"] == m["expected"]["cold"], "cold decision differs")
    for case, pin in POSITIVES.items():
        require(m["expected"][case]["certificate_sha256"] == pin, "pilot comparison")
    for case, rows in archive["data"].items():
        if case != "endpoint":
            require(len(rows) == stats.SECTIONS[case], "missing ablation")
        for i, r in enumerate(rows):
            replay_row(r, m, case, i)
    require(
        len(m["preparation_ns"]) == 4 and sum(m["preparation_ns"]) == m["setup_ns"],
        "setup totals",
    )
    audit.natural(m["compile_ns"], *m["preparation_ns"])
    chronology(r for name in CASES for r in archive["data"][name])
    return stats.audit_stop(archive["data"]["endpoint"])


def load_file(path):
    with gzip.open(path, "rb") as file:
        body = file.read(6_000_001)
    require(len(body) <= 6_000_000, "oversized study report")
    archive = json.loads(body)
    require(wire(archive) == body, "altered report encoding")
    return archive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path)
    p.add_argument("--launch", action="store_true")
    p.add_argument(
        "--control",
        type=Path,
        help="one engineering pair per case in a separate directory",
    )
    p.add_argument("--seal", type=Path)
    p.add_argument("--read", type=Path, default=ROOT / "results/packed-study.json.gz")
    p.add_argument("--worker", nargs=7, help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.worker:
        base, scratch, source, case, method, lib, start = a.worker
        worker(Path(base), Path(scratch), Path(source), case, method, lib, int(start))
        return
    if a.launch or a.control:
        require(
            a.source and not (a.launch and a.control),
            "supply source, choose a single mode",
        )
        require(not a.control or a.control.resolve() != STUDY, "separate control root")
        conduct(a.control or STUDY, a.source.resolve(), a.control is not None)
        if not a.seal:
            return
    if a.seal:
        require(
            a.source and not a.control, "raw verification of final campaign required"
        )
        profile = parse((STUDY / "profile.json").read_bytes())
        archive = {
            "profile": profile,
            "data": {case: load_phase(STUDY, profile, case) for case in CASES},
        }
        inspect(archive, a.source.resolve())
        with (
            a.seal.open("xb") as out,
            gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0) as z,
        ):
            z.write(wire(archive))
        require(load_file(a.seal) == archive, "archive round trip")
        a.read = a.seal
    print(
        json.dumps(
            inspect(load_file(a.read), a.source if not a.seal else None), indent=2
        )
    )


if __name__ == "__main__":
    main()
