#!/usr/bin/env python3
"""Stand-alone Bell-XOR/2 checker. No producer imports or floating point."""

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from contextlib import ExitStack
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

TRUST = [
    "Kavuri-v2-II-VB-VE-finite-dimensional-relativistic-circuit",
    "stationary-frame-survey-clock-envelopes-local-gates-and-trial-order",
    "isolated-verifiers-including-Aprime-and-authenticated-records",
    "fresh-mutually-independent-uniform-X-U-V-independent-of-state-and-history",
    "source-and-memory-in-standard-robustness-cut-QAprime-JA-vs-JB-at-M_in",
    "pathwise-conditional-sum-per-attempt-including-all-scored-trials",
    "precommitted-policy-calibration-and-nonrollback-attempt-allocation",
    "complete-ordered-slots-no-postselection-late-absent-invalid-reply-to-zero",
    "direct-target-inputs-routed-consistently-before-cut-and-removal",
]
UNIT = 1_000_000_000_000_000


def ensure(yes, reason):
    if not yes:
        raise ValueError(reason)


def canonical(x):
    return (
        json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode("ascii")


def decode(b):
    ensure(0 < len(b) <= 65536, "missing or long line")
    x = json.loads(b.decode("ascii"))
    ensure(b == canonical(x), "not canonical")
    return x


def single(path):
    with open(path, "rb") as f:
        data = f.read(65537)
    return decode(data), data


def vector(xs, length, low, high):
    ensure(
        isinstance(xs, list)
        and len(xs) == length
        and all(type(j) is int and low <= j <= high for j in xs),
        "invalid integer vector",
    )
    return xs


@lru_cache(65536)
def ln_bounds(q):
    """Exact atanh series. Resolve both ticks or reject."""
    if q == 1:
        return 0, 0
    u = (q - 1) / (q + 1)
    part = F(0)
    z = u
    for i in range(1, 243, 2):
        part += 2 * z / i
        z *= u * u
        if i >= 19 and i % 10 == 9:
            tail = 2 * abs(z) / ((i + 2) * (1 - u * u))
            lo, hi = (part - tail) * UNIT, (part + tail) * UNIT
            if math.floor(lo) == math.floor(hi) and math.ceil(lo) == math.ceil(hi):
                return math.floor(lo), math.ceil(hi)
    raise ValueError("inconclusive log enclosure")


def factors(diagonal, mode):
    vector(diagonal, 16, 5_000_000_000, 15_000_000_000)
    bit = (0, 1)
    f = {
        (x, y, a, b): F(diagonal[4 * x + 8 * y + a + 2 * b], 10**10)
        for x, y, a, b in product(bit, repeat=4)
    }
    v = []
    for i, j, k, l in product(bit, repeat=4):
        v.append((f[0, 0, i, k] + f[1, 0, j, k] + f[0, 1, i, l] + f[1, 1, j, l]) / 4)
    high = max(v)
    constant = min(
        sum(min(f[x, y, a, 0] + f[x, y, a, 1] for a in bit) for x in bit) / 4
        for y in bit
    )
    weights = {}
    for x, y, a, b, c in product(bit, repeat=5):
        pair = (f[x, y, a, b] + f[x, y, a, c]) / 2
        weights[x, y, a, b, c] = (
            constant if mode in ("constant", "constant_ns") and b != c else pair
        )
    low = (
        min(v)
        if mode == "range"
        else sum(
            min(weights[(x, y) + abc] for abc in product(bit, repeat=3))
            for x, y in product(bit, repeat=2)
        )
        / 4
    )
    if mode == "constant_ns":
        # Independently enumerate local choices and binary couplings at half marginals.
        labels = [(0, 0), (1, 1), (0, 1)]

        def loss(y, i, j, z):
            return weights[(0, y, i) + z] + weights[(1, y, j) + z]

        deterministic = min(
            (loss(0, i, j, a) + loss(1, i, j, b)) / 4
            for i, j in product(bit, repeat=2)
            for a, b in product(labels, repeat=2)
        )
        mixed = (
            sum(
                min(
                    loss(y, 0, i, a) + loss(y, 1, 1 - i, b)
                    for i in bit
                    for a, b in product(labels, repeat=2)
                )
                for y in bit
            )
            / 8
        )
        low = min(deterministic, mixed)
    ticks = [None] * 32
    for (x, y, a, b, c), w in weights.items():
        ticks[x + 2 * y + 4 * a + 8 * b + 16 * c] = ln_bounds(w / high)[0]
    return ticks, math.ceil((1 - low / high) * UNIT)


def enclosure(g, count):
    ensure(
        set(g)
        == {
            "d_mm",
            "aprime_min_mm",
            "gates_ps",
            "epoch",
            "t0_ps",
            "offset_ps",
            "drift_ppb",
            "period_ps",
            "target_mm",
            "window_ps",
        },
        "unrecognized geometry",
    )
    ensure(
        type(g["epoch"]) is str and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,80}", g["epoch"]),
        "epoch",
    )
    s, t, r, u, m, z = vector(g["gates_ps"], 6, 0, 10**12)
    start = vector([g["t0_ps"]], 1, 1 - 10**30, 10**30 - 1)[0]
    p, offset, ppb, dist = vector(
        [g["period_ps"], g["offset_ps"], g["drift_ppb"], g["aprime_min_mm"]],
        4,
        0,
        10**12,
    )
    a, b = vector(g["d_mm"], 2, 1, 10**9)
    c = F(299792458, 10**9)
    ra, rb = (r - s) * c / 2, (u - t) * c / 2
    length = min(u - s, r - t) * c
    ensure(a <= b <= min(length, ra + rb) and min(ra, rb) > 0, "empty cone set")
    ensure(m <= z and dist > max(0, z - t, u - m) * c, "measurement separation")
    ensure(
        ppb <= 10**6 and p * F(10**9 - ppb, 10**9) > max(r, u, z) - min(s, t, m),
        "overlap",
    )
    ax = math.floor(max(-ra, a - rb, (a - length) / 2))
    bx = math.ceil(min(ra, b + rb, (b + length) / 2))
    sqr = min(ra**2, rb**2, (length**2 - a * a) / 4)
    radius = math.isqrt(math.floor(sqr))
    radius += int(radius**2 < sqr)
    slack = offset + math.ceil(F((count - 1) * p * ppb, 10**9))
    left = start - slack + math.floor(max(s, t, (s + t + a / c) / 2))
    right = start + slack + (count - 1) * p + math.ceil(min(r, u, (r + u - a / c) / 2))
    lower, upper, h = vector(g["target_mm"], 3, -(10**10), 10**10)
    begin, end = vector(g["window_ps"], 2, -(10**30), 10**30)
    ensure(
        lower <= ax <= bx <= upper and radius <= h and begin <= left <= right <= end,
        "outside claim",
    )
    return dict(
        axial_mm=[ax, bx],
        radius_mm=radius,
        window_ps=[left, right],
        slot_count=count,
        slot_stride_ps=p,
        epoch_slack_ps=slack,
    )


