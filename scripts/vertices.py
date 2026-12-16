"""Generate the symmetric tripartite diagonal from bipartite vertices and cuts.

This separate exact calculation uses integers and rank tests. It needs neither
a linear program nor any imported Bell-scoring functions. Coordinates are
conditional probabilities ordered x,y,a,z with z=0,1,2 for 00,11,disagreement.
"""

import json
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations, product
from math import gcd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
B = range(2)
T = range(3)
COLS = tuple(product(B, B, B, T))
SIGNS = [s for s in product((1, -1), repeat=4) if sum(s) in (2, -2)]
CUTS = [
    [s[x + 2 * y] * (1 - 2 * a) * (1, -1, 0)[z] for x, y, a, z in COLS] for s in SIGNS
]


def initial():
    # List vertices with common denominator two. For the parity ones
    # choose any two distinct merged symbols for each remote input.
    for u in product(B, repeat=2):
        for v in product(T, repeat=2):
            yield tuple(2 * int(a == u[x] and z == v[y]) for x, y, a, z in COLS)
    for pairs in product(combinations(T, 2), repeat=2):
        for s in SIGNS:
            yield tuple(
                int(z == pairs[y][a ^ int(s[x + 2 * y] < 0)]) for x, y, a, z in COLS
            )


def equations():
    for i, j in product(B, repeat=2):
        yield [int((x, y) == (i, j)) for x, y, a, z in COLS]
    for i in B:
        yield [(1 - 2 * y) * int(x == i and a == 0) for x, y, a, z in COLS]
    for j, k in product(B, repeat=2):
        yield [(1 - 2 * x) * int(y == j and z == k) for x, y, a, z in COLS]


EQ = list(equations())


def rank(rows):
    """Integer Gaussian elimination without division."""
    span = {}
    for v in rows:
        for i in range(len(v)):
            if v[i]:
                if i not in span:
                    span[i] = v
                    break
                u = span[i]
                v = [u[i] * a - v[i] * b for a, b in zip(v, u)]
    return len(span)


def dot(x, y):
    return sum(i * j for i, j in zip(x, y, strict=True))


def vertex(v, den):
    support = [i for i, n in enumerate(v) if n]
    score = [dot(c, v) for c in CUTS]
    if max(score) > 2 * den:
        return False
    eq = EQ + [c for c, n in zip(CUTS, score, strict=True) if n == 2 * den]
    return len(support) <= len(eq) and rank(
        [[row[i] for i in support] for row in eq]
    ) == len(support)


def vertices():
    raw = list(initial())
    if len(set(raw)) != 108 or rank(EQ) != 10:
        raise ArithmeticError("starting polytope")
    out = set()
    for c in CUTS:
        costs = [dot(c, r) for r in raw]
        for u, p in zip(raw, costs, strict=True):
            if p <= 4:
                continue
            for v, q in zip(raw, costs, strict=True):
                if q >= 4:
                    continue
                mix = tuple(
                    (4 - q) * a + (p - 4) * b for a, b in zip(u, v, strict=True)
                )
                d = 2 * (p - q)
                g = gcd(d, *mix)
                mix = tuple(n // g for n in mix)
                if vertex(mix, d // g):
                    out.add((d // g, mix))
    # Surviving old vertices are extreme in the smaller set as well.
    for v in raw:
        if vertex(v, 2):
            g = gcd(2, *v)
            out.add((2 // g, tuple(n // g for n in v)))
    return sorted(out)


def evaluate(boxes, f, k=None):
    # Each input occurs with probability 1/4. For the average score,
    # the disagreement entry is the arithmetic mean of the diagonal.
    coef = []
    for x, y, a, z in COLS:
        row = f[x + 2 * y]
        if z < 2:
            w = row[a + 2 * z]
        elif k is None:
            w = (row[a] + row[a + 2]) / 2
        else:
            w = k
        coef.append(w / 4)
    vals = [dot(coef, v) / den for den, v in boxes]
    return min(vals), max(vals)


def summary():
    raw = json.loads((ROOT / "data/reference.json").read_bytes())
    f = [[Q(i, raw["scale"]) for i in row] for row in raw["diagonal"]]
    boxes = vertices()
    found = {
        name: evaluate(boxes, f, k)
        for name, k in [
            ("printed", Q(raw["mismatch"], raw["scale"])),
            ("repaired", Q("0.91184090835")),
            ("average", None),
        ]
    }
    target = json.loads((ROOT / "results/diagonal.json").read_bytes())
    if len(boxes) != 180 or any(
        bounds != tuple(Q(target[name][k]["value"]) for k in ("lower", "upper"))
        for name, bounds in found.items()
    ):
        raise ValueError("extremal comparison")
    return {
        "vertices": len(boxes),
        "by_denominator": dict(Counter(d for d, _ in boxes)),
        "by_support": dict(
            sorted(Counter(sum(x > 0 for x in r) for _, r in boxes).items())
        ),
        "extrema": {k: list(map(str, v)) for k, v in found.items()},
    }


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2))
