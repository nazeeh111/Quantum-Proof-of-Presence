"""A serial delivery comparison with no eager test decoding and no live hardware."""

import argparse
import fcntl
import gzip
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import packed_check
import packed_service
from qpv.__main__ import allocate
from qpv.core import digest, parse, require, validate, wire
from scripts import beacon_clock as b
from scripts import ingest as app
from scripts import ingest_clock as old
from scripts import paired_clock as c
from scripts import serial_stats as stats
from scripts import service_study as stored

WORK = ROOT / "build/serial-record"
MANIFEST = ROOT / "data/serial.sha256"
ARCHIVE = ROOT / "results/serial.json.gz"
RESULT = ROOT / "results/serial-summary.json"
now = time.perf_counter_ns


def setup(source, arm, start, base):
    """Run identical tasks with two different join points. No test tape decoding."""
    marks = {"entry": now() - start}
    base.mkdir(mode=0o700)
    mode = stats.METHODS[arm]
    ref = app.targets()[mode]

    def call(fn, path):
        t = now() - start
        result = fn(path)
        return result, [t, now() - start]

    with ThreadPoolExecutor(2) as pool:
        authentication = pool.submit(call, stored.authenticate, source)
        build = pool.submit(call, packed_check.build, base)
        entries, marks["libraries"] = call(app.setup, source)
        if arm == "wait":
            authentication.result()
            build.result()
        marks["prior_start"] = now() - start
        # decode() checks both approved digests of the exact bytes *before*
        # inflation. No signature task relies on the result of the fit.
        history = app.calibration(entries[0])
        require(digest(history) == stored.HISTORY, "unapproved prior")
        marks["prior_end"] = now() - start
        plans, fallback = c.fit_plans(history, b.JOB, b.SOURCE, 240)
        plan = plans[app.METHODS[mode]]
        require(
            fallback is False and digest(wire(plan)) == ref["plan_sha256"], "wrong fit"
        )
        validate(plan)
        marks["fit"] = now() - start
        _, marks["authentication"] = authentication.result()
        library, marks["build"] = build.result()
    marks["ready"] = now() - start
    return marks, entries, plan, library, ref


def work(source, arm, start, base):
    m, entries, plan, library, ref = setup(source, arm, start, base)
    planfile = base / "plan"
    planfile.write_bytes(wire(plan))
    allocate(base / "registry.sqlite", plan)
    target = base / "checked"
    target.mkdir(mode=0o700)
    reader = app.Marks(app.Requested(entries), start)
    m["registered"] = now() - start
    cert = packed_service.projected(planfile, plan, reader, target, library)
    m["published"] = now() - start
    require(
        reader.hash.hexdigest() == ref["raw_sha256"]
        and len(reader.reads) == ref["frames"]
        and wire(cert) == (target / "certificate.json").read_bytes(),
        "unapproved result",
    )
    return {
        "stamps": m,
        "reads": reader.reads,
        "cpu_ns": time.process_time_ns() + stored.children_ns(),
        "response": cert,
        "fallback": False,
    }


def launch(source, arm, folder, lease, ref):
    civil = time.time_ns()
    start = now()
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as temp:
        d = Path(temp) / "run"
        cmd = [
            sys.executable,
            "-I",
            str(Path(__file__).resolve()),
            "--worker",
            arm,
            str(start),
            str(d),
            "--source",
            source,
        ]
        with (folder / (arm + ".log")).open("xb") as err:
            p = subprocess.Popen(
                cmd,
                cwd=ROOT,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=err,
                pass_fds=(lease.fileno(),),
                start_new_session=True,
            )
            try:
                old.publish(folder / (arm + ".group"), p.pid)
                # No worker may launch descendants until recovery knows its group.
                p.stdin.write(b"!")
                p.stdin.close()
                row, cert = old.collect(
                    p, d, {"start": start, "utc": civil}, start, civil, ref
                )
            finally:
                old.reap([p])
        return old.verify_spool(d, row, cert, ref)


def profile(control):
    if control:
        pin = "engineering"
    else:
        old.freeze()
        for line in MANIFEST.read_text("ascii").splitlines():
            expected, path = line.split("  ")
            require(
                stored.hashfile(ROOT / path) == expected, "different experiment " + path
            )
        pin = stored.hashfile(MANIFEST)
    return {
        "control": control,
        "registration": pin,
        "host": c.host(),
        "seed": stats.CONTROL if control else stats.SEED,
        "targets": app.targets(),
    }


