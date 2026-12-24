"""One registered look with a bet on three fresh setting pairs, then continuation.

The fixed design uses the ordinary verifier's score, geometry, tagger and
attempt register. A dedicated verifier checks both the digits and the loss.
"""

import argparse
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from . import core, lab
from .__main__ import allocate
from .core import digest, log_tick, parse, require, wire

ROOT = Path(__file__).resolve().parents[1]
EARLY = 35_859_714
SLOTS = 60_000_000
BATCH = 250_000
BASE = "ee70ea48ef7d15f91ac4c057ab0156bf0fd6c9d1e59196cab282bf4195f57321"


def template(job, source, look=EARLY):
    """Example survey only. An operator must register the actual validated geometry."""
    p = parse((ROOT / "math/deadline-1s.plan").read_bytes())
    p.update(
        version="bell-xy/1",
        schedule="three-pairs",
        early_slots=look,
        job=job,
        source=source,
        evidence="packed-replay",
    )
    rules(p)
    return p


def rules(p):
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
        and p["version"] == "bell-xy/1"
        and p["schedule"] == "three-pairs"
        and p["evidence"] in ("packed-replay", "timed-lab")
        and type(p["early_slots"]) is int
        and 4 <= p["early_slots"] < SLOTS,
        "unsupported setting plan",
    )
    ordinary = dict(p, version="bell-xor/2", schedule="endpoint")
    del ordinary["early_slots"]
    _, [(terms, slope)] = core.validate(ordinary)
    return terms, slope, 64 * log_tick(2, 1, True) + 480 * slope


def winning_ticks(j):
    """Lower log ticks of (j+448)/(8j) with directed range reduction."""
    require(type(j) is int and 1 <= j <= 64, "winning count")
    num, den = j + 448, 8 * j
    gain = 0
    while num > 2 * den:
        gain += log_tick(2, 1)
        den *= 2
    return gain + log_tick(num, den)


def select(score, gate):
    return next((j for j in range(64, 0, -1) if score + winning_ticks(j) >= gate), 0)


def read_exact(stream, length):
    data = bytearray()
    while len(data) < length:
        part = stream.read(length - len(data))
        require(
            part and len(part) <= length - len(data), "missing or extra requested bytes"
        )
        data.extend(part)
    return bytes(data)


def consume(plan, source, transcript, spool):
    terms, slope, gate = rules(plan)
    tag = plan["evidence"] == "timed-lab"
    chain = sha256(b"bell-xy/1\x00" + wire(plan))
    seen = score = 0
    early = plan["early_slots"]

    def packet(size, j=None):
        nonlocal seen, score
        raw = read_exact(source, size * (lab.TAG.size if tag else 1))
        packed = lab.convert(raw, seen, plan["geometry"]) if tag else raw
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
                else winning_ticks(j)
                if rank < j
                else -3 * log_tick(2, 1, True)
            )
            row.update(winning=j, rank=rank)
        score += add
        row["add_ticks"] = add
        payload = wire(row)
        transcript.write(payload)
        chain.update(payload)
        spool.write(raw)
        seen += size

    while seen < early - 3:
        packet(min(BATCH, early - 3 - seen))
    # This scalar is fixed before the first byte of the reserved slots is read.
    winners = select(score, gate)
    packet(3, winners)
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
    source_fd = os.dup(sys.stdin.fileno()) if raw == "-" else raw
    with (
        open(source_fd, "rb", buffering=0) as source,
        (out / "trace.jsonl").open("xb") as trace,
        (out / "prefix.slots").open("xb") as capture,
    ):
        cert = consume(p, source, trace, capture)
    pending = out / "candidate"
    with pending.open("xb") as f:
        f.write(wire(cert))
    subprocess.run(
        [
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
        ],
        check=True,
    )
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
