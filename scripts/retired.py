"""Account for two unfinished ordinals following the 27 December interruption.

Only the operator mode can settle a group. It is specific to the recorded
incident and cannot dispatch a process or replace a sample.
"""

import argparse
import fcntl
import gzip
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, wire
from scripts import lost_pipe
from scripts import native_calendar as native
from scripts import serial_clock as serial

CASES = {
    "native": (
        46,
        "046",
        "native-calendar",
        "231953e577d58f8df7dee49554977908ebecfd11",
        "1c539e0eae6f5dcb2031b5f3b49046599af72cf03d193dd007c907aab295cc57",
    ),
    "serial": (
        1057,
        "1057",
        "serial-record",
        "60ef19c37ab34d9a8ef561b7c3c74e64fd66b561",
        "a6337adac7b1756a538ab6dd37169cdc71f0bb38d9be2bfb10ff9c018645ed06",
    ),
}
FAULT = "8a127a96522668e34d01ab9b87388a5ef64ab4403ce4cb996c09edc24a6634e3"
RAW = "3e063a3fa9ad79e0791669cc19dcec2111ab54f55987011052a3e5d34147555a"
TRACES = {
    "paper_stop": "5ebef8ca30b07dd474f6876c519f7d7259a19c0a301a1bf319e385ff31905c1f",
    "range_adapt": "6782c55e549aa353bee1cf6f955f1c9cd00553529626e2ed8ee77f878fdf9816",
}


def pin(name):
    return ROOT / "data" / f"{name}-retired-{CASES[name][0]}.json"


def commitment(name, archive):
    i, _, _, sha, marker = CASES[name]
    native_case = name == "native"
    k = "rows" if native_case else "records"
    if not native_case:
        lost_pipe.validate("serial", archive)
    rows = archive[k]
    require(len(rows) > i, "prefix length")
    record = rows[i].copy()
    require(
        record.pop("interrupted") is True
        and record.pop("arms" if native_case else "services") == {},
        "unexpected receipt",
    )
    record.pop("settled")
    require(digest(wire(record)) == marker, "enrollment")
    return {
        "index": i,
        "registration_revision": sha,
        "enrolled_sha256": marker,
        "outcome": "unknown on all arms",
        "evidence": (
            {
                "consumed_bytes_per_arm": 6000000,
                "trace_sha256": TRACES,
                "raw_sha256": RAW,
            }
            if native_case
            else {"fault_sha256": FAULT, "exception": "ValueError", "receipt": False}
        ),
        "prefix_sha256": digest(wire({**archive, k: rows[: i + 1]})),
    }


def check(name, archive):
    require(
        pin(name).read_bytes() == wire(commitment(name, archive)),
        "retired ordinal changed",
    )


def native_unfinished(d, refs, frames):
    """Check both incomplete traces without imputing a receipt or exposing times."""
    names = {"enrolled.json"}
    for name, expected in refs.items():
        work = d / name
        blob = (work / "plan").read_bytes()
        plan = parse(blob)
        require(digest(blob) == expected["plan_sha256"], "plan")
        with sqlite3.connect(
            (work / "registry.sqlite").as_uri() + "?mode=ro&immutable=1", uri=True
        ) as db:
            require(
                db.execute("SELECT job,i,k,plan FROM spent").fetchall()
                == [(plan["job"], 1, 1, digest(blob))],
                "attempt",
            )
        trace = (work / "checked/trace.jsonl").read_bytes()
        raw = (work / "checked/captured.raw").read_bytes()
        require(
            len(raw) == 6000000
            and digest(raw) == RAW
            and digest(trace) == TRACES[name],
            "incomplete content",
        )
        for i, (counts, sha) in enumerate(frames[:24]):
            require(
                sum(counts) == 250000
                and digest(raw[i * 250000 : (i + 1) * 250000]) == sha,
                "frame",
            )
        whole, cert = native.study.m.checker.make(plan, frames)
        require(
            whole.startswith(trace)
            and trace.count(b"\n") == 24
            and digest(whole) == expected["trace_sha256"]
            and digest(wire(cert)) == expected["certificate_sha256"],
            "prefix walk",
        )
        require(not (d / (name + ".log")).read_bytes(), "native diagnostic")
        names.update(
            {
                name + ".log",
                name + ".group",
                name + "/plan",
                name + "/registry.sqlite",
                name + "/packed.dylib",
                name + "/checked/trace.jsonl",
                name + "/checked/captured.raw",
            }
        )
    require(
        {str(f.relative_to(d)) for f in d.rglob("*") if f.is_file()} == names,
        "unreviewed partial",
    )


