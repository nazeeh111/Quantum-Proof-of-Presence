"""All-fixed win-score converses with a time-dependent full allowance.

The outer comparison permits a different constant in each prefix payoff.
The lower witness uses one actual stake. No floating point operations.
"""

import sys
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import UNIT, ceiling, log_tick, require, wire
from scripts import finish_math as fm
from scripts import ordered_power as op

C = F(77, 500)
B = 480
MAX_LOSSES = 950
OUT = ROOT / "results/stake-bounds.json"


@lru_cache(maxsize=1)
def odds():
    values = []
    for x in (1 + C / 2, 1 - 3 * C / 2, F(2)):
        pair = check.ln_bounds(x)
        require(
            all(
                pair[k] == log_tick(x.numerator, x.denominator, bool(k)) for k in (0, 1)
            ),
            "disjoint log implementations",
        )
        values.append(pair)
    return tuple(values)


@lru_cache(maxsize=6000)
def row(t):
    """For t>960, the normalized score is a Bernoulli LR versus q=3/4+240/t."""
    if t <= 2 * B:
        return (0, 0, 0, 0)
    rate = 1 + B * C / t
    lo, hi = check.ln_bounds(rate)
    p0 = F(3 * t + 2 * B, 4 * t) * (1 + C / 2) / rate
    return t * lo, t * hi, p0.numerator, p0.denominator


def above(t, j):
    """Upper log margin in ticks, maximizing the constant stake separately here."""
    win, loss, h = odds()
    if t - 4 * j <= 2 * B:
        return -64 * h[0]
    low, _, num, den = row(t)
    w = t - j
    margin = win[1] * w + loss[1] * j - low - 64 * h[0]
    # Gap = t KL(w/t || num/den). Bound by chi-square, or the larger
    # endpoint second derivative divided by two for interior frequencies.
    sq = (w * den - t * num) ** 2
    q = t * num * (den - num)
    drift = ceiling(UNIT * sq, q)
    if j:
        r = max(
            ceiling(UNIT * sq, 2 * q),
            ceiling(UNIT * t * sq, 2 * w * j * den**2),
        )
        drift = min(drift, r)
    return margin + drift


def below(t, j):
    win, loss, h = odds()
    if t <= 2 * B:
        return -64 * h[1] + (t - j) * win[0] + j * loss[0] - t * win[1]
    return (t - j) * win[0] + j * loss[0] - 64 * h[1] - row(t)[1]


def payable(t, j, d):
    x = below(t, j)
    if x >= 0 or x <= -fm.CUT * UNIT or not d:
        return 0
    return fm.terminal(x - 40, d, False)[1] if x > -fm.CUT * UNIT + 40 else 0


def solve(n, suffix, upper):
    require(
        (n, suffix, upper)
        in (
            (5411, True, True),
            (5412, True, False),
            (5438, False, True),
            (5439, False, False),
        ),
        "registered analytical horizon",
    )
    require(above(n, MAX_LOSSES) <= -fm.CUT * UNIT, "loss cap")
    # Use the same lower neighbor for nonmonotone policies in both
    # directions. Total variation over all n decisions is at most n/2^64.
    p = op.LOW
    unit = fm.M
    round_up = op.SCALE - 1 if upper else 0
    v = [0] * (MAX_LOSSES + 1)
    rules = []
    win, loss, h = odds()
    for t in range(n, -1, -1):
        d = n - t
        if t <= 960:
            count = 0
        else:
            count = max(
                0, (t * win[0] - row(t)[1] - 64 * h[1]) // (win[0] - loss[0]) + 1
            )
        v[:count] = [unit] * count
        possible = t > 960
        for j in range(count, min(t + 1, MAX_LOSSES)):
            onward = (p * v[j] + (op.SCALE - p) * v[j + 1] + round_up) >> op.GRID
            if not possible:
                v[j] = onward
                continue
            if upper:
                x = above(t, j)
                if x <= (-fm.CUT * UNIT if suffix and d else -1):
                    # The true supremum decreases with j, even if above() does not.
                    possible = False
                    v[j] = onward
                    continue
                leaf = unit if x >= 0 else fm.terminal(x, d, True)[0]
            elif suffix and 1 <= d <= 6:
                k = payable(t, j, d)
                if not k:
                    possible = False
                    v[j] = onward
                    continue
                leaf = k * (unit >> (3 * d))
                if leaf > onward:
                    rules.append([d, j, k])
            else:
                possible = False
                v[j] = onward
                continue
            v[j] = max(onward, leaf)
    charge = ceiling(n * unit, op.SCALE)
    if upper:
        if suffix:
            charge += fm.exp_fixed(-fm.CUT * UNIT, True)
        power = ceiling((v[0] + charge) * fm.SCALE, unit)
    else:
        power = (v[0] - charge) * fm.SCALE // unit
    require((power < fm.TARGET) == upper, "no strict deadline separation")
    print(
        "time-dependent debit",
        n,
        "switch" if suffix else "ordinary",
        "upper" if upper else "lower",
        power,
        len(rules),
        flush=True,
    )
    return {"slots": n, "power_ppt": power, "rules": rules}


def calculate():
    op.law()
    return {
        "fixed_stake": [C.numerator, C.denominator],
        "allowance": B,
        "stake_log_intervals": odds(),
        "switch_upper": solve(5411, True, True),
        "switch_lower": solve(5412, True, False),
        "ordinary_upper": solve(5438, False, True),
        "ordinary_lower": solve(5439, False, False),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--write", type=Path)
    opt = parser.parse_args()
    raw = wire(calculate())
    if opt.write:
        with opt.write.open("xb") as f:
            f.write(raw)
    else:
        require(raw == OUT.read_bytes(), "time-dependent price certificate drift")
        print("Reconstructed four bounds.")
