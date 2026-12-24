"""Finite CDF enclosures for the fixed scalar average on the nominal honest law.

This specializes the smoothing proof of paper/deadline.tex. The higher
coefficients are the power series of the exact characteristic function
after division by the matching Gaussian. No asymptotic error term.
"""

import argparse
import hashlib
import itertools
import json
import math
import sys
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import setting_finish as finish
from scripts.power import TICK, require

P = tuple(finish.P)
X = tuple(Q(x, TICK) for x in finish.TICKS)
MEAN = sum(a * b for a, b in zip(P, X, strict=True))
CENTER = tuple(x - MEAN for x in X)
VAR = sum(a * x**2 for a, x in zip(P, CENTER, strict=True))
N0 = 139 * 250000 - 3
N1 = 146 * 250000
K = 39
WIDTH = Q(1, 10**9)
CUTOFF = 96 * 10**9
TWO_PI = 6283185307179586  # strict lower, in 10^-15
CONSTANT = Q(39894228040143267793, 10**20)  # 1/sqrt(2 pi), rounded down
SCALE = 10**70
GRID = 10**16
ERR = Q(1, 10**13)


def constants():
    def atan(k):
        x = sum(Q((-1) ** j, (2 * j + 1) * k ** (2 * j + 1)) for j in range(22))
        return x, x + Q(1, 45 * k**45)

    a, b = atan(5)
    c, d = atan(239)
    t, u = 32 * a - 8 * d, 32 * b - 8 * c
    require(TWO_PI < t * TICK <= u * TICK < TWO_PI + 1, "circle constants")
    require(
        CONSTANT**2 * u < 1 < (CONSTANT + Q(1, 10**20)) ** 2 * t, "Gaussian density"
    )


def series():
    """Unstandardized coefficients of log E exp(z (X-mu))."""
    out = [Q(0)]
    m = [
        sum(p * x**k for p, x in zip(P, CENTER, strict=True)) / math.factorial(k)
        for k in range(K + 1)
    ]
    for j in range(1, K + 1):
        out.append(m[j] - sum((k * out[k] * m[j - k] for k in range(1, j)), Q(0)) / j)
    require(m[1] == out[1] == 0 and out[2] * 2 == VAR, "cumulants")
    return out


@lru_cache(None)
def cumulants():
    return tuple(series())


def coefficients(n, majorant=False):
    """Coefficients before division by s^j. For a uniform bound use s >= 9."""
    b = [Q(1)]
    log = cumulants()
    for j in range(1, K + 1):
        total = sum(
            (
                k * b[j - k] * (abs(log[k]) if majorant else log[k])
                for k in range(3, j + 1)
            ),
            Q(0),
        )
        b.append(n * total / j)
    if majorant:
        return [a / 9**j for j, a in enumerate(b)]
    # Exact integer square-root enclosure. Each rounded value errs by <1/SCALE.
    den = VAR * n

    def signed_floor(x, j):
        return (1 if x >= 0 else -1) * math.isqrt(int((x * SCALE) ** 2 / den**j))

    return [signed_floor(a, j) for j, a in enumerate(b)]


def phase_cover(stop=CUTOFF):
    """Greedy modular intervals. All comparisons are in integer phase ticks."""
    pairs = []
    for i, j in itertools.combinations(range(len(P)), 2):
        gap = abs(finish.TICKS[i] - finish.TICKS[j])
        # Require distance to 2*pi Z at least sqrt(210/(n p_i p_j)).
        d = math.isqrt(int(210 * TICK**2 / (N0 * P[i] * P[j]))) + 1
        if gap and 2 * d < TWO_PI:
            require(N0 * P[i] * P[j] * d * d >= 210 * TICK**2, "phase witness")
            pairs.append((gap, d, i, j))
    pairs.sort()
    left = 8
    count = 0
    log = hashlib.sha256()
    while left < stop:
        right = left
        for j, (step, d, i, h) in enumerate(pairs):
            if j == 6 and right > left:
                break
            k = left * step // TWO_PI
            if k * (TWO_PI + 1) + d <= left * step:
                end = ((k + 1) * TWO_PI - d) // step
                if end > right:
                    right = end
                    witness = i, h, k
        require(right > left, "uncontrolled Fourier frequency")
        right = min(right, stop)
        log.update((" ".join(map(str, (left, right, *witness))) + "\n").encode("ascii"))
        count += 1
        left = right
    return {"intervals": count, "sha256": log.hexdigest()}