def read(folder, config, resume=False):
    """Count interrupted groups as missing on all arms. Keep every partial row."""
    data = []
    numbered = sorted(d for d in folder.iterdir() if d.name.isdecimal())
    limit = 1 if config["control"] else stats.N
    require(len(numbered) <= limit, "extra group")
    for i, d in enumerate(numbered):
        require(d.name == f"{i:04}" and d.is_dir() and not d.is_symlink(), "index gap")
        m = d / "enrolled.json"
        if not m.exists():
            require(
                i == len(numbered) - 1
                and all(f.name.startswith(".unpublished-") for f in d.iterdir()),
                "missing enrollment",
            )
            break
        require(not (d / "fault.json").exists(), "recorded operation fault")
        marker = parse(m.read_bytes())
        services = {
            a: parse((d / (a + ".json")).read_bytes())
            for a in stats.ARMS
            if (d / (a + ".json")).is_file()
        }
        final = d / "settled.json"
        unresolved = not final.exists()
        if unresolved:
            require(resume, "unclosed group")
            require(i == len(numbered) - 1, "unsettled interior group")
            c.retired(d)
            end = {"interrupted": True, "settled": time.time_ns()}
        else:
            end = parse(final.read_bytes())
        if end["interrupted"]:
            require(
                not any(f.stat().st_size for f in d.glob("*.log")),
                "worker diagnostics require investigation",
            )
        row = {**marker, "services": services, **end}
        require(
            m.read_bytes()
            == wire(
                {k: row[k] for k in ("seed", "index", "enrolled", "session", "order")}
            )
            and wire(end) == wire({k: row[k] for k in ("interrupted", "settled")}),
            "unexpected marker",
        )
        stats.check_one(
            row, config["seed"], i, config["targets"], data[-1] if data else None
        )
        if unresolved:
            old.publish(final, end)
        data.append(row)
    return data


def measure(root, source, control):
    require((root.resolve() != WORK.resolve()) == control, "wrong study scope")
    root.mkdir(parents=True, exist_ok=True)
    with (root / "lease").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config = profile(control)
        record = root / "registration.json"
        if not record.exists():
            require(not list(root.glob("*/enrolled.json")), "lost registration")
            old.publish(record, config)
        require(record.read_bytes() == wire(config), "changed registration")
        rows = read(root, config, True)
        print(
            "Retained",
            len(rows),
            "retired",
            [r["index"] for r in rows if r["interrupted"]],
            flush=True,
        )
        session = time.time_ns()
        seed = config["seed"]
        for i in range(len(rows), 1 if control else stats.N):
            d = root / f"{i:04}"
            d.mkdir(exist_ok=True)
            group = {
                "index": i,
                "seed": seed,
                "order": stats.order(seed, i),
                "session": session,
                "enrolled": time.time_ns(),
            }
            old.publish(d / "enrolled.json", group)
            print("Enrolled", i, flush=True)
            try:
                services = {}
                for arm in group["order"]:
                    ref = config["targets"][stats.METHODS[arm]]
                    services[arm] = launch(source, arm, d, lease, ref)
                    old.publish(d / (arm + ".json"), services[arm])
                done = {"interrupted": False, "settled": time.time_ns()}
                row = {**group, "services": services, **done}
                stats.check_one(
                    row, seed, i, config["targets"], rows[-1] if rows else None
                )
                old.publish(d / "settled.json", done)
                rows.append(row)
            except Exception as exc:
                old.publish(
                    d / "fault.json",
                    {"type": type(exc).__name__, "time": time.time_ns()},
                )
                raise
            print("Complete", i, flush=True)
        if control and not rows[0]["interrupted"]:
            for a, v in rows[0]["services"].items():
                print("Control", a, v["receipt_ns"], "overlap", stats.parts(a, v)[1])
        print("Closed", len(rows), flush=True)


