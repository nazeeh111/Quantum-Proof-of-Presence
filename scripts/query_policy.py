"""Reconstruct the pilot policy, calculate its costs and choose delivery batches."""

import sys
from collections import deque
from fractions import Fraction as F
from functools import lru_cache
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bits_check
import check
import query_check as reader
from qpv.core import digest, require, wire

N = 1803
Q = 2**48
SIZE = 416**N
H = 19
L = 28


def table():
    """Recover the base policy from one interior supporting price.

    The four policies use a nearby price, so ties in the lower-bound
    certificate do not have to be classified by floating-point tests.
    """
    # Costs in 10^-8 units and likelihoods in 10^-56 units.
    grid = 10**56
    prior, lh, ll = 97464000, 199459800000000, 174123825364578
    ratios = [grid * (388**N) // 397**N]
    for _ in range(N):
        ratios.append(ratios[-1] * 397 // 388)
    v = [grid * lh] * 103
    rules = []
    for n, r in zip(range(N, -1, -1), ratios, strict=True):
        left, right = -1, 102
        for j in range(min(n, 101) + 1):
            lose_h = lh * grid
            lose_l = ll * r
            best = min(lose_h, lose_l)
            if n < N:
                delay = prior * grid + (10**8 - prior) * r
                best = min(best, delay + (397 * v[j] + H * v[j + 1]) // 416)
            if best == lose_l:
                left = j
            elif best == lose_h:
                right = min(right, j)
            v[j] = best
            r = (28 * 397 * r) // (19 * 388)
        rules.append([n, left, right])
    forward = list(reversed(rules))
    return [x for i, x in enumerate(forward) if not i or x[1:] != forward[i - 1][1:]]


def policies(knots, branch):
    diff = {n: (a, b) for n, a, b in knots}
    rows = []
    for n in range(N + 1):
        if n in diff:
            a, b = diff[n]
        rows.append((a, b))
    if branch == 1:
        rows[1086] = (rows[1086][0], 81)
    if branch == 2:
        rows[1362] = (61, rows[1362][1])
    if branch == 3:
        rows[1802] = (100, rows[1802][1])
    return rows


@lru_cache(maxsize=4)
def word_counts(boundaries):
    """Count terminal words by length and errors before assigning probabilities."""
    active = {0: 1}
    out = []
    for n, (lo, hi) in enumerate(boundaries[1:], 1):
        new = {}
        for k, count in active.items():
            new[k] = new.get(k, 0) + count
            new[k + 1] = new.get(k + 1, 0) + count
        for j in list(new):
            if j <= lo or j >= hi:
                out.append((n, j, new.pop(j), j <= lo))
        active = new
    require(not active, "unterminated decision")
    return out


def single_law(words, p):
    """Mass of each terminal cylinder over the common denominator 416^N."""
    s = [SIZE]
    incorrect = 0
    for n, j, count, directed in words:
        while len(s) <= n:
            s.append(s[-1])
        mass = count * p**j * (416 - p) ** (n - j) * 416 ** (N - n)
        s[n] -= mass
        if directed == (p == L):
            incorrect += mass
    # One branch decides by the penultimate bit on every tape.
    s.extend([s[-1]] * (N + 1 - len(s)))
    require(len(s) == N + 1 and s[-1] == 0 and min(s) == 0, "total law")
    return s, incorrect


@lru_cache(maxsize=1)
def flows(raw):
    knots = check.decode(raw)
    out = []
    for branch in range(4):
        words = word_counts(tuple(policies(knots, branch)))
        out.append([single_law(words, p) for p in (H, L)])
    return out


def solve(A, b):
    """Cramer's rule is practical here because there are four columns."""

    def det(rows):
        if len(rows) == 1:
            return rows[0][0]
        return sum(
            (-1) ** i * v * det([r[:i] + r[i + 1 :] for r in rows[1:]])
            for i, v in enumerate(rows[0])
        )

    d = det(A)
    require(d, "singular mixture")
    return [
        F(det([r[:i] + [x] + r[i + 1 :] for r, x in zip(A, b, strict=True)]), d)
        for i in range(len(A))
    ]


def rebuild():
    """Re-solve the four-policy mixture, reserving 2e-18 before dyadic rounding."""
    parent = check.single(bits_check.DEFAULT)[0]
    knots = table()
    columns = []
    for h, l in flows(wire(knots)):
        columns.append([SIZE, sum(h[0]) - sum(l[0]), h[1], l[1]])
    a = [(22750000000000 - x) * 1000 - 2 for x in parent["probability_ticks"][:2]]
    coeff = solve(
        [list(row) for row in zip(*columns, strict=True)],
        [SIZE, 0, *[F(x * SIZE, 10**18) for x in a]],
    )
    weights = [round(p * Q) for p in coeff]
    weights[0] += Q - sum(weights)
    require(min(weights) > 0, "infeasible mixture")
    return {
        "schema": "adaptive-pilot/1",
        "scope": "two fixed visibility laws, adaptive individual pilot outcomes, one D or F continuation",
        "parent": parent,
        "knots": knots,
        "weights": weights,
        "price_milli": 0,
        "prior_ppm": 500000,
        "endpoints": list(range(1, N + 1)),
    }


def original(p):
    """Earliest evaluation preserving the old rule on every full bit string."""
    # Condition on the total number of errors. The decisive error or
    # nonerror is an order statistic of a uniformly located subset.
    total = 0
    for j in range(N + 1):
        mass = comb(N, j) * p**j * (416 - p) ** (N - j)
        for t, k in ((100, 1003), (101, 21)):
            a, b = (N - t, N - j + 1) if j <= t else (t + 1, j + 1)
            value, remainder = divmod(mass * (N + 1) * a, b)
            require(remainder == 0, "order statistic")
            total += value * k
    return F(total, 1024 * SIZE)


def tails(plan):
    pairs = flows(wire(plan["knots"]))
    return [
        [
            sum(
                share * p[t][0][i]
                for p, share in zip(pairs, plan["weights"], strict=True)
            )
            for i in range(N + 1)
        ]
        for t in (0, 1)
    ]


def optimize(x, fee):
    """Prefix shortest path with a monotone lower envelope of lines."""
    if fee == 0:
        return list(range(1, len(x)))
    hull = deque()
    chosen = []
    value = 0
    for i, s in enumerate(x[:-1]):
        # Line for a batch starting at i and ending at j.
        m = 1000 * s
        b = value + fee * s - i * m
        if not hull or m != hull[-1][0] or b < hull[-1][1]:
            if hull and m == hull[-1][0]:
                hull.pop()
            while len(hull) >= 2:
                u, v, _ = hull[-2]
                y, z, _ = hull[-1]
                if (z - v) * (y - m) < (b - z) * (u - y):
                    break
                hull.pop()
            hull.append((m, b, i))
        j = i + 1
        while len(hull) > 1:
            u, v, _ = hull[0]
            y, z, _ = hull[1]
            if j * (u - y) <= z - v:
                break
            hull.popleft()
        slope, offset, k = hull[0]
        value = slope * j + offset
        chosen.append(k)
    path = [len(x) - 1]
    while path[-1]:
        path.append(chosen[path[-1] - 1])
    return path[-2::-1]


def proposal(price=0, prior=500000):
    require(type(price) is int and 0 <= price <= 10**9, "price out of range")
    require(type(prior) is int and 0 <= prior <= 10**6, "normal weight out of range")
    plan, raw = check.single(reader.DEFAULT)
    require(
        digest(raw)
        == "698b8bbd4d12924905998b23454f60cf62d5b9f131feef46581a1af6690d200f",
        "default adaptive witness differs",
    )
    if price:
        h, l = tails(plan)
        x = [prior * a + (10**6 - prior) * b for a, b in zip(h, l, strict=True)]
        plan["endpoints"] = optimize(x, price)
    plan.update(price_milli=price, prior_ppm=prior)
    return plan


def minimax_grids(h, l, price):
    """Find two supporting grids by intersecting active cost lines.

    h and l use the same arbitrary positive scaling. This is a finite
    search. Each unsuccessful intersection strictly narrows the interval
    between two known workload weights.
    """

    def solve(x):
        endpoints = optimize(x, price)
        values = []
        for law in (h, l):
            total = last = 0
            for j in endpoints:
                total += ((j - last) * 1000 + price) * law[last]
                last = j
            values.append(total)
        return endpoints, values[1], values[0] - values[1]

    a = solve(l)
    if a[2] <= 0:
        return a[0], []
    b = solve(h)
    if b[2] >= 0:
        return b[0], []
    while True:
        den = a[2] - b[2]
        num = b[1] - a[1]
        require(0 <= num <= den, "workload bracket")
        new = solve([num * u + (den - num) * v for u, v in zip(h, l, strict=True)])
        bound = den * a[1] + num * a[2]
        value = den * new[1] + num * new[2]
        require(value <= bound, "inconsistent active support")
        if value == bound:
            return a[0], b[0]
        if new[2] >= 0:
            a = new
        else:
            b = new


def blended(base, h, l, fee, a, b):
    """Use the true integer costs for the mixing probability."""

    def slope(ends):
        last = 0
        cost = 0
        for e in ends:
            cost += ((e - last) * 1000 + fee) * (h[last] - l[last])
            last = e
        return cost

    plan = {k: v for k, v in base.items() if k != "prior_ppm"}
    mix = Q
    if b:
        first, second = slope(a), slope(b)
        require(first >= 0 > second, "grid cost ordering")
        mix = round(F(-second * Q, first - second))
    plan.update(
        schema="adaptive-minimax/1", price_milli=fee, endpoints=a, alternate=b, mix=mix
    )
    return plan


def minimax(price):
    plan = proposal()
    require(type(price) is int and 0 <= price <= 10**9, "price out of range")
    h, l = tails(plan)
    # Small integers only propose a pair. The checker must certify the
    # exact intersection and the original distributions. Retry at full
    # precision if the preview cannot identify exact supporting grids.
    for shift in (h[0].bit_length() - 128, 0):
        a, b = minimax_grids([x >> shift for x in h], [x >> shift for x in l], price)
        try:
            chosen = blended(plan, h, l, price, a, b)
            reader.verify(chosen)
            return chosen
        except ValueError:
            if not shift:
                raise
    raise ValueError("no certified workload profile")
