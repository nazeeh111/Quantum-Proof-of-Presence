"""Audit one specific shutdown disposition before resuming the frozen serial clock.

Only for the operator holding both local checkouts and the original private log.
No worker is launched here. Replaying released statistics needs no operator log.
"""

import argparse
import fcntl
import hashlib
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "build/clean-60ef19c"
SUCCESSOR = ROOT / "build/extra-60ef19c"
RECEIPT = ROOT / "data/serial-handoff.json"

SHA = "60ef19c37ab34d9a8ef561b7c3c74e64fd66b561"
EXPECTED = {
    "enrolled.json": "0c0a3b38b24d4b0458f6a669519d57ee0847fa566cc2f3f794417d8a171d406f",
    "wait.log": "3b3470e3529344e44b4dafcc5a5168fcabd94f7c560f0ea1572e503a04a99a4f",
    "packed.dylib": "5c9f6566c530658abf505c4dd584a579bcc5667047a663697511165e9d0c0997",
    "plan": "f317e1e22ffa5873ecb589ba80305badc4e81e132c249bedbf528ba321dcb56a",
    "captured.raw": "6763265ceb00d6f9f97052872fa5d1db5f23da0d498764655e5711baae3e997d",
    "trace.jsonl": "31758a0df490a0d2802e3721d810e1be3599fa9b4346723fdc17ce7701ca865f",
}
REL = "0343/wait.log"
REVIEWED = "0343/disposition/wait.log"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(root):
    out = {}
    for f in root.rglob("*"):
        require(not f.is_symlink() and (f.is_dir() or f.is_file()), "unsupported entry")
        if f.is_file():
            out[f.relative_to(root).as_posix()] = sha(f)
    return out


def checkout(root):
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip()
        == SHA,
        "wrong code",
    )
    require(
        subprocess.check_output(["git", "status", "--porcelain"], cwd=root) == b"",
        "dirty checkout",
    )


def incident(d):
    names = [f for f in d.rglob("*") if f.is_file()]
    require(
        len(names) == len(EXPECTED) + 2
        and {f.name for f in names}
        == set(EXPECTED) | {"registry.sqlite", "wait.group"},
        "unexpected record",
    )
    files = {f.name: f for f in names}
    require(files["wait.group"] == d / "wait.group", "misplaced group marker")
    for name, pin in EXPECTED.items():
        require(sha(files[name]) == pin, "changed " + name)
    require(
        files["wait.log"] == d / "wait.log"
        and b"system is shutting down" in files["wait.log"].read_bytes(),
        "diagnostic",
    )
    require((d / "enrolled.json").samefile(files["enrolled.json"]), "enrollment")
    with sqlite3.connect(
        files["registry.sqlite"].as_uri() + "?mode=ro&immutable=1", uri=True
    ) as con:
        rows = con.execute("select job,i,k,plan from spent").fetchall()
    require(rows == [("CURBy-28294-28297-two-party", 1, 1, EXPECTED["plan"])], "guard")
    return files


def commitment(archive):
    from qpv.core import digest, wire

    rows = archive["records"]
    require(
        len(rows) >= 344
        and all(
            type(v["index"]) is int and v["index"] == i for i, v in enumerate(rows)
        ),
        "ordinal sequence",
    )
    current = rows[343]
    require(
        current["interrupted"] is True and current["services"] == {},
        "recovered group replaced",
    )
    marker = {k: current[k] for k in ("index", "order", "enrolled", "session", "seed")}
    require(digest(wire(marker)) == EXPECTED["enrolled.json"], "different enrollment")
    return {
        "revision": SHA,
        "successor": str(SUCCESSOR.relative_to(ROOT)),
        "next_index": 344,
        "observed_result": "unknown",
        "original_diagnostic_sha256": EXPECTED["wait.log"],
        "settled_prefix_sha256": digest(
            wire({"profile": archive["profile"], "records": rows[:344]})
        ),
    }


def validate(archive):
    from qpv.core import wire

    require(RECEIPT.read_bytes() == wire(commitment(archive)), "different continuation")


def handoff():
    src, dest = ORIGINAL.resolve(strict=True), SUCCESSOR.resolve(strict=True)
    require(
        src == ORIGINAL and dest == SUCCESSOR and not RECEIPT.exists(),
        "single designated continuation",
    )

    checkout(src)
    checkout(dest)
    start = src / "build/serial-record"
    target = dest / "build/serial-record"
    require(not target.exists() and src != dest, "not fresh")
    sys.path.insert(0, str(src))
    from scripts import serial_clock as clock

    require(clock.ROOT == src, "wrong frozen reader")
    with (start / "lease").open("rb") as lease:
        fcntl.flock(lease, fcntl.LOCK_NB | fcntl.LOCK_EX)
        initial = snapshot(start)
        files = incident(start / "0343")
        clock.c.retired(start / "0343")
        require(
            sha(src / "build/check343/packed.dylib") == EXPECTED["packed.dylib"],
            "library reconstruction",
        )
        control = src / "build/restart-check26"
        controls = clock.read(control, clock.profile(True))
        require(
            len(controls) == 1 and not controls[0]["interrupted"], "excluded control"
        )
        require(files["captured.raw"].stat().st_size == 250_000, "partial spool")
        config = clock.profile(False)
        require(
            (start / "registration.json").read_bytes() == clock.wire(config),
            "registration",
        )
        require(
            sorted(d.name for d in start.iterdir() if d.is_dir())
            == [f"{j:04}" for j in range(344)],
            "prior calendar",
        )
        require(snapshot(start) == initial, "original changed")
        # The first staging pass preserved all bytes and verified that the ordinary
        # reader refuses the unresolved diagnostic. After review it filed that
        # exact log in disposition/ and retired the ordinal with that same reader.
        # A system directory rename error left this checked stage in place.
        scratch = dest / "build/serial-handoff"
        expected = dict(initial)
        expected[REVIEWED] = expected.pop(REL)
        with (scratch / "lease").open("rb") as second:
            fcntl.flock(second, fcntl.LOCK_NB | fcntl.LOCK_EX)
            summary = snapshot(scratch)
            remainder = dict(summary)
            remainder.pop("0343/settled.json")
            require(remainder == expected, "unapproved difference from original")
            rows = clock.read(scratch, config)
            require(len(rows) == 344, "number of groups")
            proof = commitment({"profile": config, "records": rows})
            require(not target.exists(), "destination occupied")
            shutil.copytree(scratch, target)
            require(snapshot(target) == summary == snapshot(scratch), "copy mismatch")
            require(snapshot(start) == initial, "changed source")
            with (target / "lease").open("rb") as final:
                fcntl.flock(final, fcntl.LOCK_NB | fcntl.LOCK_EX)
                require(clock.read(target, config) == rows, "different prior groups")
                clock.old.publish(RECEIPT, proof)
    print(
        "Preserved",
        len(initial),
        "files and pinned all 344 prior groups. Next index 344.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--complete-staged-copy", action="store_true", help="operator only"
    )
    args = parser.parse_args()
    if args.complete_staged_copy:
        handoff()
    else:
        sys.path.insert(0, str(ROOT))
        from scripts import serial_clock

        validate(serial_clock.read_archive())
        print("The calendar retains the precommitted interrupted prefix through 343.")
