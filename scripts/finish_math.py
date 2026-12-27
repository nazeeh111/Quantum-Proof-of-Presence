"""Certified finite horizon with a predictable switch to fresh settings.

All proof decisions and Bellman recurrences are integer operations. The ideal
routing law has independent win bits. The security argument does not assume
that law. See docs/finish.md for the scope of each optimization.
"""

import argparse
import math
import sys
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import UNIT, ceiling, digest, log_tick, require, wire
from scripts import ordered_power as old

RATE = F(191, 1250)
GATE = 64 * log_tick(2, 1, True)
TOLL = 480 * int(RATE * UNIT)
END = 5433
TAIL = 6
LIMIT = 930
B = 84
M = 1 << B
SCALE = 10**12
TARGET = 977250000000
STEPS = 20
CUT = 18
REPORT = ROOT / "results/finish.json"


@lru_cache
def coefficients():
    u, v, h = [check.ln_bounds(a) for a in (1 + RATE / 2, 1 - 3 * RATE / 2, F(2))]
    require(h[1] * 64 == GATE and (RATE * UNIT).denominator == 1, "threshold scale")
    a, b = 1 / (2 + RATE), 3 / (2 - 3 * RATE)
    den = math.lcm(a.denominator, b.denominator)
    require(u[0] > 0 > v[1], "log signs")
    return u, v, h, int(a * den), int(b * den), den


def margin(t, j):
    u, v, *_ = coefficients()
    return (t - j) * u[0] + j * v[0] - GATE - TOLL


def majorant(t, j):
    """Upper ticks for the best real stake, including the exact 64 log(2)."""
    u, v, h, a, b, d = coefficients()
    if t - 4 * j <= 960:
        return -64 * h[0]
    deriv = (t - j) * a - j * b - 480 * d
    curvature = 9 * (t - j) + 144 * j
    return (
        (t - j) * u[1]
        + j * v[1]
        - 64 * h[0]
        - TOLL
        + ceiling(32 * UNIT * deriv**2, curvature * d * d)
    )


def exp_fixed(v, upper, steps=STEPS):
    """Enclose exp(v/UNIT) for nonpositive v by dyadic squaring."""
    require(-CUT * UNIT <= v <= 0 and 1 << steps > CUT, "exp range")
    base = (1 << steps) * UNIT
    if upper:
        x = ceiling(base * M, base - v)
        for _ in range(steps):
            x = (x * x + M - 1) >> B
    else:
        x = (base + v) * M // base
        for _ in range(steps):
            x = x * x >> B
    return x


def terminal(v, d, upper):
    """Mass and number of favorable leaves, conditional on this prefix."""
    if v >= 0:
        return M, None
    if v <= -CUT * UNIT or d == 0:
        return 0, 0
    fair = exp_fixed(v, upper)
    if d is None or d * 3 >= B:
        require(upper, "uncapped terminal precision is an upper relaxation")
        return fair, None
    step = 1 << (B - d * 3)
    count = fair // step
    return step * count, count


