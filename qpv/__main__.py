"""Consume the first crossing or available prefix without fetching another frame."""

import argparse
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys

from .core import packed_frames, parse, verify, require, validate, wire


def allocate(db, p):
    # Local guard only. Trusted storage must prevent rollback or a second registry.
    con = sqlite3.connect(db, isolation_level=None)
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute(
            "CREATE TABLE IF NOT EXISTS spent(job TEXT, i INT, k INT, plan TEXT, "
            "PRIMARY KEY(job,i))"
        )
        rows = con.execute(
            "SELECT k,i FROM spent WHERE job=? ORDER BY i", (p["job"],)
        ).fetchall()
        require(
            rows == [(p["slots"], j) for j in range(1, p["attempt"])],
            "attempt reuse, gap or resize",
        )
        con.execute(
            "INSERT INTO spent VALUES(?,?,?,?)",
            (p["job"], p["attempt"], p["slots"], sha256(wire(p)).hexdigest()),
        )
        con.commit()
    finally:
        con.close()


def binned(src):
    while line := src.readline(65537):
        yield parse(line), None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument(
        "input", help="packed bytes or one canonical histogram per line, - for stdin"
    )
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--ledger",
        type=Path,
        help="persistent SQLite attempt registry, required in lab mode",
    )
    args = parser.parse_args()
    with args.plan.open("rb") as f:
        p = parse(f.read(65537))
    validate(p)
    packed = p["evidence"] in ("packed-replay", "laboratory")
    require(p["evidence"] != "laboratory" or args.ledger, "missing attempt registry")
    args.out.mkdir(parents=True, exist_ok=False)
    if args.ledger:
        allocate(args.ledger, p)
    with sys.stdin.buffer if args.input == "-" else open(args.input, "rb") as f:
        with (args.out / "trace.jsonl").open("xb") as sink:
            cert = verify(p, packed_frames(f, p) if packed else binned(f), sink)
    (args.out / "certificate.json").write_bytes(wire(cert))
    print(
        p["evidence"], cert["status"], cert["consumed"], "slots", cert["chain_sha256"]
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        sqlite3.Error,
        RecursionError,
    ) as e:
        sys.exit("ABORT " + str(e))
