"""Local mixtures and matching witnesses for one shared ideal CHSH setting.

All finite certificates live in Q(sqrt(2)). The general tail and ratio
inequalities are reduced to rational comparisons at their worst endpoints.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache
from math import ceil, comb, isqrt, lcm
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "results/shared-robustness.json"
UNIT = 10**15


def check(condition, label):
    if not condition:
        raise ValueError(label)


@dataclass(frozen=True)
class Number:
    a: Q
    b: Q

    def __add__(self, x):
        return Number(self.a + x.a, self.b + x.b)

    def __sub__(self, x):
        return Number(self.a - x.a, self.b - x.b)

    def __mul__(self, q):
        return Number(self.a * q, self.b * q)

    def __truediv__(self, n):
        return self * Q(1, n)

    def floor(self, scale=1):
        """Integer square root, including the strict negative irrational case."""
        m = lcm(self.a.denominator, self.b.denominator)
        a, b = int(scale * m * self.a), int(scale * m * self.b)
        s = isqrt(2 * b * b)
        return (a + (s if b >= 0 else -1 - s)) // m

    def upper(self, scale=1):
        return -(self * (-1)).floor(scale)

    def __lt__(self, v):
        return (self - v).floor() < 0

    def as_pair(self):
        return [str(self.a), str(self.b)]


ZERO = Number(Q(0), Q(0))
ONE = Number(Q(1), Q(0))
RHO = Number(Q(-1, 2), Q(1, 2))


@lru_cache(None)
def ideal(m):
    """Binomial error distribution via (2+s)(2-s)=2 for s=sqrt(2)."""
    check(type(m) is int and 1 <= m <= 4096, "task size")
    powers = [(1, 0)]
    for i in range(m):
        a, b = powers[-1]
        powers.append((2 * a + 2 * b, a + 2 * b))
    p = []
    for j in range(m + 1):
        a, b = powers[abs(m - 2 * j)]
        c = Q(comb(m, j), 1 << (2 * m - min(j, m - j)))
        p.append(Number(a * c, (b if 2 * j <= m else -b) * c))
    check(sum(p, ZERO) == ONE and all(ZERO < v for v in p), "ideal law")
    return tuple(p)


MIDDLE = {
    1: "",
    2: "0011",
    3: "0012 0111",
    4: "0013 0022 1111",
    5: "0014 0113 0122 1112",
    6: "0015 0024 0123 1113 1122",
    7: "0016 0115 0124 1114 1123 1222",
}
# Other nonsingular supports used only in the small finite range.
SMALL = {
    4: "0013 0022 0112",
    5: "0014 0023 0113 1112",
    6: "0015 0024 0033 1113 1122",
    7: "0016 0025 0115 1114 1123 1222",
}


def signed_range(m):
    b = m // 4
    a = b if m in (1, 2, 6, 10) or (m % 4 == 3 and m <= 59) else b - 1
    return a, m - 4 * a


def degrees(m, counts):
    """t columns with three errors, m-t with one. Each triple omits one row."""
    if len(counts) != 4 or min(counts) < 0 or max(counts) > m:
        return False
    t, r = divmod(sum(counts) - m, 2)
    return r == 0 and 0 <= t <= m and sum(max(0, t - k) for k in counts) <= t


def basis_system(matrix, rhs):
    """Equalities with rational coefficients and Q(sqrt(2)) RHS.
    Reject dependent columns and inconsistent residual rows.
    """
    A = [list(map(Q, row)) for row in matrix]
    y = list(rhs)
    n = len(A[0]) if A else 0
    check(
        len(A) == len(y) and all(len(row) == n for row in A), "linear system dimensions"
    )
    for c in range(n):
        j = next((i for i in range(c, len(A)) if A[i][c]), None)
        check(j is not None, "dependent columns")
        A[c], A[j] = A[j], A[c]
        y[c], y[j] = y[j], y[c]
        scale = 1 / A[c][c]
        y[c] = y[c] * scale
        A[c] = [v * scale for v in A[c]]
        for k in range(len(A)):
            if k == c or not A[k][c]:
                continue
            z = A[k][c]
            y[k] = y[k] - y[c] * z
            A[k] = [s - z * t for s, t in zip(A[k], A[c], strict=True)]
    check(all(v == ZERO for v in y[n:]), "inconsistent equations")
    return y[:n]


def groups(text):
    return [tuple(map(int, t)) for t in text.split()]


def middle(d, system, masses):
    rows = groups(system)
    check(
        all(len(v) == 4 and max(v) < d and sum(v) == d for v in rows)
        and len(rows) == d - 1,
        "bad middle counts",
    )
    A = [[v.count(i) for v in rows] for i in range(1, d)]
    return list(zip(rows, basis_system(A, masses), strict=True))


@lru_cache(1)
def support():
    data = json.loads((ROOT / "data/shared-bases.json").read_bytes())
    check(
        set(map(int, data)) == set(range(1, 21)) | {25, 26, 27},
        "small support inventory",
    )
    return data


def finite(m, q, add):
    raw = support()[str(m)].split()
    check(all(term[0] in "+-" and len(term) == 5 for term in raw), "signed term")
    terms = [(1 if s[0] == "+" else -1, tuple(int(k, 28) for k in s[1:])) for s in raw]
    A = [[sign * counts.count(j) for sign, counts in terms] for j in range(m + 1)]
    amounts = basis_system(A, q)
    for side in (-1, 1):
        for (s, counts), w in zip(terms, amounts, strict=True):
            if s == side:
                add(counts, w, negative=s == -1)


def extraction(m, p):
    a, d = signed_range(m)
    check(a >= 0 and 1 <= d <= 7, "clipping index")
    residual = list(p)
    kept = []

    def pay(counts, w):
        check(sum(counts) == m and not w < ZERO, "extraction counts")
        kept.append((counts, w))
        for j in counts:
            residual[j] = residual[j] - w

    for j in range(a + d, m + 1):
        k, r = divmod(m - j, 3)
        pay((j,) + (k,) * (3 - r) + (k + 1,) * r, p[j])
    system = MIDDLE[d] if m >= 160 else SMALL.get(d, MIDDLE[d])
    if m in (14, 18):
        system = "0015 0024 0114 1113 1122"
    if m < 20 and d == 4:
        system = MIDDLE[4]
    for counts, w in middle(d, system, p[a + 1 : a + d]):
        pay(tuple(a + i for i in counts), w)
    eta = sum((mass * min(d, max(0, j - a)) for j, mass in enumerate(p)), ZERO) * 4 / d
    check(
        all(not v < ZERO for v in residual)
        and all(v == ZERO for v in residual[a + 1 :])
        and sum(residual, ZERO) == ONE - eta,
        "unfunded extraction",
    )
    # Local fraction and generalized robustness. For each residual count j,
    # adjoining m-3j supplies a local quadruple and a nonsignaling correction.
    check(
        all(degrees(m, (j, j, j, m - 3 * j)) for j in range(a + 1)),
        "generalized completion",
    )
    witness = (
        sum((mass * max(-3 * d, min(d, m - 4 * j)) for j, mass in enumerate(p)), ZERO)
        / d
    )
    check(witness == ONE - eta, "clipped witness")
    return kept, eta


def residual_triples(m, q, add):
    a, _ = signed_range(m)
    K = (m + 3) // 4
    low = (K + 2) // 3
    core = range((K + 1) // 2, a + 1)
    # Work on a private residual balance and clear corrections first.
    r = list(q)
    triples = []
    owed = [ZERO, ZERO]

    def assign(j, k, w):
        offset = (j - K) % 2
        required = m - K - offset
        counts = (j, k, k, required)
        check(degrees(m, counts), "positive completion parity")
        for i in counts[:3]:
            r[i] = r[i] - w
            check(not r[i] < ZERO, "missing positive mass")
        owed[offset] += w
        triples.append((counts, w))

    for j in range(low):
        for k in core:
            if r[j] == ZERO:
                break
            if r[k] != ZERO:
                assign(j, k, min(r[j], r[k] / 2))
        check(r[j] == ZERO, "donor exhausted")
    for j in range(low, a + 1):
        if r[j] != ZERO:
            assign(j, j, r[j] / 3)
    check(all(t == ZERO for t in r), "incomplete grouping")
    A, B = owed
    hi = m - K
    if m % 2:
        add((hi, hi, hi, hi - 1), (A * 3 - B) / 8, negative=True)
        add((hi, hi - 1, hi - 1, hi - 1), (B * 3 - A) / 8, negative=True)
    else:
        for j, quantity in enumerate(owed):
            add((hi - j,) * 4, quantity / 4, negative=True)
    for counts, w in triples:
        add(counts, w)


def solve(m, export=None):
    check(type(m) is int and 1 <= m <= 4096, "positive width")
    p = ideal(m)
    q = list(p)
    totals = [ZERO, ZERO]
    sizes = [0, 0]

    def add(counts, x, negative=False):
        check(not x < ZERO and degrees(m, counts), "invalid local component")
        for j in counts:
            q[j] = q[j] + x if negative else q[j] - x
            check(not q[j] < ZERO, "negative coefficient")
        totals[negative] += x * 4
        sizes[negative] += 1
        if export is not None:
            export.append([list(counts), -1 if negative else 1, (x * 4).as_pair()])

    groups_, eta = extraction(m, p)
    if m >= 12:
        for counts, amount in groups_:
            add(counts, amount)
    if str(m) in support():
        finite(m, q, add)
    else:
        residual_triples(m, q, add)
    coefficient = RHO if m <= 11 else (ONE - eta) / 3
    check(
        totals == [ONE + coefficient, coefficient] and q == [ZERO] * (m + 1),
        "signed mixture",
    )
    if m <= 11:
        dual = sum((mass * (m - 4 * j) for j, mass in enumerate(p)), ZERO) / (2 * m)
        check(dual == RHO and (ONE - eta) / 3 < RHO, "linear witness")
    return coefficient, sizes, eta


def inequalities():
    """Uniform checks for b>=40, including every relevant middle inverse."""
    odds = Number(Q(3), Q(-2))
    p = Number(Q(1, 2), Q(-1, 4))
    r = Q(515, 1000)
    check(ONE * Q(171, 1000) < odds < ONE * Q(172, 1000) and odds * 3 < ONE * r, "odds")
    check(r**6 * (1 + r + r**2) ** 2 < Q(6, 100), "below clipping supply")
    middle_bounds = {}
    for d in range(4, 8):
        lo = hi = Q(1)
        input_bounds = [(lo, hi)]
        for i in range(1, d - 1):
            lo *= Q(171, 1000) * Q(120 + d - 4 - i + 1, 40 + i)
            hi *= r
            input_bounds.append((lo, hi))
        inverse = []
        for i in range(d - 1):
            solved = middle(
                d, MIDDLE[d], [ONE if j == i else ZERO for j in range(d - 1)]
            )
            inverse.append([w.a for _, w in solved])
        floor_w = Q(1)
        used = Q(0)
        for g, term in enumerate(groups(MIDDLE[d])):
            floor_w = min(
                floor_w,
                sum(
                    row[g] * corners[row[g] < 0]
                    for row, corners in zip(inverse, input_bounds, strict=True)
                ),
            )
            used += term.count(0) * sum(
                row[g] * corners[row[g] >= 0]
                for row, corners in zip(inverse, input_bounds, strict=True)
            )
        demand = used + r ** (d - 1) * (3 + 2 * r + r * r)
        # p_(a+1) / p_a = (3b+r'+1) t / b, with r'=d-4.
        check(
            floor_w > 0 and demand * Q(172, 1000) * (3 + Q(d - 3, 40)) < 1,
            "middle supply",
        )
        middle_bounds[str(d)] = [
            (floor_w * 10**6) // 1,
            ceil(used * 10**6),
            ceil(demand * 10**6),
        ]
    lo, hi = Q(146, 1000), Q(147, 1000)
    check(ONE * lo < p < ONE * hi, "failure interval")
    z = Q(53, 100)
    check((1 - lo * (1 - z)) ** 12 < z * Q(93, 100) ** 3, "lower third")
    z = Q(83, 100)
    check((1 - lo * (1 - z)) ** 8 < z * Q(993, 1000) ** 2, "lower half")
    z = Q(9, 5)
    check(
        (1 + hi * (z - 1)) ** 4 < z * Q(87, 100) and (1 + hi * (z - 1)) ** 3 < Q(3, 2),
        "upper tail",
    )
    tail = Q(3, 2) * Q(87, 100) ** 40
    rare = Q(93, 100) ** 40
    # Core ends at a=b-1. At b>=40, eta<=4*tail and J>=b has mass <=tail.
    check(2 * rare < 1 - Q(993, 1000) ** 40 - 5 * tail, "donor range")
    check(Q(1, 2) - Q(1, 2**81) - 4 * tail - 2 * rare > Q(1, 4), "parity range")
    return middle_bounds


def probability_limit(slope):
    n = 1615
    s = Q(slope.upper(10**24), 10**24)
    check(s > Q(480, n), "monotone")
    power = ((1 + s) / (1 + Q(480, n))) ** n / (1 << 64)
    check(power < Q(3909, 4000), "width exclusion")
    return -((-power * 10**12) // 1)


def certificate(m):
    parts = []
    s, _, _ = solve(m, parts)
    return {
        "width": m,
        "basis": ["1", "sqrt(2)"],
        "robustness": s.as_pair(),
        "columns": ["four error counts", "sign", "mixture weight in basis"],
        "terms": parts,
    }


def audit(independent=False):
    if independent:
        sys.path.insert(0, str(ROOT))
        import width_check

    bounds = inequalities()
    rows = []
    for m in (*range(1, 164), 231, 232, 233, 234, 235, 236, 237, 240, 259, 512):
        s, components, eta = solve(m)
        if independent:
            checked = width_check.mixture(certificate(m))
            check(checked == (s.a, s.b), "independent decomposition")
        g = (ONE - eta) / 3
        rows.append(
            {
                "width": m,
                "cap_start": signed_range(m)[0],
                "local_fraction_in_1e15": [eta.floor(UNIT), eta.upper(UNIT)],
                "generalized_robustness_in_1e15": [g.floor(UNIT), g.upper(UNIT)],
                "standard_robustness_in_1e15": [s.floor(UNIT), s.upper(UNIT)],
                "component_counts": components,
            }
        )
    slope, _, _ = solve(236)
    return {
        "scope": "Local fraction and behavior robustness for ideal CHSH strings on a shared question pair. Pretrial state resources are a separate assumption.",
        "middle_ppm": bounds,
        "through_1615_width_at_most_236_upper_in_1e12": probability_limit(slope),
        "eta_236_in_1e15": [
            (ONE - slope * 3).floor(UNIT),
            (ONE - slope * 3).upper(UNIT),
        ],
        "finite_checks": rows,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", type=Path, help="new file for the audited checks")
    cli.add_argument(
        "--independent",
        action="store_true",
        help="also send every constructed decomposition to the standalone checker",
    )
    cli.add_argument(
        "--width",
        type=int,
        help="export exact signed mixture for a positive width",
    )
    cli.add_argument("--export", type=Path)
    a = cli.parse_args()
    if a.width is not None or a.export:
        if not a.export or not a.width or a.write or a.independent:
            cli.error("use --width M --export NEW.json")
        data = certificate(a.width)
        with a.export.open("x") as f:
            json.dump(
                data,
                f,
                indent=2,
                sort_keys=True,
            )
            f.write("\n")
        return
    d = audit(a.independent)
    raw = (json.dumps(d, sort_keys=True, indent=2) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as f:
            f.write(raw)
    else:
        check(raw == FILE.read_bytes(), "shared-setting report drift")
    print(
        "Exact signed weights and matching witnesses at",
        len(d["finite_checks"]),
        "widths.",
    )
    print(
        "Hit upper at width <=236 through task 1615",
        d["through_1615_width_at_most_236_upper_in_1e12"],
        "/ 10^12",
    )
    print(d["scope"])


if __name__ == "__main__":
    main()
