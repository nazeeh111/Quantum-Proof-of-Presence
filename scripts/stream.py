"""Acquisition client with an external plan pin and a file-backed attempt ledger."""

import argparse
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core, lab
from qpv.__main__ import allocate, binned
from qpv.parallel import joined
from scripts.ledger import persistent_path, require_array_decoder


def basic(plan, src, home, ledger, arrays):
    core.validate(plan)
    kind = plan["evidence"]
    core.require(not arrays or kind == "timed-lab", "array decoding requires timed-lab")
    if arrays:
        require_array_decoder()
    home.mkdir(mode=0o700, parents=True)
    spec = home / "plan"
    spec.write_bytes(core.wire(plan))
    allocate(ledger, plan)

    def decode(stream):
        # Base decoders accumulate partial reads and treat record-aligned
        # early EOF as a negative result. A torn tag must still abort.
        if kind == "timed-lab":
            return lab.timed_frames(stream, plan, arrays)
        if kind in ("packed-replay", "laboratory"):
            return core.packed_frames(stream, plan)
        return binned(stream)

    source = os.dup(sys.stdin.fileno()) if str(src) == "-" else src
    buffering = -1 if kind == "binned-replay" else 0
    with open(source, "rb", buffering=buffering) as handle:
        return joined(spec, plan, handle, decode, home, arrays)


def run(spec, src, home, ledger, pin, *, table=None, arrays=False):
    db = persistent_path(ledger)
    with spec.open("rb") as f:
        blob = f.read(65537)
    core.require(core.digest(blob) == pin, "external plan digest")
    plan = core.parse(blob)
    version = plan["version"]
    core.require(
        (table is not None) == (version == "bell-stake/1"),
        "table is specific to bell-stake/1",
    )
    core.require(
        not arrays or version == "bell-xor/2", "arrays are for the base grammar"
    )
    if version == "bell-xor/2":
        return basic(plan, src, home, db, arrays)
    if version == "bell-stake/1":
        from scripts.stake_issue import run as issue_stake

        return issue_stake(spec, src, home, db, pin, table)
    if version == "bell-finish/1":
        from scripts.finish import run as issue
    elif version == "bell-ports/1":
        from scripts.ports import run as issue
    elif version == "bell-advance/1":
        from scripts.advance import run as issue
    elif version in ("bell-xy/1", "bell-xy/2", "bell-xy/3"):
        from scripts.setting import run as issue

        if plan["evidence"] != "packed-replay":
            require_array_decoder()
    else:
        raise ValueError("unrecognized plan version")
    return issue(spec, os.fspath(src), home, db, pin)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("plan", "input", "output"):
        cli.add_argument(key, type=Path)
    cli.add_argument(
        "--ledger", type=Path, required=True, help="persistent attempt file"
    )
    cli.add_argument(
        "--pin", required=True, help="registered SHA-256 of the canonical plan"
    )
    cli.add_argument(
        "--table", type=Path, help="compressed actions for a bell-stake/1 plan"
    )
    cli.add_argument(
        "--arrays", action="store_true", help="NumPy decoding for timed bell-xor/2"
    )
    a = cli.parse_args()
    run(a.plan, a.input, a.output, a.ledger, a.pin, table=a.table, arrays=a.arrays)
    v = core.parse((a.output / "certificate.json").read_bytes())
    print(
        "Checked",
        v["status"],
        v["consumed"],
        "observations. Trusted premises remain external.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        KeyError,
        TypeError,
        OSError,
        ValueError,
        RuntimeError,
        sqlite3.Error,
        EOFError,
    ) as e:
        raise SystemExit("Aborted. " + str(e)) from e
