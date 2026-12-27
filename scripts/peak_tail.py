"""Honest-power upper bound with the peak paid before a suffix of 2,316 slots.

This calculation concerns the ideal routing law and the peak charge only.
It does not inspect empirical times, authorize an attempt or price a smaller
finite-horizon charge. All comparisons here use rational arithmetic.
"""

import argparse
import hashlib
import itertools
import json
import math
import subprocess
import tempfile
from bisect import bisect_right
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "results/peak-tail.json"
KERNEL = ROOT / "native/peak_tail.c"
D = 2316
MARKS = 605
COUPLING = 1 << 64
P = F(COUPLING // 2 + math.isqrt(COUPLING**2 // 8), COUPLING)
K = 4 * P - 3
RATE = 960
UNIT = 1 << 31
PREC = 1 << 384
BASE = 88
STEP = F(BASE + 1, BASE)
WIDTH = BASE * 92
OPTIONS = 9
FACTOR = F(31, 5000)
SCHEDULE = (5400, 5404, 5405, 5406, 5407)
PARTITION = (
    (2400, 100),
    (5000, 95),
    (6200, 40),
    (7400, 15),
    (9500, 10),
    (10500, 15),
    (11700, 30),
    (13000, 60),
    (15000, 150),
)


def require(test, label):
    if not test:
        raise ValueError(label)


def ceil(a, b):
    return -(-a // b)


def law():
    require(
        8 * (P - F(1, 2)) ** 2 < 1 < 8 * (P + F(1, COUPLING) - F(1, 2)) ** 2,
        "win enclosure",
    )
    require(0 < MARKS < RATE and 0 < D * K <= RATE, "prefix and residual cost")
    # H'(t)/H(t) = 960 - m/t. The derivative after dividing by M(t)^D
    # is nonpositive throughout [1,4/3], as follows from its right endpoint.
    t = F(4, 3)
    require(RATE - MARKS / t <= D * K / (1 + K * (t - 1)), "nonincreasing ratio")


def edges():
    values = [600]
    for stop, step in PARTITION:
        values.extend(range(values[-1] + step, stop, step))
        values.append(stop)
    return [1 + F(i, 100000) for i in values]


def slope(left, right):
    """For t in the interval use unnormalised honest mass 1/S on a hold."""
    require(1 <= left < right <= F(4, 3), "peak interval")
    den = 1 + (RATE - MARKS / left) * (right - left) / D
    result = (1 + K * (right - 1)) / den
    require(1 <= result <= 1 + K * (right - 1), "hold price")
    return result


def down_power(x, n):
    """A lower bound for PREC*x^n, x nonnegative."""
    require(x >= 0 and n >= 0, "negative power")
    a = math.floor(PREC * x)
    b = PREC
    while n:
        if n & 1:
            b = b * a // PREC
        a = a * a // PREC
        n >>= 1
    return b


def budget(left, price, slots=D):
    """Floor from below of PREC*exp(960*(left-1))/left^m/price^slots."""
    x = RATE * (left - 1) / 256
    require(0 <= x <= 2 and price >= 1, "interval scaling")
    e = sum(x**i / math.factorial(i) for i in range(18))
    numerator = down_power(e, 256)
    upper = down_power(1 / left, MARKS)
    return numerator * upper * down_power(1 / price, slots) // PREC**2


def split(mass, multiplier, powers):
    j = bisect_right(powers, multiplier) - 1
    require(0 <= j < len(powers) - 1, "jump range")
    high = mass * (multiplier - powers[j]) / (powers[j + 1] - powers[j])
    return j - 128, math.floor((mass - high) * UNIT), math.floor(high * UNIT)


def moves(price, powers):
    out = []
    for i in range(1, OPTIONS + 1):
        weight = F(i, OPTIONS)
        a = 1 + weight * (3 * price / (4 * P) - 1)
        b = 1 + weight * (price / (4 * (1 - P)) - 1)
        wa = split(P, a, powers)
        wb = split(1 - P, b, powers)
        require(wa[0] < 0 <= wb[0] and sum(wa[1:] + wb[1:]) <= UNIT, "action")
        out.append((*wa, *wb))
    return out


def knots(width=WIDTH):
    # Terminal values rounded down. Separately round the actual abscissas
    # upward for interpolation of the final values. Both reduce credited mass.
    initial, high = [UNIT], [PREC]
    for _ in range(width):
        initial.append(initial[-1] * BASE // (BASE + 1))
        high.append(ceil(high[-1] * BASE, BASE + 1))
    require(all(a > b for a, b in itertools.pairwise(high)), "grid precision")
    return initial[::-1], high[::-1]


def encode(d, initial, rows):
    n = len(rows[0])
    require(all(len(r) == n for r in rows), "action count")
    seq = [[len(rows), d, len(initial), n], initial]
    seq.extend(action for group in rows for action in group)
    return "".join(" ".join(map(str, row)) + "\n" for row in seq).encode("ascii")


def propagate(binary, source):
    return subprocess.check_output([binary], input=source)


def scalar(d, initial, actions):
    """Slow direct check for a reduced input."""
    values = initial
    for _ in range(d):

        def at(j, row=values):
            return 0 if j < 0 else row[min(j, len(row) - 1)]

        results = []
        for j, prev in enumerate(values):
            best = prev
            for k, x, y, l, z, w in actions:
                amount = (
                    x * at(j + k)
                    + y * at(j + k + 1)
                    + z * at(j + l)
                    + w * at(j + l + 1)
                )
                best = max(best, amount // UNIT)
            results.append(best)
        values = results
    return values


def binary_at(folder):
    exe = Path(folder) / "tail"
    subprocess.run(
        ["cc", "-O3", "-std=c11", "-Wall", "-Wextra", "-Werror", KERNEL, "-o", exe],
        check=True,
    )
    return exe


def masses(n, x):
    """Outward recurrence starting at a central exact binomial term."""
    a, b = x.numerator, x.denominator - x.numerator
    k = n * b // (a + b)
    prob = [0] * (n + 1)
    prob[k] = PREC * math.comb(n, k) * a ** (n - k) * b**k // (a + b) ** n
    for j in range(k, n):
        prob[j + 1] = prob[j] * (n - j) * b // ((j + 1) * a)
    for j in range(k, 0, -1):
        prob[j - 1] = prob[j] * j * a // ((n - j + 1) * b)
    require(0 < sum(prob) <= PREC, "loss masses")
    return prob


def interpolate(grid, values, x):
    j = bisect_right(grid, x) - 1
    if j < 0:
        return 0
    if j == len(grid) - 1:
        return values[j]
    return (values[j] * (grid[j + 1] - x) + values[j + 1] * (x - grid[j])) // (
        grid[j + 1] - grid[j]
    )


def high_tail():
    """Prefix peaks above the partition use an entirely unmarked tail."""
    p = masses(D, P)
    q = masses(D, F(3, 4))
    return [(x, y) for x, y in zip(p, q, strict=True) if x and y]


def distribution(n, factor=FACTOR):
    a = masses(n - D, P)
    b = masses(n - D - MARKS, F(3, 4))
    # The support of the comparison is shorter. Omitted atoms contribute zero.
    return [
        (x, y * factor.numerator * (1 << 64), x * factor.denominator)
        for x, y in zip(a, b)
        if x and y
    ]


def price(n, terms, parts, grid, rows, tail, factor=FACTOR):
    cash = edges()
    low = budget(cash[0], 1 + K * (cash[0] - 1))
    high = budget(cash[-1], F(1), 0)
    minima = []
    for _, num, den in terms:
        x = num * low // den
        y = num * high // den
        covered = sum(min(PREC * g, y * h) for g, h in tail)
        minima.append(min(UNIT, x * UNIT // PREC, covered * UNIT // PREC**2))
    for column, values in zip(parts, rows, strict=True):
        for i, (_, num, den) in enumerate(terms):
            if minima[i]:
                w = num * column // den
                minima[i] = min(minima[i], interpolate(grid, values, w))
    total = sum(x[0] * v for x, v in zip(terms, minima, strict=True))
    overlap = F(total, PREC * UNIT)
    bound = 1 + factor - overlap + F(n, COUPLING)
    require(0 < overlap <= 1, "overlap")
    return {
        "slots": n,
        "overlap_ppt_down": math.floor(overlap * 10**12),
        "upper_ppt": math.ceil(bound * 10**12),
        "prefix_sha256": hashlib.sha256(
            (" ".join(map(str, minima)) + "\n").encode("ascii")
        ).hexdigest(),
    }


def parameters():
    law()
    partitions = edges()
    powers = [STEP**i for i in range(-128, 129)]
    prices = [slope(a, b) for a, b in itertools.pairwise(partitions)]
    weights = [budget(a, b) for a, b in zip(partitions, prices)]
    actions = [moves(s, powers) for s in prices]
    return weights, actions


def prepare():
    weights, actions = parameters()
    initial, grid = knots()
    return weights, actions, initial, grid


def checked_rows(raw, n, width=WIDTH):
    from array import array

    rows = []
    for line in raw.splitlines():
        v = array("I", map(int, line.split()))
        require(
            len(v) == width + 1
            and v[-1] == UNIT
            and all(x <= y for x, y in itertools.pairwise(v)),
            "numerical row",
        )
        rows.append(v)
    require(len(rows) == n, "number of peak intervals")
    return rows


def derive():
    weights, actions, initial, grid = prepare()
    data = encode(D, initial, actions)
    print(
        "Verified",
        len(weights),
        "peak intervals and",
        len(actions) * OPTIONS,
        "actions",
        flush=True,
    )
    work = ROOT / "build"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as folder:
        exe = binary_at(folder)
        tiny = initial[-131:]
        sample = actions[::73]
        control = propagate(exe, encode(7, tiny, sample))
        require(
            [list(map(int, s.split())) for s in control.splitlines()]
            == [scalar(7, tiny, choice) for choice in sample],
            "short propagation",
        )
        raw = propagate(exe, data)
    result = report(weights, grid, data, raw)
    return json.dumps(result, sort_keys=True, indent=2).encode("ascii") + b"\n"


def report(weights, grid, data, raw):
    rows = checked_rows(raw, len(weights))
    tail = high_tail()
    bounds = []
    for n in SCHEDULE:
        point = price(n, distribution(n), weights, grid, rows, tail)
        print("Horizon", n, "upper in trillionths", point["upper_ppt"], flush=True)
        bounds.append(point)
    return {
        "charge": "peak",
        "tail": D,
        "marks": MARKS,
        "scale": UNIT,
        "p": [P.numerator, P.denominator],
        "factor": [FACTOR.numerator, FACTOR.denominator],
        "width": WIDTH,
        "grid": [STEP.numerator, STEP.denominator],
        "intervals": len(weights),
        "actions_per_interval": OPTIONS,
        "input_sha256": hashlib.sha256(data).hexdigest(),
        "rows_sha256": hashlib.sha256(raw).hexdigest(),
        "bounds": bounds,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--write", type=Path, help="save the new result in a fresh file"
    )
    args = parser.parse_args()
    result = derive()
    if args.write:
        with args.write.open("xb") as stream:
            stream.write(result)
    else:
        require(RESULT.read_bytes() == result, "different upper bound")
