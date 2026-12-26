"""Verify a reserved-setting decision from a raw transcript and external pin.

Stand-alone with check.py. No producer imports. Timed input additionally
uses NumPy for the independent integer tag decoder.
"""

import argparse
import hashlib
import os
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as c

# Indexed by the original six-bit byte. A set upper bit is invalid.
MAP = (
    bytes((x % 2) + 2 * ((x // 2) % 2 ^ (x // 4) % 2) + 4 * (x // 8) for x in range(64))
    + b"\xff" * 192
)
BOUND = 60_000_000
FIXED = [
    10000085060,
    9234995151,
    9218296831,
    10574718809,
    10000065070,
    9833925472,
    8660341412,
    10615713702,
    10000052410,
    8643630432,
    9799983668,
    10565073577,
    9999797459,
    10165937057,
    10199866201,
    8244493912,
]


def parse(p):
    for key in ("job", "source"):
        c.ensure(
            type(p[key]) is str and re.fullmatch("[A-Za-z0-9_.:-]{1,128}", p[key]), key
        )
    c.ensure(
        p["evidence"] in ("timed-lab", "packed-replay")
        or (
            p["version"] in ("bell-xy/2", "bell-xy/3")
            and p["evidence"] == "timed-replay"
        ),
        "data type",
    )
    early = c.vector([p["early_slots"]], 1, 4, BOUND - 1)[0]
    c.enclosure(p["geometry"], BOUND)
    standard = {
        "version": "bell-xy/1",
        "schedule": "three-pairs",
        "block": 250_000,
        "prior": [0] * 32,
        "attempt": 1,
        "slots": 1,
        "arm": "bounded",
        "expected_slots": BOUND,
        "candidates": [FIXED],
        "extension": "range",
        "assumptions": c.TRUST,
        "source_sha256": "e86a74b9e6b77177952fd399216ef3d5907214b568acc12c372ccdd8143aba08",
        "claim": "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions",
        **{k: p[k] for k in ("job", "source", "early_slots", "evidence", "geometry")},
    }
    if p["version"] == "bell-xy/3":
        c.ensure(
            type(p["grid_slots"]) is int
            and p["grid_slots"] in (12_500, 25_000)
            and early == 35_750_000,
            "late schedule",
        )
        standard.update(
            version="bell-xy/3",
            schedule="late-grid",
            first_grid_slot=34_249_990,
            grid_slots=p["grid_slots"],
            pairs=10,
            reserve_bits=22,
        )
    elif p["version"] == "bell-xy/2":
        pair_count, loss = p["pairs"], p["reserve_bits"]
        c.ensure(
            type(pair_count) is int
            and type(loss) is int
            and (pair_count, loss) in ((10, 3), (10, 22), (11, 22))
            and early > pair_count,
            "rank design",
        )
        standard.update(
            version="bell-xy/2",
            schedule="reserved-pairs",
            pairs=pair_count,
            reserve_bits=loss,
        )
    c.ensure(c.canonical(standard) == c.canonical(p), "different protocol")
    return early


def payoff(count):
    """Independent range reduction and rational log enclosure."""
    low = c.ln_bounds(Fraction(2))[0]
    price = Fraction(1, 8) + Fraction(56, count)
    exponent = 0
    while price > 2:
        price /= 2
        exponent += 1
    return exponent * low + c.ln_bounds(price)[0]


def large_prize(j, total, loss):
    """Sum exact rational powers directly. Reduce at powers of two."""
    c.ensure(1 <= j <= total, "winning set size")
    floor = Fraction(1, 2**loss)
    price = floor + (1 - floor) * Fraction(total, j)
    k = price.numerator.bit_length() - price.denominator.bit_length()
    if k and 2**k >= price:
        k -= 1
    reduced = price / 2**k
    c.ensure(1 <= reduced <= 2, "price range")
    u = (reduced - 1) / (reduced + 1)
    partial = sum(2 * u**i / i for i in range(1, 40, 2))
    return k * c.ln_bounds(Fraction(2))[0] + (
        partial.numerator * c.UNIT // partial.denominator
    )


def cutoff(score, gate, total, loss):
    """Build the count one bit at a time, then verify both boundary prices."""
    j = 0
    for shift in reversed(range(total.bit_length())):
        candidate = j + (1 << shift)
        if candidate <= total and score + large_prize(candidate, total, loss) >= gate:
            j = candidate
    gain = large_prize(j, total, loss) if j else 0
    c.ensure(not j or score + gain >= gate, "unaffordable rank")
    c.ensure(
        j == total or score + large_prize(j + 1, total, loss) < gate, "missed rank"
    )
    return j, gain


def verify(plan, trace, certificate, raw, pin, exact=False, ready=None):
    c.ensure(ready is None or exact, "following requires an exact prefix")
    p, encoded = c.single(plan)
    c.ensure(hashlib.sha256(encoded).hexdigest() == pin, "unregistered plan")
    at = parse(p)
    terms, slope = c.factors(FIXED, "range")
    high = c.ln_bounds(Fraction(2))[1]
    gate = 64 * high + 480 * slope
    pairs, loss = 3, 3
    if p["version"] == "bell-xy/1":
        payouts = [payoff(i) for i in range(1, 65)]
        c.ensure(payouts == sorted(payouts, reverse=True), "payout order")
    else:
        pairs, loss = p["pairs"], p["reserve_bits"]
    chain = hashlib.sha256(p["version"].encode("ascii") + b"\x00" + encoded)
    stride = 1 if p["evidence"] == "packed-replay" else 38
    index = score = 0
    early_value = None
    ordinary = ()
    if p["version"] == "bell-xy/3":
        ordinary = range(34_249_990, 35_749_990 + 1, p["grid_slots"])
    with open(trace, "rb") as records, open(raw, "rb", buffering=0) as source:
        while index < BOUND:
            draw = index == at - pairs
            if draw:
                if pairs == 3:
                    count = sum(score + prize >= gate for prize in payouts)
                    prize = payouts[count - 1] if count else 0
                else:
                    count, prize = cutoff(score, gate, 1 << (2 * pairs), loss)
                size = pairs
            elif ordinary and index < ordinary[0]:
                size = min(250_000, ordinary[0] - index)
            elif index in ordinary:
                size = ordinary.step
            else:
                limit = at - pairs if index < at - pairs else BOUND
                size = min(limit - index, 250_000)
            if ready is not None:
                c.ensure(ready.read(1) == b"\x01", "missing or invalid frame signal")
            block = source.read(size * stride)
            c.ensure(len(block) == size * stride, "short raw prefix")
            if stride == 1:
                symbols = block.translate(MAP)
                c.ensure(255 not in symbols, "invalid packed byte")
            else:
                symbols = c.array_symbols(block, index, p["geometry"]["gates_ps"])
            hist = [symbols.count(k) for k in range(32)]
            row = {
                "first": index,
                "raw_sha256": hashlib.sha256(block).hexdigest(),
                "counts": hist,
            }
            if draw:
                rank = sum(
                    (digit % 4) << (2 * j) for j, digit in enumerate(reversed(symbols))
                )
                row.update(rank=rank, winning=count)
                gain = 0
                if count:
                    gain = prize if rank < count else -loss * high
            else:
                gain = sum(terms[k] * v for k, v in enumerate(hist))
            row["add_ticks"] = gain
            data = records.readline(65537)
            c.ensure(c.canonical(row) == data, "incorrect observation or decision")
            chain.update(data)
            index += size
            score += gain
            if index == at or index in ordinary:
                early_value = score
                if score >= gate:
                    break
        if ready is not None:
            c.ensure(ready.read(1) == b"", "signal beyond decision")
        c.ensure(records.read(1) == b"", "trace beyond decision")
        if exact:
            c.ensure(
                os.fstat(source.fileno()).st_size == stride * index, "extra raw input"
            )
    expected = {
        "plan": p,
        "plan_sha256": pin,
        "chain_sha256": chain.hexdigest(),
        "consumed": index,
        "gate_ticks": gate,
        "status": "CROSSING" if score >= gate else "TIMEOUT",
        "coefficient_ticks": slope,
        "log_lower_ticks": score,
        "early_score_ticks": early_value,
        "debit_ticks": slope * 480,
        "risk_denominator": 1 << 64,
        "max_total_standard_robustness": 480,
        "unit": c.UNIT,
        "enclosure": c.enclosure(p["geometry"], index),
    }
    c.ensure(c.single(certificate)[1] == c.canonical(expected), "incorrect certificate")
    return expected


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("plan", "trace", "certificate"):
        p.add_argument(name, type=Path)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--pin", required=True)
    p.add_argument(
        "--exact-size",
        action="store_true",
        help="require a spool ending at the decision",
    )
    p.add_argument("--require-crossing", action="store_true")
    p.add_argument(
        "--follow",
        action="store_true",
        help="wait for byte 01 on stdin after each committed frame, then EOF at closure. Requires --exact-size",
    )
    a = p.parse_args()
    if a.follow and not a.exact_size:
        p.error("--follow requires --exact-size")
    r = verify(
        a.plan,
        a.trace,
        a.certificate,
        a.raw,
        a.pin,
        a.exact_size,
        sys.stdin.buffer if a.follow else None,
    )
    c.ensure(not a.require_crossing or r["status"] == "CROSSING", "expected a crossing")
    print(
        "CHECKED",
        r["status"],
        r["consumed"],
        "slots. Registry completeness and physical premises unverified.",
    )


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError) as error:
        raise SystemExit(f"Setting check rejected the input. {error}") from None
