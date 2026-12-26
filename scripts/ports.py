"""One-pass Bell scoring with separate, ordered return ports."""

import argparse
import hashlib
import math
import os
import sqlite3
import subprocess
import sys
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core, lab
from qpv.__main__ import allocate
from qpv.core import SCALE, UNIT, digest, dot, require, wire
from scripts.advance import receive

VERSION = "bell-ports/1"
EXTENSION = "ordered"
EVIDENCE = ("packed-replay", "timed-replay", "laboratory", "timed-lab")


def table(row):
    """Walsh coefficients, scaled by 8 in raw table units."""
    require(core.ints(row, 32, 1, 10**13), "ordered score range")
    w = [[0] * 4 for _ in range(8)]
    for j, value in enumerate(row):
        x, y, a, b, c = ((j >> k) & 1 for k in range(5))
        d, e = (c, b) if y else (b, c)
        bits = a + 2 * d + 4 * e
        for r, col in enumerate(w):
            col[x + 2 * y] += value * (-1) ** ((r & bits).bit_count())
    require(not any(w[7]), "three-way interaction")
    require(all(w[1][x] + w[1][2 + x] == 0 for x in (0, 1)), "A terms")
    require(
        all(w[k][y] + w[k][y + 1] == 0 for k in (2, 4, 6) for y in (0, 2)), "pair terms"
    )
    for r in (3, 5):
        require(
            len({abs(z) for z in w[r]}) == 1 and math.prod(w[r]) <= 0, "CHSH direction"
        )
    require(
        all(w[3][y] * w[5][y] == w[3][y + 1] * w[5][y + 1] for y in (0, 2)),
        "incompatible orientations",
    )
    total = abs(w[3][0]) + abs(w[5][0])
    normalizer = sum(w[0]) + 2 * total
    require(
        4 * total <= normalizer
        and all(normalizer <= 64 * v <= 3 * normalizer for v in row),
        "mean or normalized factor range",
    )
    return [core.log_tick(32 * v, normalizer) for v in row], core.ceiling(
        UNIT * 4 * total, normalizer
    )


def validate(p):
    require(
        p["version"] == VERSION
        and p["extension"] == EXTENSION
        and p["evidence"] in EVIDENCE,
        "ordered raw plan",
    )
    menu = p["candidates"]
    require(type(menu) is list and 1 <= len(menu) <= 12, "candidate list")
    # Reuse the original geometry, registration, policy and raw-input schema.
    # A neutral score validates the shared fields only. No neutral scores
    # enter selection, the ledger or the returned certificate.
    common = dict(
        p,
        version="bell-xor/2",
        extension="range",
        evidence="packed-replay" if p["evidence"] == "timed-replay" else p["evidence"],
        candidates=[[SCALE] * 16 for _ in menu],
    )
    n, _ = core.validate(common)
    return n, [table(values) for values in menu]


def win(stake, swap=False):
    """Stake is an even integer in units of 10^-10."""
    require(type(stake) is int and stake % 2 == 0 and 0 <= stake <= SCALE // 3, "stake")
    out = [None] * 32
    for x, y, a, b, c in product((0, 1), repeat=5):
        d = (b, c)[y ^ int(swap)]
        out[x + 2 * y + 4 * a + 8 * b + 16 * c] = (
            SCALE + stake * (1 if a ^ d == x * y else -3) // 2
        )
    return out


def consume(p, source, spool, trace, ready=None):
    n, menu = validate(p)
    budget = 480 if p["arm"] == "bounded" else 0
    cut = (63 + p["slots"].bit_length()) * core.log_tick(2, 1, True)
    raw_hash = hashlib.sha256()
    choices = hashlib.sha256()
    history = p["prior"][:]
    seen = blocks = score = price = 0
    hit = False
    tagged = p["evidence"].startswith("timed-")
    while seen < p["expected_slots"] and not hit:
        total = sum(history)
        pick = max(
            range(len(menu)),
            key=lambda i: (
                n * dot(history, menu[i][0]) - budget * max(price, menu[i][1]) * total
            ),
        )
        logs, rate = menu[pick]
        size = min(p["block"], p["expected_slots"] - seen)
        data = receive(source, size * (lab.TAG.size if tagged else 1))
        packed = lab.convert(data, seen, p["geometry"]) if tagged else data
        counts = core.histogram(packed)
        choice = bytes([pick])
        raw_hash.update(data)
        choices.update(choice)
        spool.write(data)
        trace.write(choice)
        if ready is not None:
            spool.flush()
            trace.flush()
            ready.write(b"\1")
            ready.flush()
        history = [a + b for a, b in zip(history, counts, strict=True)]
        score += dot(logs, counts)
        price = max(price, rate)
        seen += size
        blocks += 1
        hit = (
            p["schedule"] != "endpoint" or seen == p["expected_slots"]
        ) and score >= cut + budget * price
    return {
        "plan": p,
        "plan_sha256": digest(wire(p)),
        "prefix_sha256": raw_hash.hexdigest(),
        "choices_sha256": choices.hexdigest(),
        "binding_sha256": digest(
            b"bell-ports/1\0" + wire(p) + raw_hash.digest() + choices.digest()
        ),
        "status": "CROSSING" if hit else "TIMEOUT",
        "consumed": seen,
        "frames": blocks,
        "nominal_n": n,
        "max_total_standard_robustness": budget,
        "risk_denominator": (1 << 64) * p["slots"],
        "unit": UNIT,
        "threshold_upper_ticks": cut,
        "max_slope_ticks": price,
        "log_lower_ticks": score,
        "debit_upper_ticks": price * budget,
        "enclosure": core.geometry(p, seen),
    }


def run(plan, raw, output, ledger, pin):
    with plan.open("rb") as f:
        blob = f.read(65537)
    p = core.parse(blob)
    require(digest(blob) == pin and blob == wire(p), "plan pin")
    validate(p)
    output.mkdir(mode=0o700, parents=True)
    (output / "plan").write_bytes(blob)
    allocate(ledger, p)
    pending = output / "candidate"
    prefix = output / "prefix.bin"
    trace = output / "choices.bin"
    cmd = [
        sys.executable,
        "-I",
        ROOT / "port_check.py",
        output / "plan",
        trace,
        pending,
        "--raw",
        prefix,
        "--pin",
        pin,
        "--follow",
    ]
    with (
        prefix.open("xb") as spool,
        trace.open("xb") as log,
        subprocess.Popen(cmd, stdin=subprocess.PIPE) as child,
    ):
        try:
            fd = os.dup(sys.stdin.fileno()) if str(raw) == "-" else raw
            with open(fd, "rb", buffering=0) as src:
                cert = consume(p, src, spool, log, child.stdin)
            with pending.open("xb") as file:
                file.write(wire(cert))
            child.stdin.close()
            require(child.wait() == 0, "independent check")
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait()
    require(pending.read_bytes() == wire(cert), "pending certificate changed")
    os.link(pending, output / "certificate.json")
    pending.unlink()
    return cert


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("plan", type=Path)
    cli.add_argument("raw", help="packed or tagged input, - for stdin")
    cli.add_argument("output", type=Path)
    cli.add_argument("--ledger", type=Path, required=True)
    cli.add_argument("--pin", required=True)
    a = cli.parse_args()
    v = run(a.plan, a.raw, a.output, a.ledger, a.pin)
    print(
        "Published",
        v["status"],
        v["consumed"],
        "slots. Physical premises and registration require external trust.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        ArithmeticError,
        RecursionError,
        sqlite3.Error,
    ) as exc:
        sys.exit("ABORT " + str(exc))