def array_symbols(block, seen, gates):
    """Independent fast check from byte columns. A slow standard-library path is retained."""
    import numpy as np

    b = np.frombuffer(block, dtype="u1").reshape(-1, 38)
    ids = b[:, :8].copy().view("<u8").flatten()
    ensure(np.all(ids == np.arange(seen, seen + len(b))), "clock sequence")
    bits = b[:, 8:14]
    ensure(bits.max() <= 1, "bit")
    cols = b[:, 14:].copy().view("<i4")
    for j in (0, 1):
        ensure(
            cols[:, j].min() >= gates[j] and cols[:, j].max() <= gates[j + 2], "send"
        )
    ensure(
        cols[:, 2].min() >= gates[4]
        and cols[:, 3].max() <= gates[5]
        and np.all(cols[:, 3] >= cols[:, 2])
        and cols[:, 4:].min() >= -1,
        "measurement",
    )
    result = bits[:, 0] + 2 * np.bitwise_xor(bits[:, 1], bits[:, 2]) + 4 * bits[:, 3]
    for j, flag in enumerate((8, 16)):
        accept = np.logical_and(cols[:, 4 + j] != -1, cols[:, 4 + j] <= gates[2 + j])
        result[accept] += flag * bits[accept, 4 + j]
    return result.tobytes()


