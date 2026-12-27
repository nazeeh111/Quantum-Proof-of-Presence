"""A finite upper bound for adaptive scores under the peak gate.

All transition prices are rational. The optional fast C11 kernel only
propagates integers. See docs/conditional-marks.md for the comparison.
"""

import argparse
import math
import subprocess
import sys
import tempfile
from bisect import bisect_right
from fractions import Fraction as F
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import ceiling, digest, require, wire

SLOTS = 5372
TAIL = 405
START = 960
CAP = 1100
W = 1 << 31
NEIGHBOR = 1 << 64
WIN = F(NEIGHBOR // 2 + math.isqrt(NEIGHBOR**2 // 8), NEIGHBOR)
STEP = F(49, 48)
RADIUS = 864
FACTOR = F(1, 160)
REPORT = ROOT / "results/conditional-marks.json"


@cache
def ratio(m):
    """Round Gamma_m / Gamma_(m+1) down, using a positive partial sum for e."""
    if m < START:
        return F(1)
    e = sum(F(1, math.factorial(j)) for j in range(25))
    r = e * F(START, m + 1) * F(m, m + 1) ** m
    require(0 < r < 1, "increment")
    return F((1 << 80) * r // 1, 1 << 80)


def weights(r, prob, multipliers):
    """Split w*r between adjacent knots in w, never in log w."""
    i = bisect_right(multipliers, r) - 1
    require(0 <= i < len(multipliers) - 1, "multiplier range")
    lo, hi = multipliers[i : i + 2]
    v = prob * (r - lo) / (hi - lo)
    return i - 128, math.floor((prob - v) * W), math.floor(v * W)


def move(m, f, b, multipliers):
    q = F(3, 4)
    a = ratio(m)
    normal = (1 - f) * q
    forced = f * a
    h = forced / (normal + forced)
    h = h + b * h * (1 - h)
    require(0 <= h < 1 and 0 <= f < 1, "mixture")
    ordinary = weights(normal / (WIN * (1 - h)), WIN * (1 - h), multipliers)
    mark = weights(forced / (WIN * h), WIN * h, multipliers) if h else (0, 0, 0)
    loss = weights((1 - f) * (1 - q) / (1 - WIN), 1 - WIN, multipliers)
    require(sum(z[1] + z[2] for z in (ordinary, mark, loss)) <= W, "mass")
    return ordinary, mark, loss


def policy(start=START, cap=CAP):
    multipliers = [STEP**j for j in range(-128, 129)]
    choices = [(F(0), F(0))]
    result = []
    for m in range(start, cap + 1):
        # The largest candidate gives equal scaled densities for a win and a loss
        # before the optional change of the honest weight on winning labels.
        top = (WIN - F(3, 4)) / (WIN - F(3, 4) + (1 - WIN) * ratio(m))
        alternatives = (
            choices
            if m == cap
            else choices
            + [
                (top * i / 7, b)
                for i in range(1, 8)
                for b in (F(0), F(1, 20), -F(1, 25))
            ]
        )
        result.append([move(m, f, b, multipliers) for f, b in alternatives])
    return result


def serialize(steps, initial, rows):
    count = len(rows[0])
    require(all(len(r) == count for r in rows[:-1]) and len(rows[-1]) == 1, "row shape")
    lines = [[steps, len(rows), len(initial), count], initial]
    lines.extend([x for part in move for x in part] for row in rows for move in row)
    return "".join(" ".join(map(str, v)) + "\n" for v in lines).encode("ascii")


def native(program, steps, initial, rows):
    text = subprocess.check_output([program], input=serialize(steps, initial, rows))
    data = list(map(int, text.split()))
    require(
        len(data) == len(initial) and all(0 <= i <= W for i in data), "kernel extent"
    )
    return data


def compile_kernel(directory):
    exe = directory / "marks"
    subprocess.run(
        [
            "cc",
            "-O3",
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            ROOT / "native/mark_overlap.c",
            "-o",
            exe,
        ],
        check=True,
    )
    return exe


def scalar(steps, initial, rows):
    """Direct scalar recursion for reduced independent kernel tests."""
    values = [initial] * len(rows)

    def read(r, i):
        return 0 if i < 0 else values[r][min(i, len(initial) - 1)]

    for _ in range(steps):
        nxt = []
        for m, choices in enumerate(rows):
            nxt.append([])
            for i in range(len(initial)):
                best = 0
                for decision in choices:
                    r = 0
                    for branch, (jump, lo, hi) in enumerate(decision):
                        row = m + int(branch == 1)
                        if lo:
                            r += lo * read(row, i + jump)
                        if hi:
                            r += hi * read(row, i + jump + 1)
                    best = max(best, r // W)
                nxt[-1].append(best)
        values = nxt
    return values[0]


def masses(n, a, b, unit):
    """Lower binomial masses by loss count. Both tails start from one exact atom."""
    k = n * b // (a + b)
    v = [0] * (n + 1)
    v[k] = math.comb(n, k) * b**k * a ** (n - k) * unit // (a + b) ** n
    for i in range(k, n):
        v[i + 1] = v[i] * (n - i) * b // ((i + 1) * a)
    for i in range(k, 0, -1):
        v[i - 1] = v[i] * i * a // ((n - i + 1) * b)
    require(sum(v) <= unit, "mass total")
    return v


def price(n, d, grid, v, factor=FACTOR):
    # For exactly START marks, Gamma_START=1 and no further normalization
    # is needed on the prefix. Lower bounds on both input measures suffice.
    scale = 1 << 192
    x = masses(n - d, WIN.numerator, WIN.denominator - WIN.numerator, scale)
    y = masses(n - d - START, 3, 1, scale)
    overlap = 0
    used = 0
    for a, b in zip(x[: len(y)], y, strict=True):
        if not a or not b:
            continue
        z = factor * (1 << 64) * b / a
        i = bisect_right(grid, z) - 1
        if i < 0:
            continue
        if i == len(grid) - 1:
            pay = v[i]
        else:
            theta = (z - grid[i]) / (grid[i + 1] - grid[i])
            pay = math.floor((1 - theta) * v[i] + theta * v[i + 1])
        overlap += a * pay
        used += 1
    require(0 < overlap <= scale * W, "overlap")
    bound = 1 + factor - F(overlap, scale * W) + F(n, NEIGHBOR)
    return {
        "contributing_counts": used,
        "overlap_lower_ppt": 10**12 * overlap // (scale * W),
        "upper_ppt": ceiling(10**12 * bound.numerator, bound.denominator),
    }


def derive():
    require(
        8 * (WIN - F(1, 2)) ** 2 < 1 < 8 * (WIN - F(1, 2) + F(1, NEIGHBOR)) ** 2,
        "win law",
    )
    rows = policy()
    grid = [STEP**i for i in range(-RADIUS, RADIUS + 1)]
    initial = [min(W, math.floor(g * W)) for g in grid]
    print("Verified rational coefficients for", len(rows), "mark counts.", flush=True)
    work = ROOT / "build"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, ignore_cleanup_errors=True) as directory:
        exe = compile_kernel(Path(directory))
        mini = policy(960, 964)
        tiny = initial[RADIUS - 42 : RADIUS + 43]
        require(
            native(exe, 7, tiny, mini) == scalar(7, tiny, mini),
            "small direct recursion",
        )
        v = native(exe, TAIL, initial, rows)
    print("Row", digest(wire(v)), flush=True)
    result = price(SLOTS, TAIL, grid, v)
    result.update(
        slots=SLOTS,
        tail_slots=TAIL,
        prefix_marks=START,
        cap=CAP,
        step=[STEP.numerator, STEP.denominator],
        radius=RADIUS,
        factor=[FACTOR.numerator, FACTOR.denominator],
        unit=W,
        row_sha256=digest(wire(v)),
        input_sha256=digest(serialize(TAIL, initial, rows)),
    )
    print(result, flush=True)
    require(result["upper_ppt"] < 977250000000, "no separation")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--write", type=Path)
    args = cli.parse_args()
    blob = wire(derive())
    if args.write:
        with args.write.open("xb") as handle:
            handle.write(blob)
    else:
        require(blob == REPORT.read_bytes(), "comparison drift")
