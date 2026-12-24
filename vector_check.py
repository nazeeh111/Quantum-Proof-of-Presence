#!/usr/bin/env python3
"""Independent vector-task checker. Copy only this file and check.py.

The mathematical test depends on trusted registration, source, physical
timing, isolation, the resource hypothesis and complete attempt accounting.
"""

import argparse
import hashlib
import math
import re
import sys
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import TRUST, canonical, enclosure, ensure, single

S = 10**15
H = 1 << 148
ORDERS = (12, 25, 53, 119, 332, 346, 754)
COMPACT = (
    1522,
    1748,
    2009,
    2309,
    2654,
    3052,
    3510,
    4039,
    4650,
    5355,
    6171,
    7117,
    8213,
    9486,
    10969,
    12698,
    14721,
    17095,
    19891,
    23198,
    27130,
    31835,
    37505,
    44403,
    52887,
    63473,
    76919,
    94407,
    117893,
    150926,
    200903,
    286332,
    460585,
    987130,
)
R = Q(323, 419)
ADDITIONAL = [
    "one-fresh-challenge-and-a-common-causal-cut-per-whole-vector",
    "keep-every-coordinate-and-task-isolated-through-the-last-bit",
    "each-port-uses-its-own-predeclared-zero-fill-and-last-bit-gate",
    "no-per-coordinate-or-prefix-reduction-of-resource-allowance",
    "task-average-uses-identical-scores-and-equal-weights-before-log",
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@lru_cache(12288)
def positive(x):
    """log x = sum (1 - 1/x)^k/k. Positive terms for x in [1,2]."""
    ensure(1 <= x <= 2, "range reduction")
    a, b = x.numerator - x.denominator, x.numerator
    floor_power = H
    lo = 0
    for k in range(1, 109):
        floor_power = (a * floor_power) // b
        lo += floor_power // k
    # At step k, floor_power differs by < k units, the term by
    # < 2 units, and the residual log series by <= 2^-108.
    return Q(lo, H), Q(lo + 216, H) + Q(1, 2**108)


@lru_cache(16384)
def interval(x):
    if x == 1:
        return Q(0), Q(0)
    ensure(x > 0, "positive score")
    exponent = 0
    while x < 1:
        exponent -= 1
        x *= 2
    while x >= 2:
        exponent += 1
        x /= 2
    a, b = positive(x)
    l, h = positive(Q(2))
    return a + min(exponent * l, exponent * h), b + max(exponent * l, exponent * h)


@lru_cache(32768)
def units(x, count=1, offset=Q(0), *, ceil=False):
    a, b = interval(x)
    rounder = math.ceil if ceil else math.floor
    y = rounder(S * (count * a + offset))
    ensure(y == rounder(S * (count * b + offset)), "tick ambiguity")
    return y


def specification(p):
    fields = [
        "version",
        "job",
        "evidence",
        "source_sha256",
        "assumptions",
        "claim",
        "geometry",
        "allowance",
        "rule",
        "horizon",
        "slots",
        "attempt",
    ]
    ensure(type(p) is dict and set(p) == set(fields), "plan fields")
    ensure(
        p["version"] == "bell-vector/1"
        and p["evidence"] in ("simulation", "timed-vector-lab")
        and p["assumptions"] == TRUST + ADDITIONAL
        and p["claim"]
        == "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions",
        "protocol",
    )
    ensure(
        re.fullmatch(r"[.a-zA-Z0-9_:-]{1,120}", p["job"])
        and re.fullmatch("[a-f0-9]{64}", p["source_sha256"]),
        "identity",
    )
    budget = p["allowance"]
    count = p["slots"]
    ensure(
        all(type(p[k]) is int for k in ("attempt", "horizon", "allowance", "slots"))
        and 1 <= p["attempt"] <= count <= 64
        and count & (count - 1) == 0
        and p["horizon"] == 4000
        and budget in [480, 0],
        "resources",
    )
    enclosure(p["geometry"], 4000)
    r = p["rule"]
    name, fee = r["name"], r["charge"]
    ensure(
        name
        in ["frequency", "threshold", "clip", "setting", "wide", "recovery", "compact"],
        "method",
    )
    size = 100 if name in ("frequency", "threshold", "clip") else 512
    width = 0
    d = Q(1, 4)
    other = {}
    if name in ("setting", "compact", "recovery"):
        ensure(fee == "dual" and budget == 480, "fixed price")
        d = Q(333333333, 1000000000)
    if name == "compact":
        size = 259
        other = {"price": str(R), "blend_ppm": list(COMPACT), "rules": ["X=U=V=0"] * 34}
    elif name == "recovery":
        size = 231
        other = {
            "price": str(R),
            "blend_milli": [280, 270, 560],
            "rules": ["X=0", "X=Y=0", "X=Y=0"],
            "trigger": "next-task-after-first-port-below-174",
            "clipping": "(4k-693)/3-in-[-3,1]",
        }
    elif name == "setting":
        other = {
            "price": str(R),
            "blend_milli": list(ORDERS),
            "rules": ["X=0"] * 5 + ["X=Y=0"] * 2,
        }
    else:
        ensure(fee in ("product", "max"), "debit kind")
        if name == "wide":
            d = Q(31, 120) if budget == 480 and fee == "max" else Q(333, 1000)
        if name == "clip":
            if fee == "max" and budget:
                d, width = Q(51, 200), 2
            else:
                d, width = Q(333, 1000), 3
    expected = {
        "name": name,
        "width": size,
        "charge": fee,
        "transition": width,
        "d": str(d),
        **other,
    }
    ensure(canonical(r) == canonical(expected), "unregistered rule")
    return name, fee, d, width, size


def extract(raw, position, m, g):
    """Parse by offsets and count matching bits explicitly."""
    length = (m + 7) // 8
    ensure(
        len(raw) == 59 + 3 * length and int.from_bytes(raw[:8], "little") == position,
        "partial or out of order",
    )
    x, u, v = raw[8:11]
    ensure(x < 2 and u < 2 and v < 2, "input bits")
    e = [
        int.from_bytes(raw[j : j + 8], "little", signed=True) for j in range(11, 59, 8)
    ]
    a, b, A, B, c, C = g["gates_ps"]
    ensure(
        a <= e[0] <= A
        and b <= e[1] <= B
        and c <= e[2] <= e[3] <= C
        and e[4] >= -1
        and e[5] >= -1,
        "invalid timing interval",
    )
    missing = [e[4] not in range(A + 1), e[5] not in range(B + 1)]
    z = [raw[j : j + length] for j in range(59, len(raw), length)]
    if m % 8:
        ensure(all(q[-1] >> (m % 8) == 0 for q in z), "padding")
    y = u ^ v

    def count(word, silent):
        result = 0
        for i, val in enumerate(z[0]):
            compare = 0 if silent else word[i]
            limit = 8 if i < length - 1 else m - 8 * i
            equal = limit - ((val ^ compare).bit_count())
            result += equal if not x * y else limit - equal
        return result

    return (x, y), missing, [count(z[1], missing[0]), count(z[2], missing[1])]


def price_adjust(c):
    if c <= R:
        return 0
    return units(c / R, offset=R / c - 1, ceil=True)


def verify(folder, pin, crossing=False):
    plan, encoded = single(folder / "plan.json")
    ensure(sha(encoded) == pin, "external pin required")
    name, price, d, gap, m = specification(plan)
    count = plan["slots"]
    budget = plan["allowance"]
    risk = units(Q(2), ceil=True) * (64 + (count - 1).bit_count())
    coeff = 2 if name == "frequency" else 3
    cap = d * coeff
    value = D = 0
    if price == "dual":
        D = math.ceil(S * R * budget)
    charge = Q(0)
    byte_count = 59 + 3 * ((m + 7) // 8)
    chain = hashlib.sha256()
    chain.update(b"vector-trace-v1\0")
    chain.update(encoded)
    strategy = plan["rule"]
    bets = strategy.get("blend_ppm", strategy.get("blend_milli", []))
    denominator = 1000000 if "blend_ppm" in strategy else 1000
    cursor = None if name == "recovery" else 0
    with (
        open(folder / "trace.jsonl", "rb") as rows,
        open(folder / "capture.raw", "rb") as source,
    ):
        for i in range(4000):
            active = cursor is not None and cursor < len(bets)
            j = bets[cursor] if active else 0
            term = strategy["rules"][cursor] if active else "none"
            raw = source.read(byte_count)
            pair, flags, wins = extract(raw, i, m, plan["geometry"])
            extra = 0
            if active:
                if term == "X=U=V=0":
                    extra = 8 * int(not any(raw[8:11]))
                elif term == "X=0":
                    extra = 2 * int(pair[0] == 0)
                else:
                    extra = 4 * int(pair == (0, 0))
                cursor = len(bets) if extra else cursor + 1
            elif cursor is None and any(k <= 173 for k in wins):
                cursor = 0
            c = cap * Q(denominator - j, denominator)
            charge = max(charge, c)
            if price == "dual":
                D += price_adjust(c)
            elif price == "product":
                D = units(1 + budget * charge / (i + 1), i + 1, ceil=True)
            else:
                D = math.ceil(S * charge * budget)
            stats = []
            for k in wins:
                if name == "recovery":
                    stats.append(
                        Q(1)
                        if k >= 174
                        else Q(-1, 3)
                        if k == 173
                        else Q(-5, 3)
                        if k == 172
                        else Q(-3)
                    )
                elif gap:
                    stats.append(Q(max(-3 * gap, min(gap, k - 75)), gap))
                elif name == "frequency":
                    stats.append(Q(4 * k - 3 * m, m))
                else:
                    stats.append(Q(1 if k > 3 * m // 4 else -3))
            base = 1 + d * sum(stats) / 2
            value += units((base * (denominator - j) + j * extra) / denominator)
            row = {
                "preselected": [j, term],
                "counts": wins,
                "settings_score": extra,
                "zero_filled": flags,
                "gross_ticks": value,
                "debit_ticks": D,
                "raw_sha256": sha(raw),
                "task": i,
            }
            received = rows.readline(2049)
            ensure(
                received == canonical(row), "wrong task, stake, score, debit or bytes"
            )
            chain.update(received)
            if value >= risk + D:
                break
        ensure(
            not rows.read(1) and not source.read(1), "extra data after first decision"
        )
    status = "CROSSING" if value >= risk + D else "TIMEOUT"
    result = {
        "plan": plan,
        "plan_sha256": pin,
        "chain_sha256": chain.hexdigest(),
        "status": status,
        "consumed": i + 1,
        "bytes_per_task": byte_count,
        "gross_ticks": value,
        "maximum_coefficient": str(charge),
        "debit_ticks": D,
        "risk_ticks": risk,
        "unit": S,
        "risk_denominator": count << 64,
        "enclosure": enclosure(plan["geometry"], i + 1),
        "physical": "unverified",
    }
    _, provided = single(folder / "certificate.json")
    ensure(provided == canonical(result), "certificate mismatch")
    ensure(not crossing or status == "CROSSING", "valid timeout, crossing required")
    return result


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("folder", type=Path)
    a.add_argument("--pin", required=True, help="out-of-band SHA-256 registration")
    a.add_argument("--require-crossing", action="store_true")
    a.add_argument("--json", action="store_true")
    p = a.parse_args()
    r = verify(p.folder, p.pin, p.require_crossing)
    if p.json:
        sys.stdout.buffer.write(canonical(r))
    else:
        print(
            "Verified arithmetic",
            r["status"],
            r["consumed"],
            "vector tasks. Physical conditions unverified.",
        )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        RecursionError,
        OSError,
        ArithmeticError,
    ) as err:
        sys.exit("Check failed. " + str(err))