def check(plan_path, transcript_path, cert_path, raw_path=None, pin=None, arrays=False):
    p, encoded = single(plan_path)
    root = hashlib.sha256(encoded).hexdigest()
    ensure(pin is None or root == pin, "unexpected plan digest")
    ensure(
        isinstance(p, dict)
        and set(p)
        == set(
            "version job source source_sha256 evidence arm schedule extension "
            "candidates prior block expected_slots attempt slots geometry assumptions claim".split()
        ),
        "plan fields",
    )
    ensure(
        p["version"] == "bell-xor/2"
        and p["assumptions"] == TRUST
        and p["claim"]
        == "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions",
        "physical statement",
    )
    for k in ("source", "job"):
        ensure(type(p[k]) is str and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", p[k]), k)
    ensure(
        type(p["source_sha256"]) is str
        and re.fullmatch("[a-f0-9]{64}", p["source_sha256"]),
        "source digest",
    )
    ensure(
        p["arm"] in ["basic", "bounded"]
        and p["schedule"] in ["adaptive", "anytime", "endpoint"]
        and p["extension"] in ["range", "constant", "floor", "constant_ns"],
        "hypothesis",
    )
    ensure(
        p["evidence"]
        in (
            "simulation",
            "laboratory",
            "binned-replay",
            "packed-replay",
            "two-party-surrogate",
            "timed-lab",
        ),
        "origin",
    )
    packing = p["evidence"] in ("laboratory", "packed-replay", "timed-lab")
    ensure(
        packing == (raw_path is not None), "supply raw bytes exactly for packed inputs"
    )
    n, B = (60000000, 480) if p["arm"] == "bounded" else (30000000, 0)
    scheduled = vector([p["expected_slots"]], 1, 1, n)[0]
    enclosure(p["geometry"], n)
    size = vector([p["block"]], 1, 1, 15000000)[0]
    slots, attempt = vector([p["slots"], p["attempt"]], 2, 1, 64)
    ensure(slots in [1, 2, 4, 8, 16, 32, 64] and attempt <= slots, "attempt budget")
    threshold = (64 + slots.bit_length() - 1) * ln_bounds(F(2))[1]
    estimates = vector(p["prior"], 32, 0, 10**11)[:]
    ensure(
        type(p["candidates"]) is list
        and 1 <= len(p["candidates"]) <= 12
        and (len(p["candidates"]) == 1 or p["schedule"] == "adaptive"),
        "policy",
    )
    bets = [factors(d, p["extension"]) for d in p["candidates"]]
    rolling = hashlib.sha256()
    rolling.update(b"bell-xor/2\0")
    rolling.update(encoded)
    seen = frames = value = cost = 0
    final = False
    decode_bytes = bytes(
        [
            4 * (k // 8) + 2 * (((k // 4) % 2) ^ ((k // 2) % 2)) + k % 2
            for k in range(64)
        ]
        + [255] * 192
    )
    with ExitStack() as context:
        source = (
            sys.stdin.buffer
            if transcript_path == "-"
            else context.enter_context(open(transcript_path, "rb"))
        )
        raw = context.enter_context(open(raw_path, "rb")) if packing else None
        while True:
            b = source.readline(65537)
            if not b:
                break
            ensure(not final and seen < scheduled, "data after stop or short block")
            row = decode(b)
            ensure(
                set(row) == {"first", "choice", "counts", "packed_sha256"},
                "frame fields",
            )
            expected = min(scheduled - seen, size)
            freq = vector(row["counts"], 32, 0, size)
            m = sum(freq)
            ensure(
                type(row["first"]) is int
                and row["first"] == seen
                and 0 < m <= expected,
                "slot sequence",
            )
            scores = []
            for j, (f, c) in enumerate(bets):
                advantage = sum(
                    (n * w - B * max(cost, c)) * k for w, k in zip(f, estimates)
                )
                scores.append((advantage, -j))
            pick = -max(scores)[1]
            ensure(
                type(row["choice"]) is int and row["choice"] == pick, "lookahead choice"
            )
            if packing:
                timed = p["evidence"] == "timed-lab"
                want = 38 * m if timed else m
                block = raw.read(want)
                ensure(
                    len(block) == want
                    and hashlib.sha256(block).hexdigest() == row["packed_sha256"],
                    "raw bytes",
                )
                if timed and arrays:
                    reduced = array_symbols(block, seen, p["geometry"]["gates_ps"])
                elif timed:
                    times = p["geometry"]["gates_ps"]
                    symbols = bytearray()
                    for ix in range(m):
                        start = 38 * ix
                        ensure(
                            int.from_bytes(block[start : start + 8], "little")
                            == ix + seen,
                            "clock sequence",
                        )
                        x, u, v, a, za, zb = block[start + 8 : start + 14]
                        ensure(max(x, u, v, a, za, zb) <= 1, "bit")
                        ta, tb, beg, end, ra, rb = struct.unpack_from(
                            "<iiiiii", block, start + 14
                        )
                        ensure(
                            times[0] <= ta <= times[2]
                            and times[1] <= tb <= times[3]
                            and times[4] <= beg <= end <= times[5]
                            and min(ra, rb) >= -1,
                            "untrusted timing",
                        )
                        qa = int(za and ra != -1 and ra <= times[2])
                        qb = int(zb and rb != -1 and rb <= times[3])
                        symbols.append(x + 2 * (u ^ v) + 4 * a + 8 * qa + 16 * qb)
                    reduced = symbols
                else:
                    reduced = block.translate(decode_bytes)
                ensure([reduced.count(k) for k in range(32)] == freq, "raw histogram")
            else:
                ensure(row["packed_sha256"] is None, "unexpected raw commitment")
            rolling.update(b)
            factors_i, sensitivity = bets[pick]
            for k, h in enumerate(freq):
                estimates[k] += h
                value += h * factors_i[k]
            cost = max(cost, sensitivity)
            seen += m
            frames += 1
            final = m < expected or (
                p["schedule"] != "endpoint" and value >= threshold + cost * B
            )
    ensure(seen > 0, "empty transcript")
    eligible = m == expected and (p["schedule"] != "endpoint" or seen == scheduled)
    status = "CROSSING" if eligible and value >= threshold + cost * B else "TIMEOUT"
    reason = (
        "threshold"
        if status == "CROSSING"
        else ("premature-eof" if seen < scheduled else "scheduled-end")
    )
    required = dict(
        plan=p,
        plan_sha256=root,
        chain_sha256=rolling.hexdigest(),
        frames=frames,
        status=status,
        reason=reason,
        consumed=seen,
        nominal_n=n,
        max_total_standard_robustness=B,
        max_slope_ticks=cost,
        log_lower_ticks=value,
        debit_upper_ticks=cost * B,
        unit=UNIT,
        risk_denominator=slots * (1 << 64),
        threshold_upper_ticks=threshold,
        enclosure=enclosure(p["geometry"], seen),
    )
    _, given = single(cert_path)
    ensure(canonical(required) == given, "certificate mismatch")
    return required


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for field in ["plan", "trace", "certificate"]:
        ap.add_argument(field)
    ap.add_argument(
        "--raw", help="required for packed/laboratory traces, prefix consumed"
    )
    ap.add_argument("--pin", help="independently registered SHA-256 of canonical plan")
    ap.add_argument("--require-crossing", action="store_true")
    ap.add_argument(
        "--arrays",
        action="store_true",
        help="NumPy vectorization for time-tag verification",
    )
    a = ap.parse_args()
    try:
        result = check(a.plan, a.trace, a.certificate, a.raw, a.pin, a.arrays)
        ensure(not a.require_crossing or result["status"] == "CROSSING", "no crossing")
        print(
            "CHECKED",
            result["plan"]["evidence"],
            result["status"],
            result["consumed"],
            "slots. Physical premises and external registration remain unverified.",
        )
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        OverflowError,
        RecursionError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))


if __name__ == "__main__":
    main()
