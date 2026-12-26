"""Resolve exactly one lost checker pipe with a complete, unpublished candidate.

Only the frozen controller may retire the enrollment or launch another one.
No service is rerun or counted as successful by this administrative check.
"""

import argparse
import fcntl
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, parse, require, wire
from scripts import serial_clock as clock
from scripts import serial_shutdown as earlier

RECEIPT = ROOT / "data/serial-373.json"
HEADER = "5ee92b78be7ecfaf0e45efea39927d48722b98a8f1d92411eb7109884950c8e4"
DIAGNOSTIC = "cbc0d2285178f228cf6fc01fde4ba09e3af158a1a5508aa0548dd4bdc5bf027e"
ROW = 373


def commitment(archive):
    earlier.validate(archive)
    rows = archive["records"]
    require(len(rows) > ROW, "missing interruption")
    item = rows[ROW]
    require(
        item["interrupted"] is True and item["services"] == {}, "missing group restored"
    )
    part = {k: item[k] for k in ("index", "order", "enrolled", "session", "seed")}
    require(digest(wire(part)) == HEADER, "changed index")
    return {
        "diagnostic_sha256": DIAGNOSTIC,
        "enrollment_sha256": HEADER,
        "original_commitment_sha256": earlier.sha(earlier.RECEIPT),
        "outcome": "unknown",
        "index": ROW,
        "settled_prefix_sha256": digest(
            wire({"profile": archive["profile"], "records": rows[: ROW + 1]})
        ),
    }


def validate(archive):
    require(
        RECEIPT.read_bytes() == wire(commitment(archive)),
        "different prefix through 373",
    )


def reconcile(d):
    trigger = d / "overlap.log"
    require(
        (d / "overlap.group").is_file()
        and earlier.sha(d / "enrolled.json") == HEADER
        and earlier.sha(trigger) == DIAGNOSTIC
        and b"BrokenPipeError" in trigger.read_bytes(),
        "not the investigated pipe interruption",
    )
    [candidate] = d.glob("tmp*/run/checked/unchecked.json")
    folder = candidate.parent.parent
    files = {
        d / "overlap.group",
        d / "enrolled.json",
        trigger,
        folder / "plan",
        folder / "packed.dylib",
        folder / "registry.sqlite",
        candidate,
        candidate.parent / "trace.jsonl",
        candidate.parent / "captured.raw",
    }
    require(
        files == {v for v in d.rglob("*") if v.is_file()},
        "unexpected marker or published result",
    )
    ref = clock.app.targets()["streamed"]
    with sqlite3.connect(
        (folder / "registry.sqlite").as_uri() + "?mode=ro&immutable=1", uri=True
    ) as con:
        entries = con.execute("SELECT job,i,k,plan FROM spent").fetchall()
    require(
        entries == [("CURBy-28294-28297-two-party", 1, 1, ref["plan_sha256"])],
        "attempt",
    )
    plan = folder / "plan"
    trace = candidate.parent / "trace.jsonl"
    raw = candidate.parent / "captured.raw"
    require(
        earlier.sha(plan) == ref["plan_sha256"]
        and earlier.sha(trace) == ref["trace_sha256"]
        and earlier.sha(raw) == ref["raw_sha256"]
        and earlier.sha(candidate) == ref["certificate_sha256"],
        "remaining evidence",
    )
    expected = check.check(plan, trace, candidate, raw, ref["plan_sha256"])
    args = [
        str(plan),
        str(trace),
        str(candidate),
        "--raw",
        str(raw),
        "--pin",
        ref["plan_sha256"],
        "--require-crossing",
    ]
    subprocess.run(
        [sys.executable, "-I", ROOT / "packed_check.py", *args], check=True, cwd=ROOT
    )
    node = parse(
        subprocess.check_output(
            ["node", ROOT / "inspector/verify.cjs", *args, "--json"], cwd=ROOT
        )
    )
    require(
        wire(node)
        == wire(
            {"arithmetic": "checked", "physical": "unverified", "certificate": expected}
        ),
        "different third reading",
    )
    return trigger


def operator():
    src = earlier.SUCCESSOR
    earlier.checkout(src)
    # Use the unchanged controller and rule files at their original revision.
    for name in (
        "serial_clock.py",
        "serial_stats.py",
        "ingest_clock.py",
        "ingest.py",
        "paired_clock.py",
    ):
        require(
            earlier.sha(src / "scripts" / name) == earlier.sha(ROOT / "scripts" / name),
            "different reader",
        )
    path = src / "build/serial-record"
    require(not RECEIPT.exists(), "already processed")
    with (path / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(
            sorted(d.name for d in path.iterdir() if d.is_dir())
            == [f"{j:04}" for j in range(ROW + 1)],
            "calendar size",
        )
        d = path / f"{ROW:04}"
        prior = earlier.snapshot(d)
        clock.c.retired(d)
        trigger = reconcile(d)
        profile = clock.profile(False)
        require(
            (path / "registration.json").read_bytes() == wire(profile),
            "different registration",
        )
        try:
            clock.read(path, profile, resume=True)
        except ValueError as exc:
            require(
                str(exc) == "worker diagnostics require investigation",
                "another failure",
            )
        else:
            raise ValueError("unreviewed receipt must block")
        require(earlier.snapshot(d) == prior, "incident changed")
        kept = d / "disposition"
        kept.mkdir(mode=0o700)
        trigger.rename(kept / trigger.name)
        rows = clock.read(path, profile, resume=True)
        archive = {"profile": profile, "records": rows}
        receipt = commitment(archive)
        after = earlier.snapshot(d)
        after.pop("settled.json")
        prior["disposition/overlap.log"] = prior.pop("overlap.log")
        require(
            prior == after and len(rows) == 374 and clock.read(path, profile) == rows,
            "settlement mismatch",
        )
        clock.old.publish(RECEIPT, receipt)
        validate(archive)
    print("Retained group 373, unknown on all arms. Next enrollment 374.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--operator", action="store_true")
    if parser.parse_args().operator:
        operator()
    else:
        validate(clock.read_archive())
        print(
            "Both precommitted serial prefixes agree, including the two investigated interruptions."
        )
