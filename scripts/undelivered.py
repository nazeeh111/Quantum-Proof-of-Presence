"""Reconcile the recorded loss of service output. Never dispatch a replacement.

Only --inspect and --settle access private operator files. Require an exact
incident match and the original controller's refusal before any disposition.
"""

import argparse
import fcntl
import gzip
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, wire
from scripts import lost_pipe as pipe
from scripts import march_ledger as ledger
from scripts import native_calendar as native
from scripts import retired, triples
from scripts import serial_clock as serial

# Folder, revision, relative schedule, last ordinal, enrollment and logs.
CASES = {
    "triple": (
        "triples-frozen27",
        "7519fd24348647fa380abdc1fac76020bfcec9e3",
        "triples",
        "006",
        "19208aef5c10fe0046e5744e5ba1d5613bd4bb5fcf34b594f79a67e7987f6533",
        dict.fromkeys(
            triples.ARMS,
            "3771dc2b48b0e1d4de1c1a29b50f68dfc5f634492bd87d5d93b567441d406a6d",
        ),
    ),
    "native": (
        "native-frozen26",
        retired.CASES["native"][3],
        "native-calendar",
        "052",
        "a90feb08bff20724f4e752cbb6f45e4fef1c53e130e97068c0f3916926eb4eb7",
        dict.fromkeys(
            native.study.ARMS,
            "c471e084eca064fb502d04b2e5a27e2159a63b0181ea317a2814654ca3951c6e",
        ),
    ),
    "serial": (
        "extra-60ef19c",
        retired.CASES["serial"][3],
        "serial-record",
        "1083",
        "f1f30f76928933a554dd09dc5e26cc11f23fcfb2fbd95863d42e55d11a4cd097",
        {"overlap": "cbc0d2285178f228cf6fc01fde4ba09e3af158a1a5508aa0548dd4bdc5bf027e"},
    ),
}
PARTIAL = {
    "wait": "5386bf26139a435eac0b4a1c0c197341d4f7da839d165d8eb04899d10368d3bd",
    "reference": "a0ab6da73979fe5063715394e3f0b47d73a1442c707a1f851a2605f6d823e7f8",
}
STOP = "7b1ceb5397fe10757e86e5050221399b351dac1a465c87e963a0625407bf1972"
AVERAGE = "60f81810c964b5c9f32bb95eb0fcb7bb1c94ca687faa7c6752c7a92d74848dc6"


def pin(name):
    return ROOT / "data" / f"{name}-undelivered-{int(CASES[name][3])}.json"


def commitment(name, archive):
    _, rev, _, ordinal, marker, logs = CASES[name]
    key = "rows" if name == "native" else "records"
    if name != "triple":
        retired.check(name, archive)
    rows = archive[key]
    i = int(ordinal)
    require(len(rows) > i, "short series")
    entry = rows[i].copy()
    receipts = entry.pop("services" if name == "serial" else "arms")
    partial = {k: digest(wire(v)) for k, v in receipts.items()}
    require(
        entry.pop("interrupted") is True
        and partial == (PARTIAL if name == "serial" else {}),
        "unavailable service credited",
    )
    entry.pop("settled")
    require(digest(wire(entry)) == marker, "changed enrollment")
    return {
        "index": i,
        "registration_revision": rev,
        "enrolled_sha256": marker,
        "diagnostic_sha256": logs,
        "partial_sha256": partial,
        "status": "unknown on all arms",
        "prefix_sha256": digest(wire({**archive, key: rows[: i + 1]})),
    }


def check(name, archive):
    require(wire(commitment(name, archive)) == pin(name).read_bytes(), "prefix drift")


