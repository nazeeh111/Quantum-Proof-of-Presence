"""Lower bound the gain from ordinary looks before the reserved-setting test.

No timing or archive observations. The common reference is a coupled copy
of the same terminal test with only one authorized look by 143 seconds.
"""

import argparse
import hashlib
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import first_passage as walk
from scripts import rank_budget as rank
from scripts.edgeworth import ERROR, Bound, W, exponential
from scripts.power import ETA, TICK, pi_factor, require, sqrt_grid

RATE = 250_000
N = 143 * RATE
B = 10
START = 137 * RATE - B
# 120 intervals of 50 ms, or the nested grid with half as many looks.
FINE = 12_500
K = 4096
U = walk.U
SCALE = 10**12
OUT = ROOT / "results/late-grid.json"


def down(z):
    return Q(math.floor(z * SCALE), SCALE)


def up(z):
    return -down(-z)


def scaled(x):
    return [math.floor(x[0] * SCALE), math.ceil(x[1] * SCALE)]


def tilt(value):
    """U times exp(-value/TICK) with absolute integer error at most three."""
    require(5 * abs(value) <= TICK, "increment size")
    q = U
    for j in range(32, 0, -1):
        q = U + (-value * q) // (TICK * j)
    return q


def coeff(r):
    """Transform numerators and denominators, including the correlated difference."""
    d = 16 + r * r
    return (
        (16 * (16 - r * r), -128 * r, d * d),
        (16 * (32 - r * r), -192 * r, d * (64 + r * r)),
        (128 * (64 - 12 * r * r), 128 * r * (r * r - 48), d**3),
        (64 * (128 - 16 * r * r), 64 * r * (r * r - 80), d * d * (64 + r * r)),
    )


def enclose(v, k):
    """Real Fourier moment in units U, divided by the period, with both tails."""
    min_pi, max_pi = walk.PI
    tail = (Q(4, K), Q(4, K), Q(16, K * K), Q(8, K * K))[k] / min_pi
    pad = Q(1, 10**10)
    alias = Q(1, 10**7)
    f = Q(v, U)
    # Use both period endpoints, including for a possibly negative partial sum.
    lower = min((f - pad) / (8 * pi) for pi in walk.PI) - tail - alias
    upper = max((f + pad) / (8 * pi) for pi in walk.PI) + tail
    require(upper >= 0 and max_pi < 4, "moment bound")
    return max(Q(0), down(lower)), up(upper)


def arithmetic(p, ticks):
    walk.constants()
    length = N - B - START
    require(K == 4096 and U == 10**30 and 0 < length <= 1_500_000, "numeric range")
    require(len(p) == len(ticks) == 24 and min(p) > 0 and sum(p) == 1, "law")
    require(
        walk.one_second(p, ticks, Q(1)) < 1 and walk.one_second(p, ticks, Q(9, 5)) < 1,
        "tilts",
    )
    require(U * 2 < math.factorial(33) * 5**33, "exponential remainder")
    # Step recurrence at modulus one. Bound each tilted characteristic value
    # within (a-3)/U before the power loop. At most 1.5M leaves in the latter.
    a = 10**7
    require(
        600 * K + 4 * len(p) + 10 < a - 3 and (a * length) ** 2 < U,
        "fixed-point products",
    )
    require(Q((2 * K + 1) * (2 * a * length + 8), U) < Q(1, 10**10), "sum error")
    # Alias bound, including negative as well as positive translates.
    require(25 < 8 * walk.PI[0] and 8 * walk.PI[1] < 26, "period")
    r = exponential(-Q(5))[1]
    v, w = r**5, r**4
    require(27**2 * v * (1 + v) / (1 - v) ** 3 + w / (1 - w) < Q(1, 10**7), "wrapping")


