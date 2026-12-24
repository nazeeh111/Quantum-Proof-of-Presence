"""A clipped shot fraction and a power limit for binary task summaries.

Model calculation only. No setting or outcome from the public archive is used.
"""

import argparse
import json
import sys
from fractions import Fraction as F
from math import ceil, comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.task_factors import RISK, need, tick
from scripts.task_power import (
    BITS,
    DISPLAY,
    Q,
    U,
    debit,
    indicator,
    logs,
    masses,
    ratio_upper,
)

OUT = ROOT / "results/task-clip.json"
# Compare the same 100-coordinate law in every row.
CASES = (
    (0, "max", 3, 333, 162),
    (480, "max", 2, 255, 1844),
    (480, "exact", 3, 333, 1650),
)


def value(k, width, d):
    """Local upper 1, lower 1−3d. Width measured in wins above 75."""
    need(
        type(k) is int
        and 0 <= k <= 100
        and type(width) is int
        and width > 0
        and 0 < d < F(1, 3),
        "score",
    )
    return 1 + d * min(1, max(-3, F(k - 75, width)))


def lower_scaled(weights, count, active):
    """C(t,j)*p0^(t-j)*p1^j in units of U, downward."""
    zero = weights[0]
    coefficient = zero**count
    p = sum(weights.values()) - zero
    for j in range(active + 1):
        yield coefficient >> ((count - 1) * BITS)
        if j != active:
            coefficient, rem = divmod(coefficient * (count - j) * p, (j + 1) * zero)
            need(rem == 0, "binomial recurrence")


