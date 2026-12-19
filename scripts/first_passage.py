"""Acquisition deadlines for the SAME fixed score under different look schedules.

Exact rational enclosures and fixed-point complex arithmetic. This file uses no
measured records, random draws, fitted clock costs or verifier implementation.
See paper/passage.tex for the argument, including the cyclic shift identity.
"""

import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import deadline as d
from scripts import local_response as local
from scripts import power as pw
from scripts import power_limits as limits
from scripts.edgeworth import (
    ERROR,
    TICK,
    Bound,
    W,
    ceil_grid,
    exponential,
    floor_grid,
    req,
)

RATE = 250_000
FINE = 5_000
M = 100
K = 300
U = 10**30
ONE = (U, 0)
PAD = 10**12  # absolute complex error 10^-18 at scale U
PI = Q(3141592, 10**6), Q(3141593, 10**6)
PPB = 10**9
LAST = 144
BACK = 24
THETAS = tuple(Q(x, 20) for x in (20, 24, 28, 32, 36, 40, 45))


def model():
    joint = [a / 4 for row in pw.honest()[0] for a in row]
    ticks, slope, hi = d.average(d.DATA["average"])
    req(hi == 4 * 10**10 and slope == 53037797200000, "score normalization")
    gate = 64 * d.LN2 + Q(480 * slope, TICK)
    req(gate * TICK == 69819562211836544, "full debit and upper log tick")
    return joint, ticks, gate


