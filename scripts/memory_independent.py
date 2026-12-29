"""Check the published broadcast witness using only integers and fractions.

Run with python3 -IBS scripts/memory_independent.py or pass - to read stdin.
The checks use the crossed CHSH characterization, Hoeffding, Markov's
inequality and change of measure. They do not rely on the optimizer or the
extension hashes. A final release pin also protects opaque metadata.
"""

import hashlib
import json
import sys
from fractions import Fraction as F
from functools import cache
from itertools import product
from math import ceil, prod
from pathlib import Path

RECEIPT = Path(__file__).resolve().parents[1] / "results" / "memory-math.json"
RELEASE = "5637bdf2941c0610e337fffb2ce969a6537f792718c88ac74d8d7cd5e4b373e7"
SCALE, TICKS, MATRIX, PPB = 10**10, 10**15, 10**18, 10**9
ALPHA, BUDGET, TARGET = F(1, 2**64), 480, F(97725, 100000)
HIGH, LOW, NEAR, RHO = F(63, 64), F(1, 2), F(1173, 2048), F(9, 16)
VIS, ANGLE = F(63, 64), (F(12, 13), F(5, 13))
PILOT, CUT = 12500, F(93, 400)
# Low-link efficiency, total slots, inverse Chernoff exponent, charged slope
METHODS = {
    "plain": (LOW, 3262500, 4, F(1, 80)),
    "directed": (NEAR, 637500, 3, F(33, 1000)),
    "average": (NEAR, 60000000, 3, F(9, 5000)),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def small_log(x):
    """Bound log(x) on [1,2] by summing -log(1-t) and a geometric tail."""
    t = 1 - 1 / x
    term, total, k = t, F(0), 1
    while True:
        total += term / k
        term *= t
        k += 1
        tail = term / (k * (1 - t))
        if tail < F(1, 10**25):
            return total, total + tail


LOG2 = small_log(F(2))


@cache
def log_bounds(x):
    require(x > 0, "log domain")
    if x < 1:
        lo, hi = log_bounds(F(1) / x)
        return -hi, -lo
    k = int(x).bit_length() - 1
    lo, hi = small_log(F(x) / (1 << k))
    return lo + k * LOG2[0], hi + k * LOG2[1]


def upper_probability(log_bound, ppb, label):
    require(type(ppb) is int and 0 < ppb < PPB, label)
    require(log_bound <= log_bounds(F(ppb, PPB))[0], label)


def root_upper(factor, degree):
    """Smallest multiple of 10^-26 bounding (SCALE/factor)^(1/degree)."""
    unit = 10**26
    target = SCALE * unit**degree
    lo, hi = 0, unit
    while factor * hi**degree < target:
        hi *= 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if factor * mid**degree < target:
            lo = mid
        else:
            hi = mid
    require(factor * lo**degree < target <= factor * hi**degree, "root bracket")
    return F(hi, unit)


def index(x, y, a, b, c):
    return x + 2 * y + 4 * a + 8 * b + 16 * c


CELLS = [tuple((i >> j) & 1 for j in range(5)) for i in range(32)]
SETTINGS = list(product(range(2), repeat=2))
VERTICES = [
    [index(x, y, a[x], b[y], c[y]) for x, y in SETTINGS]
    for a, b, c in product(SETTINGS, repeat=3)
]
CHSH = [s for s in product((-1, 1), repeat=4) if prod(s) == -1]


def feature(cell, average):
    x, y, a, b, c = cell
    first = (-1) ** (a ^ (x * y) ^ (c if y else b))
    second = (-1) ** (a ^ (x * y) ^ (b if y else c))
    return F(first + second, 2) if average else F(first)


def extrema(table):
    means = [F(sum(table[i] for i in v), 4) for v in VERTICES]
    return min(means), max(means)


def calibrate(table, slope, average):
    """Remove the CHSH terms and test that the remainder is affine-constant.

    Deterministic assignments span the marginal affine space. Indeed their
    distinct sign monomials A_x, B_y, C_y, B_y C_y and the products of A_x
    with those three end monomials are independent Walsh characters. Hence a
    constant remainder on all 64 assignments cannot hide an interaction.
    """
    require(
        len(table) == 32 and all(type(v) is int and v > 0 for v in table),
        "positive score table",
    )
    if average:
        require(
            all(
                table[i] == table[index(x, y, a, c, b)]
                for i, (x, y, a, b, c) in enumerate(CELLS)
            ),
            "exchange symmetry",
        )
    residual = [
        F(v, SCALE) - slope * feature(cell, average) for v, cell in zip(table, CELLS)
    ]
    require(extrema(residual) == (1 - slope / 2,) * 2, "score interaction")
    require(extrema(table) == (SCALE * (1 - slope), SCALE), "calibrated extrema")


def emissions(low):
    """Enumerate settings, quantum outcomes, and true high/low return bits."""
    for x, y, a, z in product(range(2), repeat=4):
        p = (1 + (-1) ** (a ^ z ^ (x * y)) * VIS * ANGLE[y]) / 16
        for high_bit, low_bit in SETTINGS:
            high_mass = z * HIGH if high_bit else 1 - z * HIGH
            low_mass = z * low if low_bit else 1 - z * low
            yield (x, y, a, high_bit, low_bit), p * high_mass * low_mass


def law(low, bias):
    result = [F(0)] * 32
    for (x, y, a, b, c), p in emissions(low):
        result[index(x, y, a, b, c)] += p * (1 + bias) / 2
        result[index(x, y, a, c, b)] += p * (1 - bias) / 2
    return result


def crossed_maximum(table):
    """Check marginal equations for joint probabilities including settings."""
    require(len(table) == 32 and min(table) > 0, "positive law")
    for x, y in SETTINGS:
        require(
            sum(table[index(x, y, *out)] for out in product(range(2), repeat=3))
            == F(1, 4),
            "setting mass",
        )
    for x in range(2):
        require(
            sum(
                (-1) ** j * table[index(x, j, 1, b, c)]
                for j, b, c in product(range(2), repeat=3)
            )
            == 0,
            "A marginal",
        )
    for y in range(2):
        for b, c in SETTINGS:
            require(
                sum((-1) ** j * table[index(j, y, a, b, c)] for j, a in SETTINGS) == 0,
                "pair marginal",
            )
    correlations = [[F(0)] * 4 for _ in range(2)]
    for (x, y, a, b, c), p in zip(CELLS, table):
        for j, answer in enumerate((c, b) if y else (b, c)):
            correlations[j][x + 2 * y] += 4 * p * (-1) ** (a ^ answer)
    return max(sum(u * v for u, v in zip(row, s)) for row in correlations for s in CHSH)


def check_lag(lag):
    mu = VIS * (HIGH + LOW) * sum(ANGLE) / 2
    k = VIS * (HIGH - LOW) * (ANGLE[0] - ANGLE[1]) / 2
    threshold = (1 - mu) / k
    signal = (HIGH - LOW) / (HIGH + LOW - 2 * HIGH * LOW)
    critical = threshold * (1 + signal * threshold) / (threshold + signal)
    for name, value in (
        ("mu", mu),
        ("k", k),
        ("threshold", threshold),
        ("signal", signal),
        ("critical", critical),
        ("one_observation_critical", threshold / signal),
    ):
        require(lag[name] == str(value), "lag " + name)
    first = F(71, 200) * signal
    second = F(71, 200) * (first + signal) / (1 + first * signal)
    require(
        RHO**2 < threshold < RHO * signal and first < threshold < second,
        "lag separation",
    )
    points = (F(0), RHO**2, -(RHO**2), RHO * signal, first, second)
    rows = lag["posteriors"]
    require(set(rows) == set(map(str, points)), "posterior list")
    for m in points:
        row = rows[str(m)]
        best = crossed_maximum(law(LOW, m))
        require(best == 2 * (mu + k * abs(m)) == F(row["chsh"]), "posterior CHSH")
        require((row["extension"] is None) == (best > 2), "posterior membership")


def check_converse(data):
    p, q = law(NEAR, F(0)), list(map(F, data["q"]))
    require(crossed_maximum(q) <= 2, "comparison CHSH")
    require(
        all(q[i] == q[index(x, y, a, c, b)] for i, (x, y, a, b, c) in enumerate(CELLS)),
        "comparison symmetry",
    )
    # Certify the projection by its residual, without solving a linear system.
    tilt = F(data["tilt"])
    require(tilt > 0, "tilt")
    residual = [(1 - v / u) / tilt for u, v in zip(p, q)]
    affine = [feature(cell, True) - r for cell, r in zip(CELLS, residual)]
    center = sum(u * feature(cell, True) for u, cell in zip(p, CELLS))
    variance = sum(u * r * r for u, r in zip(p, residual))
    require(
        extrema(affine) == (center, center)
        and variance == F(data["variance"])
        and tilt * variance == center - F(1, 2),
        "projection residual",
    )

    # The comparison uses the honest conditional order kernel at each prefix.
    # Both symmetrized laws give equal mass to the two orders on disagreement,
    # so the 32-cell likelihood ratios equal those for unordered symbols.
    # Round each signed contribution upward before summing to keep the
    # rational denominators small. Fraction.__ceil__ uses integer arithmetic.
    unit = 10**24
    kl = F(sum(ceil(unit * u * log_bounds(u / v)[1]) for u, v in zip(p, q)), unit)
    chi = sum((u - v) ** 2 / v for u, v in zip(p, q))
    kl_bound = F(data["kl_upper_1e15"], TICKS)
    chi_bound = F(data["chi2_upper_1e15"], TICKS)
    require(kl <= kl_bound and chi <= chi_bound, "divergence bound")
    event = (
        TARGET * log_bounds(TARGET / ALPHA)[0]
        + (1 - TARGET) * log_bounds((1 - TARGET) / (1 - ALPHA))[0]
    )
    through = data["insufficient_through_slots"]
    require(
        through == 32000000
        and through * kl_bound < F(data["event_kl_lower_1e9"], PPB) <= event,
        "event KL",
    )
    early = data["early_slots"]
    require(early == 12000000, "early horizon")
    # Cauchy and (1+chi)^n <= exp(n*chi).
    upper_probability(
        (early * chi_bound - 64 * LOG2[0]) / 2,
        data["early_any_hit_upper_ppb"],
        "early crossing",
    )


def moment_matrix(low, roots, average):
    """Sum over the physical emissions, retaining the previous mismatch sign."""
    if average:
        return [F(1)], [[sum(p * roots[index(*cell)] for cell, p in emissions(low))]]
    signs = (0, 1, -1)
    matrix = [[F(0)] * 3 for _ in signs]
    for (x, y, a, b, c), p in emissions(low):
        col = signs.index(b - c)
        matrix[0][col] += p
        for row, previous in enumerate(signs[1:], 1):
            # The previous sole-click port is high now with this probability.
            same = (1 + previous * RHO) / 2
            matrix[row][col] += p * (
                same * roots[index(x, y, a, b, c)]
                + (1 - same) * roots[index(x, y, a, c, b)]
            )
    return matrix[0], matrix


def check_endpoint(row, table, threshold):
    name = row["method"]
    low, count, degree, slope = METHODS[name]
    average = name == "average"
    require(
        row["slots_including_pilot"] == count and row["inverse_exponent"] == degree,
        "endpoint schedule",
    )
    calibrate(table, slope, average)
    roots = [root_upper(v, degree) for v in table]
    initial, moment = moment_matrix(low, roots, average)
    require(
        initial == list(map(F, row["initial"])) and sum(initial) == 1, "initial law"
    )
    size = len(initial)
    upper = row["matrix_1e18_up"]
    vector = row["vector_1e18"]
    rate = row["contraction_1e18_up"]
    require(
        len(vector) == len(upper) == size
        and all(type(v) is int and v > 0 for v in vector)
        and type(rate) is int
        and 0 < rate < MATRIX,
        "positive vector and contraction",
    )
    for i, line in enumerate(upper):
        require(
            len(line) == size
            and all(
                type(u) is int and u >= MATRIX * z for u, z in zip(line, moment[i])
            ),
            "moment majorant",
        )
        require(
            sum(u * v for u, v in zip(line, vector)) <= rate * vector[i],
            "vector inequality",
        )
    # Ordered scores spend their first post-pilot trial gathering a sign.
    n = count - PILOT - int(not average)
    multiplier = sum(p * v for p, v in zip(initial, vector)) / min(vector)
    require((slope * TICKS).denominator == 1, "exact debit")
    gate = F(threshold + n, TICKS) + BUDGET * slope  # one floor tick per log
    log_miss = (
        log_bounds(multiplier)[1] + n * log_bounds(F(rate, MATRIX))[1] + gate / degree
    )
    upper_probability(log_miss, row["miss_upper_ppb"], "endpoint " + name)


def verify(data):
    require(
        data["format"] == "bell-broadcast-bounds/1"
        and data["score_scale"] == SCALE
        and data["low"] == [str(LOW), str(NEAR)],
        "receipt format",
    )
    threshold = data["threshold_ticks"]
    one_bit, extra = divmod(threshold, 64)
    require(
        extra == 0 and one_bit - 1 < TICKS * LOG2[0] <= TICKS * LOG2[1] <= one_bit,
        "risk threshold",
    )
    check_lag(data["lag"])
    check_converse(data["converse"])
    pilot = data["pilot_miss_upper_ppb"]
    require(data["pilot_slots"] == PILOT and len(pilot) == 2, "pilot schedule")
    for i, low in enumerate((LOW, NEAR)):
        # Mismatch is invariant under the orientation swap, hence iid.
        mismatch = sum(p for (_, _, _, b, c), p in emissions(low) if b != c)
        require((mismatch > CUT) if i == 0 else (mismatch < CUT), "pilot branch")
        upper_probability(-2 * PILOT * (mismatch - CUT) ** 2, pilot[i], "pilot error")
    rows = data["endpoint"]
    require([row["method"] for row in rows] == list(METHODS), "endpoint list")
    for row in rows:
        check_endpoint(row, data["factors"][row["method"]], threshold)
    plain, directed, average = (row["miss_upper_ppb"] for row in rows)
    converse = data["converse"]
    paired = PPB - pilot[1] - directed - average - converse["early_any_hit_upper_ppb"]
    require(
        paired == data["pair_success_lower_ppb"]
        and paired >= PPB * TARGET
        and PPB - pilot[0] - plain >= PPB * TARGET,
        "joint guarantee",
    )
    require(
        data["minimum_paired_lead_slots"]
        == converse["early_slots"] - METHODS["directed"][1],
        "paired lead",
    )
    return paired


def unique_object(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate JSON key")
    return result


def check_release(raw):
    data = json.loads(raw, object_pairs_hook=unique_object)
    paired = verify(data)
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    require(
        hashlib.sha256(canonical).hexdigest() == RELEASE, "unexpected release metadata"
    )
    return paired


def main():
    if sys.argv[1:] not in ([], ["-"]):
        raise SystemExit("usage: python3 -IBS scripts/memory_independent.py [-]")
    try:
        paired = check_release(
            sys.stdin.buffer.read() if sys.argv[1:] else RECEIPT.read_bytes()
        )
    except (
        ValueError,
        ArithmeticError,
        KeyError,
        TypeError,
        IndexError,
        OSError,
    ) as error:
        raise SystemExit(f"Rejected memory witness: {error}") from None
    print(f"Verified broadcast bounds. Paired success at least {paired}/{PPB}.")


if __name__ == "__main__":
    main()
