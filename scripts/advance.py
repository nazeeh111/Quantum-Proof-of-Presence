"""Shift a registered Bell policy's decisions while keeping its original predictor."""

import argparse
import os
import sqlite3
import subprocess
import sys
from hashlib import sha256
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core, lab
from qpv.__main__ import allocate
from qpv.core import digest, dot, log_tick, parse, require, wire

VERSION = "bell-advance/1"
ASSIGNMENTS = tuple(
    tuple(4 * x + 8 * y + v[x] + 2 * v[2 + y] for x, y in product(range(2), repeat=2))
    for v in product(range(2), repeat=4)
)


def complete(values, mode):
    """Integer units of 1/(4*SCALE) before dividing by the maximal deterministic mean."""
    old, charged = core.table(values, mode)
    t = values[:]
    sums = [sum(t[i] for i in v) for v in ASSIGNMENTS]
    upper = max(sums)
    for i in range(16):
        rows = [k for k, v in enumerate(ASSIGNMENTS) if i in v]
        add = upper - max(sums[k] for k in rows)
        t[i] += add
        for k in rows:
            sums[k] += add
    covered = {i for k, v in enumerate(ASSIGNMENTS) if sums[k] == upper for i in v}
    require(len(covered) == 16 and max(sums) == upper, "coverage")

    common = mode in ("constant", "constant_ns")
    minima = [
        min(values[4 * r + a] + values[4 * r + a + 2] for a in range(2))
        for r in range(4)
    ]
    delta = [minima[r ^ 1] - minima[r] if common else 0 for r in range(4)]
    weights = []
    for j in range(32):
        row, a, b, c = j % 4, (j >> 2) & 1, (j >> 3) & 1, j >> 4
        base = 4 * row + a
        w = 2 * (t[base + 2 * b] + t[base + 2 * c])
        weights.append(w + (delta[row] if b != c else 0))
    require(min(weights) > 0, "nonpositive completion")
    ticks = [log_tick(w, upper) for w in weights]
    rate = core.ceiling((upper - min(sums)) * core.UNIT, upper)
    require(
        all(x >= y for x, y in zip(ticks, old, strict=True)) and 0 <= rate <= charged,
        "domination",
    )
    return (
        ticks,
        rate,
        {
            "completed": t,
            "upper": upper,
            "minimum": min(sums),
            "weights": weights,
            "shifts": delta,
        },
    )


def prepare(p):
    require(
        p["version"] == VERSION
        and p["evidence"]
        in ("packed-replay", "laboratory", "timed-lab", "timed-replay"),
        "raw plan required",
    )
    prior = dict(p, version="bell-xor/2")
    if p["evidence"] == "timed-replay":
        prior["evidence"] = "packed-replay"
    shadow = core.Stream(prior)
    menu = [complete(row, p["extension"])[:2] for row in p["candidates"]]
    return shadow, menu


