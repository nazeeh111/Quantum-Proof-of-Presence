#!/usr/bin/env python3
"""Verify local mixtures and power receipts without the proof generators.

Reconstruct the honest error law by polynomial multiplication in Z[sqrt(2)].
"""

import argparse
import json
import sys
from fractions import Fraction as Q
from functools import lru_cache
from math import ceil, isqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import vector_check as reader

UNIT = 10**12
MAX_INPUT = 64 * 1024 * 1024


def ensure(test, message):
    if not test:
        raise ValueError(message)


def unique(items):
    d = dict(items)
    ensure(len(d) == len(items), "repeated JSON key")
    return d


def read(file):
    with file.open("rb") as f:
        blob = f.read(MAX_INPUT + 1)
    ensure(len(blob) <= MAX_INPUT, "oversize proof")
    return json.loads(blob, object_pairs_hook=unique)


@lru_cache(maxsize=12)
def law(m):
    """Coefficients of ((2+sqrt(2))+(2-sqrt(2))x)^m / 4^m."""
    values = [(1, 0)]
    for _ in range(m):
        out = []
        for (a, b), (c, d) in zip(values + [(0, 0)], [(0, 0)] + values, strict=True):
            out.append((2 * (a + b + c - d), a + 2 * b - c + 2 * d))
        values = out
    ensure(
        sum(a for a, _ in values) == 4**m and sum(b for _, b in values) == 0,
        "normalization",
    )
    return tuple((Q(a, 4**m), Q(b, 4**m)) for a, b in values)


def parse_pair(v):
    ensure(
        type(v) is list and len(v) == 2 and all(type(w) is str for w in v),
        "quadratic weight",
    )
    a, b = map(Q, v)
    ensure(v == [str(a), str(b)], "noncanonical fraction")
    if b > 0:
        ensure(a >= 0 or a * a < 2 * b * b, "negative coefficient")
    else:
        ensure(a >= 0 and a * a >= 2 * b * b, "negative coefficient")
    return (a, b)


def joint_degree(counts, m):
    """Realize the local edges. Each error column must have odd parity."""
    ensure(
        type(counts) is list
        and len(counts) == 4
        and all(type(i) is int and 0 <= i <= m for i in counts),
        "error counts",
    )
    triples, odd = divmod(sum(counts) - m, 2)
    ensure(0 <= triples <= m and not odd, "unattainable sum")
    # The first 'triples' bits each miss one row. The rest have one owner.
    misses = [max(0, triples - v) for v in counts]
    misses[0] += triples - sum(misses)
    ensure(all(0 <= k <= triples for k in misses), "unattainable triple")
    off, pos = 0, triples
    rows = []
    for k, n in zip(counts, misses, strict=True):
        extra = k - triples + n
        ensure(extra >= 0 and pos + extra <= m, "insufficient singleton capacity")
        row = ((1 << triples) - 1) ^ (((1 << n) - 1) << off)
        rows.append(row | (((1 << extra) - 1) << pos))
        pos += extra
        off += n
    x, y, z, w = rows
    ensure(
        off == triples
        and pos == m
        and x ^ y ^ z ^ w == (1 << m) - 1
        and [v.bit_count() for v in rows] == counts,
        "column parity",
    )


def mixture(data):
    m = data["width"]
    ensure(type(m) is int and 1 <= m <= 4096, "positive width")
    ensure(
        set(data) == {"width", "terms", "basis", "columns", "robustness"}
        and data["basis"] == ["1", "sqrt(2)"]
        and data["columns"] == ["four error counts", "sign", "mixture weight in basis"],
        "scope",
    )
    coeff = parse_pair(data["robustness"])
    total = [[Q(0), Q(0)] for _ in range(2)]
    values = [[Q(0), Q(0)] for _ in range(m + 1)]
    for counts, sign, weight in data["terms"]:
        ensure(type(sign) is int and sign in [-1, 1], "unsigned term")
        joint_degree(counts, m)
        for k, w in enumerate(parse_pair(weight)):
            total[int(sign < 0)][k] += w
            for j in counts:
                values[j][k] += w * sign / 4
    ensure(total == [[1 + coeff[0], coeff[1]], list(coeff)], "wrong coefficient totals")
    ensure(tuple(map(tuple, values)) == law(m), "signed mixture misses honest mass")

    # Match the dual Bell functional exactly. The local range is [-1,0].
    def dual(d):
        def score(j):
            if not d:
                return Q(m - 4 * j, 2 * m)
            return Q(min(d, max(-3 * d, m - 4 * j)), 3 * d)

        return tuple(
            sum(v[k] * score(j) for j, v in enumerate(values)) for k in range(2)
        )

    # Test both possible clip transitions, without relying on the generator's choice.
    ensure(
        dual(0) == coeff
        or any(dual(d) == coeff for d in range(1, 8) if (m - d) % 4 == 0),
        "no matching dual",
    )
    return coeff


def lower(pair, scale):
    # Adapt radical precision to the coefficient to allow cancellation.
    a, b = pair
    d = 1 << (
        scale.bit_length()
        + max(0, abs(b.numerator).bit_length() - b.denominator.bit_length())
        + 20
    )
    z = Q(isqrt(2 * d * d) + (b < 0), d)
    return (scale * (a + b * z)) // 1


