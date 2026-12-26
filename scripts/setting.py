"""Registered Bell looks with a bet on fresh setting pairs and continuation.

The fixed design uses the ordinary verifier's score, geometry, tagger and
attempt register. A dedicated verifier checks both the digits and the loss.
"""

import argparse
import os
import subprocess
import sys
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core, lab
from qpv.__main__ import allocate
from qpv.core import digest, log_tick, parse, require, wire

EARLY = 35_859_714
DEADLINES = {
    (3, 3): EARLY,
    (10, 3): 35_845_897,
    (10, 22): 35_818_981,
    (11, 22): 35_818_981,
}
SLOTS = 60_000_000
BATCH = 250_000
BASE = "ee70ea48ef7d15f91ac4c057ab0156bf0fd6c9d1e59196cab282bf4195f57321"


def template(job, source, look=None, *, pairs=3, reserve_bits=3, late_ms=None):
    """Example survey only. An operator must register the actual validated geometry."""
    require((pairs, reserve_bits) in DEADLINES, "unknown rank design")
    p = parse((ROOT / "math/deadline-1s.plan").read_bytes())
    p.update(
        version="bell-xy/1",
        schedule="three-pairs",
        early_slots=DEADLINES[pairs, reserve_bits] if look is None else look,
        job=job,
        source=source,
        evidence="packed-replay",
    )
    if pairs != 3:
        p.update(
            version="bell-xy/2",
            schedule="reserved-pairs",
            pairs=pairs,
            reserve_bits=reserve_bits,
        )
    if late_ms is not None:
        require(
            (pairs, reserve_bits) == (10, 22)
            and look is None
            and type(late_ms) is int
            and late_ms in (50, 100),
            "late look calendar",
        )
        p.update(
            version="bell-xy/3",
            schedule="late-grid",
            early_slots=143 * BATCH,
            first_grid_slot=137 * BATCH - pairs,
            grid_slots=late_ms * 250,
        )
    rules(p)
    return p


def rules(p):
    grid = p["version"] == "bell-xy/3"
    if grid:
        require(
            p["schedule"] == "late-grid"
            and p["early_slots"] == 143 * BATCH
            and p["pairs"] == 10
            and p["reserve_bits"] == 22
            and type(p["first_grid_slot"]) is int
            and p["first_grid_slot"] == 137 * BATCH - 10
            and type(p["grid_slots"]) is int
            and p["grid_slots"] in (12_500, 25_000),
            "unsupported look grid",
        )
        p = {k: v for k, v in p.items() if k not in ("first_grid_slot", "grid_slots")}
    modern = grid or p["version"] == "bell-xy/2"
    if modern:
        pairs, bits = p["pairs"], p["reserve_bits"]
        require(
            type(pairs) is int
            and type(bits) is int
            and pairs != 3
            and (pairs, bits) in DEADLINES
            and (grid or p["schedule"] == "reserved-pairs"),
            "unsupported rank design",
        )
        p = {k: v for k, v in p.items() if k not in ("pairs", "reserve_bits")}
    else:
        pairs = 3
        require(
            p["version"] == "bell-xy/1" and p["schedule"] == "three-pairs",
            "unsupported setting version",
        )
    base = {
        k: v
        for k, v in p.items()
        if k
        not in (
            "version",
            "job",
            "source",
            "geometry",
            "schedule",
            "early_slots",
            "evidence",
        )
    }
    require(
        digest(wire(base)) == BASE
        and (
            p["evidence"] in ("packed-replay", "timed-lab")
            or (modern and p["evidence"] == "timed-replay")
        )
        and type(p["early_slots"]) is int
        and pairs < p["early_slots"] < SLOTS,
        "unsupported setting plan",
    )
    ordinary = dict(p, version="bell-xor/2", schedule="endpoint")
    del ordinary["early_slots"]
    if ordinary["evidence"] == "timed-replay":
        # Reuse only the ordinary score and geometry validation. The actual
        # plan and both commitments retain the synthetic timing label.
        ordinary["evidence"] = "simulation"
    _, [(terms, slope)] = core.validate(ordinary)
    return terms, slope, 64 * log_tick(2, 1, True) + 480 * slope


def lower_series(num, den):
    """The positive 20-term polynomial is monotone on [1,2]."""
    require(0 < den <= num <= 2 * den, "unreduced price")
    u = Fraction(num - den, num + den)
    t = 0
    for exponent in range(39, 0, -2):
        t = Fraction(2, exponent) + t * u * u
    return int(core.UNIT * u * t)


def winning_ticks(j, pairs=3, reserve_bits=3):
    """Lower log ticks of rho+(1-rho) M/j with directed range reduction."""
    total = 4**pairs
    require(type(j) is int and 1 <= j <= total, "winning count")
    q = 1 << reserve_bits
    num, den = j + (q - 1) * total, q * j
    gain = 0
    while num > 2 * den:
        gain += log_tick(2, 1)
        den *= 2
    return gain + (log_tick(num, den) if pairs == 3 else lower_series(num, den))


