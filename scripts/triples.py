"""One fixed set of concurrent cold triples. The default only replays closed records."""

import argparse
import csv
import fcntl
import gzip
import itertools
import json
import math
import sqlite3
import sys
import time
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qpv.core import digest, parse, require, wire
from scripts import ingest_clock as io
from scripts import march_arrival as old
from scripts import march_calendar as service
from scripts import march_packets as packets
from scripts import native_calendar as shared
from scripts import paired_clock as system

REF, ADAPT, LOCK = "paper_stop", "range_adapt", "range_fixed"
ARMS = (REF, ADAPT, LOCK)
PERM = list(itertools.permutations(ARMS))
N = 396
RANK = (3909 * N + 3999) // 4000
NS = 10**9
TAPE = "triples.json.gz"
SUMMARY = "triples.json"
LIVE = ROOT / "build/triples"
PINS = ROOT / "data/triples.sha256"


def freeze():
    service.freeze()
    for line in PINS.read_text("ascii").splitlines():
        key, file = line.split("  ")
        require(digest((ROOT / file).read_bytes()) == key, "unregistered code " + file)
    return digest(PINS.read_bytes())


def risk():
    q = F(N * 91, 4000)
    exp_lower = sum(q**j / math.factorial(j) for j in range(72))
    bound = (4 + 3 * q + q * q + q**3 / 6) / exp_lower
    require(bound < F(3, 100), "registered error")
    return math.ceil(10**12 * bound)


def order(i):
    require(type(i) is int and 0 <= i < N, "ordinal")
    return list(PERM[i % 6])


def check(row, i, previous, refs):
    require(
        set(row)
        == {"order", "mode", "index", "enrolled", "settled", "interrupted", "arms"}
        and wire([row["mode"], row["index"], row["order"]])
        == wire(["cold", i, order(i)])
        and type(row["interrupted"]) is bool,
        "enrollment",
    )
    old.ordered([previous, row["enrolled"], row["settled"]], "calendar")
    arms = row["arms"]
    require(
        type(arms) is dict
        and set(arms) <= set(ARMS)
        and (row["interrupted"] or set(arms) == set(ARMS)),
        "missing service",
    )
    for a, v in arms.items():
        old.check_arm(v, "cold", refs[a])
        require(
            v["utc_elapsed_ns"] <= row["settled"] - row["enrolled"],
            "receipt after settlement",
        )
    old.ordered(
        [
            arms[a][f]
            for f in ("spawn", "arrival", "release")
            for a in order(i)
            if a in arms
        ],
        "barrier",
    )


def success(g):
    if g["interrupted"]:
        return False
    if any(g["arms"][a]["identity"]["status"] != "CROSSING" for a in ARMS):
        return False
    low, high = old.interval(g, REF)
    return (
        low >= 167980000000
        and high <= 300 * NS
        and all(old.interval(g, a)[1] <= 160 * NS for a in (ADAPT, LOCK))
    )


def quantile(rows, a):
    intervals = [old.interval(row, a) for row in rows]
    return [
        sorted(items, key=lambda v: (v is None, v))[RANK - 1]
        for items in zip(*intervals, strict=True)
    ]


def report(rows):
    require(len(rows) == N and RANK == 387, "fixed calendar")
    refs = old.record()["decisions"]
    require(
        [refs[a]["consumed"] for a in ARMS] == [37000000, 29750000, 29750000],
        "frozen counts",
    )
    for i, g in enumerate(rows):
        check(g, i, rows[i - 1]["settled"] if i else 1, refs)
    failures = [i for i, g in enumerate(rows) if not success(g)]
    arms = {}
    for a in ARMS:
        summary = old.summarize(rows, a)
        # The original ten-pair quantile is a maximum. At N=396 take rank 387.
        summary["target_ns"] = quantile(rows, a)
        arms[a] = summary
    return {
        "scope": "Concurrent host service on one previously used two-party tape under an imposed release floor.",
        "enrolled": N,
        "misses": failures,
        "unknown": [i for i, g in enumerate(rows) if g["interrupted"]],
        "qualified": len(failures) <= 3,
        "error_upper_ppt": risk(),
        "rank": RANK,
        "hits_by_order": [sum(success(r) for r in rows[i::6]) for i in range(6)],
        "arms": arms,
    }