def short_moments(p, ticks):
    """Damped periodic sums over all 120 suffix lengths. Only integer products."""
    arithmetic(p, ticks)
    n = (N - B - START) // FINE
    require(n == 120 and n * FINE == N - B - START, "fine grid")
    sums = [[0, 0, 0, 0] for _ in range(n)]
    phases = [walk.phase(-x, 1) for x in ticks]
    values = [
        (tilt(x) * mass.numerator // mass.denominator, 0)
        for mass, x in zip(p, ticks, strict=True)
    ]
    for r in range(K + 1):
        if r:
            values = [walk.mult(a, b) for a, b in zip(values, phases, strict=True)]
        parts = tuple(map(sum, zip(*values, strict=True)))
        step = walk.power(parts, FINE)
        z = step
        weight = 1 if r == 0 else 2
        rational = coeff(r)
        for j, row in enumerate(sums):
            if j:
                z = walk.mult(z, step)
            for i, (x, y, d) in enumerate(rational):
                row[i] += weight * ((z[0] * x - z[1] * y) // d)
    return [tuple(enclose(v, k) for k, v in enumerate(row)) for row in sums]


def moment_side(moments, step_mean, upper):
    """One directed side of the Spitzer recursions. All inputs are nonnegative."""
    rnd = up if upper else down
    A = [Q(0)] + [v[0][upper] for v in moments]
    Bm = [Q(0)] + [v[1][not upper] for v in moments]
    paired = [Q(0)] + [v[1][upper] for v in moments]
    gap = [Q(0)] + [v[3][upper] for v in moments]
    C = [Q(0)] + [v[2][upper] for v in moments]
    require(
        min(A + Bm + paired + gap + C) >= 0 and max(Bm + paired) < 1 and step_mean > 0,
        "nonnegative recurrence",
    )
    D, F, V, Csum = [Q(0)], [Q(1)], [Q(0)], [Q(0)]
    # f decreases with b. At fixed a-b, v increases with b, so evaluate
    # the whole v formula at the same endpoint of each b interval.
    laplace = [Q(1)]
    height = Q(0)
    for j in range(1, len(A)):
        D.append(rnd(D[-1] + A[j] / j))
        Csum.append(rnd(Csum[-1] + C[j] / j))
        F.append(rnd(sum((1 - Bm[i]) * F[j - i] for i in range(1, j + 1)) / j))
        height = rnd(height + (paired[j] + gap[j]) / j)
        laplace.append(
            rnd(sum((1 - paired[i]) * laplace[j - i] for i in range(1, j + 1)) / j)
        )
        V.append(max(Q(0), height + laplace[j] - 1))
    m = len(moments)
    second = rnd(Csum[m] + sum((A[i] / i) * D[m - i] for i in range(1, m + 1)))
    mixed = rnd(sum((step_mean + A[i] / i) * V[m - i] for i in range(1, m + 1)))
    return D[m], F[m], V[m], second, mixed


def density(bound, gate):
    """Affine lower bound at x = gate - prefix, for -6 <= x <= 8."""
    t = Q(184, 100)
    c = Q(732, 10000)
    worst_skew = 1 - bound.gamma[1] / 3
    zlo = bound.on_left(gate + 6 + 2 * W)[0]
    zhi = bound.on_left(gate - 8 - 2 * W)[1]
    require(zlo > Q(84, 100) and zhi < Q(299, 100), "CDF interval")
    require(
        worst_skew * pi_factor()[0] * exponential(-t * t / 2)[0] > c, "tangent height"
    )
    require(
        worst_skew * pi_factor()[0] * exponential(Q(-1, 2))[0]
        > c * (1 + t * (t - Q(84, 100))),
        "extension to -0.84",
    )
    # On [-3,-1] the Gaussian density is convex. Where the line is
    # negative its sign suffices. On [-1,-.84] use the preceding check.
    l, h = sqrt_grid(bound.var)
    gap = bound.mean - gate
    q = c * t / bound.var
    lo = c * (1 + t * (t - gap / l)) / h
    hi = c * (1 + t * (t - gap / h)) / l
    require(gap > 0 and 0 < lo <= hi <= 8 * q, "right truncation")
    pad = 4 * W * hi + 2 * ERROR
    # Under the 9/5 tilt, both u and u^2 are <= exp(9u/5) for u>=0.
    loss = (hi + 6 * q + q / 2) * exponential(-Q(18, 5))[1] ** 3
    return lo, hi, q, pad, loss


def improvement(moments, step_mean, profile):
    lower = moment_side(moments, step_mean, False)
    upper = moment_side(moments, step_mean, True)
    a, _, slope, pad, loss = profile
    require(
        all(x <= y for x, y in zip(lower, upper, strict=True)) and a > slope,
        "interval orientation",
    )
    _, F, V, second, _ = lower
    mixed = upper[4]
    cost = pad * (1 - F) + 2 * W * slope * moments[-1][0][1] + loss
    saving = (a - slope) * V + slope * (second / 2 - mixed) - cost
    result = {
        k: scaled(v)
        for k, v in zip(
            (
                "mean_drawdown",
                "laplace",
                "mean_extra_width",
                "second_drawdown",
                "mixed",
            ),
            zip(lower, upper, strict=True),
            strict=True,
        )
    }
    result.update(
        ordinary_looks=len(moments) + 1,
        gain_lower=math.floor(saving * SCALE),
        error_cost_upper=math.ceil(cost * SCALE),
    )
    return result, down(saving)


def proof():
    p, ticks, gate = walk.model()
    require(
        rank.proof() == json.loads(rank.OUT.read_bytes()), "terminal-only certificate"
    )
    require(
        tuple(p) == rank.c.P
        and ticks == rank.c.finish.TICKS
        and gate * TICK == rank.GATE,
        "common inputs",
    )
    require(rank.continuation(B, rank.LIGHT) >= 18, "loss path")
    prefix = Bound(p, ticks, START)
    profile = density(prefix, gate)
    base = down(1 - rank.band(N - B, rank.LIGHT, B, True)[1])
    require(base < ETA, "expected one-look gap")
    moments = short_moments(p, ticks)
    raw = [[scaled(z) for z in row] for row in moments]
    stamp = hashlib.sha256(json.dumps(raw, separators=(",", ":")).encode()).hexdigest()
    out = {}
    for stride in (1, 2):
        row, gain = improvement(
            moments[stride - 1 :: stride], FINE * stride * rank.c.MEAN, profile
        )
        success = base + gain
        row.update(
            step_slots=FINE * stride,
            success_lower=math.floor(success * SCALE),
            qualifies=success >= ETA,
        )
        out[str(50 * stride)] = row
    return {
        "scope": "Independent honest law P. Nominal acquisition only. One attempt at 2^-64, total standard robustness 480. No empirical outcomes.",
        "prefix": prefix.record,
        "last_slot": N,
        "gate_ticks": rank.GATE,
        "suffix_pairs": B,
        "reserve_bits": 22,
        "scale": SCALE,
        "frequency_limit": K,
        "moment_sha256": stamp,
        "one_look_success_lower": math.floor(base * SCALE),
        "grids_ms": out,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--save", type=Path)
    a = p.parse_args()
    result = proof()
    raw = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if a.save:
        with a.save.open("x") as f:
            f.write(raw)
    else:
        require(OUT.read_text() == raw, "different certificate")
    print(raw, end="")


if __name__ == "__main__":
    main()