def inspect(name, d, home):
    _, _, _, _, marker, logs = CASES[name]
    config = parse((home / "registration.json").read_bytes())
    require(digest((d / "enrolled.json").read_bytes()) == marker, "wrong group")
    files = {d / "enrolled.json"}
    if name == "serial":
        require(serial.profile(False) == config, "serial profile")
        for a, key in PARTIAL.items():
            require(
                pipe.control.sha(d / (a + ".json")) == key
                and not (d / (a + ".log")).read_bytes(),
                "partial receipt",
            )
            files.update(d / (a + ext) for ext in (".json", ".log", ".group"))
    elif name == "native":
        require(
            config["host"] == native.util.host()
            and config["index"] == native.packets.PACKETS
            and config["mode"] is None
            and config["manifest"] == native.freeze(),
            "native profile",
        )
        refs, frames = native.study.identities()
    else:
        triples.validate_registration(config, False)
        require(config["host"] == triples.system.host(), "different host")
        data = triples.old.record()
        refs, frames = data["decisions"], data["frames"]
    for a, key in logs.items():
        log = d / (a + ".log")
        raw = log.read_bytes()
        require(
            digest(raw) == key
            and b"BrokenPipeError" in raw
            and raw.rstrip().endswith(b"ValueError: independent checker failed"),
            "new diagnostic",
        )
        files.update((log, d / (a + ".group")))
        if name == "serial":
            [plan] = list(d.glob("tmp*/run/plan"))
            work = plan.parent
            ref = serial.app.targets()[serial.stats.METHODS[a]]
        else:
            work = d / a
            ref = dict(refs[a], raw_sha256=STOP if a == triples.REF else AVERAGE)
            triples.check_partial(work, ref, frames)
        files.add(work / "packed.dylib")
        files.update(pipe.score(work, ref))
    require(
        files == {f for f in d.rglob("*") if f.is_file()},
        "unreviewed evidence",
    )

    def read(resume):
        if name == "serial":
            return serial.read(home, config, resume)
        if name == "native":
            return native.retained(home, None, refs, frames, resume)
        return triples.load(home, data, False, resume)

    return read, config


def operator(name, settle):
    checkout, rev, calendar, ordinal, _, logs = CASES[name]
    src = ROOT / "build" / checkout
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=src).decode().strip()
        == rev
        and not subprocess.check_output(["git", "status", "--porcelain"], cwd=src),
        "checkout",
    )
    files = {
        "serial": ("serial_clock", "serial_stats"),
        "triple": ("triples", "native_calendar", "march_calendar", "march_arrival"),
        "native": ("native_calendar", "native_rate", "march_calendar", "march_arrival"),
    }
    for file in (*files[name], "paired_clock", "ingest_clock"):
        path = Path("scripts") / (file + ".py")
        require(pipe.control.sha(ROOT / path) == pipe.control.sha(src / path), "reader")
    home = src / "build" / calendar
    d = home / ordinal
    i = int(ordinal)
    require(home.resolve() == home and not (home / "lease").is_symlink(), "location")
    with (home / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(
            not pin(name).exists()
            and not (d / "settled.json").exists()
            and sorted(s.name for s in home.iterdir() if s.name.isdecimal())
            == [str(j).zfill(len(ordinal)) for j in range(i + 1)],
            "already settled, changed or continued",
        )
        serial.c.retired(d)
        original = pipe.control.snapshot(d)
        read, config = inspect(name, d, home)
        try:
            read(True)
        except ValueError as e:
            expected = (
                "worker diagnostics require investigation"
                if name == "serial"
                else "service diagnostics"
            )
            require(str(e) == expected, "unexpected refusal")
        else:
            raise ValueError("unreviewed fault accepted")
        require(original == pipe.control.snapshot(d), "incident changed")
        print(
            name,
            "candidates checked, delivery absent, original refusal verified",
            flush=True,
        )
        if not settle:
            return
        saved = d / "disposition"
        saved.mkdir(mode=0o700)
        for arm in logs:
            file = arm + ".log"
            (d / file).rename(saved / file)
            original["disposition/" + file] = original.pop(file)
        rows = read(True)
        after = pipe.control.snapshot(d)
        after.pop("settled.json")
        require(
            original == after and len(rows) == i + 1 and read(False) == rows,
            "changed evidence",
        )
        key = "profile" if name == "serial" else "registration"
        archive = {key: config, "rows" if name == "native" else "records": rows}
        serial.old.publish(pin(name), commitment(name, archive))
        check(name, archive)
        print("Counted", i, "as interrupted. Next unused ordinal", i + 1)


def audit(name):
    file = {
        "serial": serial.ARCHIVE.name,
        "triple": triples.TAPE,
        "native": native.TAPE,
    }[name]
    with gzip.open(ROOT / "results" / file, "rb") as f:
        data = f.read(40_000_001)
    require(len(data) <= 40_000_000, "archive extent")
    archive = json.loads(data)
    require(wire(archive) == data, "noncanonical record")
    check(name, archive)
    if name == "triple":
        check_late_interruption(archive)


def check_late_interruption(archive):
    """Check the retained returns without crediting either of them."""
    mark = ledger.inputs(
        "data/triple-interruption-266.json",
        "7d18a6196c59d7398b6f8b6dc9a5d83f0a1e6a9de3fca0e297956c186e533410",
    )
    ledger.check_incident(archive, ledger.TRIPLE, mark)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("study", choices=CASES)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--inspect", action="store_true")
    group.add_argument("--settle", action="store_true")
    a = cli.parse_args()
    if a.inspect or a.settle:
        operator(a.study, a.settle)
    else:
        audit(a.study)
        print("Confirmed interrupted prefix", a.study, int(CASES[a.study][3]))