def verify_partial_packets(raw, known, limit, frames):
    """A detached shared file alone cannot authenticate any part of a capture."""
    size = 250000
    count, tail = divmod(raw.stat().st_size, size)
    require(count * size + tail <= limit, "partial length")
    with raw.open("rb") as f:
        for i in range(count):
            require(digest(f.read(size)) == frames[i][1], "partial frame")
        if tail:
            require(
                known.is_file()
                and not known.is_symlink()
                and known.stat().st_size == limit,
                "partial exemplar",
            )
            with known.open("rb") as donor:
                donor.seek(count * size)
                packet = donor.read(size)
            require(
                digest(packet) == frames[count][1] and f.read(tail) == packet[:tail],
                "partial fragment",
            )
        require(not f.read(1), "extra bytes")


def check_partial(base, ref, frames):
    """Inspect retained bytes, including a possible pending approval. Assign no time."""
    plan = base / "plan"
    registry = base / "registry.sqlite"
    out = base / "checked"
    raw = out / "captured.raw"
    trace = out / "trace.jsonl"
    pending = out / "unchecked.json"
    if not plan.exists():
        require(
            not any(p.exists() for p in (registry, raw, trace, pending)),
            "partial without plan",
        )
        return
    blob = plan.read_bytes()
    p = parse(blob)
    require(digest(blob) == ref["plan_sha256"], "partial plan")
    if registry.exists():
        with sqlite3.connect(
            registry.as_uri() + "?mode=ro&immutable=1", uri=True
        ) as db:
            require(
                db.execute("SELECT job,i,k,plan FROM spent").fetchall()
                == [(p["job"], 1, 1, digest(blob))],
                "partial attempt",
            )
    else:
        require(not out.exists(), "missing partial registry")
    if trace.exists() or raw.exists():
        require(
            raw.exists() and trace.exists() and raw.stat().st_size <= ref["consumed"],
            "partial extent",
        )
        expected, cert = old.m.checker.make(p, frames)
        transcript = trace.read_bytes()
        require(
            expected.startswith(transcript)
            and digest(expected) == ref["trace_sha256"]
            and digest(wire(cert)) == ref["certificate_sha256"],
            "partial trace",
        )
        verify_partial_packets(
            raw, base.parent.parent / (base.name + ".slots"), ref["consumed"], frames
        )
    if pending.exists():
        require(
            raw.is_file()
            and raw.stat().st_size == ref["consumed"]
            and digest(trace.read_bytes()) == ref["trace_sha256"]
            and digest(pending.read_bytes()) == ref["certificate_sha256"],
            "incomplete pending receipt",
        )
        import check as reader

        reader.check(plan, trace, pending, raw, ref["plan_sha256"])