def mult(a, b):
    x, y = a
    s, t = b
    return ((x * s - y * t) // U, (x * t + y * s) // U)


def power(z, k):
    """Positive integer power as a binary product tree with k leaves."""
    req(type(k) is int and k >= 1, "positive exponent")
    if k == 1:
        return z
    h = power(z, k // 2)
    return mult(h, h) if k % 2 == 0 else mult(mult(h, h), z)


def phase(tick, odd):
    """Taylor through degree 32 at one sixty-fourth the angle, then square."""
    num, den = tick * odd, TICK * 4 * 64
    req(2 * abs(num) <= den, "Taylor radius")
    x, y = ONE
    for k in range(32, 0, -1):
        x, y = U + (-num * y) // (k * den), (num * x) // (k * den)
    return power((x, y), 64)


def characteristic(p, ticks, odd):
    den = math.lcm(*(t.denominator for t in p))
    x = y = 0
    for prob, val in zip(p, ticks, strict=True):
        a, b = phase(val, odd)
        mass = den * prob.numerator // prob.denominator
        x += a * mass
        y += b * mass
    return (x // den, y // den)


def constants():
    """Check the uniform error budgets used in the Taylor and product trees."""
    req(U < 2**33 * math.factorial(33), "Taylor remainder under one unit")
    # Horner error < 5 units. Multiplying approximate unit-disc values adds
    # < 2 units for floors and < 1 for the error product. A product of k
    # phases has error <= 8k-3. Averaging adds < 2 after 64 leaves.
    req(8 * 64 - 3 + 2 <= 600 - 3, "one-slot error")
    req((600 * BACK * RATE) ** 2 < U and 600 * BACK * RATE < PAD, "power error")
    lo, hi = pw.pi_factor()
    req(2 * PI[0] * hi**2 < 1 < 2 * PI[1] * lo**2, "pi enclosure")
    req(4 * PI[0] > Q(25, 2), "triangle radius")
    # Density derivatives on [-3,3] and [-3,-1.85].
    req(hi < Q(2, 5), "peak density")
    req(
        hi * exponential(-Q(1, 2))[1] + Q(8, 1000) * 30 * hi / 6 < Q(26, 100),
        "curvature",
    )
    z = Q(185, 100)
    req(
        (z + Q(8, 1000) * 30 / 6) * hi * exponential(-z * z / 2)[1] < Q(14, 100),
        "left curvature",
    )
    req(Q(8, 1000) * 36 / 6 < 1, "increasing corrected CDF")
    req(Q(26, 100) * 3**2 / 2 > 1, "far right extension")


def triangle(p, ticks):
    """Bound E of the periodic triangle at 100 fine and 8 coarse partial sums.

    Frequencies are odd / 4 radians per nat. All inner sums use integer
    directed rounding. The full omitted series is nonnegative and <= 1/599
    before the 16/pi multiplier. No assumption on a density of the increments.
    """
    req(M * FINE <= BACK * RATE and 8 <= BACK, "exponent coverage")
    req(min(p) > 0 and sum(p) == 1 and K > 0, "triangle inputs")
    fine = [0] * M
    coarse = [0] * 8
    for odd in range(1, 2 * K, 2):
        a = characteristic(p, ticks, odd)
        for size, totals, upper in ((FINE, fine, False), (RATE, coarse, True)):
            base = power(a, size)
            z = base
            for k in range(len(totals)):
                if k:
                    z = mult(z, base)
                v = U - z[0]
                req(-PAD <= v <= 2 * U + PAD, "characteristic function")
                if upper:
                    totals[k] -= (-v - PAD) // (odd * odd)
                else:
                    totals[k] += max(0, v - PAD) // (odd * odd)
    return (
        [floor_grid(Q(16 * a, U) / PI[1]) for a in fine],
        [ceil_grid(16 * (Q(a, U) + Q(1, 2 * K - 1)) / PI[0]) for a in coarse],
    )


def one_second(p, ticks, theta):
    """Upper bound on E exp(-theta * Y) for a one-second honest sum Y."""
    w = sum(
        a * exponential(-theta * Q(t, TICK))[1] for a, t in zip(p, ticks, strict=True)
    )
    return exponential(RATE * (w - 1))[1]


def endpoint(p, ticks, gate, n):
    """Use the lower CDF at the highest non-crossing tick."""
    law = Bound(p, ticks, n)
    cut = gate - Q(1, TICK)
    req(law.on_left(cut - 2 * W)[0] > 1, "positive skew correction")
    return 1 - law.cdf(cut, False)


def fine_grid(p, ticks, gate, lower, rates):
    """Keep only the past 2 s of looks, including the left endpoint."""
    n = 7220 * FINE
    head = Bound(p, ticks, n - M * FINE)
    mu = head.mean / (n - M * FINE)
    r = M * FINE * mu
    deficit = sum(
        max(Q(0), t - i * FINE * mu) / (2 * i) for i, t in enumerate(lower, 1)
    )
    req(len(lower) == M and rates[Q(9, 5)] < 1, "suffix coverage")
    s_lo, s_hi = pw.sqrt_grid(head.var)
    req((head.mean - gate - 2 * W) / s_hi >= Q(185, 100), "left region")
    # E max = r + E drawdown. The reversed exponential bound gives
    # E drawdown <= 5/9. The argument Z below already includes the 2w shift.
    base = gate + 2 * W - head.mean - r
    req(base < 0, "sign of numerator")
    eta = 2 + (base - deficit) / s_hi
    req(-Q(1, 10) <= 2 + (base - Q(5, 9)) / s_lo <= eta < 0, "Taylor center")
    # H(-2) and H'(-2). Bound the quadratic from below everywhere so it
    # also dominates the CDF to the left of the central inversion region.
    lo, hi = pw.pi_factor()
    a, b = exponential(Q(-2))
    h0 = pw.normal(Q(2), True) + head.gamma[1] * hi * b / 2
    dl, dh = lo * a, hi * b * (1 + head.gamma[1] / 3)
    beta = Q(14, 100)
    req(dl > beta / 10, "increasing Taylor polynomial in the mean")
    far = head.mean - Q(299, 100) * s_lo - 2 * W
    req(
        head.cdf(far, True)
        < Q(2, 1000)
        < Q(1, 100)
        < pw.normal(Q(2), False) - dh**2 / (2 * beta),
        "far left extension",
    )
    # The polynomial is increasing in E[Z+2] on [-0.1,0], so insert its
    # upper bound. Var(max) <= Var(sum) by opposite monotonicity.
    variance = Q(M * FINE, n - M * FINE)
    miss = h0 + dl * eta + beta * (eta**2 + variance) / 2 + ERROR
    req(1 - miss > pw.ETA, "insufficient early-stopping power")
    return {
        "slots": n,
        "prefix": head.record,
        "suffix_looks": M + 1,
        "drawdown_lower_1e9": math.floor(deficit * PPB),
        "mean_offset_upper_1e9": math.ceil(eta * PPB),
        "success_lower_1e9": math.floor((1 - miss) * PPB),
    }


def coarse_grid(p, ticks, gate, upper, rates):
    """Bound a final hit plus paths whose last hit is strictly earlier."""
    rho = rates[Q(1)]
    req(rho < 1, "exponential decay")
    final = endpoint(p, ticks, gate, LAST * RATE)
    early = rho ** (BACK + 1)
    extra = 0
    groups = []
    inv_e = exponential(Q(-1))[1]
    far = exponential(Q(-5, 2))[1] ** 5
    req(len(upper) == 8, "coarse moment coverage")
    for j in range(1, BACK + 1):
        n = (LAST - j) * RATE
        head = Bound(p, ticks, n)
        s = pw.sqrt_grid(head.var)[0]
        # Both signs at the left endpoint, with a tick to handle equality.
        z = head.on_left(gate + 2 * W)[0]
        req(head.on_left(gate - Q(1, TICK) - 2 * W)[1] <= 2, "local density range")
        derivative = Q(101, 100) * pw.pi_factor()[1] * exponential(-z * z / 2)[1] / s
        rem = 2 * ERROR + (4 * W + Q(1, TICK)) * derivative
        moment = inv_e * rho**j
        if j <= len(upper):
            partial = (upper[j - 1] - j * RATE * head.mean / n) / 2
            tail = far * (rho**j + rates[Q(-1)] ** j)
            moment = min(moment, partial + tail)
        req(moment > 0, "positive part")
        moment2 = min(4 * inv_e**2 * rates[t] ** j / t**2 for t in THETAS)
        add = (
            rem * rho**j
            + derivative * moment / j
            + Q(26, 100) * moment2 / (2 * j * head.var)
        )
        extra += add
        groups.append(
            {
                "seconds": j,
                "positive_part_upper_1e9": math.ceil(moment * PPB),
                "square_upper_1e9": math.ceil(moment2 * PPB),
                "last_hit_upper_1e12": math.ceil(add * 10**12),
            }
        )
    total = final + early + extra
    req(total < pw.ETA, "inconclusive whole-second bound")
    return {
        "slots": LAST * RATE,
        "final_upper_1e9": math.ceil(final * PPB),
        "early_upper_1e9": math.ceil(early * PPB),
        "last_hits_upper_1e9": math.ceil(extra * PPB),
        "success_upper_1e9": math.ceil(total * PPB),
        "terms": groups,
    }


def common_cover(p, ticks):
    """Shared witness for every inversion in the first-passage proof."""
    rows = []
    for lo, hi, i, j in ((8, 101, 0, 16), (101, 348, 0, 21), (348, 18000, 12, 18)):
        step = Q(abs(ticks[i] - ticks[j]), TICK)
        dist = min(lo * step, 6 - hi * step)
        margin = 30_000_000 * p[i] * p[j] * dist**2
        req(dist > 0 and margin >= 100, "common frequency interval")
        rows.append([lo, hi, i, j, math.floor(margin * 100)])
    return rows


def proof():
    constants()
    p, ticks, gate = model()
    lower, upper = triangle(p, ticks)
    rates = {theta: one_second(p, ticks, theta) for theta in (*THETAS, Q(-1))}
    fine = fine_grid(p, ticks, gate, lower, rates)
    coarse = coarse_grid(p, ticks, gate, upper, rates)
    # Recheck the 137 s comparison and its local representation. The
    # more recent bound through 139 s would be too loose to join.
    local.prove()
    prior = limits.signature()["general_nonsignaling"]
    req(prior["n"] == 137 * RATE, "coverage of previous converse")
    # Above that point the finite-frequency hypotheses hold throughout by
    # monotonicity, and the worst lower CDF occurs at the largest n.
    start = Bound(p, ticks, prior["n"])
    req(start.on_left(gate + 2 * W)[0] > 1, "left endpoint range")
    end_n = 1449 * RATE // 10
    terminal = endpoint(p, ticks, gate, end_n)
    req(
        Q(prior["success_upper_1e6"], 10**6) <= terminal < pw.ETA, "endpoint comparison"
    )
    existing = d.deadline(p, ticks, 53037797200000, 145)
    req(existing["success_lower_1e9"] > pw.ETA * PPB, "145 s attainment")
    return {
        "scope": "One fixed average under the specified independent law, acquisition only. Full 480-unit charge and one registered start.",
        "gate_ticks": int(gate * TICK),
        "common_cover_margin_floor_1e2": common_cover(p, ticks),
        "odd_frequencies": K,
        "triangle_moment_scale": 10**12,
        "fine_lower": [int(t * 10**12) for t in lower],
        "coarse_upper": [int(t * 10**12) for t in upper],
        "one_second_mgf_upper_1e12": {
            str(t): int(a * 10**12) for t, a in rates.items()
        },
        "fine": fine,
        "coarse": coarse,
        "endpoint": {
            "previous_success_upper_1e6": prior["success_upper_1e6"],
            "from_slots": prior["n"],
            "through_slots": end_n,
            "success_upper_1e9": math.ceil(terminal * PPB),
        },
        "whole_seconds_sufficient": 145,
        "terminal_145_lower_1e9": existing["success_lower_1e9"],
    }


if __name__ == "__main__":
    print(json.dumps(proof(), indent=2))