def price(n, *, upper, window=TAIL, fixed=None, ideal=False, limit=LIMIT):
    """Backward super/subsolution. An upper row may use a different stake in every cell."""
    require(0 < n <= END + 1 and 0 <= window <= n and 0 < limit <= LIMIT, "horizon")
    require(fixed is None or 0 <= fixed <= n, "suffix length")
    require(not ideal or upper, "relaxation")
    if limit <= n:
        require(majorant(n, limit) <= -CUT * UNIT, "loss tail")
    p = old.LOW
    error = old.SCALE - 1 if upper else 0
    values = [0] * (limit + 1)
    policy = []
    skipped = 0
    u, v, *_ = coefficients()
    for t in range(n, -1, -1):
        remaining = n - t
        # These states already pass with the executable fixed stake.
        sure = min(limit, t + 1, max(0, (t * u[0] - GATE - TOLL) // (u[0] - v[0]) + 1))
        values[:sure] = [M] * sure
        permit = (
            remaining == fixed if fixed is not None else (upper or remaining <= window)
        )
        for j in range(sure, min(t + 1, limit)):
            onward = (
                p * values[j] + (old.SCALE - p) * values[j + 1] + error
            ) >> old.GRID
            if upper:
                x = majorant(t, j)
                if x <= -CUT * UNIT:
                    # Do not assume the quadratic bound is itself monotone.
                    # The exact maximum decreases with the number of losses.
                    skipped += 1
                    for k in range(j, min(t + 1, limit)):
                        values[k] = (
                            p * values[k] + (old.SCALE - p) * values[k + 1] + error
                        ) >> old.GRID
                    break
            else:
                x = margin(t, j)
            if x < 0 and not permit:
                values[j] = onward
                continue
            leaf, count = terminal(x, None if ideal else remaining, upper)
            if fixed is not None and remaining == fixed:
                # A prespecified final look commits even when all favorable
                # leaves have disappeared. No later Bell scores are available.
                values[j] = leaf
            else:
                values[j] = max(leaf, onward)
            if not upper and x < 0 and count and (leaf > onward or remaining == fixed):
                policy.append([remaining, j, count])
    # Absolute TV via slotwise coupling. At most one switch is chosen, so
    # one uniform reward truncation charge covers every deleted opportunity.
    raw = values[0]
    allowance = ceiling(n * M, old.SCALE)
    if upper:
        allowance += exp_fixed(-CUT * UNIT, True)
    ticks = (
        ceiling((raw + allowance) * SCALE, M)
        if upper
        else ((raw - allowance) * SCALE) // M
    )
    return {
        "slots": n,
        "upper": upper,
        "fixed_suffix": fixed,
        "ideal": ideal,
        "picounits": ticks,
        "initial_units": raw,
        "allowance_units": allowance,
        "skipped_rows": skipped,
        "rules": sorted(policy),
    }


def proof():
    old.law()
    require(majorant(END + 1, LIMIT) <= -CUT * UNIT, "tail guard")
    # Zero suffix permits ordinary Bell looks only.
    earlier = price(5432, upper=True)
    adaptive = price(5433, upper=False)
    generous = price(5430, upper=True, ideal=True)
    one = price(5433, upper=True, fixed=1)
    two = price(5433, upper=True, fixed=2)
    fixed = price(5434, upper=False, fixed=2)
    ordinary = price(5433, upper=True, window=0, fixed=0)
    require(not ordinary["rules"], "upper relaxation")
    upper = [earlier, generous, one, two, ordinary]
    for row in [*upper, adaptive, fixed]:
        require((row["picounits"] < TARGET) == row["upper"], "unresolved deadline")
        print(
            row["slots"],
            row["fixed_suffix"],
            "upper" if row["upper"] else "lower",
            row["picounits"],
            len(row["rules"]),
            "actions",
            flush=True,
        )
    return {
        "scope": "Ideal routed Bell acquisition with a switch to fresh settings. No service or laboratory evidence.",
        "unit_denominator": M,
        "law": old.law(),
        "stake": [RATE.numerator, RATE.denominator],
        "max_losses_excluded_from": LIMIT,
        "cut_nats": CUT,
        "settings_per_trial": 3,
        "scored_through": END,
        "terminal_window": TAIL,
        "target_picounits": TARGET,
        "ordinary_upper": ordinary,
        "any_upper": earlier,
        "any_witness": adaptive,
        "short_prefix_upper": generous,
        "one_upper": one,
        "two_upper": two,
        "two_witness": fixed,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--write", type=Path)
    options = cli.parse_args()
    blob = wire(proof())
    if options.write:
        with options.write.open("xb") as f:
            f.write(blob)
    else:
        require(REPORT.read_bytes() == blob, "finish calculation changed")
    print("Probability certificate", digest(blob))