def check_files(d, a, receipt, missing, ref, frames, seen):
    """Reconcile all complete publications. A partial write can never become a receipt."""
    base = d / a
    checked = base / "checked"
    cert = checked / "certificate.json"
    pending = checked / "unchecked.json"
    raw = checked / "captured.raw"
    require(
        not any(p.is_symlink() for p in (base, checked, cert, pending, raw)),
        "unexpected link",
    )
    if not receipt and not cert.exists():
        require(missing, "missing publication")
        check_partial(base, ref, frames)
        return
    require(cert.is_file() and not pending.exists(), "ambiguous publication")
    require(raw.is_file() and raw.stat().st_size == ref["consumed"], "captured length")
    reg = base / "registry.sqlite"
    require(reg.is_file() and not reg.is_symlink(), "registry")
    plan = parse((base / "plan").read_bytes())
    with sqlite3.connect(reg.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        require(
            db.execute("SELECT job,i,k,plan FROM spent").fetchall()
            == [(plan["job"], 1, 1, ref["plan_sha256"])],
            "attempt",
        )
    if a not in seen or not raw.samefile(seen[a]):
        service.spool(base, ref, frames)
        seen[a] = raw
    else:
        for file, key in (
            (cert, "certificate_sha256"),
            (base / "plan", "plan_sha256"),
            (checked / "trace.jsonl", "trace_sha256"),
        ):
            require(digest(file.read_bytes()) == ref[key], "per-arm commitment")


def load(home, data, control, resume):
    dirs = sorted(d for d in home.iterdir() if d.name.isdecimal())
    require(len(dirs) <= (1 if control else N), "excess enrollment")
    seen = {}
    rows = []
    for i, d in enumerate(dirs):
        require(
            d.name == f"{i:03}" and d.is_dir() and not d.is_symlink(), "ordinal gap"
        )
        service.clean_logs(d)
        require(not any(p.is_symlink() for p in d.rglob("*")), "operator link")
        head, final = d / "enrolled.json", d / "settled.json"
        if not head.exists():
            require(
                resume
                and i == len(dirs) - 1
                and all(p.name.startswith(".unpublished-") for p in d.iterdir()),
                "missing enrollment",
            )
            break
        meta = parse(head.read_bytes())
        require(
            set(meta) == {"index", "order", "mode", "enrolled"}, "enrollment fields"
        )
        absent = not final.exists()
        if absent:
            require(resume and i == len(dirs) - 1, "missing settlement")
            system.retired(d)
            end = {"interrupted": True, "settled": time.time_ns()}
        else:
            end = parse(final.read_bytes())
        require(set(end) == {"interrupted", "settled"}, "settlement fields")
        arms = {}
        for path in d.glob("*.json"):
            if path in (head, final):
                continue
            require(path.stem in ARMS and not path.is_symlink(), "extra receipt")
            arms[path.stem] = parse(path.read_bytes())
        row = {**meta, "arms": arms, **end}
        check(row, i, rows[-1]["settled"] if i else 1, data["decisions"])
        for a in ARMS:
            check_files(
                d,
                a,
                a in arms,
                end["interrupted"],
                data["decisions"][a],
                data["frames"],
                seen,
            )
        if absent:
            io.publish(final, end)
        rows.append(row)
    return rows


def validate_registration(profile, control):
    require(
        set(profile) == {"host", "manifest", "control", "index", "preparation_ns"}
        and profile["manifest"] == ("engineering" if control else freeze())
        and profile["index"] == packets.PACKETS
        and profile["control"] is control
        and type(profile["host"]) is list
        and len(profile["host"]) == 4
        and all(type(s) is str and 0 < len(s) < 120 for s in profile["host"])
        and type(profile["preparation_ns"]) is list
        and len(profile["preparation_ns"]) == 2
        and all(old.integer(v) and v > 0 for v in profile["preparation_ns"]),
        "profile",
    )


def operator(home, source, control=False, seal=None):
    require(
        (
            not home.resolve().is_relative_to(LIVE.resolve())
            if control
            else home.resolve() == LIVE.resolve()
        )
        and not home.is_symlink(),
        "study location",
    )
    require(not control or not seal, "control cannot seal")
    home = home.resolve()
    home.mkdir(parents=True, exist_ok=True)
    data = old.record()
    with (home / "lease").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        reg = home / "registration.json"
        if not reg.exists():
            require(
                not seal and not any(p.name.isdecimal() for p in home.iterdir()),
                "missing registration",
            )
            t = time.perf_counter_ns()
            u = time.time_ns()
            require(packets.generate(source) == packets.committed(), "source changed")
            init = [time.perf_counter_ns() - t, time.time_ns() - u]
            io.publish(
                reg,
                {
                    "host": system.host(),
                    "manifest": "engineering" if control else freeze(),
                    "control": control,
                    "index": packets.PACKETS,
                    "preparation_ns": init,
                },
            )
        profile = parse(reg.read_bytes())
        validate_registration(profile, control)
        require(profile["host"] == system.host(), "host profile changed")
        rows = load(home, data, control, not seal)
        print(
            "Retained",
            len(rows),
            "interrupted",
            [i for i, r in enumerate(rows) if r["interrupted"]],
            flush=True,
        )
        if seal:
            require(
                not seal.exists() and len(rows) == N,
                "incomplete calendar or occupied output",
            )
            require(packets.generate(source) == packets.committed(), "different source")
            summary = report(rows)
            payload = wire({"registration": profile, "records": rows})
            seal.mkdir(mode=0o700)
            with (seal / TAPE).open("xb") as f:
                f.write(gzip.compress(payload, mtime=0))
            io.publish(seal / SUMMARY, summary)
            return
        while len(rows) < (1 if control else N):
            i = len(rows)
            d = home / f"{i:03}"
            d.mkdir(mode=0o700, exist_ok=True)
            head = {
                "index": i,
                "order": order(i),
                "mode": "cold",
                "enrolled": time.time_ns(),
            }
            io.publish(d / "enrolled.json", head)
            print("Enrolled", i, flush=True)
            try:
                arms = service.launch(head, d, source, lock, data)
                service.clean_logs(d)
                end = {"settled": time.time_ns(), "interrupted": False}
                row = {**head, **end, "arms": arms}
                check(row, i, rows[-1]["settled"] if i else 1, data["decisions"])
                for a in ARMS:
                    shared.compact(d, a)
                io.publish(d / "settled.json", end)
                rows.append(row)
            except Exception as exc:
                io.publish(d / "fault.json", {"type": type(exc).__name__})
                raise
            print("Complete", i, flush=True)
        if control:
            require(not rows[0]["interrupted"], "incomplete control")
            for a in ARMS:
                print("Excluded control", a, rows[0]["arms"][a]["receipt_ns"])
        print("Closed", len(rows), flush=True)


def audit(folder):
    with gzip.open(folder / TAPE, "rb") as f:
        payload = f.read(40_000_001)
    require(len(payload) <= 40_000_000, "archive extent")
    data = json.loads(payload)
    require(
        wire(data) == payload and set(data) == {"records", "registration"}, "encoding"
    )
    validate_registration(data["registration"], False)
    summary = report(data["records"])
    require(wire(summary) == (folder / SUMMARY).read_bytes(), "summary drift")
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    act = cli.add_mutually_exclusive_group()
    act.add_argument("--measure", action="store_true")
    act.add_argument("--control", type=Path, help="separate engineering directory")
    act.add_argument("--seal", type=Path)
    cli.add_argument("--source", type=Path)
    cli.add_argument("--csv", type=Path)
    opt = cli.parse_args()
    if opt.measure or opt.control or opt.seal:
        if not opt.source or (opt.csv and not opt.seal):
            cli.error("operation requires --source, CSV only on closure")
        operator(opt.control or LIVE, opt.source.resolve(), bool(opt.control), opt.seal)
    elif opt.source:
        require(packets.generate(opt.source) == packets.committed(), "archive source")
    if not (opt.measure or opt.control):
        answer = audit(opt.seal or ROOT / "results")
        if opt.csv:
            with opt.csv.open("x", encoding="ascii", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["arm", "ns", "certain", "possible", "enrolled"])
                for name in ARMS:
                    writer.writerows(
                        (name, *v) for v in answer["arms"][name]["empirical_cdf"]
                    )
        print(answer["scope"])
        print(
            "Enrolled",
            answer["enrolled"],
            "qualified",
            answer["qualified"],
            "misses",
            answer["misses"],
        )