def select(score, gate, pairs=3, reserve_bits=3):
    left, right = 0, 4**pairs + 1
    while right - left > 1:
        j = (left + right) // 2
        if score + winning_ticks(j, pairs, reserve_bits) >= gate:
            left = j
        else:
            right = j
    return left


def read_exact(stream, length):
    data = bytearray()
    while len(data) < length:
        part = stream.read(length - len(data))
        require(
            part and len(part) <= length - len(data), "missing or extra requested bytes"
        )
        data.extend(part)
    return bytes(data)


def consume(plan, source, transcript, spool, ready=None):
    terms, slope, gate = rules(plan)
    tag = plan["evidence"] in ("timed-lab", "timed-replay")
    decode = lab.convert if plan["version"] == "bell-xy/1" else lab.fast_convert
    chain = sha256(plan["version"].encode("ascii") + b"\x00" + wire(plan))
    seen = score = 0
    early = plan["early_slots"]
    pairs, bits = (plan.get("pairs", 3), plan.get("reserve_bits", 3))

    def packet(size, j=None):
        nonlocal seen, score
        raw = read_exact(source, size * (lab.TAG.size if tag else 1))
        packed = decode(raw, seen, plan["geometry"]) if tag else raw
        counts = core.histogram(packed)
        row = {"first": seen, "counts": counts, "raw_sha256": digest(raw)}
        if j is None:
            add = core.dot(terms, counts)
        else:
            rank = 0
            for value in packed:
                rank = 4 * rank + (core.INDEX[value] & 3)
            add = (
                0
                if j == 0
                else winning_ticks(j, pairs, bits)
                if rank < j
                else -bits * log_tick(2, 1, True)
            )
            row.update(winning=j, rank=rank)
        score += add
        row["add_ticks"] = add
        payload = wire(row)
        spool.write(raw)
        transcript.write(payload)
        if ready is not None:
            spool.flush()
            transcript.flush()
            ready.write(b"\x01")
            ready.flush()
        chain.update(payload)
        seen += size

    start = plan.get("first_grid_slot", early - pairs)
    while seen < start:
        packet(min(BATCH, start - seen))
    if plan["version"] == "bell-xy/3":
        while seen < early - pairs and score < gate:
            packet(plan["grid_slots"])
    if plan["version"] != "bell-xy/3" or score < gate:
        # Commit the cutoff before reading any digit. Earlier grid crossings
        # have already stopped, even when the very last ordinary look won.
        winners = select(score, gate, pairs, bits)
        packet(pairs, winners)
    first = score
    if first < gate:
        while seen < SLOTS:
            packet(min(BATCH, SLOTS - seen))
    return {
        "plan": plan,
        "plan_sha256": digest(wire(plan)),
        "chain_sha256": chain.hexdigest(),
        "status": "CROSSING" if score >= gate else "TIMEOUT",
        "consumed": seen,
        "risk_denominator": 2**64,
        "max_total_standard_robustness": 480,
        "coefficient_ticks": slope,
        "debit_ticks": 480 * slope,
        "gate_ticks": gate,
        "early_score_ticks": first,
        "log_lower_ticks": score,
        "unit": core.UNIT,
        "enclosure": core.geometry(plan, seen),
    }


def run(planfile, raw, out, ledger, pin):
    with planfile.open("rb") as f:
        p = parse(f.read(65537))
    require(digest(wire(p)) == pin, "unregistered plan")
    rules(p)
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    (out / "plan").write_bytes(wire(p))
    allocate(ledger, p)
    pending = out / "candidate"
    command = [
        sys.executable,
        "-I",
        ROOT / "setting_check.py",
        out / "plan",
        out / "trace.jsonl",
        pending,
        "--raw",
        out / "prefix.slots",
        "--pin",
        pin,
        "--exact-size",
        "--follow",
    ]
    # The pipe signals publication only. The independent reader takes every
    # data byte from the two append-only files. It must also see final EOF.
    with (
        (out / "trace.jsonl").open("xb") as trace,
        (out / "prefix.slots").open("xb") as capture,
        subprocess.Popen(command, stdin=subprocess.PIPE) as child,
    ):
        source_fd = os.dup(sys.stdin.fileno()) if raw == "-" else raw
        with open(source_fd, "rb", buffering=0) as source:
            cert = consume(p, source, trace, capture, child.stdin)
        with pending.open("xb") as f:
            f.write(wire(cert))
        child.stdin.close()
        require(child.wait() == 0, "independent rejection")
    require(pending.read_bytes() == wire(cert), "candidate changed")
    os.link(pending, out / "certificate.json")
    pending.unlink()
    return cert


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("plan", type=Path)
    p.add_argument(
        "raw", help="packed input or timed records as registered, or - for stdin"
    )
    p.add_argument("output", type=Path)
    p.add_argument(
        "--ledger", required=True, type=Path, help="persistent attempt register"
    )
    p.add_argument(
        "--pin", required=True, help="independently registered SHA-256 of the plan"
    )
    a = p.parse_args()
    result = run(a.plan, a.raw, a.output, a.ledger, a.pin)
    print(
        result["status"],
        result["consumed"],
        "slots. External physical premises unverified.",
    )


if __name__ == "__main__":
    main()
