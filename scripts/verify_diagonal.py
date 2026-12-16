"""Verify extremal values from explicit tripartite tables and supporting Bell scores.

No optimizer and no imports from the evaluation or LP implementation. A complete
table on all eight setting triples certifies attainability in the relaxation.
"""

import json
from fractions import Fraction as Q
from itertools import combinations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLOTS = list(product(range(2), repeat=3))
XY = list(product(range(2), repeat=2))
DET = list(product(range(2), repeat=4))


def require(ok, label):
    if not ok:
        raise ValueError(label)


def local_means(t):
    return [sum(t[x + 2 * y][v[x] + 2 * v[y + 2]] for x, y in XY) / 4 for v in DET]


def build(w):
    lam = [Q(r) for r in w["local_mix"]]
    half = [Q(r) for r in w["mismatch_coupling"]]
    require(len(lam) == 16 and len(half) == 8, "dimension")
    require(sum(lam) == 1 and min(*lam, *half) >= 0, "weight")
    table = {k: {o: Q(0) for o in SLOTS} for k in SLOTS}
    for (x, y, z), row in table.items():
        for v, prob in zip(DET, lam, strict=True):
            row[v[x], v[y + 2], v[z + 2]] += prob
        if y == z:
            for k, r in zip(SLOTS, half, strict=True):
                if k[0] == y:
                    a = k[x + 1]
                    for b, c in XY:
                        row[a, b, c] += r if b != c else -r
    return table


def verify_box(table):
    for r in table.values():
        require(
            sum(r.values()) == 1 and min(r.values()) >= 0, "conditional probabilities"
        )
    # Vary each input holding the other two inputs fixed. Check that the
    # joint distribution of the other two outputs is unchanged in every cell.
    for party in range(3):
        marginal = {}
        for inp in SLOTS:
            for out in SLOTS:
                key = (inp[:party] + inp[party + 1 :], out[:party] + out[party + 1 :])
                marginal[key] = (
                    marginal.get(key, 0) + (-1) ** inp[party] * table[inp][out]
                )
        require(not any(marginal.values()), "signaling")


def verify(t, h, w, direction):
    """direction=1 proves a minimum, direction=-1 a maximum."""
    val = Q(w["value"])
    p = build(w)
    verify_box(p)
    achieved = (
        sum(
            p[x, y, y][a, b, c]
            * (t[x + 2 * y][a + 2 * b] if b == c else h[x + 2 * y][a])
            for x, y in XY
            for a, b, c in SLOTS
        )
        / 4
    )
    require(achieved == val, "attainment")
    g = [[Q(x) for x in row] for row in w["supporting_table"]]
    require(len(g) == 4 and all(len(r) == 4 for r in g), "dimensions")
    require(
        all(
            direction * (t[r][j] - g[r][j]) >= 0 for r, j in product(range(4), repeat=2)
        ),
        "agreement comparison",
    )
    for y, i, j in SLOTS:
        gap = 0
        for x, a in enumerate((i, j)):
            r = x + 2 * y
            gap += h[r][a] - (g[r][a] + g[r][a + 2]) / 2
        require(direction * gap >= 0, "mismatch comparison")
    require(min(direction * u for u in local_means(g)) == direction * val, "support")
    return val


def relaxed(t, k):
    # Two settings each, binary vs four outputs. See Barrett et al., Thm. 1.
    def factor(x, y, a, z):
        return t[x + 2 * y][a + 2 * (z % 2)] if z in (0, 3) else k

    values = [
        sum(factor(x, y, a[x], z[y]) for x, y in XY) / 4
        for a in XY
        for z in product(range(4), repeat=2)
    ]
    require(len(values) == 64, "deterministic")
    for b in product(combinations(range(4), 2), repeat=2):
        for parity in DET:
            if sum(parity) % 2:
                values.append(
                    sum(
                        factor(x, y, a, b[y][a ^ parity[x + 2 * y]])
                        for x, y, a in SLOTS
                    )
                    / 8
                )
    require(len(values) == 352, "two-party vertex count")
    return min(values), max(values)


def check(payload):
    raw = json.loads((ROOT / "data/reference.json").read_text())
    t = [[Q(v, raw["scale"]) for v in row] for row in raw["diagonal"]]
    mid = [[(row[i] + row[i + 2]) / 2 for i in range(2)] for row in t]
    k = min((mid[2 * y][a] + mid[2 * y + 1][b]) / 2 for y, a, b in SLOTS)
    lo, hi = relaxed(t, k)
    require((lo, hi) == (Q("0.876960836200"), Q("1.0394798089875")), "coupling")
    print("Two-party relaxation", lo, hi)
    expected = {
        "printed": ("0.8769666355", "1.000000005525"),
        "repaired": ("0.876966629975", "1"),
        "average": ("0.921040382025", "1"),
    }
    require(payload.keys() == expected.keys(), "factor families")
    for name, extrema in expected.items():
        c = k if name == "repaired" else Q(raw["mismatch"], raw["scale"])
        h = mid if name == "average" else [[c, c] for _ in t]
        lower = verify(t, h, payload[name]["lower"], 1)
        upper = verify(t, h, payload[name]["upper"], -1)
        require((lower, upper) == tuple(map(Q, extrema)), "reference values")
        print("Tripartite", name, lower, upper)
    print(
        "Debit saving over coupling",
        480 * (Q(payload["repaired"]["lower"]["value"]) - lo),
    )


if __name__ == "__main__":
    check(json.loads((ROOT / "results/diagonal.json").read_text()))