def analytical_bounds():
    """Uniform constants and monotonicity of both smoothed envelopes."""
    constants()
    require(
        N0 * VAR >= 81 and N1 * VAR <= 100 and MEAN > 0 and 8 * (max(X) - min(X)) <= 3,
        "uniform scale",
    )
    # Cauchy circle of radius 20, |log(f)-(f-1)| majorized termwise.
    skew = sum(p * abs(x) ** 3 for p, x in zip(P, CENTER, strict=True))
    b = 20 * max(map(abs, CENTER)) / 9
    require(b < 1, "radius")
    tail = N0 * skew * (Q(20, 9)) ** 3 / (6 * (1 - b / 4))
    u = (200 + tail) / N0
    require(u < 1 and tail + N0 * u * u / (2 * (1 - u)) < 18, "Cauchy exponent")
    # e < 11/4 by the geometric tail starting at degree four. e > 27/10.
    require(
        Q(27, 10) < sum(Q(1, math.factorial(k)) for k in range(5))
        and sum(Q(1, math.factorial(k)) for k in range(4)) + Q(1, 24) * Q(5, 4)
        < Q(11, 4),
        "exponential",
    )
    cap = Q(11, 4) ** 18
    require(K == 39, "truncation order")
    small = cap * 2**19 * math.factorial(19) / (20**40 * (1 - Q(14, 20)))
    gaussian = 40 * cap * Q(10, 27) ** 98 / (196 - 39)
    middle = Q(10, 27) ** 39 / 78
    require(Q(27, 10) ** 26 > CUTOFF and WIDTH * CUTOFF == 96, "band limits")
    high = 26 * Q(10, 27) ** 42
    tail_freq = Q(1, 24 * 4**24)
    require(
        (small + gaussian + middle + high + tail_freq) / 3 < Q(1, 10**14),
        "Fourier error",
    )
    # Uniform bounds for all |z|<=3 on H', partial_n H and the CDF correction.
    herm = [1, 3]
    for k in range(1, K):
        herm.append(3 * herm[k] + k * herm[k - 1])
    d = coefficients(N0, True)
    slope = sum(d[j] * herm[j] for j in range(3, K + 1))
    drift = sum(Q(j, 2) * d[j] * herm[j - 1] for j in range(3, K + 1))
    norm = sum(d[j] * herm[j - 1] for j in range(3, K + 1))
    require(
        slope < Q(48, 1000) and drift < Q(21, 1000) and norm < 1 and N0 * MEAN > 80,
        "CDF derivatives",
    )
    require(
        Q(sum(herm), SCALE) < Q(1, 10**25)
        and Q(9, 2) ** 44 / math.factorial(44) < Q(1, 10**24),
        "evaluation errors",
    )
    return {
        "cauchy_bound_upper": math.ceil(cap),
        "density_correction_ppm_upper": math.ceil(slope * 10**6),
        "log_time_correction_ppm_upper": math.ceil(drift * 10**6),
    }


