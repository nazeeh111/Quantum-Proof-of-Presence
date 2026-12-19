"""Recreate the two searched witnesses in math/deadline.json.

Search is not part of the proof. The independent rational calculation
checks the rounded matrices without invoking this file or an optimizer.
No empirical run or held-out record enters this calculation.
"""

import json
import sys
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import power as pw
from scripts import power_limits as limits


def dec(q):
    return D(q.numerator) / D(q.denominator)


def dot(x, y):
    return sum((u * v for u, v in zip(x, y, strict=True)), D(0))


def reduce_rows(matrix):
    rows = [list(row) for row in matrix]
    cols = []
    for j in range(len(rows[0])):
        i = len(cols)
        if i == len(rows):
            break
        k = max(range(i, len(rows)), key=lambda k: abs(rows[k][j]))
        if not rows[k][j]:
            continue
        rows[i], rows[k] = rows[k], rows[i]
        rows[i] = [x / rows[i][j] for x in rows[i]]
        for k in range(len(rows)):
            if k != i:
                rows[k] = [
                    x - rows[k][j] * y for x, y in zip(rows[k], rows[i], strict=True)
                ]
        cols.append(j)
    return cols, rows


def solve(a, b):
    pivots, m = reduce_rows([list(r) + [v] for r, v in zip(a, b, strict=True)])
    pw.require(pivots == list(range(len(b))), "singular system")
    return [row[-1] for row in m]


def average(p):
    # F = 1 + M t. All eight three-win deterministic means stay one.
    winners = []
    for v in pw.MENUS:
        if sum((v[x] ^ v[2 + y]) == x * y for x, y in pw.SETTINGS) == 3:
            winners.append(
                [
                    D(+(v[x] + 2 * v[2 + y] == j))
                    for x, y in pw.SETTINGS
                    for j in range(4)
                ]
            )
    pivots, rref = reduce_rows(winners)
    free = [j for j in range(16) if j not in pivots]
    pw.require(len(free) == 8, "facet dimension")
    mat = [
        [-rref[pivots.index(i)][j] if i in pivots else D(+(i == j)) for j in free]
        for i in range(16)
    ]
    # Expand to agreement and mismatch rows before taking logarithms.
    full = []
    for i in range(4):
        for a, z in pw.CELLS:
            left, right = mat[4 * i + a], mat[4 * i + a + 2]
            full.append(
                [
                    x if z == 0 else y if z == 1 else (x + y) / 2
                    for x, y in zip(left, right, strict=True)
                ]
            )
    # Any one-win assignment gives the same lower mean on this affine slice.
    one = next(
        v
        for v in pw.MENUS
        if sum((v[x] ^ v[2 + y]) == x * y for x, y in pw.SETTINGS) == 1
    )
    low = [
        sum(
            mat[4 * i + one[x] + 2 * one[y + 2]][j]
            for i, (x, y) in enumerate(pw.SETTINGS)
        )
        / 4
        for j in range(8)
    ]
    base = pw.averaged()[0]
    t = [D(base[j]) / pw.UNIT - 1 for j in free]
    n = 145 * 250000
    for _ in range(10):
        g = [1 + dot(row, t) for row in full]
        l = [x.ln() for x in g]
        mu = dot(p, l)
        h = [a * (b - mu) for a, b in zip(p, l, strict=True)]
        v = dot(h, l)
        z = D("2.005") / (v * n).sqrt()
        w = [a - z * b for a, b in zip(p, h, strict=True)]
        deriv = [
            [a / b for a, b in zip(col, g, strict=True)]
            for col in zip(*full, strict=True)
        ]
        grad = [dot(w, d) + 480 * low[j] / n for j, d in enumerate(deriv)]

        def entry(a, b, h=h, v=v, w=w, z=z):
            ab = [x * y for x, y in zip(a, b, strict=True)]
            var = dot(p, ab) - dot(p, a) * dot(p, b) - dot(h, a) * dot(h, b) / v
            return dot(w, ab) + z * var

        step = solve([[entry(a, b) for a in deriv] for b in deriv], grad)
        t = [x + y for x, y in zip(t, step, strict=True)]
    values = [round((1 + dot(row, t)) * pw.UNIT) for row in mat]
    return [values[i : i + 4] for i in range(0, 16, 4)]


def coordinates(p):
    n = 139 * 250000
    start = limits.INPUTS["general_agreement_coordinates"]

    def full(t):
        return [a / 4 for r in limits.general_law(n, t)[0] for a in r]

    ref = full(start)
    a = []
    for j, x in enumerate(start):
        q = full(start[:j] + [x + 1] + start[j + 1 :])
        # The first search used binary64 coordinates for the one-unit
        # finite differences. Reproduce that convention explicitly.
        a.append(
            [D.from_float(float(v) - float(w)) for v, w in zip(q, ref, strict=True)]
        )
    t = [D(0)] * 7
    for _ in range(5):
        q = [
            dec(x) + dot(row, t)
            for x, row in zip(ref, zip(*a, strict=True), strict=True)
        ]
        l = [(v / w).ln() for v, w in zip(p, q, strict=True)]
        m = dot(p, l)
        h = [v * (w - m) for v, w in zip(p, l, strict=True)]
        k = D("1.7") / (dot(h, l) * n).sqrt()
        weight = [x - k * y for x, y in zip(p, h, strict=True)]
        d = [[x / y for x, y in zip(col, q, strict=True)] for col in a]
        info = [
            [dot(p, [x * y for x, y in zip(f, g, strict=True)]) for f in d] for g in d
        ]
        step = solve(info, [dot(weight, v) for v in d])
        t = [x + y for x, y in zip(t, step, strict=True)]
    return [x + round(y) for x, y in zip(start, t, strict=True)]


def derive():
    with localcontext() as ctx:
        ctx.prec = 60
        p = [dec(v / 4) for row in pw.honest()[0] for v in row]
        return {"average": average(p), "general_agreement_coordinates": coordinates(p)}


if __name__ == "__main__":
    want = json.loads((ROOT / "math/deadline.json").read_bytes())
    result = derive()
    print(json.dumps(result, indent=2))
    pw.require(all(want[k] == v for k, v in result.items()), "different design")