def task_mass(m, indices):
    masses = law(m)
    scale = 10**27
    z = tuple(sum(masses[j][i] for j in indices) for i in range(2))
    return Q(lower(z, scale), scale)


def integer_equality(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def all_branches(data, n, weights, prizes, scale):
    stake = Q(333333333, 10**9)
    high = 1 + stake
    c = 3 * stake
    ordinary = reader.units(high)
    fee = reader.price_adjust(c)
    initial = ceil(reader.S * 480 * reader.R)
    risk = 64 * reader.units(Q(2), ceil=True)
    ensure(
        data["tasks"] == n and len(data["branches"]) == len(weights) + (n == 1616),
        "branch census",
    )
    if n == 1616:
        ensure(data["blend_milli"] == list(weights), "recovery stakes")
    else:
        ensure(data["blend_ppm"] == list(weights), "compact stakes")

    def check(j, gross, cost):
        expected = {
            "first": j,
            "gross_ticks": gross,
            "debit_ticks": cost,
            "margin_ticks": gross - cost - risk,
        }
        ensure(
            integer_equality(expected, data["branches"][j - (n == 1615)])
            and gross >= cost + risk,
            "invalid margin",
        )

    gross = n * ordinary
    cost = initial + n * fee
    if n == 1616:
        check(0, gross, cost)
        gross += reader.units(1 - stake / 3) - ordinary
    for j, (u, payout) in enumerate(zip(weights, prizes, strict=True), 1):
        s = Q(u, scale)
        cost += reader.price_adjust((1 - s) * c) - fee
        check(j, gross - ordinary + reader.units((1 - s) * high + s * payout), cost)
        gross += reader.units((1 - s) * high) - ordinary


def power_bound(slope):
    n = 1615
    factor = (1 + slope) / (1 + Q(480, n))
    ensure(factor > 1, "nonincreasing ratio")
    bound = Q(1, 2**64) * factor**n
    ensure(bound < Q(3909, 4000), "power exclusion")
    return ceil(UNIT * bound)


def audit(proof, record, general):
    ensure(proof["width"] == 236, "wrong width")
    a, b = mixture(proof)
    rate = Q(-lower((-a, -b), 10**24), 10**24)
    tight = power_bound(rate)
    ensure(
        general["through_1615_width_at_most_236_upper_in_1e12"] == tight, "sharp bound"
    )
    ensure(
        record["charge"] == "dual"
        and record["price"] == "323/419"
        and record["budget"] == 480
        and record["probability_unit"] == UNIT
        and record["log_tick_unit"] == reader.S
        and record["target"] == "3909/4000"
        and record["risk_ticks"] == 64 * reader.units(Q(2), ceil=True),
        "power scope",
    )
    coarser = record["obstruction"]
    ensure(
        coarser["width_at_most"] == 236
        and coarser["tasks"] == 1615
        and coarser["local_mixture_ppb"] == 37684,
        "coarse domain",
    )
    q = Q(10**9 - 37684, 3 * 10**9)
    ensure(
        rate < q
        and str(q) == coarser["mean_slope_up"]
        and power_bound(q) == coarser["hit_upper"],
        "weaker bound",
    )
    u, v = record["recovery"], record["compact"]
    ensure(u["width"] == 231 and v["width"] == 259, "wrong vector widths")
    all_branches(u, 1616, [280, 270, 560], [2, 4, 4], 1000)
    all_branches(v, 1615, reader.COMPACT, [8] * 34, 10**6)
    top = task_mass(231, range(58))
    near = task_mass(231, [58])
    wide = task_mass(259, range(65))
    plus = Q(23 * 1613, 32) * near * top**1615
    scores = [top**1616 + plus, 1 - Q(7, 8) ** 34 - 1615 * (1 - wide)]
    ensure(
        top * UNIT // 1 == u["top_task_lower"]
        and near * UNIT // 1 == u["near_task_lower"]
        and top**1616 * UNIT // 1 == u["all_top_lower"]
        and plus * UNIT // 1 == u["additional_lower"]
        and ceil((1 - wide) * UNIT) == v["miss_upper"],
        "power terms",
    )
    ensure(
        [x * UNIT // 1 for x in scores] == [u["hit_lower"], v["hit_lower"]]
        and min(scores) >= Q(3909, 4000),
        "insufficient lower bound",
    )
    return tight


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mixture", type=Path, help="check only this exported local decomposition"
    )
    args = parser.parse_args()
    if args.mixture:
        d = read(args.mixture)
        mixture(d)
        print("Verified local decomposition and matching witness at width", d["width"])
        return
    data = ROOT / "results"
    hit = audit(
        read(data / "shared-236.json"),
        read(data / "vector-width.json"),
        read(data / "shared-robustness.json"),
    )
    print(
        "Checked the 236-bit signed representation, dual witness and both power schedules."
    )
    print(
        "Through task 1615 the ideal 236-bit hit probability is at most",
        hit,
        "/ 10^12.",
    )
    print("No physical link, quantum state or clock is certified by this calculation.")


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        KeyError,
        TypeError,
        ZeroDivisionError,
        IndexError,
        OSError,
    ) as err:
        sys.exit("Width check failed. " + str(err))
