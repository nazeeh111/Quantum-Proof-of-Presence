"""Rational certificates for a two-state broadcast model, using no fitted data."""

import argparse
import math
import sys
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import check
import port_check
from qpv.core import UNIT, digest, require, wire
from scripts import port_geometry, ports

H = V = F(63, 64)
RHO = F(9, 16)
LOW = F(1, 2)
NEAR = F(1173, 2048)
TARGET = F(3909, 4000)
PILOT = 12500
LOOK = 12500
HORIZON = 60_000_000
BOUND = 480
TICKS = 64 * check.ln_bounds(F(2))[1]
FAST = 637500
EARLY = 12_000_000
LATE = 32_000_000
DEN = 10**10
PPB = 10**9
OUT = ROOT / "results" / "memory-math.json"
STAKES = {"plain": F(1, 80), "directed": F(33, 1000), "average": F(9, 5000)}


def bits(j):
    return tuple((j >> k) & 1 for k in range(5))


def index(x, y, a, b, c):
    return x + 2 * y + 4 * a + 8 * b + 16 * c


def swap(j):
    x, y, a, b, c = bits(j)
    return index(x, y, a, c, b)


def features(j):
    x, y, a, b, c = bits(j)
    X, Y, A, B, C = [1 - 2 * i for i in (x, y, a, b, c)]
    D, E = (C, B) if y else (B, C)
    M = F(B + C, 2)
    sign = 1 - 2 * x * y
    base = [X, Y, X * Y, Y * A, X * Y * A]
    controls = base + [X * t * z for t in (D, E, D * E) for z in (1, Y)]
    folded = base + [X * t * z for t in (M, B * C) for z in (1, Y)]
    return sign * A * D - F(1, 2), controls, sign * A * M - F(1, 2), folded


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def scores(name):
    out = []
    for j in range(32):
        z, control, mean, folded = features(j)
        if name == "directed":
            z += F(dot(control, [7, -28, 6, -6, 28, -7, -6, -7, -6, -7, -6]), 100)
        elif name == "average":
            z = mean + F(
                dot(folded, [54, -206, 31, -119, 187, -107, -62, -53, -31]), 1000
            )
        else:
            require(name == "plain", "unknown score")
        w = DEN * (1 + STAKES[name] * z)
        require(w.denominator == 1, "not representable")
        out.append(int(w))
    return out


def mismatch(low):
    return (H * (1 - low) + low * (1 - H)) / 2


def sole(j):
    _, _, _, b, c = bits(j)
    return 0 if b == c else (1 if b else 2)


@cache
def channel(low):
    """Joint law with port one strong. y is the parity, not a postselection."""
    p = []
    for j in range(32):
        x, y, a, b, c = bits(j)
        r = V * F(5 if y else 12, 13)
        p.append(
            sum(
                (1 + (-1) ** (a + z + x * y) * r)
                * (H * z if b else 1 - H * z)
                * (low * z if c else 1 - low * z)
                / 16
                for z in (0, 1)
            )
        )
    require(min(p) > 0 and sum(p) == 1, "link law")
    port_geometry.validate([4 * q for q in p])
    return tuple(p)


def compare(p):
    """An explicit nonsignaling extension is checked even at exact equality."""
    law = [4 * q for q in p]
    ext = port_geometry.extend(law)
    top = max(max(t.values()) for t in port_geometry.chsh(law))
    require(top <= 2, "comparison law is outside")
    return digest(wire([[str(x) for x in row] for row in ext]))


def orientation(low, bias):
    p = channel(low)
    return [(p[j] * (1 + bias) + p[swap(j)] * (1 - bias)) / 2 for j in range(32)]


def solve(rows):
    n = len(rows)
    a = [list(map(F, row)) for row in rows]
    for k in range(n):
        require(a[k][k] > 0, "Gram pivot")
        a[k] = [v / a[k][k] for v in a[k]]
        for i in range(n):
            if i != k:
                a[i] = [v - a[i][k] * w for v, w in zip(a[i], a[k], strict=True)]
    return [row[-1] for row in a]


def comparison():
    """Orthogonally project off every symmetric affine nuisance direction."""
    p = orientation(NEAR, 0)
    z = [features(j)[2] for j in range(32)]
    basis = [[1, *features(j)[3]] for j in range(32)]
    columns = list(zip(*basis, strict=True))

    def gram(u, v):
        return dot(p, [a * b for a, b in zip(u, v, strict=True)])

    b = solve([[gram(u, v) for v in columns] + [gram(u, z)] for u in columns])
    residual = [a - dot(b, row) for a, row in zip(z, basis, strict=True)]
    require(all(gram(u, residual) == 0 for u in columns), "orthogonality")
    variance = gram(residual, residual)
    tilt = dot(p, z) / variance
    q = [pi * (1 - tilt * r) for pi, r in zip(p, residual, strict=True)]
    require(dot(q, z) == 0 and min(q) > 0 and sum(q) == 1, "null face")
    return p, q, variance, tilt


