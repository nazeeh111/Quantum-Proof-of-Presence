#!/usr/bin/env python3
"""Independent Bell advance checker. Requires only check.py and raw prefix bytes."""

import argparse
import hashlib
import math
import re
import struct
import sys
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as oracle
from check import UNIT, canonical, ensure, vector

BITS = (0, 1)
DECODE = (
    bytes(k % 2 + 2 * ((k // 2) % 2 ^ (k // 4) % 2) + 4 * (k // 8) for k in range(64))
    + bytes([255]) * 192
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normal_form(values, mode):
    """Complete by solving each one-coordinate bound in rational units."""
    vector(values, 16, 5_000_000_000, 15_000_000_000)
    f = dict(enumerate(Q(x, 10**10) for x in values))
    lines = [
        (a + 2 * u, 4 + b + 2 * u, 8 + a + 2 * v, 12 + b + 2 * v)
        for a, b, u, v in product(BITS, repeat=4)
    ]
    limit = max(sum(f[i] for i in line) for line in lines)
    t = f.copy()
    for ix in t:
        t[ix] = min(
            limit - sum(t[i] for i in line if i != ix) for line in lines if ix in line
        )
        ensure(t[ix] >= f[ix], "agreement decreased")
    sums = {line: sum(t[i] for i in line) for line in lines}
    ensure(
        max(sums.values()) == limit
        and all(any(ix in u and v == limit for u, v in sums.items()) for ix in t),
        "cover",
    )
    # In binary Fourier coordinates only one CHSH normal can remain.
    r = [t[i] - t[i + 1] - t[i + 2] + t[i + 3] for i in range(0, 16, 4)]
    ensure(
        len({abs(z) for z in r}) == 1
        and (not r[0] or math.prod(r) < 0)
        and limit - min(sums.values()) == abs(r[0])
        and len(set(sums.values())) <= 2,
        "unexpected local range",
    )
    constant = mode in ("constant", "constant_ns")
    old_min = {}
    for y in BITS:
        for x in BITS:
            i = 4 * x + 8 * y
            old_min[x, y] = min(f[i] + f[i + 2], f[i + 1] + f[i + 3]) / 2
    floor = min((old_min[0, y] + old_min[1, y]) / 2 for y in BITS)
    w = [None] * 32
    for x, y, a, z, b in product(BITS, repeat=5):
        i = 4 * x + 8 * y + a
        value = (t[i + 2 * z] + t[i + 2 * b]) / 2
        if constant and z != b:
            value += (old_min[0, y] + old_min[1, y]) / 2 - old_min[x, y]
            ensure(value >= floor, "constant reply")
        else:
            ensure(value >= (f[i + 2 * z] + f[i + 2 * b]) / 2, "averaged reply")
        w[x + 2 * y + 4 * a + 8 * z + 16 * b] = oracle.ln_bounds(4 * value / limit)[0]
    return w, math.ceil(UNIT * abs(r[0]) / limit)


def parse(p):
    ensure(
        type(p) is dict
        and set(p)
        == {
            "version",
            "job",
            "source",
            "source_sha256",
            "evidence",
            "arm",
            "schedule",
            "extension",
            "candidates",
            "prior",
            "block",
            "expected_slots",
            "attempt",
            "slots",
            "geometry",
            "assumptions",
            "claim",
        },
        "schema",
    )
    ensure(
        p["version"] == "bell-advance/1"
        and p["assumptions"] == oracle.TRUST
        and p["claim"]
        == "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions",
        "statement",
    )
    for name in ("job", "source"):
        ensure(
            type(p[name]) is str and re.fullmatch("[A-Za-z0-9:._-]{1,128}", p[name]),
            name,
        )
    ensure(
        type(p["source_sha256"]) is str
        and re.fullmatch("[0-9a-f]{64}", p["source_sha256"]),
        "source commitment",
    )
    ensure(
        p["evidence"] in ("packed-replay", "timed-replay", "laboratory", "timed-lab")
        and p["arm"] in ("basic", "bounded")
        and p["extension"] in ("constant", "constant_ns", "floor", "range")
        and p["schedule"] in ("adaptive", "anytime", "endpoint"),
        "design",
    )
    n, b = (60_000_000, 480) if p["arm"] == "bounded" else (30_000_000, 0)
    attempts, ordinal = vector([p["slots"], p["attempt"]], 2, 1, 64)
    ensure(
        attempts in (1, 2, 4, 8, 16, 32, 64) and ordinal <= attempts,
        "attempt allocation",
    )
    vector([p["block"]], 1, 1, 15_000_000)
    vector([p["expected_slots"]], 1, 1, n)
    vector(p["prior"], 32, 0, 10**11)
    oracle.enclosure(p["geometry"], n)
    ensure(
        type(p["candidates"]) is list
        and 1 <= len(p["candidates"]) <= 12
        and (len(p["candidates"]) == 1 or p["schedule"] == "adaptive"),
        "menu",
    )
    old = [oracle.factors(t, p["extension"]) for t in p["candidates"]]
    new = [normal_form(t, p["extension"]) for t in p["candidates"]]
    for (x, h), (y, k) in zip(old, new, strict=True):
        ensure(
            h >= k >= 0 and all(q <= r for q, r in zip(x, y, strict=True)), "domination"
        )
    return n, b, old, new


def gated(data, start, gates):
    lo_a, lo_b, end_a, end_b, begin, finish = gates
    for j in range(len(data) // 38):
        i, x, u, v, a, b, c, l, r, f, g, h, k = struct.unpack_from(
            "<Q6B6i", data, 38 * j
        )
        ensure(i == start + j and max(x, u, v, a, b, c) < 2, "index or bit")
        ensure(
            lo_a <= l <= end_a
            and lo_b <= r <= end_b
            and begin <= f <= g <= finish
            and min(h, k) >= -1,
            "tag envelope",
        )
        yield (
            x
            + 2 * (u ^ v)
            + 4 * a
            + 8 * (b and 0 <= h <= end_a)
            + 16 * (c and 0 <= k <= end_b)
        )


def width(m, r, gap):
    """Smallest positive prefix for which the worst unpaid old suffix fits."""
    ensure(gap >= 0, "negative guarantee")
    start, end = 1, m
    while start < end:
        trial = (start + end) // 2
        if (m - trial) * r <= gap:
            end = trial
        else:
            start = trial + 1
    return start


def bound(p, seen, total, shortfall, largest):
    # Resolve the earliest possible original look independently by bisection.
    step = p["block"] if p["schedule"] != "endpoint" else total
    if (total - seen) * largest < shortfall:
        return None
    lo, hi = (seen - 1) // step + 1, (total - 1) // step + 1
    while lo < hi:
        mid = (lo + hi) // 2
        if (mid * step - seen) * largest >= shortfall:
            hi = mid
        else:
            lo = mid + 1
    return min(total, step * lo)


def verify(plan, trace, certificate, raw, pin, exact=False, ready=None):
    p, encoded = oracle.single(plan)
    ensure(sha(encoded) == pin, "unexpected plan digest")
    ensure(ready is None or exact, "following requires an exact prefix")
    n, b, old, new = parse(p)
    top = max(max(values) for values, _ in old)
    total = p["expected_slots"]
    chain = hashlib.sha256(b"bell-advance/1\0" + encoded)
    gate = (63 + p["slots"].bit_length()) * oracle.ln_bounds(Q(2))[1]
    hist = p["prior"][:]
    s = t = count = lines = h = k = 0
    tag = p["evidence"].startswith("timed-")
    with open(raw, "rb", buffering=0) as source, open(trace, "rb") as inp:
        hit = False
        while count < total and not hit:
            scores = [
                sum(
                    (v * n - b * max(h, c)) * f
                    for v, f in zip(ticks, hist, strict=True)
                )
                for ticks, c in old
            ]
            choice = scores.index(max(scores))
            baseline, h0 = old[choice]
            transformed, k0 = new[choice]
            h, k = max(h, h0), max(k, k0)
            length = min(total - count, p["block"])
            head = width(length, max(baseline), t - s + b * (h - k))
            for piece in (head, length - head):
                if not piece:
                    continue
                if ready is not None:
                    ensure(ready.read(1) == b"\x01", "missing producer notification")
                size = piece * (38 if tag else 1)
                data = source.read(size)
                ensure(data is not None and len(data) == size, "short raw prefix")
                symbols = (
                    bytes(gated(data, count, p["geometry"]["gates_ps"]))
                    if tag
                    else data.translate(DECODE)
                )
                ensure(255 not in symbols, "invalid bits")
                bins = [symbols.count(j) for j in range(32)]
                expected = canonical(
                    {
                        "first": count,
                        "advance": length - head,
                        "choice": choice,
                        "raw_sha256": sha(data),
                        "counts": bins,
                    }
                )
                ensure(
                    inp.readline(65537) == expected,
                    "trace does not match causal replay",
                )
                chain.update(expected)
                lines += 1
                count += piece
                s += sum(freq * x for x, freq in zip(baseline, bins, strict=True))
                t += sum(freq * x for x, freq in zip(transformed, bins, strict=True))
                hist = [a + b1 for a, b1 in zip(hist, bins, strict=True)]
                if t >= gate + b * k:
                    hit = True
                    break
            ensure(hit or s < gate + b * h, "missed a reference crossing")
        if ready is not None:
            ensure(ready.read(1) == b"", "excess producer signal")
        ensure(inp.read(1) == b"", "trace after stop")
        ensure(not exact or source.read(1) == b"", "suffix supplied as exact prefix")
    verdict = {
        "plan": p,
        "plan_sha256": pin,
        "chain_sha256": chain.hexdigest(),
        "frames": lines,
        "consumed": count,
        "status": "CROSSING" if hit else "TIMEOUT",
        "nominal_n": n,
        "max_total_standard_robustness": b,
        "max_slope_ticks": k,
        "debit_upper_ticks": b * k,
        "log_lower_ticks": t,
        "reference_log_ticks": s,
        "reference_max_slope_ticks": h,
        "reference_not_before": bound(p, count, total, gate + b * h - s, top),
        "risk_denominator": p["slots"] * (1 << 64),
        "unit": UNIT,
        "threshold_upper_ticks": gate,
        "enclosure": oracle.enclosure(p["geometry"], count),
    }
    ensure(oracle.single(certificate)[1] == canonical(verdict), "certificate mismatch")
    return verdict


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("plan", "trace", "certificate"):
        cli.add_argument(key, type=Path)
    cli.add_argument("--raw", type=Path, required=True)
    cli.add_argument("--pin", required=True)
    cli.add_argument("--require-crossing", action="store_true")
    cli.add_argument("--exact-size", action="store_true")
    cli.add_argument("--follow", action="store_true")
    a = cli.parse_args()
    v = verify(
        a.plan,
        a.trace,
        a.certificate,
        a.raw,
        a.pin,
        a.exact_size,
        sys.stdin.buffer if a.follow else None,
    )
    ensure(v["status"] == "CROSSING" or not a.require_crossing, "no crossing")
    print(
        "CHECKED",
        v["status"],
        v["consumed"],
        "slots. Physical premises and registration remain unverified.",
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
    ) as error:
        sys.exit("REJECTED " + str(error))
