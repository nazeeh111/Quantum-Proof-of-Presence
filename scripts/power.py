"""A model-specific separation with rational witnesses. Python standard library only.

No calls to any QPV producer, optimizer, simulation, sampling or certificate checker.
Only the printed design inputs and the explicit four-row witness are read.
"""

import itertools
import json
import math
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = json.loads((ROOT / "data/reference.json").read_bytes())
DATA = json.loads((ROOT / "math/power.json").read_bytes())
TICK = 10**15
UNIT = 10**10
D = Q(1, 500000)
ETA = Q(3909, 4000)
BITS = (0, 1)
SETTINGS = tuple((i % 2, i // 2) for i in range(4))
CELLS = tuple(itertools.product(BITS, range(3)))
MENUS = tuple(itertools.product(BITS, repeat=4))
FINE = 10**6


def require(cond, label):
    if not cond:
        raise ValueError(label)


def chsh(joint):
    """Four conditional rows, with outcomes a+2b."""
    return sum(
        (-1) ** (a + b + x * y) * joint[i][a + 2 * b]
        for i, (x, y) in enumerate(SETTINGS)
        for a, b in SETTINGS
    )


def local_component(target, base):
    """Decompose into a normalized component above CHSH 2 and eight deterministic points."""
    w = (chsh(target) - 2) / (chsh(base) - 2) if base is not None else Q(0)
    require(0 <= w <= 1, "mixture weight")
    residual = [
        [p - w * base[i][j] if base is not None else p for j, p in enumerate(row)]
        for i, row in enumerate(target)
    ]
    coeff = []
    for v in MENUS:
        loss = [
            (i, v[x] + 2 * v[2 + y])
            for i, (x, y) in enumerate(SETTINGS)
            if (v[x] ^ v[2 + y]) != x * y
        ]
        if len(loss) == 1:
            i, j = loss[0]
            mass = residual[i][j]
            require(mass >= 0, "negative local coefficient")
            coeff.append(mass)
            for i, (x, y) in enumerate(SETTINGS):
                residual[i][v[x] + 2 * v[2 + y]] -= mass
    require(
        len(coeff) == 8 and sum(coeff) + w == 1 and not any(map(any, residual)),
        "mixture reconstruction",
    )
    return w, coeff


def honest():
    counts = [list(r) for r in REF["estimate"]]
    for i, j, d in DATA["reference_edits"]:
        counts[i][j] += d
    require(
        min(map(min, counts)) > 0 and all(sum(row) == UNIT for row in counts),
        "agreement probabilities",
    )
    joint = [[Q(k, UNIT) for k in row] for row in counts]
    # Bell pair, real-plane Bloch angles 0,2 theta (Alice), theta,-theta (Bob).
    c = Q(3, 5)
    probs = [
        [(1 + (-1) ** (a ^ b) * corr) / 4 for a, b in SETTINGS]
        for corr in (c, c, c, 4 * c**3 - 3 * c)
    ]
    w, coeff = local_component(joint, probs)
    law = [
        [D / 2 if z == 2 else (1 - D) * row[a + 2 * z] for a, z in CELLS]
        for row in joint
    ]
    return law, w, coeff


def boxes(table):
    denom = DATA["witness_denominator"]
    require(
        len(table) == 4
        and all(len(row) == 6 and min(row) >= 0 and sum(row) == denom for row in table),
        "witness rows",
    )
    plus = [[Q(p, denom) for p in row] for row in table]
    marginal = []
    for i, row in enumerate(plus):
        require(
            row[2] + row[5] == plus[i ^ 1][2] + plus[i ^ 1][5], "mismatch depends on x"
        )
        marginal.append([row[3 * a + b] + row[3 * a + 2] / 2 for a, b in SETTINGS])
    _, coeff = local_component(marginal, None)
    # a=0. Both ends emit one at y=0. They disagree at y=1.
    minus = [[Q(a == 0 and z == 1 + y) for a, z in CELLS] for x, y in SETTINGS]
    return plus, minus, coeff


def collapse(rows):
    return [row[j] / 4 for row in rows for j in (0, 1, 3, 4)] + [
        sum(row[2] + row[5] for row in rows) / 4
    ]


def log_ticks(q):
    """Atanh expansion for 1/2 <= q <= 2. All comparisons are rational."""
    require(Q(1, 2) <= q <= 2, "log domain")
    if q == 1:
        return 0, 0
    u = (q - 1) / (q + 1)
    z = u
    val = Q(0)
    for j in range(1, 82, 2):
        val += 2 * z / j
        z *= u * u
        if j >= 19 and j % 10 == 9:
            e = 2 * abs(z) / ((j + 2) * (1 - u * u))
            a = math.floor((val - e) * TICK)
            b = math.ceil((val + e) * TICK)
            if b - a == 1:
                return a, b
    raise ArithmeticError("unresolved logarithm")


def pi_factor():
    """Prove rational bounds for 1/sqrt(2 pi) using Machin's identity."""

    def atan(n):
        s = sum(Q((-1) ** i, (2 * i + 1) * n ** (2 * i + 1)) for i in range(12))
        return s, s + Q(1, 25 * n**25)

    a, b = atan(5)
    c, d = atan(239)
    lower, upper = Q(39894228, 10**8), Q(39894229, 10**8)
    require(
        2 * (16 * b - 4 * c) * lower**2 < 1 < 2 * (16 * a - 4 * d) * upper**2,
        "pi bounds",
    )
    return lower, upper


def normal(x, upper):
    """Rational bound on Phi(-x), x nonnegative. Taylor's theorem fixes the sign."""
    a, b = pi_factor()
    require(0 <= x <= 3, "normal domain")
    degree = 31 if upper else 30
    s = sum(
        (-1) ** j * x ** (2 * j + 1) / ((2 * j + 1) * 2**j * math.factorial(j))
        for j in range(degree + 1)
    )
    require(s > 0, "quadrature sign")
    return Q(1, 2) - (a if upper else b) * s


def sqrt_grid(q):
    """Adjacent grid points enclosing the nonnegative square root."""
    a = math.isqrt(math.floor(q * FINE**2))
    return Q(a, FINE), Q(a + 1, FINE)


def moment_bound(p, ticks, n):
    require(all(v > 0 for v in p) and sum(p) == 1, "probability")
    mean = sum(v * g for v, g in zip(p, ticks, strict=True))
    var = sum(v * (g - mean) ** 2 for v, g in zip(p, ticks, strict=True))
    third = sum(v * abs(g - mean) ** 3 for v, g in zip(p, ticks, strict=True))
    require(var > 0, "variance")
    # Use 1/2 in the iid Berry--Esseen inequality.
    err = sqrt_grid(third**2 / (4 * n * var**3))[1]

    def tail(t, upper):
        require(t < n * mean, "threshold to left of mean")
        grid = sqrt_grid((n * mean - t) ** 2 / (n * var))
        return normal(grid[0 if upper else 1], upper)

    detail = {
        "n": n,
        "mean_nats_floor_1e6": math.floor(mean * n * FINE / TICK),
        "sd_nats_floor_1e6": int(sqrt_grid(n * var / TICK**2)[0] * FINE),
        "berry_esseen_upper_1e6": int(err * FINE),
    }
    return tail, err, detail


def averaged():
    cells = [
        UNIT + ((i - UNIT) * 65 + 50) // 100 for row in REF["diagonal"] for i in row
    ]
    means = [
        Q(
            sum(
                cells[4 * i + v[x] + 2 * v[2 + y]] for i, (x, y) in enumerate(SETTINGS)
            ),
            4 * UNIT,
        )
        for v in MENUS
    ]
    high = max(means)
    slope = math.ceil(TICK * (1 - min(means) / high))

    def g(i, a, z):
        if z == 2:
            return (g(i, a, 0) + g(i, a, 1)) / 2
        return Q(cells[4 * i + a + 2 * z], UNIT) / high

    ticks = [log_ticks(g(i, a, z))[0] for i in range(4) for a, z in CELLS]
    return cells, ticks, slope


def certificate():
    law, w, local = honest()
    plus, minus, ext = boxes(DATA["plus"])
    cells, ticks, slope = averaged()
    n1 = 147 * 250000
    probs = [p / 4 for row in law for p in row]
    tail, eps, left = moment_bound(probs, ticks, n1)
    gate = 64 * log_ticks(Q(2))[1] + 480 * slope
    left["threshold_ticks"] = gate
    left["slope_ticks"] = slope
    left["factor"] = cells
    left["log_ticks"] = ticks
    failure = tail(gate, True) + eps
    left["success_lower_1e6"] = math.floor((1 - failure) * FINE)
    require(1 - failure > ETA, "average failed target")
    n2 = 164 * 250000
    rate = Q(480, n2)
    p = collapse(law)
    q = [
        (1 + rate) * a - rate * b
        for a, b in zip(collapse(plus), collapse(minus), strict=True)
    ]
    require(min(q) > 0 and sum(q) == 1, "signed projection")
    llr = [log_ticks(v / u)[1] for v, u in zip(p, q, strict=True)]
    tail, eps, right = moment_bound(p, llr, n2)
    m = 16
    floors = []
    for j in range(1, m + 1):
        t = Q(m, j)
        k = 57
        while t > 2:
            k += 1
            t /= 2
        floors.append(k * log_ticks(Q(2))[0] + log_ticks(t)[0])
    part = sum(tail(t, False) for t in floors) / m
    failure = part - eps - Q(1, 128)
    right["projected_q"] = [str(v) for v in q]
    right["log_ratio_ticks"] = llr
    right["grid_ticks"] = floors
    right["mean_normal_lower_1e6"] = math.floor(part * FINE)
    right["success_upper_1e6"] = math.ceil((1 - failure) * FINE)
    require(1 - failure < ETA, "constant comparison inconclusive")
    return {
        "scope": "A model-specific acquisition bound for one registered attempt, no physical timing inference.",
        "honest_agreement_bell_weight": str(w),
        "honest_agreement_local_weights": list(map(str, local)),
        "plus_marginal_local_weights": list(map(str, ext)),
        "average": left,
        "constant_class": right,
    }


if __name__ == "__main__":
    print(json.dumps(certificate(), indent=2))
