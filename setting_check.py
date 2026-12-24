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
    c.ensure(p["evidence"] in ("timed-lab", "packed-replay"), "data type")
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


def verify(plan, trace, certificate, raw, pin, exact=False):
    p, encoded = c.single(plan)
    c.ensure(hashlib.sha256(encoded).hexdigest() == pin, "unregistered plan")
    at = parse(p)
    terms, slope = c.factors(FIXED, "range")
    high = c.ln_bounds(Fraction(2))[1]
    gate = 64 * high + 480 * slope
    payouts = [payoff(i) for i in range(1, 65)]
    c.ensure(payouts == sorted(payouts, reverse=True), "payout order")
    chain = hashlib.sha256(b"bell-xy/1\x00" + encoded)
    stride = 38 if p["evidence"] == "timed-lab" else 1
    index = score = 0
    early_value = None
    with open(trace, "rb") as records, open(raw, "rb", buffering=0) as source:
        while index < BOUND:
            draw = index == at - 3
            if draw:
                count = sum(score + prize >= gate for prize in payouts)
                size = 3
            else:
                limit = at - 3 if index < at - 3 else BOUND
                size = min(limit - index, 250_000)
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
                rank = 16 * (symbols[0] % 4) + 4 * (symbols[1] % 4) + symbols[2] % 4
                row.update(rank=rank, winning=count)
                gain = 0
                if count:
                    gain = payouts[count - 1] if rank < count else -3 * high
            else:
                gain = sum(terms[k] * v for k, v in enumerate(hist))
            row["add_ticks"] = gain
            data = records.readline(65537)
            c.ensure(c.canonical(row) == data, "incorrect observation or decision")
            chain.update(data)
            index += size
            score += gain
            if index == at:
                early_value = score
                if score >= gate:
                    break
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
    a = p.parse_args()
    r = verify(a.plan, a.trace, a.certificate, a.raw, a.pin, a.exact_size)
    c.ensure(not a.require_crossing or r["status"] == "CROSSING", "expected a crossing")
    print(
        "CHECKED",
        r["status"],
        r["consumed"],
        "slots. Registry completeness and physical premises unverified.",
    )


if __name__ == "__main__":
    main()