def shift(size, excess, budget, old_rate, rate, max_tick):
    credit = excess + budget * (old_rate - rate)
    require(credit >= 0 and size > 0, "negative credit or empty packet")
    return size - 1 if max_tick <= 0 else min(size - 1, credit // max_tick)


def possible(shadow, seen, value, peak, largest):
    """Earliest baseline look not excluded by the maximal remaining increment."""
    missing = shadow.cut + shadow.budget * peak - value
    if missing > 0 and largest <= 0:
        return None
    need = seen + (core.ceiling(missing, largest) if missing > 0 else 0)
    if need > shadow.expected:
        return None
    if shadow.p["schedule"] == "endpoint":
        return shadow.expected
    b = shadow.p["block"]
    return min(shadow.expected, b * core.ceiling(need, b))


def receive(stream, n):
    data = bytearray()
    while len(data) < n:
        part = stream.read(n - len(data))
        require(part and len(part) <= n - len(data), "short or oversized acquisition")
        data.extend(part)
    return bytes(data)


def consume(p, source, trace, capture, ready=None):
    shadow, menu = prepare(p)
    largest = max(max(row) for row, _ in shadow.menu)
    chain = sha256(b"bell-advance/1\0" + wire(p))
    tagged = p["evidence"].startswith("timed-")
    width = lab.TAG.size if tagged else 1
    budget = shadow.budget
    total = shadow.expected
    peak = seen = score = frames = 0
    while seen < total:
        require(seen == shadow.n and not shadow.accepted, "baseline passed")
        j = shadow.next_choice()
        ref, old_rate = shadow.menu[j]
        bet, rate = menu[j]
        old_peak = max(shadow.slope, old_rate)
        peak = max(peak, rate)
        amount = min(total - seen, p["block"])
        d = shift(amount, score - shadow.score, budget, old_peak, peak, max(ref))
        pieces = (amount - d, d) if d else (amount,)
        old_score = shadow.score
        merged = [0] * 32
        checksum = sha256()
        for size in pieces:
            # Both widths and the choice are fixed before either pull.
            raw = receive(source, size * width)
            checksum.update(raw)
            symbols = lab.convert(raw, seen, p["geometry"]) if tagged else raw
            counts = core.histogram(symbols)
            payload = wire(
                {
                    "first": seen,
                    "choice": j,
                    "advance": d,
                    "counts": counts,
                    "raw_sha256": digest(raw),
                }
            )
            capture.write(raw)
            trace.write(payload)
            if ready is not None:
                capture.flush()
                trace.flush()
                ready.write(b"\x01")
                ready.flush()
            chain.update(payload)
            score += dot(counts, bet)
            old_score += dot(counts, ref)
            merged = [x + y for x, y in zip(merged, counts, strict=True)]
            frames += 1
            seen += size
            hit = score >= shadow.cut + budget * peak
            if hit or seen == total:
                return {
                    "plan": p,
                    "plan_sha256": digest(wire(p)),
                    "chain_sha256": chain.hexdigest(),
                    "frames": frames,
                    "consumed": seen,
                    "status": "CROSSING" if hit else "TIMEOUT",
                    "nominal_n": shadow.limit,
                    "max_total_standard_robustness": budget,
                    "max_slope_ticks": peak,
                    "debit_upper_ticks": peak * budget,
                    "log_lower_ticks": score,
                    "reference_log_ticks": old_score,
                    "reference_max_slope_ticks": old_peak,
                    "reference_not_before": possible(
                        shadow, seen, old_score, old_peak, largest
                    ),
                    "risk_denominator": p["slots"] * 2**64,
                    "unit": core.UNIT,
                    "threshold_upper_ticks": shadow.cut,
                    "enclosure": core.geometry(p, seen),
                }
        shadow.take(merged, checksum.hexdigest(), j)
        require(
            shadow.score == old_score
            and shadow.slope == old_peak
            and not shadow.accepted,
            "reference monitor",
        )
    raise ValueError("missing decision")


def run(plan, raw, output, ledger, pin):
    with Path(plan).open("rb") as f:
        p = parse(f.read(65537))
    require(digest(wire(p)) == pin, "unregistered plan")
    prepare(p)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (output / "plan").write_bytes(wire(p))
    allocate(ledger, p)
    pending = output / "candidate"
    cmd = [
        sys.executable,
        "-I",
        ROOT / "advance_check.py",
        output / "plan",
        output / "trace.jsonl",
        pending,
        "--raw",
        output / "prefix.slots",
        "--pin",
        pin,
        "--exact-size",
        "--follow",
    ]
    with (
        (output / "trace.jsonl").open("xb") as trace,
        (output / "prefix.slots").open("xb") as spool,
        subprocess.Popen(cmd, stdin=subprocess.PIPE) as child,
    ):
        fd = os.dup(sys.stdin.fileno()) if str(raw) == "-" else raw
        with open(fd, "rb", buffering=0) as src:
            cert = consume(p, src, trace, spool, child.stdin)
        with pending.open("xb") as f:
            f.write(wire(cert))
        child.stdin.close()
        require(child.wait() == 0, "independent rejection")
    require(pending.read_bytes() == wire(cert), "publication changed")
    os.link(pending, output / "certificate.json")
    pending.unlink()
    return cert


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("plan", type=Path)
    cli.add_argument("input", help="registered packed or tagged stream, or - for stdin")
    cli.add_argument("output", type=Path)
    cli.add_argument("--pin", required=True)
    cli.add_argument("--ledger", type=Path, required=True)
    args = cli.parse_args()
    result = run(args.plan, args.input, args.output, args.ledger, args.pin)
    print(
        "Published",
        result["status"],
        result["consumed"],
        "slots. Physical evidence and registration require external trust.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        ArithmeticError,
        TypeError,
        KeyError,
        RecursionError,
        sqlite3.Error,
    ) as error:
        sys.exit("ABORT " + str(error))