# Horner coefficients sharing a single exact denominator. Powers of 2*GRID^2
# are absorbed here since every evaluation uses an integer argument/GRID.
ODD = math.lcm(*range(1, 88, 2))
DEN = math.factorial(43) * ODD * (2 * GRID**2) ** 43
EXP = tuple(DEN // (math.factorial(j) * (2 * GRID**2) ** j) for j in range(44))
CDF = tuple(v // (2 * j + 1) for j, v in enumerate(EXP))


def series_value(z, coef):
    s = 0
    for c in reversed(coef):
        s = c - z * z * s
    return Q(s, DEN)


@lru_cache(maxsize=12)
def density(n):
    require(type(n) is int and N0 <= n <= N1, "prefix range")
    return coefficients(n)


def approximation(n, cut):
    """Taylor inversion at one rational cut. Return ticks of 10^-16."""
    coef = density(n)
    delta = n * MEAN - cut
    require(0 < cut and delta >= 0 and delta**2 <= 9 * n * VAR, "CDF range")
    z = -math.isqrt(int((delta * GRID) ** 2 / (n * VAR)))
    last, h, total = 0, 1, 0
    for k in range(1, K + 1):
        total = GRID * total + h * coef[k]
        last, h = h, z * h - (k - 1) * last * GRID**2
    correction = Q(total, SCALE * GRID ** (K - 1))
    value = Q(1, 2) + CONSTANT * (
        Q(z, GRID) * series_value(z, CDF) - correction * series_value(z, EXP)
    )
    return math.floor(value * GRID)


def enclose(n, gates):
    """For each gate the failure event is S<=gate-1 in integer ticks."""
    cuts = [Q(t - 1, TICK) for t in gates]
    lower = sum(approximation(n, x - 2 * WIDTH) for x in cuts)
    upper = sum(approximation(n, x + 2 * WIDTH) for x in cuts)
    return (1 - Q(upper, GRID * len(cuts)) - ERR, 1 - Q(lower, GRID * len(cuts)) + ERR)


COUNTS = (36_232_677, 35_995_319, 35_893_774, 35_859_714)
REPORT = finish.ROOT / "results/scalar-deadlines.json"
DENOM = 10**14


def boundary(b):
    """One terminal family at an asserted integer boundary, verifying both sides."""
    m = 4**b
    n = COUNTS[b] - b
    r = finish.FLOOR
    actual = finish.thresholds(m, r)
    # For the upper bound we allow exact ordinary logs, exact terminal logs
    # and 64 log 2. The ordinary score loses at most one tick per observation.
    loose = [
        finish.GATE - N1 - 64 - finish.logarithm(r + (1 - r) * Q(m, j))[1]
        for j in range(1, m + 1)
    ]
    require(
        0 < min(loose) <= max(loose) < min(int(MEAN * N0 * TICK), finish.GATE),
        "cut range",
    )
    require(all(x <= y for x, y in zip(loose, actual, strict=True)), "log directions")
    for gates in (actual, loose):
        for x in (
            Q(min(gates) - 1, TICK) - 2 * WIDTH,
            Q(max(gates) - 1, TICK) + 2 * WIDTH,
        ):
            # Extremal n for the range and derivative comparison. All intermediate
            # z(n) are between the endpoints for each positive cut.
            for t in (N0, N1):
                require(
                    0 < x < t * MEAN and (t * MEAN - x) ** 2 < 9 * t * VAR,
                    "uniform CDF domain",
                )
    top = math.ceil(enclose(n - 1, loose)[1] * DENOM)
    lo, hi = enclose(n, actual)
    require(
        Q(top, DENOM) < finish.pw.ETA <= Q(math.floor(lo * DENOM), DENOM),
        "unclear adjacent powers",
    )
    return {
        "pairs": b,
        "settings_ranks": m,
        "first_total_slots": COUNTS[b],
        "ordinary_slots": n,
        "time_us": 4 * COUNTS[b],
        "earlier_upper_allowing_exact_logs": top,
        "power_at_first": [math.floor(lo * DENOM), math.ceil(hi * DENOM)],
    }


def proof():
    require(sum(P) == 1 and min(P) > 0 and finish.U == 4 * 10**10, "model")
    require(
        finish.C == 53037797200000 and finish.GATE == 69819562211836544, "fixed score"
    )
    require(
        TICK == 10**15 and finish.FLOOR == Q(1, 8) and finish.d.RATE == 250000,
        "parameters",
    )
    for row in finish.d.DATA["average"]:
        for a, z in finish.pw.CELLS:
            v = (
                Q(row[a] + row[a + 2], 2 * 10**10)
                if z == 2
                else Q(row[a + 2 * z], 10**10)
            )
            l, h = finish.pw.log_ticks(v)
            require(0 <= h - l <= 1, "ordinary tick slack")
    result = {
        "scope": "One early look with the fixed scalar average and a final setting-only bet retaining at least 1/8. Independent honest P. Nominal acquisition, no measured clock.",
        "probability_scale": DENOM,
        "cdf_error_after_shifts": str(ERR),
        "half_width": str(WIDTH),
        "ordinary_slot_range": [N0, N1],
        "analytic_checks": analytical_bounds(),
        "frequency_cover": phase_cover(),
        "rows": [boundary(b) for b in range(4)],
    }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--write",
        type=Path,
        help="write a fresh report instead of checking the released file",
    )
    a = p.parse_args()
    result = proof()
    body = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as f:
            f.write(body)
    else:
        require(REPORT.read_bytes() == body, "different deadline certificate")
    for row in result["rows"]:
        print(
            row["pairs"],
            "setting pairs,",
            row["first_total_slots"],
            "slots,",
            row["time_us"],
            "microseconds",
        )
    print(result["scope"])


if __name__ == "__main__":
    main()
