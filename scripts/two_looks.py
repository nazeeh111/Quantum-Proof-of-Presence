"""Two deterministic looks under the fixed independent honest law.

Both bounds use counts of 4 microsecond slots. The executable uniform
plan adds earlier and later looks without changing the statistic.
"""

import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import first_passage as f
from scripts import power as p
from scripts.edgeworth import ERROR, TICK, Bound, W, exponential, floor_grid, req


def triangles(masses, ticks, gaps):
    """One lower bound on E|Y| per gap. No continuum approximation."""
    req(f.K == 300 and min(gaps) > 0 and max(gaps) <= 6_000_000, "moment range")
    values = [0] * len(gaps)
    for r in range(1, 2 * f.K, 2):
        a = f.characteristic(masses, ticks, r)
        for index, gap in enumerate(gaps):
            x = f.power(a, gap)[0]
            req(abs(x) <= f.U + f.PAD, "real part")
            values[index] += max(0, f.U - x - f.PAD) // (r * r)
    return [floor_grid(Q(16 * v, f.U) / f.PI[1]) for v in values]


def pair(masses, ticks, gate, start, gap, abs_lower):
    """Apply the quadratic CDF majorant to a single independent last block."""
    req(
        start >= 30_000_000 and 0 < gap <= 6_000_000 and start + gap <= 60_000_000,
        "two look positions",
    )
    b = Bound(masses, ticks, start)
    s0, s1 = p.sqrt_grid(b.var)
    req(b.on_left(gate + 2 * W)[0] >= Q(185, 100), "Taylor range")
    r, v = b.mean * gap / start, b.var * gap / start
    # M = max(0,Y), D = max(0,-Y). E[M^2] = E[Y^2]-E[D^2].
    low = (abs_lower - r) / 2
    high = (p.sqrt_grid(v + r * r)[1] - r) / 2
    req(0 < low <= high and r > 0, "drawdown interval")
    var_bound = v - 2 * low * (r + low)
    req(0 <= var_bound < v, "truncation correction")
    placement = gate + 2 * W - b.mean - r
    req(placement < 0, "left of the center")
    eta = 2 + (placement - low) / s1
    req(-Q(1, 10) <= 2 + (placement - high) / s0 <= eta < 0, "mean argument")
    # Same H and outward directions as in the fine-grid calculation.
    a, c = p.pi_factor()
    l, h = exponential(Q(-2))
    H = p.normal(Q(2), True) + b.gamma[1] * c * h / 2
    lower_slope, upper_slope = a * l, c * h * (1 + b.gamma[1] / 3)
    beta = Q(14, 100)
    req(lower_slope > beta / 10, "quadratic derivative")
    endpoint = b.mean - Q(299, 100) * s0 - 2 * W
    req(
        b.cdf(endpoint, True)
        < Q(2, 1000)
        < Q(1, 100)
        < p.normal(Q(2), False) - upper_slope**2 / (2 * beta),
        "left extension",
    )
    miss = H + lower_slope * eta + beta * (eta**2 + var_bound / b.var) / 2 + ERROR
    return {
        "first": start,
        "second": start + gap,
        "gap": gap,
        "triangle_lower_1e12": int(abs_lower * 10**12),
        "negative_part_lower_1e9": math.floor(low * f.PPB),
        "suffix_variance_upper_1e9": math.ceil(var_bound * f.PPB),
        "mean_argument_offset_upper_1e9": math.ceil(eta * f.PPB),
        "success_lower_1e9": math.floor((1 - miss) * f.PPB),
    }


def proof():
    f.constants()
    masses, ticks, gate = f.model()
    # The first pair appends a fractional look at 144.80 s. The second
    # aligns both looks on a uniform clock with only 60 checks to 144.90 s.
    gaps = [200000, 603750]
    lows = triangles(masses, ticks, gaps)
    first = [144 * f.RATE, 59 * gaps[1]]
    pairs = [
        pair(masses, ticks, gate, k, m, a)
        for k, m, a in zip(first, gaps, lows, strict=True)
    ]
    for row, count in zip(pairs, (181, 60), strict=True):
        req(
            row["first"] == (count - 1) * row["gap"]
            and row["second"] == count * row["gap"],
            "uniform alignment",
        )
        req(row["success_lower_1e9"] > p.ETA * f.PPB, "insufficient two-look power")
        row["uniform_looks"] = count
    return {
        "scope": "Two preannounced looks of the same fixed average. Specified independent law. One attempt, full 480 units. Acquisition only.",
        "gate": int(gate * TICK),
        "pairs": pairs,
    }


if __name__ == "__main__":
    print(json.dumps(proof(), indent=2))
