#!/usr/bin/env python3
"""Packed Bell-XOR/2 input with a single histogram pass and concurrent checking.

The plan, evidence, ledger, byte layout, output and checker are unchanged.
No raw timing tag or binned input can enter this particular adapter.
"""

import argparse
import sqlite3
import sys
from pathlib import Path

from qpv.__main__ import allocate
from qpv.core import digest, parse, require, validate
from qpv.parallel import joined


def histogram(data):
    import numpy as np

    # Count all raw bytes first. Any set padding bit increases the array length.
    freq = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=64)
    require(freq.size == 64, "invalid packed slot")
    out = [0] * 32
    for b, n in enumerate(freq.tolist()):
        x = b & 1
        y = ((b >> 1) ^ (b >> 2)) & 1
        out[x + 2 * y + 4 * (b >> 3)] += n
    return out


def frames(src, plan):
    remaining = plan["expected_slots"]
    while remaining:
        size = min(remaining, plan["block"])
        data = bytearray()
        while len(data) < size:
            chunk = src.read(size - len(data))
            if not chunk:
                break
            require(len(data) + len(chunk) <= size, "source overrun")
            data.extend(chunk)
        if not data:
            break
        yield histogram(data), digest(data)
        remaining -= len(data)
        if len(data) < size:
            break


def run(path, pin, source, out, ledger=None):
    with path.open("rb") as spec:
        raw = spec.read(65537)
    require(digest(raw) == pin, "unregistered plan")
    p = parse(raw)
    validate(p)
    require(p["evidence"] in ("packed-replay", "laboratory"), "packed input required")
    require(p["evidence"] != "laboratory" or ledger, "missing registry")
    out.mkdir(parents=True, exist_ok=False)
    if ledger:
        allocate(ledger, p)
    if source == "-":
        return joined(path, p, sys.stdin.buffer, lambda f: frames(f, p), out)
    with open(source, "rb") as stream:
        return joined(path, p, stream, lambda f: frames(f, p), out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path)
    ap.add_argument("input", help="one byte per slot, or - for stdin")
    ap.add_argument("output", type=Path)
    ap.add_argument("--pin", required=True, help="SHA-256 obtained at registration")
    ap.add_argument("--ledger", type=Path)
    args = ap.parse_args()
    c = run(args.plan, args.pin, args.input, args.output, args.ledger)
    print("CHECKED", c["plan"]["evidence"], c["status"], c["consumed"], "slots")
    print("External registration, authenticity and physical premises require trust.")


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
        ImportError,
    ) as exc:
        sys.exit("ABORT " + str(exc))
