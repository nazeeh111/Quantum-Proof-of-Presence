"""Exact extremal symmetric scores for two-input tripartite nonsignaling boxes.

Post-freeze analysis. The evaluation and checking procedures do not use this LP.
No numerical optimizer is needed. Use verify_diagonal.py on its JSON output.
"""

import json
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BITS = (0, 1)
CELLS = list(product(BITS, repeat=4))  # x,y,a,b
VERTICES = list(product(BITS, repeat=4))  # a0,a1,b0,b1
PAIRS = list(product(BITS, repeat=3))  # y,i,j


def simplex(cost, constraints):
    """Maximize c.x with x >= 0, A.x <= b, b >= 0. Use Bland's rule."""
    n, m = len(cost), len(constraints)
    base = list(range(n, n + m))
    rows = []
    for i, (a, b) in enumerate(constraints):
        if len(a) != n or b < 0:
            raise ValueError("initial basis")
        rows.append([Q(z) for z in [*a, *(int(j == i) for j in range(m)), b]])
    rows.append([-Q(c) for c in cost] + [Q(0)] * (m + 1))
    for _ in range(5000):
        j = next((k for k, z in enumerate(rows[-1][:-1]) if z < 0), None)
        if j is None:
            vals = [Q(0)] * (n + m)
            for i, k in enumerate(base):
                vals[k] = rows[i][-1]
            return vals[:n], rows[-1][n:-1], rows[-1][-1]
        eligible = [
            (r[-1] / r[j], base[i], i) for i, r in enumerate(rows[:-1]) if r[j] > 0
        ]
        if not eligible:
            raise ArithmeticError("unbounded")
        _, _, i = min(eligible)
        base[i] = j
        rows[i] = [u / rows[i][j] for u in rows[i]]
        for k, r in enumerate(rows):
            if k != i and r[j]:
                rows[k] = [v - r[j] * w for v, w in zip(r, rows[i], strict=True)]
    raise ArithmeticError("simplex limit")


def extreme(f, h, sign=1):
    """Minimize sign times the original score. Return both witnesses.

    f[x,y,a,b] is the agreement entry and h[x,y,a] the mismatch entry.
    lambda is a mixture of 16 vertices. r[y,i,j] couples half the
    mismatch mass for a=i at x=0 and a=j at x=1. Each r variable
    consumes the same amount from each b column in both incident rows.
    """
    if sign not in (-1, 1):
        raise ValueError("direction")
    s = {c: sign * Q(f[c]) for c in CELLS}
    bound = 1 + 4 * max(abs(u) for u in [*s.values(), *h.values()])
    objective = [
        bound - sum(s[x, y, v[x], v[2 + y]] for x, y in product(BITS, repeat=2))
        for v in VERTICES
    ]
    for y, i, j in PAIRS:
        objective.append(
            sum(
                s[x, y, a, b] - sign * h[x, y, a]
                for x, a in enumerate((i, j))
                for b in BITS
            )
        )
    cons = []
    for x, y, a, b in CELLS:
        use = [-int(v[x] == a and v[2 + y] == b) for v in VERTICES]
        use += [int(p == y and (i, j)[x] == a) for p, i, j in PAIRS]
        cons.append((use, 0))
    # A strictly positive objective on normalized feasible points forces equality.
    cons.append(([1] * 16 + [0] * 8, 1))
    primal, dual, total = simplex(objective, cons)
    support = {c: sign * (s[c] - d) for c, d in zip(CELLS, dual[:-1], strict=True)}
    return {
        "value": str(sign * (bound - total) / 4),
        "local_mix": list(map(str, primal[:16])),
        "mismatch_coupling": list(map(str, primal[16:])),
        "supporting_table": [
            [str(support[x, y, a, b]) for b in BITS for a in BITS]
            for y in BITS
            for x in BITS
        ],
    }


def reference():
    raw = json.loads((ROOT / "data/reference.json").read_bytes())
    f = {
        (x, y, a, b): Q(raw["diagonal"][x + 2 * y][a + 2 * b], raw["scale"])
        for x, y, a, b in CELLS
    }
    means = {c: sum(f[(*c, b)] for b in BITS) / 2 for c in product(BITS, repeat=3)}
    k = min(sum(min(means[x, y, a] for a in BITS) for x in BITS) / 2 for y in BITS)
    policies = {
        "printed": {c: Q(raw["mismatch"], raw["scale"]) for c in means},
        "repaired": {c: k for c in means},
        "average": means,
    }
    return {
        name: {"lower": extreme(f, h), "upper": extreme(f, h, -1)}
        for name, h in policies.items()
    }


if __name__ == "__main__":
    print(json.dumps(reference(), indent=2))