def exp_inverse(x):
    """Upper bound for exp(-x) by a positive Taylor lower sum, x nonnegative."""
    require(x >= 0, "wrong exponential tail")
    # Round the argument down before the series to keep proof integers small.
    x = F(math.floor(x * 10**14), 10**14)
    term = acc = F(1)
    for j in range(1, 81):
        term *= x / j
        acc += term
    return 1 / acc


def converse():
    p, q, variance, tilt = comparison()
    ext = compare(q)
    require(all(q[swap(j)] == q[j] for j in range(32)), "not symmetric")
    entropy = (
        sum(a * check.ln_bounds(a / b)[1] for a, b in zip(p, q, strict=True)) / UNIT
    )
    chi = sum((a - b) ** 2 / b for a, b in zip(p, q, strict=True))
    # h binary event. Drop -(1-t) log(1-alpha), a nonnegative term.
    floor = (
        TARGET * (check.ln_bounds(TARGET)[0] + 64 * check.ln_bounds(F(2))[0])
        + (1 - TARGET)
        * (check.ln_bounds(64 * (1 - TARGET))[0] - 6 * check.ln_bounds(F(2))[1])
    ) / UNIT
    require(0 < entropy < F(134, 10**8) and LATE * entropy < floor, "KL gap")
    require(0 < chi < F(268, 10**8), "second moment")
    prob = exp_inverse((64 * F(check.ln_bounds(F(2))[0], UNIT) - EARLY * chi) / 2)
    return {
        "local_extension_sha256": ext,
        "variance": str(variance),
        "tilt": str(tilt),
        "kl_upper_1e15": math.ceil(entropy * UNIT),
        "chi2_upper_1e15": math.ceil(chi * UNIT),
        "event_kl_lower_1e9": math.floor(floor * PPB),
        "insufficient_through_slots": LATE,
        "early_slots": EARLY,
        "early_any_hit_upper_ppb": math.ceil(PPB * prob),
        "q": [str(x) for x in q],
    }


@cache
def inv_root(q, m):
    """Upper grid neighbor of q^(-1/m), established by integer powers."""
    unit = 10**18
    need = q.denominator * unit**m
    lo, hi = 0, 2 * unit
    while hi - lo > 1:
        k = (lo + hi) // 2
        if k**m * q.numerator >= need:
            hi = k
        else:
            lo = k
    require(lo**m * q.numerator < need <= hi**m * q.numerator, "root")
    return F(hi, unit)


def transfer(name, low, m):
    p = channel(low)
    base = scores(name)
    tilt = [inv_root(F(w, DEN), m) for w in base]
    if name == "average":
        require(all(base[swap(j)] == w for j, w in enumerate(base)), "symmetry")
        return [F(1)], [[dot(p, tilt)]]
    pi = [sum(p[j] for j in range(32) if sole(j) == k) for k in range(3)]
    require(pi[0] == 1 - mismatch(low) and sum(pi) == 1, "class weights")
    a = [pi[:], [F(0)] * 3, [F(0)] * 3]
    for previous, j, change in product((1, 2), range(32), range(2)):
        good = (previous == 1) != bool(change)
        mass = (1 + RHO * (1 - 2 * change)) / 2
        a[previous][sole(j)] += mass * p[j] * tilt[j if good else swap(j)]
    return pi, a


def endpoint(name, low, n, m):
    pi, matrix = transfer(name, low, m)
    require(PILOT < n <= HORIZON and n % LOOK == 0, "unauthorized deadline")
    # Bound the matrix by the exact upward-rounded entries in the receipt.
    matrix = [[F(math.ceil(10**18 * u), 10**18) for u in row] for row in matrix]
    v = [F(1)] * len(pi)
    for _ in range(7):
        v = [F(math.ceil(dot(row, v) * 10**18), 10**18) for row in matrix]
    r = max(dot(row, v) / x for row, x in zip(matrix, v, strict=True))
    r = F(math.ceil(10**18 * r), 10**18)
    require(0 < r < 1 and min(v) > 0, "no contraction")
    # On a miss the ideal log product is below the tick threshold plus at
    # most one tick per test slot. The first predictive factor is neutral.
    steps = n - PILOT - (name != "average")
    cost = F(TICKS + steps, UNIT) + BOUND * STAKES[name]
    log_bound = cost / m + steps * (r - 1) + dot(pi, v) / min(v) - 1
    return {
        "method": name,
        "inverse_exponent": m,
        "slots_including_pilot": n,
        "matrix_1e18_up": [[math.ceil(10**18 * x) for x in row] for row in matrix],
        "initial": [str(u) for u in pi],
        "vector_1e18": [int(x * 10**18) for x in v],
        "contraction_1e18_up": math.ceil(10**18 * r),
        "miss_upper_ppb": math.ceil(PPB * exp_inverse(-log_bound)),
    }


