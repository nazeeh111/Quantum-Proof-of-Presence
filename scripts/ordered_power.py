"""Exact deadline checks for a specified asymmetric-loss Bell law.

One upward walk covers all constant stakes and looks simultaneously.
A separate likelihood comparison bounds arbitrary calibrated strategies.
No recorded host clocks or laboratory outcomes enter this calculation.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import UNIT, digest, log_tick, require, wire

BUDGET = 480
END = 5459
STAKE = Q(31, 200)
TARGET = 977_250_000
GRID = 64
SCALE = 2**GRID
MASS = 2**112
LOW = SCALE // 2 + math.isqrt(SCALE**2 // 8)
HIGH = LOW + 1
OUT = ROOT / "results/ordered-power.json"


def law():
    require(
        8 * (2 * LOW - SCALE) ** 2 < 4 * SCALE**2 < 8 * (2 * HIGH - SCALE) ** 2,
        "win probability",
    )
    return [LOW, HIGH, SCALE]


def logs():
    a = 1 + STAKE / 2
    b = 1 - 3 * STAKE / 2
    values = []
    for p in (a, b, Q(2)):
        pair = check.ln_bounds(p)
        require(
            pair
            == tuple(log_tick(p.numerator, p.denominator, up) for up in (False, True)),
            "log ticks",
        )
        values.append(pair)
    return values


def fixed(t, ticks):
    """Least wins needed for the actual paid fixed-point test."""
    (u, _), (v, _), (_, w) = ticks
    require((UNIT * STAKE).denominator == 1 and u > 0 > v, "scales")
    threshold = 64 * w + BUDGET * int(UNIT * STAKE)
    return min(t + 1, (threshold - t * v + u - v - 1) // (u - v))


def bars(n):
    """Certified necessary win counts for any constant stake, 0 through 2/3."""
    ticks = logs()
    (_, u), (_, v), (w, _) = ticks
    gap = 64 * w + BUDGET * int(STAKE * UNIT)
    # For the quadratic upper envelope, f'(c*) = D / den exactly.
    r = 1 / (2 + STAKE)
    s = 3 / (2 - 3 * STAKE)
    den = math.lcm(r.denominator, s.denominator)
    R, S = int(r * den), int(s * den)

    def excluded(t, k):
        if 4 * k <= 3 * t + 2 * BUDGET:
            return True  # Derivative at zero is nonpositive.
        d = k * R - (t - k) * S - BUDGET * den
        # 64*m = 9*k + 144*(t-k).
        return (gap - k * u - (t - k) * v) * (
            9 * k + 144 * (t - k)
        ) * den * den > 32 * UNIT * d * d

    actual = []
    relaxed = []
    for t in range(1, n + 1):
        j = fixed(t, ticks)
        actual.append(j)
        if t < 1000:
            require(
                max(Q(0), (Q(t, 2) - BUDGET) * Q(2, 3)) * UNIT < 64 * w, "early bound"
            )
            lo = t
        else:
            # Any proven exclusion at k covers every count through k.
            # The binary search just locates one. No monotonicity of the
            # relaxed bound is assumed in the certificate.
            lo, hi = 0, j
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if excluded(t, mid):
                    lo = mid
                else:
                    hi = mid
            require(excluded(t, lo), "missing exclusion")
        require(1 <= lo + 1 <= j <= t + 1, "necessary boundary")
        relaxed.append(lo + 1)
    return actual, relaxed


def reach(boundary, prob, upper, scale=MASS, bits=GRID):
    """Convolve the surviving states in integer units. Remove all earlier hits."""
    unit = 1 << bits
    require(0 < prob < unit and scale > 0 and len(boundary) > 0, "recurrence law")
    maximum = max(i - k for i, k in enumerate(boundary, 1))
    if maximum < 0:
        return [0] * len(boundary)
    # More than 'maximum' losses is an irreversible failure at every later
    # look. Dropping that state contributes no future hit probability.
    vec = [scale] + [0] * maximum
    pad = (unit - 1) if upper else 0
    hit = 0
    result = []
    lost = unit - prob
    for t, k in enumerate(boundary, 1):
        limit = min(t, maximum)
        for i in range(limit, 0, -1):
            vec[i] = (vec[i] * prob + vec[i - 1] * lost + pad) >> bits
        vec[0] = (vec[0] * prob + pad) >> bits
        for i in range(t - k + 1):
            hit += vec[i]
            vec[i] = 0
        result.append(hit)
    require(hit <= scale + len(boundary) * (maximum + 1), "rounding budget")
    return result


def binomial_tail(n, k, r, base):
    """Exact point mass at k and strict upper tail, both with denominator base**n."""
    require(0 <= k < n and 0 < r < base, "binomial range")
    # Ascend from k using the exact ratio of consecutive masses.
    q = base - r
    atom = math.comb(n, k) * r**k * q ** (n - k)
    a = atom
    total = 0
    for j in range(k + 1, n + 1):
        a, rem = divmod(a * (n + 1 - j) * r, j * q)
        require(rem == 0, "nonintegral mass")
        total += a
    require(a == r**n and atom + total <= base**n, "tail endpoint")
    return atom, total


def upper_class():
    """Uniform random marked set followed by a finite likelihood inequality."""
    n, m, k, bottom = 5340, 1033, 4506, 2200
    require(
        n > k > bottom > m >= 2 * BUDGET
        and LOW * (bottom - m) > 3 * (SCALE - LOW) * bottom,
        "increasing slope",
    )
    pa, pt = binomial_tail(n, k, LOW, SCALE)
    qa, qt = binomial_tail(n - m, k - m, 3, 4)
    pden = SCALE**n
    qden = 4 ** (n - m)
    z = m - 2 * BUDGET
    partial = sum(Q(z**i, math.factorial(i)) for i in range(241))
    gamma = Q(m, 2 * BUDGET) ** m / partial
    # Multiply by P(k)/Q(k) without cancelling giant rational denominators.
    remaining = gamma * qden / (1 << 64) - qt
    require(0 < remaining < qa, "active likelihood boundary")
    weight = remaining / qa
    value = pt * weight.denominator + pa * weight.numerator
    d = pden * weight.denominator
    # P(K<bottom) <= 2^bottom E[2^-K] < 2^-100.
    require(
        5 * (2 * SCALE - LOW) < 6 * SCALE and (1 << (bottom + 100)) * 3**n < 5**n,
        "lower tail",
    )
    result = (value * 10**12 + d - 1) // d + math.ceil(
        (Q(n, SCALE) + Q(1, 2**100)) * 10**12
    )
    require(result < 1000 * TARGET, "universal upper")
    return {
        "n": n,
        "marked": m,
        "boundary": k,
        "ignored_below": bottom,
        "risk_upper_1e30": math.ceil(gamma * 10**30 / 2**64),
        "honest_strict_tail_upper_1e12": (pt * 10**12 + pden - 1) // pden,
        "comparison_strict_tail_lower_1e30": qt * 10**30 // qden,
        "conditional_acceptance_upper_1e12": result,
    }


def fixed_channels():
    """Both ports carry the measured bit with unequal static transmission."""
    left, right = Q(99, 100), Q(41, 100)
    cosine, sine = Q(12, 13), Q(5, 13)
    require(cosine**2 + sine**2 == 1 and 0 < right < left < 1, "analyzers")
    require((left + right) ** 2 < 2 and left**2 + right**2 > 1, "channel criterion")
    p = Q(1, 2) + (left * cosine + right * sine) / 4
    require(p == Q(3993, 5200), "selected CHSH win law")
    # Win and loss coefficients for c=167/5000, exactly representable in the plan.
    c = Q(167, 5000)
    a, b = 1 + c / 2, 1 - 3 * c / 2
    uw, vw = [check.ln_bounds(f)[0] for f in (a, b)]
    require(
        all(log_tick(f.numerator, f.denominator) == t for f, t in ((a, uw), (b, vw))),
        "channel ticks",
    )
    n = 100_000
    gate = 64 * check.ln_bounds(Q(2))[1] + int(BUDGET * c * UNIT)
    k = (gate - vw * n + uw - vw - 1) // (uw - vw)
    require(0 < k < n * p and k == 76519, "terminal cutoff")
    # Upper bound P(K<k) using the k-1 mass and downward ratios. The
    # omitted terms have successively smaller ratios, so bound geometrically.
    r, s = p.numerator, p.denominator - p.numerator
    j = k - 1
    u = 10**30
    z = math.comb(n, j) * r**j * s ** (n - j) * u
    d = (r + s) ** n
    lo, hi = z // d, (z + d - 1) // d
    l, h = lo, hi
    for _ in range(1500):
        x = j * s
        y = (n - j + 1) * r
        require(0 < x < y, "downward ratio")
        l, h = l * x // y, (h * x + y - 1) // y
        lo += l
        hi += h
        j -= 1
    x, y = j * s, (n - j + 1) * r
    hi += (h * x + y - x - 1) // (y - x)
    ok = (u - hi) * 10**12 // u
    require(0 <= lo <= hi <= u and ok > 1000 * TARGET, "static channels")
    return {
        "efficiencies": [str(left), str(right)],
        "analyzers": [str(cosine), str(sine)],
        "win": str(p),
        "stake": str(c),
        "n": n,
        "minimum_wins": k,
        "endpoint_lower_1e12": ok,
        "endpoint_upper_1e12": 10**12 - lo * 10**12 // u,
        "nominal_ns": n * 4000,
    }


def whole():
    p, q, _ = law()
    print("Checking all constant stakes and earlier looks", flush=True)
    actual, relaxed = bars(END)
    earlier = reach(relaxed[:-1], q, True)
    lower = reach(actual, p, False)
    few = lower[-1] * 10**12 // MASS
    most = (earlier[-1] * 10**12 + MASS - 1) // MASS
    require(most < 1000 * TARGET < few, "separation")
    k = actual[-1]
    atom, tail = binomial_tail(END, k, HIGH, SCALE)
    single = ((atom + tail) * 10**12 + SCALE**END - 1) // SCALE**END
    require(single < 1000 * TARGET, "endpoint comparison")
    print("Verifying uniform marked-set likelihood bound", flush=True)
    return {
        "scope": "Specified ideal quantum law only. No optical or processor timing evidence.",
        "win_bracket": law(),
        "paid_stake": str(STAKE),
        "budget": BUDGET,
        "log_ticks": logs(),
        "first_slot": END,
        "nominal_ns": END * 4000,
        "wins_at_final_gate": k,
        "fixed_stopped_lower_1e12": few,
        "fixed_endpoint_upper_1e12": single,
        "through_previous_all_stakes_upper_1e12": most,
        "boundary_sha256": digest(wire([actual, relaxed])),
        "hit_series_sha256": digest(wire([lower, earlier])),
        "all_predictable": upper_class(),
        "fixed_channels": fixed_channels(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--write", type=Path, help="new report instead of checking stored result"
    )
    a = parser.parse_args()
    data = whole()
    if a.write:
        with a.write.open("xb") as f:
            f.write(wire(data))
    else:
        require(OUT.read_bytes() == wire(data), "probability result mismatch")
    print("Analytical two-port bounds. Both returns retained, 480 total.")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