def read_archive(path=ARCHIVE):
    with gzip.open(path, "rb") as f:
        payload = f.read(16_000_001)
    require(len(payload) <= 16_000_000, "archive size")
    body = json.loads(payload)
    require(
        set(body) == {"profile", "records"} and wire(body) == payload,
        "archive encoding",
    )
    meta = body["profile"]
    require(
        wire(meta) == wire({**profile(False), "host": meta["host"]}),
        "cohort registration",
    )
    return body


def audit(path=ARCHIVE):
    body = read_archive(path)
    meta = body["profile"]
    result = stats.report(body["records"], meta["targets"])
    result.update(archive_sha256=stored.hashfile(path), host=meta["host"])
    return result


def combined():
    """Replay seven archived schedules without access to any enrollment root."""
    from scripts import (
        cold_audit,
        family,
        fixed_audit,
        grouped_audit,
        ingest_release,
        paired_audit,
        recorded_replay,
    )

    data = ROOT / "results"
    prior = paired_audit.analyze(
        paired_audit.read_archive(data / "paired-requests.json.gz")
    )
    fixed = fixed_audit.inspect(fixed_audit.read(data / "fixed-requests.json.gz"))[-1]
    stored_report = stored.inspect(recorded_replay.released_service())
    fresh = cold_audit.inspect(cold_audit.read(), "study")
    raw = grouped_audit.RAW.read_bytes()
    tables, _ = grouped_audit.summary(grouped_audit.unpack(raw), False)
    tables["archive_sha256"] = digest(raw)
    require(
        grouped_audit.encode(tables) == grouped_audit.SUMMARY.read_bytes(),
        "queue summary",
    )
    signed = ingest_release.inspect()[0]
    serial = read_archive()
    published = json.loads(RESULT.read_bytes())
    require(
        published.pop("archive_sha256") == stored.hashfile(ARCHIVE)
        and published.pop("host") == serial["profile"]["host"],
        "serial archive",
    )
    return family.seven(
        prior,
        fixed,
        stored_report,
        fresh,
        tables["panels"]["warm"],
        signed,
        serial["records"],
        published,
    )


def seal(folder, source):
    require(wire(app.pinned(source)) == wire(app.targets()), "signed workload changed")
    with (WORK / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        profile_data = profile(False)
        require(
            (WORK / "registration.json").read_bytes() == wire(profile_data),
            "wrong closure",
        )
        rows = read(WORK, profile_data)
        require(len(rows) == stats.N, "incomplete calendar")
    destination = folder / ARCHIVE.name
    blob = wire({"profile": profile_data, "records": rows})
    folder.mkdir()
    with (
        destination.open("xb") as f,
        gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0) as out,
    ):
        out.write(blob)
    old.publish(folder / RESULT.name, audit(destination))


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--source", type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--combined",
        action="store_true",
        help="verify all 1,348 timing tests from the seven released archives",
    )
    group.add_argument("--control", type=Path, help="separate engineering folder")
    group.add_argument("--worker", nargs=3, help=argparse.SUPPRESS)
    group.add_argument("--enroll", action="store_true", help="reserved calendar only")
    group.add_argument(
        "--seal", type=Path, help="audit a completed calendar under a fresh path"
    )
    a = p.parse_args()
    if a.source:
        a.source = a.source.resolve()
    if (a.worker or a.enroll or a.control or a.seal) and not a.source:
        p.error("provide signed source")
    if a.worker:
        arm, start, path = a.worker
        require(sys.stdin.buffer.read(1) == b"!", "worker not registered")
        sys.stdout.buffer.write(wire(work(a.source, arm, int(start), Path(path))))
    elif a.enroll or a.control:
        measure(a.control or WORK, a.source, bool(a.control))
    elif a.seal:
        seal(a.seal, a.source)
        print("Sealed", a.seal)
    else:
        result = audit()
        require(wire(result) == RESULT.read_bytes(), "serial summary drift")
        if a.source:
            require(
                wire(app.pinned(a.source)) == wire(app.targets()), "source mismatch"
            )
        print(
            "Serial deliveries on one two-party tape",
            result["n"],
            "retired",
            result["retired"],
        )
        for scope in ("registered", "seven"):
            print(scope, result[scope]["limits_ms"], "ms open left")
            for label, info in result[scope]["comparisons"].items():
                print(label, info)
        if a.combined:
            print(json.dumps(combined(), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