def serial_unfinished(d, config, home):
    info = (d / "fault.json").read_bytes()
    require(
        digest(info) == FAULT and parse(info)["type"] == "ValueError",
        "controller failure",
    )
    require(
        {str(f.relative_to(d)) for f in d.rglob("*") if f.is_file()}
        == {"enrolled.json", "fault.json", "overlap.group", "overlap.log"}
        and not (d / "overlap.log").read_bytes(),
        "other incident data",
    )
    require(
        parse((d / "enrolled.json").read_bytes())["order"][0] == "overlap",
        "first worker",
    )
    try:
        serial.read(home, config, resume=True)
    except ValueError as exc:
        require(str(exc) == "recorded operation fault", "unexpected refusal")
    else:
        raise ValueError("no refusal of unresolved fault")


def operator(name, checkout, settle):
    i, label, subdir, sha, marker = CASES[name]
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout)
        .decode()
        .strip()
        == sha
        and not subprocess.check_output(["git", "status", "--porcelain"], cwd=checkout),
        "operator revision",
    )
    home = checkout.resolve() / "build" / subdir
    d = home / label
    require(home.is_dir() and not home.is_symlink(), "calendar")
    with (home / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(
            not pin(name).exists()
            and not (d / "settled.json").exists()
            and max(int(f.name) for f in home.iterdir() if f.name.isdecimal()) == i,
            "already retired or continued",
        )
        require(
            digest((d / "enrolled.json").read_bytes()) == marker
            and not any(f.is_symlink() for f in d.rglob("*")),
            "wrong ordinal",
        )
        serial.c.retired(d)
        saved = {
            str(f.relative_to(d)): digest(f.read_bytes())
            for f in d.rglob("*")
            if f.is_file()
        }
        reg = parse((home / "registration.json").read_bytes())
        if name == "native":
            refs, frames = native.study.identities()
            require(
                reg["manifest"] == native.freeze()
                and reg["index"] == native.packets.PACKETS
                and reg["host"] == native.util.host()
                and reg["mode"] is None,
                "native registration",
            )
            native_unfinished(d, refs, frames)
        else:
            require(serial.profile(False) == reg, "serial registration")
            serial_unfinished(d, reg, home)
        print(
            "Checked incomplete group",
            i,
            "without any issued service receipt.",
            flush=True,
        )
        if not settle:
            return
        if name == "native":
            rows = native.retained(home, None, refs, frames, True)
            require(
                native.retained(home, None, refs, frames, False) == rows,
                "history changed",
            )
            result = {"registration": reg, "rows": rows}
        else:
            # Preserve the exact diagnostic in the sole operator tree. This does
            # not authorize erasing a different diagnostic or rerunning the group.
            review = d / "disposition"
            review.mkdir(mode=0o700)
            (d / "fault.json").rename(review / "fault.json")
            saved["disposition/fault.json"] = saved.pop("fault.json")
            rows = serial.read(home, reg, resume=True)
            require(serial.read(home, reg, resume=False) == rows, "history changed")
            result = {"profile": reg, "records": rows}
        actual = {
            str(f.relative_to(d)): digest(f.read_bytes())
            for f in d.rglob("*")
            if f.is_file()
        }
        actual.pop("settled.json")
        require(actual == saved and len(rows) == i + 1, "incident changed")
        serial.old.publish(pin(name), commitment(name, result))
        check(name, result)
        print("Retired without replacement. Next unused ordinal", i + 1, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("name", choices=CASES)
    cli.add_argument("--operator", type=Path, help="private original frozen checkout")
    cli.add_argument("--settle", action="store_true")
    args = cli.parse_args()
    if args.operator:
        operator(args.name, args.operator, args.settle)
    else:
        if args.settle:
            cli.error("settlement requires the original operator tree")
        with gzip.open(
            ROOT
            / "results"
            / (native.TAPE if args.name == "native" else serial.ARCHIVE.name),
            "rb",
        ) as stream:
            data = stream.read(16000001)
        require(len(data) <= 16000000, "extent")
        check(args.name, json.loads(data))
        print("Verified interrupted prefix", args.name, CASES[args.name][0])