def cutoff():
    mu = V * (H + LOW) * 17 / 26
    k = V * (H - LOW) * 7 / 26
    delta = (H - LOW) / (2 * mismatch(LOW))
    threshold = (1 - mu) / k
    require(RHO**2 < threshold < RHO * delta, "lag cutoff")
    middle = F(71, 200)
    first = middle * delta
    second = middle * (first + delta) / (1 + first * delta)
    require(first < threshold < second, "two observations")
    out = {}
    for t in (F(), RHO**2, -(RHO**2), RHO * delta, first, second):
        law = orientation(LOW, t)
        top = max(max(z.values()) for z in port_geometry.chsh([4 * q for q in law]))
        require(top == 2 * (mu + k * abs(t)), "crossed value")
        out[str(t)] = {
            "chsh": str(top),
            "extension": compare(law) if top <= 2 else None,
        }
    return {
        "mu": str(mu),
        "k": str(k),
        "signal": str(delta),
        "threshold": str(threshold),
        "critical": str(threshold * (1 + threshold * delta) / (threshold + delta)),
        "one_observation_critical": str(threshold / delta),
        "posteriors": out,
    }


def fit(misses):
    require(type(misses) is int and 0 <= misses <= PILOT, "pilot count")
    return "plain" if 400 * misses >= 93 * PILOT else "directed"


def pilot_error(low):
    return math.ceil(PPB * exp_inverse(2 * PILOT * (mismatch(low) - F(93, 400)) ** 2))


def compute():
    factors = {}
    for name, stake in STAKES.items():
        values = scores(name)
        for s in (False, True):
            u = [values[swap(j) if s else j] for j in range(32)]
            compiled = ports.table(u)
            require(compiled == port_check.factors(u), "independent range")
            require(compiled[1] == stake * UNIT, "incorrect stake")
            require(compiled[0] == [check.ln_bounds(F(w, DEN))[0] for w in u], "scale")
        factors[name] = values
    a = endpoint("plain", LOW, 3_262_500, 4)
    b = endpoint("directed", NEAR, FAST, 3)
    c = endpoint("average", NEAR, HORIZON, 3)
    converse_rule = converse()
    missed = (
        b["miss_upper_ppb"]
        + c["miss_upper_ppb"]
        + pilot_error(NEAR)
        + converse_rule["early_any_hit_upper_ppb"]
    )
    require(missed <= (1 - TARGET) * PPB, "pair power")
    require(
        a["miss_upper_ppb"] + pilot_error(LOW) < (1 - TARGET) * PPB, "lag-one power"
    )
    require(LATE > 50 * FAST, "speed ratio")
    return {
        "format": "bell-broadcast-bounds/1",
        "low": [str(LOW), str(NEAR)],
        "threshold_ticks": TICKS,
        "pilot_slots": PILOT,
        "score_scale": DEN,
        "factors": factors,
        "lag": cutoff(),
        "converse": converse_rule,
        "pilot_miss_upper_ppb": [pilot_error(LOW), pilot_error(NEAR)],
        "endpoint": [a, b, c],
        "pair_success_lower_ppb": PPB - missed,
        "minimum_paired_lead_slots": EARLY - FAST,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--emit", action="store_true", help="print canonical proof data"
    )
    opt = parser.parse_args()
    value = compute()
    raw = wire(value)
    if opt.emit:
        sys.stdout.buffer.write(raw)
    else:
        require(raw == OUT.read_bytes(), "proof data differ")
        for item in value["endpoint"]:
            print(
                item["method"],
                item["slots_including_pilot"],
                "slots, conditional miss upper ppb",
                item["miss_upper_ppb"],
            )
        print("Paired success lower ppb", value["pair_success_lower_ppb"])
        print("Synthetic broadcast law. No measured speed or physical position claim.")


if __name__ == "__main__":
    main()
