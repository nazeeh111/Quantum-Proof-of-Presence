"""Extend the finite power comparison with local witnesses and arbitrary mismatch scores.

Integer/rational verification. The model and interval operations are shared with power.py.
"""

import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import power as pw

INPUTS = json.loads((ROOT / "math/limits.json").read_bytes())
N1 = 164 * 250000
N2 = 137 * 250000


def check_moment(p, q, n, m):
    """Larger likelihood cut grid and Shevtsova (2011), Theorem 1."""
    pw.require(min(q) > 0 and sum(q) == 1, "auxiliary law")
    ticks = [pw.log_ticks(x / y)[1] for x, y in zip(p, q, strict=True)]
    tail, eps, detail = pw.moment_bound(p, ticks, n)
    old = detail.pop("berry_esseen_upper_1e6")
    # eps is a rational upper bound on beta_3/(2 sqrt(n)).
    err = Q("0.3328") * (2 * eps + Q("0.429") * pw.sqrt_grid(Q(1, n))[1])
    cdf = Q()
    for j in range(1, m + 1):
        v = Q(m, j)
        k = 57
        while v > 2:
            k += 1
            v /= 2
        cut = k * pw.log_ticks(Q(2))[0] + pw.log_ticks(v)[0]
        cdf += tail(cut, False) / m
    bound = 1 - cdf + err + Q(1, 128)
    pw.require(bound < pw.ETA, "no separation")
    detail.update(
        grid=m,
        old_error_upper_1e6=old,
        berry_esseen_upper_1e6=math.ceil(err * pw.FINE),
        mean_normal_lower_1e6=math.floor(cdf * pw.FINE),
        success_upper_1e6=math.ceil(bound * pw.FINE),
        comparison_law=list(map(str, q)),
    )
    return detail


def local_laws():
    """z=2 is disagreement with a fair choice of orientation for that y."""
    den = INPUTS["denominator"]
    tables = INPUTS["local_plus"]
    pw.require(
        sum(t[-1] for t in tables) == den and all(t[-1] > 0 for t in tables), "weight"
    )
    out = []
    for x, y in pw.SETTINGS:
        row = [Q(0)] * 6
        for t in tables:
            pw.require(t[x] in pw.BITS and t[2 + y] in range(3), "deterministic row")
            row[3 * t[x] + t[2 + y]] += Q(t[-1], den)
        out.append(row)
    _, neg, _ = pw.boxes(pw.DATA["plus"])
    return out, neg


def general_law(n=N2, coordinates=None):
    """Build a full positive comparison law and a tripartite extension for its majorant."""
    rate = Q(480, n)
    d = pw.D
    if coordinates is None:
        coordinates = INPUTS["general_agreement_coordinates"]
    u0, u1, v0, v1, h0, h1, h2 = [Q(t, INPUTS["denominator"]) for t in coordinates]
    h3 = h0 + h1 + h2 - u0 - v0 - (rate + d / 2) / (1 - d)
    law = []
    for i, (x, y) in enumerate(pw.SETTINGS):
        u, v, h = (u0, u1)[x], (v0, v1)[y], (h0, h1, h2, h3)[i]
        row = [1 - u - v + h, u - h, v - h, h]
        law.append([d / 2 if z == 2 else (1 - d) * row[a + 2 * z] for a, z in pw.CELLS])
    _, neg = local_laws()
    pos = [
        [(t + rate * a) / (1 + rate) for t, a in zip(r, s, strict=True)]
        for r, s in zip(law, neg, strict=True)
    ]
    marg = []
    for i, row in enumerate(pos):
        pw.require(
            min(row) >= 0
            and sum(row) == 1
            and row[2] + row[5] == pos[i ^ 1][2] + pos[i ^ 1][5],
            "extension",
        )
        marg.append([row[a * 3 + b] + row[a * 3 + 2] / 2 for a, b in pw.SETTINGS])
    _, coeff = pw.local_component(marg, None)
    return law, pos, neg, coeff


def signature():
    honest, _, _ = pw.honest()
    pos, neg = local_laws()
    rate = Q(480, N1)
    q = [
        (1 + rate) * p - rate * k
        for p, k in zip(pw.collapse(pos), pw.collapse(neg), strict=True)
    ]
    local = check_moment(pw.collapse(honest), q, N1, 128)
    law, _, _, coeff = general_law()
    general = check_moment(
        [v / 4 for r in honest for v in r], [v / 4 for r in law for v in r], N2, 64
    )
    general["majorant_local_mass"] = list(map(str, coeff))
    return {
        "scope": "Power under the independent model only. One attempt, full 480-unit charge.",
        "local_constant": local,
        "general_nonsignaling": general,
    }


if __name__ == "__main__":
    print(json.dumps(signature(), indent=2))