def convolution(states, steps, cap, divisor):
    out = {}
    for c, w in steps.items():
        for i, v in states.items():
            if (a := c + i) <= cap:
                out[a] = out.get(a, 0) + w * v
    return {k: z for k, v in out.items() if (z := v // divisor) > 0}


def before(weights, t, cap):
    """Jump to just before the first possible crossing.

    Condition on nonzero deficiencies. Terms above the cap can never hit.
    The integer error allowance covers the initial mixing and all roundings.
    """
    active = {c: p for c, p in weights.items() if c > 0}
    need(t > 0 and cap >= 0 and weights[0] > 0 and active, "deficit support")
    jmax = min(t, cap // min(active))
    div = sum(active.values())
    conditional = {0: U}
    mixture = {}
    for j, a in enumerate(lower_scaled(weights, t, jmax)):
        for key, count in conditional.items():
            mixture[key] = mixture.get(key, 0) + ((a * count) >> BITS)
        if j < jmax:
            conditional = convolution(conditional, active, cap, div)
    # <= cap+1 output floors per convolution, <= cap+1 floors per mixture
    # term and one scalar binomial floor per term, weighted by at most one.
    error = (2 * jmax + 1) * (cap + 1) + (jmax + 1)
    return mixture, error, jmax


def directional(weights, limits, period, cap):
    alive, rounding, jmax = before(weights, period, cap)
    missing = U - sum(weights.values())
    need(missing >= 0, "nonnegative omitted mass")
    curve = []
    hits = 0
    for threshold in limits:
        alive = convolution(alive, weights, cap, U)
        for key in [k for k in alive if k <= threshold]:
            hits += alive.pop(key)
        rounding += cap + 1
        curve.append(hits)
    err = rounding + (period + len(limits)) * missing
    return curve, err, jmax


def power(b, kind, width, milli, nmax, grid=10**12):
    d = F(milli, 1000)
    best = tick(1 + d)
    loss = [best - tick(value(k, width, d)) for k in range(101)]
    least = min(v for v in loss if v > 0)
    need(0 < grid <= least, "quantization")

    def margin(n):
        return n * best - RISK - debit(n, b, 3 * d, kind)

    # A hit requires the all-win score to suffice. Dividing the continuous
    # boundary by t gives a decreasing threshold; exact integer ceiling is
    # equivalent when compared to integer scores.
    t, last = 1, nmax
    need(margin(t) < 0 and margin(last) > 0, "horizon")
    while last - t > 1:
        c = (last + t) // 2
        if margin(c) < 0:
            t = c
        else:
            last = c
    limits = [margin(k) // grid for k in range(last, nmax + 1)]
    cap = max(limits)
    ret = {}
    for name, extra in (("up", grid - 1), ("down", 0)):
        step = {}
        for z, (p, _) in zip(loss, masses(100), strict=True):
            k = (z + extra) // grid
            step[k] = step.get(k, 0) + p
        ret[name] = directional(step, limits, t, cap)
    lower = ret["up"][0]
    hi, err, jmax = ret["down"]
    bands = []
    for n, (l, h) in enumerate(zip(lower, hi, strict=True), last):
        need(0 <= l <= h + err and l <= U, "quantization ordering")
        a = l * DISPLAY // U
        z = min(DISPLAY, ((h + err) * DISPLAY + U - 1) // U)
        bands.append([n, a, z])
    i = next((j for j, v in enumerate(bands) if v[1] >= Q * DISPLAY), None)
    need(i is not None and i > 0, "no crossing within calculation horizon")
    return {
        "budget": b,
        "pricing": kind,
        "width": width,
        "stake_thousandths": milli,
        "grid_ticks": grid,
        "maximum_grid_index": cap,
        "nonzero_cutoff": jmax,
        "first_possible": last,
        "final": nmax,
        "error_units": err,
        "error_scale": U,
        "quantile": [next(v[0] for v in bands if v[2] >= Q * DISPLAY), bands[i][0]],
        "near_target": bands[max(0, i - 3) : i + 2],
    }


def upper_risk(n, b, r, kind):
    if kind == "exact" or not b:
        need(n * r <= b, "constant feasible allocation")
        return F(1, 1 << 64)
    y = 64 * logs(2)[0] - ratio_upper(n, b, r, F(1), "max")
    need(0 < y < 45, "expected negative exponent")
    v = F(1)
    for j in range(200, 0, -1):
        v = 1 + v * y / j
    return 1 / v


def test_mass(n, k, p, q):
    # Independent success and failure masses with a common denominator.
    denom = p.denominator * q.denominator
    a = p.numerator * q.denominator
    b = q.numerator * p.denominator
    scale = denom**n
    return (
        F(sum(comb(n, j) * a ** (n - j) * b**j for j in range(k)), scale),
        F(comb(n, k) * a ** (n - k) * b**k, scale),
    )


def binary_limit(n, b, r, k, kind):
    """Finite testing inequality on all histories that select a binary factor."""
    yes, no = indicator(100)
    h = F(3, 4) * (1 + r)
    need(0 < h < F(yes, U), "likelihood ordering")
    risk = upper_risk(n, b, r, kind)
    q_before, q_at = test_mass(n, k, h, 1 - h)
    p_before_hi, p_at_hi = test_mass(n, k, 1 - F(no, U), 1 - F(yes, U))
    _, p_at_lo = test_mass(n, k, F(yes, U), F(no, U))
    delta = risk - q_before
    bound = p_before_hi + (p_at_hi if delta >= 0 else p_at_lo) * delta / q_at
    need(0 < bound < Q, "inconclusive binary comparison")
    return {
        "n": n,
        "required_at_least": n + 1,
        "budget": b,
        "pricing": kind,
        "coefficient": str(r),
        "miss_cut": k,
        "upper": ceil(DISPLAY * bound),
    }


def calculate():
    fixed = [
        binary_limit(190, 0, F(0), 3, "max"),
        binary_limit(1898, 480, F(241, 800), 15, "max"),
        binary_limit(1754, 480, F(480, 1754), 14, "exact"),
    ]
    comparisons = []
    for item, baseline in zip(CASES, fixed, strict=True):
        r = power(*item, grid=250 * 10**9 if item[2] == 2 else 10**12)
        need(r["quantile"][0] == r["quantile"][1], "unresolved quantile")
        need(
            (r["budget"], r["pricing"]) == (baseline["budget"], baseline["pricing"]),
            "different premises",
        )
        z = baseline["required_at_least"] - r["quantile"][-1]
        need(z > 0, "not separated")
        print(item, r["quantile"], r["near_target"], "minimum lead", z, flush=True)
        comparisons.append({"clipped": r, "binary": baseline, "minimum_lead": z})
    return {
        "probability_unit": DISPLAY,
        "scope": "Post-evaluation ideal 100-shot law, no measurement",
        "target": str(Q),
        "comparisons": comparisons,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", type=Path)
    a = p.parse_args()
    body = (json.dumps(calculate(), sort_keys=True, indent=2) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as h:
            h.write(body)
    else:
        need(body == OUT.read_bytes(), "clipping results changed")


if __name__ == "__main__":
    main()
