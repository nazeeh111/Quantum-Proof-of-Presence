"""Certify the first one-look slot over every fixed number of terminal pairs.

The ordinary score and honest law are those of scalar_cdf. The finite uniform
sum is bounded by an exponential mixture integral plus an explicit lattice
correction. No random trials or floating-point decisions enter this audit.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import scalar_cdf as c
from scripts.power import ETA, TICK, require

GATE = c.finish.GATE
OUT = c.finish.ROOT / "results/rank-budget.json"
DEN = 10**14
RADIX = 10**20
K = 32
DEPTH = 18
ORDERS = 80
ERR = Q(7, 10**11)
OPEN = 35_818_981
RESERVED = 35_845_897
LOOSE = Q(GATE - c.N1 - 64, TICK) - 2 * c.WIDTH
TIGHT = Q(GATE + 64, TICK) + 2 * c.WIDTH
RESERVE = Q(1, 8)
LIGHT = Q(1, 2**22)


def analytic():
    """Common bounds for the smooth proxy, including global derivatives."""
    require(c.K == 39 and c.SCALE == 10**70 and c.ERR == Q(1, 10**13), "CDF method")
    b = c.coefficients(c.N0, True)
    moment = [Q(2, 5), Q(1, 3)]
    while len(moment) <= K + c.K + 1:
        moment.append((len(moment) - 1) * moment[-2])

    def d(k):
        return sum(a * moment[k + j - 1] for j, a in enumerate(b))

    require(1 + sum(b[j] * moment[j - 1] for j in range(3, c.K + 1)) < 2, "signed CDF")
    require(
        d(1) < 1 and d(2) < Q(34, 100) and d(K) / 9**K < Q(1, 10**14),
        "Fourier derivatives",
    )
    bound = [1, 5]
    for j in range(1, c.K):
        bound.append(5 * bound[j] + j * bound[j - 1])
    mag = sum(b[j] * bound[j] for j in range(3, c.K + 1))
    size = sum(b[j] * bound[j - 1] for j in range(3, c.K + 1))
    drift = sum(j * b[j] * bound[j - 1] / 2 for j in range(3, c.K + 1))
    require(
        mag < Q(21, 100) and size < Q(4, 100) and drift < Q(7, 100),
        "length monotonicity",
    )
    for t in c.N0, c.N1:
        require(81 < t * c.VAR < 100 and t * c.MEAN > 80, "length range")
        for cut in (LOOSE - 25, TIGHT):
            delta = t * c.MEAN - cut
            require(
                cut > 40
                and delta > 0
                and Q(8, 5) ** 2 * t * c.VAR < delta**2 < 25 * t * c.VAR,
                "uniform standardized range",
            )
    # phi(x) <= 0.4 exp(-1.28) for |x| >= 1.6.
    ex = sum(Q(32, 25) ** k / math.factorial(k) for k in range(7))
    require(Q(2, 5) * Q(121, 100) / ex < Q(14, 100), "density on the cut range")
    require(Q(14, 100) / 8 + Q(34, 100) / 81 < Q(1, 40), "curvature on the grid")
    # Ignore |H| <= 2 in the tail t > 25, or extend by its boundary value.
    extra = 4 * Q(10, 27) ** 25 + c.ERR + Q(1, 10**12)
    require(extra < ERR, "total allowance")
    require(
        Q(9, 2) ** ORDERS / math.factorial(ORDERS) < Q(1, 10**30), "Gaussian series"
    )
    # z for the endpoint and the first partial segment may reach -3.5.
    require(Q(8) ** ORDERS / math.factorial(ORDERS) < Q(1, 10**30), "edge evaluation")
    require(4 * RESERVE**DEPTH < Q(1, 10**15), "geometric remainder")
    total = sum(d(k) / 9**k for k in range(1, K))
    require(total < Q(1, 20), "absolute integral correction")
    require(
        sum(moment[: K + c.K + 1]) * Q(K, c.SCALE) < Q(1, 10**14), "coefficient errors"
    )
    return {
        "derivative_order": K,
        "mixture_terms": DEPTH,
        "proxy_correction_ppm_upper": math.ceil(size * 10**6),
        "proxy_density_ppm_upper": math.ceil(mag * 10**6),
        "proxy_length_ppm_upper": math.ceil(drift * 10**6),
        "taylor_remainder_times_1e16_upper": math.ceil(d(K) * 10**16 / 9**K),
    }


def gaussian(z):
    """Alternating Taylor polynomials for phi and Phi at |z|<=4."""
    require(-4 <= z < 0, "evaluation range")
    e = acc = zacc = Q(1)
    for j in range(1, ORDERS):
        e *= -z * z / (2 * j)
        acc += e
        zacc += e / (2 * j + 1)
    return c.CONSTANT * acc, Q(1, 2) + c.CONSTANT * z * zacc


@lru_cache(None)
def mixture(r):
    """Coefficients of the integrated Taylor series for -log of the rank variable."""
    return tuple(
        (1 - r) * sum(r ** (l - 1) / l**k for l in range(1, DEPTH + 1))
        for k in range(1, K)
    )


def evaluate(n, cut, r=None):
    """Approximate H at a point or under the continuous rank integral."""
    inv = Q(math.isqrt(int(RADIX**2 / (n * c.VAR))), RADIX)
    z = Q(math.floor((cut - n * c.MEAN) * inv * RADIX), RADIX)
    phi, p = gaussian(z)
    coef = c.density(n)
    # Integer representation of He_j(z) times RADIX**j.
    numer = math.floor(z * RADIX)
    herm = [1, numer]
    for i in range(1, c.K + K):
        herm.append(numer * herm[i] - i * RADIX**2 * herm[i - 1])

    def term(k):
        start = 3 if not k else 0
        return Q(
            sum(
                coef[j] * herm[j + k - 1] * RADIX ** (c.K - j)
                for j in range(start, c.K + 1)
            ),
            c.SCALE * RADIX ** (c.K + k - 1),
        )

    correction = term(0)
    if r is not None:
        # Taylor sign times Hermite derivative sign is negative at every order.
        correction += sum(a * inv**k * term(k) for k, a in enumerate(mixture(r), 1))
    return p - phi * correction


@lru_cache(None)
def band(n, r, b, candidate):
    """Failure bounds on the proxy. b=None means a continuous final uniform."""
    require(c.N0 <= n <= c.N1 and Q(0) <= r <= RESERVE, "parameters")
    cut = TIGHT if candidate else LOOSE
    base = evaluate(n, cut, r)
    if b is None:
        return base - ERR, base + ERR
    require(b in (8, 9, 10, 11), "rank count")
    m = 4**b
    v = Q(1, 2 ** (14 if b == 8 else 16))
    require((m * v).denominator == 1, "initial grid segment")
    e = c.finish.logarithm(r + (1 - r) / v)
    require(0 <= e[1] - e[0] <= 20 and e[1] < 25 * TICK and m <= 2**22, "small rank")
    f = evaluate(n, cut)
    head = evaluate(n, cut - Q(e[0], TICK))
    require(0 < head < f < 1, "CDF order")
    loss = Q(1, 40) / (8 * m * m * v)
    return (
        base + (f - head) / (2 * m) - loss - ERR,
        base + (f + head) / (2 * m) + loss + ERR,
    )


def cases(target, r, actual):
    """Each earlier rule belongs to one of four finite grids or the integral."""
    rows = []
    for a, b, n in (
        (0, 8, target),
        (9, 9, target - 9),
        (10, 10, target - 11),
        (11, 11, target - (12 if r == 0 else 11)),
        (12, None, target - 12),
    ):
        low, high = band(n, r, b, False)
        upper = math.ceil((1 - low) * DEN)
        rows.append(
            {
                "b_min": a,
                "b_max": b,
                "last_ordinary_slots": n,
                "power_upper": upper,
            }
        )
    win = []
    for b in (10, 11) if r == 0 else (10,):
        low, high = band(target - b, actual, b, True)
        win.append({"b": b, "power_lower": math.floor((1 - high) * DEN)})
    return {
        "first_total_slots": target,
        "nominal_us": 4 * target,
        "class_floor": str(r),
        "implemented_floor": str(actual),
        "exclusions": rows,
        "at_deadline": win,
    }


def continuation(b, floor):
    """Joint miss through 60 million slots with this dyadic loss."""
    loss = c.finish.logarithm(floor)[0]
    rate = sum(
        p * c.finish.exponential(-Q(t, 2 * TICK))[1]
        for p, t in zip(c.P, c.finish.TICKS, strict=True)
    )
    exponent = Q(GATE - loss, 2 * TICK) + (60_000_000 - b) * (rate - 1)
    return math.floor(-exponent / c.finish.d.LN2)


def proof():
    require(
        (GATE, TICK, c.N0, c.N1) == (69819562211836544, 10**15, 34_749_997, 36_500_000),
        "fixed design",
    )
    require(
        c.finish.C == 53037797200000
        and c.finish.U == 4 * 10**10
        and ETA == Q(3909, 4000),
        "resource charge",
    )
    require(
        c.WIDTH == Q(1, 10**9) and sum(c.P) == 1 and min(c.P) > 0,
        "analytic prerequisites",
    )
    require(
        c.analytical_bounds()
        and c.phase_cover() == json.loads(c.REPORT.read_bytes())["frequency_cover"],
        "frequency proof",
    )
    for row in c.finish.d.DATA["average"]:
        for a, z in c.finish.pw.CELLS:
            value = (
                Q(row[a] + row[a + 2], 2 * 10**10)
                if z == 2
                else Q(row[a + 2 * z], 10**10)
            )
            low, high = c.finish.pw.log_ticks(value)
            require(0 <= high - low <= 1, "ordinary log slack")
    out = analytic()
    result = [cases(RESERVED, RESERVE, RESERVE), cases(OPEN, Q(0), LIGHT)]
    for block in result:
        for row in block["exclusions"]:
            require(Q(row["power_upper"], DEN) < ETA, "shorter deadline not excluded")
        for row in block["at_deadline"]:
            require(Q(row["power_lower"], DEN) >= ETA, "deadline not reached")
            row["joint_miss_at_most_two_to_minus"] = continuation(
                row["b"], Q(block["implemented_floor"])
            )
            require(
                row["joint_miss_at_most_two_to_minus"]
                >= (27 if block["class_floor"] == "1/8" else 18),
                "continuation",
            )
    return {
        "scope": "One deterministic early look after a fixed scalar prefix and a fair bet on any fixed number of final (X,Y) pairs. No earlier stops. Nominal independent P only.",
        "probability_scale": DEN,
        "analytic": out,
        "added_uniform_error": str(ERR),
        "profiles": result,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--write", type=Path, help="write a fresh copy of the report")
    a = p.parse_args()
    result = proof()
    encoded = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("ascii")
    if a.write is None:
        require(OUT.read_bytes() == encoded, "different rank certificate")
    else:
        with a.write.open("xb") as file:
            file.write(encoded)
    for row in result["profiles"]:
        print(
            "Floor",
            row["class_floor"],
            "first total",
            row["first_total_slots"],
            "nominal us",
            row["nominal_us"],
            "qualifying suffix lengths",
            [x["b"] for x in row["at_deadline"]],
        )
    print(result["scope"])


if __name__ == "__main__":
    main()
