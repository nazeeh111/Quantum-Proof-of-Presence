"""Audit two precise interruptions. No reruns and no acceptance credit.

The operator path requires the original working files, clean frozen code,
exclusive leases, the exact incident markers and offline verification.
Only the original controllers write a settlement. Public audits need only
the released interruption commitments and the corresponding final archives.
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

import advance_check
import check
from qpv.core import digest, parse, require, wire
from scripts import delivery_calendar as pair
from scripts import serial_clock as serial
from scripts import serial_pipe as previous
from scripts import serial_shutdown as control

PAIR = "86c0d7f5935489bc0ef5f5bd41a8313332a1ebeb"
SPECS = {
    "serial": (
        control.SUCCESSOR,
        control.SHA,
        "serial-record",
        "0466",
        "4ad33621afb5b6a1647f0c604914f15d1a21c13807d7eb8404d5fbe4712ad7f3",
        {"wait": "cbc0d2285178f228cf6fc01fde4ba09e3af158a1a5508aa0548dd4bdc5bf027e"},
    ),
    "paired": (
        ROOT / "build/clean-86c0d7f",
        PAIR,
        "paired-delivery",
        "031",
        "bb83873f3b4549de78300d3c54429071359f9e6b49a366b8fb17e552df5f36d2",
        {
            "completed": "6ae69b83234f5fe9d5f31907b386ee17e1c6140344dc73eb3e8091a7d27ffa6b",
            "paper_stop": "90761821e1ab335dd70a12554d491a4a14772cc70075cf960ee50bdceb7531b1",
        },
    ),
}
PARTIAL = {
    "overlap": "12becfa5dcd3c118f4d19282b81cad55b23aefadcc372454ef3d0a5a412ee125",
    "reference": "ce35d36e802c0a026630b28efceb3dcbe45265dbc8a86a09546746afd64692b9",
}


def pin(name):
    return ROOT / "data" / f"{name}-interruption-{int(SPECS[name][3])}.json"


def commitment(name, archive):
    _, sha, _, label, enrolled, logs = SPECS[name]
    if name == "serial":
        previous.validate(archive)
    n = int(label)
    rows = archive["records"]
    require(n < len(rows) and rows[n]["interrupted"] is True, "missing interruption")
    entry = rows[n].copy()
    del entry["settled"], entry["interrupted"]
    partial = entry.pop("services" if name == "serial" else "arms")
    hashes = {key: digest(wire(v)) for key, v in partial.items()}
    require(
        hashes == (PARTIAL if name == "serial" else {})
        and digest(wire(entry)) == enrolled,
        "enrollment or partial receipt drift",
    )
    return {
        "frozen_sha": sha,
        "enrolled_sha256": enrolled,
        "index": n,
        "status": "unknown on all arms",
        "diagnostic_sha256": logs,
        "partial_sha256": hashes,
        "settled_prefix_sha256": digest(wire(dict(archive, records=rows[: n + 1]))),
    }


def validate(name, archive):
    require(
        pin(name).read_bytes() == wire(commitment(name, archive)),
        "interruption prefix differs",
    )


def score(work, ref, ordered=False):
    plan = work / "plan"
    inner = work if ordered else work / "checked"
    raw = inner / ("prefix.slots" if ordered else "captured.raw")
    pending = inner / ("candidate" if ordered else "unchecked.json")
    trace = inner / "trace.jsonl"
    guard = work / "registry.sqlite"
    require(not (inner / "certificate.json").exists(), "unexpected publication")
    with sqlite3.connect(guard.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        rows = db.execute("SELECT job,i,k,plan FROM spent").fetchall()
    value = parse(plan.read_bytes())
    require(rows == [(value["job"], 1, 1, ref["plan_sha256"])], "attempt")
    for file, key in (
        (plan, "plan"),
        (raw, "raw"),
        (trace, "trace"),
        (pending, "certificate"),
    ):
        require(control.sha(file) == ref[key + "_sha256"], "wrong " + key)
    expected = ref["plan_sha256"]
    if ordered:
        result = advance_check.verify(plan, trace, pending, raw, expected, exact=True)
    else:
        result = check.check(plan, trace, pending, raw, expected)
        args = [
            str(plan),
            str(trace),
            str(pending),
            "--raw",
            str(raw),
            "--pin",
            expected,
            "--require-crossing",
        ]
        subprocess.run(
            [sys.executable, "-I", ROOT / "packed_check.py", *args],
            check=True,
            cwd=ROOT,
        )
        third = parse(
            subprocess.check_output(
                ["node", ROOT / "inspector/verify.cjs", *args, "--json"], cwd=ROOT
            )
        )
        require(
            wire(third)
            == wire(
                {
                    "arithmetic": "checked",
                    "physical": "unverified",
                    "certificate": result,
                }
            ),
            "different independent check",
        )
    require(
        result["status"] == "CROSSING" and wire(result) == pending.read_bytes(),
        "candidate",
    )
    return {raw, trace, pending, guard, plan}


def reconcile(name, d):
    _, _, _, _, enrolled, logs = SPECS[name]
    require(control.sha(d / "enrolled.json") == enrolled, "wrong marker")
    files = {d / "enrolled.json"}
    for arm, sha in logs.items():
        diagnostic = d / (arm + ".log")
        require(
            control.sha(diagnostic) == sha
            and b"BrokenPipeError" in diagnostic.read_bytes(),
            "diagnostic",
        )
        files.update([diagnostic, d / (arm + ".group")])
    if name == "serial":
        [work] = list(d.glob("tmp*/run/plan"))
        files.update(score(work.parent, serial.app.targets()["streamed"]))
        files.add(work.parent / "packed.dylib")
        for arm, key in PARTIAL.items():
            require(
                control.sha(d / (arm + ".json")) == key
                and not (d / (arm + ".log")).read_bytes(),
                "partial",
            )
            files.update(d / (arm + suffix) for suffix in (".json", ".log", ".group"))
    else:
        refs, frames = pair.study.references()
        for arm in logs:
            ordered = arm == "completed"
            raw = (
                pair.study.RAW_PREFIX
                if ordered
                else "7b1ceb5397fe10757e86e5050221399b351dac1a465c87e963a0625407bf1972"
            )
            files.update(score(d / arm, dict(refs[arm], raw_sha256=raw), ordered))
            if not ordered:
                files.add(d / arm / "packed.dylib")
                with (d / arm / "checked/captured.raw").open("rb") as f:
                    for counts, h in frames[: refs[arm]["packets"]]:
                        require(digest(f.read(sum(counts))) == h, "source packet")
                    require(not f.read(1), "overread")
    require(
        files == {p for p in d.rglob("*") if p.is_file()}, "unexpected incident content"
    )


def operator(name, settle=False):
    src, rev, sub, label, _, logs = SPECS[name]
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=src).decode().strip()
        == rev
        and not subprocess.check_output(["git", "status", "--porcelain"], cwd=src),
        "frozen checkout",
    )
    readers = (
        ("serial_clock.py", "serial_stats.py")
        if name == "serial"
        else (
            "delivery_calendar.py",
            "paired_delivery.py",
            "march_calendar.py",
            "march_arrival.py",
        )
    )
    for file in (*readers, "ingest_clock.py", "paired_clock.py"):
        require(
            control.sha(ROOT / "scripts" / file) == control.sha(src / "scripts" / file),
            "changed reader",
        )
    path = src / "build" / sub
    d = path / label
    require(not pin(name).exists(), "already settled")
    with (path / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(
            sorted(p.name for p in path.iterdir() if p.name.isdecimal())
            == [str(j).zfill(len(label)) for j in range(int(label) + 1)],
            "later enrollment",
        )
        serial.c.retired(d)
        prior = control.snapshot(d)
        reconcile(name, d)
        config = serial.profile(False) if name == "serial" else pair.register(None)
        require(
            (path / "registration.json").read_bytes() == wire(config), "registration"
        )

        def read(resume):
            if name == "serial":
                return serial.read(path, config, resume=resume)
            return pair.load(path, None, *pair.study.references(), resume=resume)

        try:
            read(True)
        except ValueError as exc:
            require(
                str(exc)
                == (
                    "worker diagnostics require investigation"
                    if name == "serial"
                    else "service diagnostics"
                ),
                "unexpected stop",
            )
        else:
            raise ValueError("unresolved incident did not block")
        require(prior == control.snapshot(d), "incident changed")
        print(
            "Verified candidates, missing publication and refusal before disposition",
            name,
            flush=True,
        )
        if not settle:
            return
        folder = d / "disposition"
        folder.mkdir(mode=0o700)
        for arm in logs:
            file = arm + ".log"
            (d / file).rename(folder / file)
            prior["disposition/" + file] = prior.pop(file)
        rows = read(True)
        after = control.snapshot(d)
        after.pop("settled.json")
        require(
            prior == after and len(rows) == int(label) + 1 and read(False) == rows,
            "settlement",
        )
        key = "profile" if name == "serial" else "registration"
        archive = {key: config, "records": rows}
        serial.old.publish(pin(name), commitment(name, archive))
        validate(name, archive)
        print(name, int(label), "unknown on all arms, next", int(label) + 1)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("study", choices=SPECS)
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--inspect", action="store_true")
    action.add_argument("--settle", action="store_true")
    a = cli.parse_args()
    if a.inspect or a.settle:
        operator(a.study, a.settle)
    elif a.study == "serial":
        validate("serial", serial.read_archive())
        print("Serial prefix verified through group 466.")
    else:
        rows, _ = pair.audit(ROOT / "results")
        with gzip.open(ROOT / "results" / pair.TAPE, "rb") as f:
            data = json.loads(f.read(20_000_001))
        require(data["records"] == rows, "paired archive changed")
        validate("paired", data)
        print("Paired prefix verified through group 31.")
