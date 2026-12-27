"""Independent arithmetic check of the comparison tree, using only its integer rows.

The separate checker verifies mass constraints for each action directly.
It does not need to recover the parameters that generated the action.
"""

import argparse
import gzip
import hashlib
import json
import math
import sys
from bisect import bisect_right
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check import canonical, ensure

ONE = 1 << 31
RATIO = F(49, 48)
P = F((1 << 63) + math.isqrt(1 << 125), 1 << 64)
N = 5372
D = 405
R = 864
M = 960
J = 1100
K = 22
CERT = ROOT / "results/conditional-marks.json"
MOVES = ROOT / "results/mark-rows.txt.gz"


def validate(action, payment, last=False):
    """A witness needs enough honest mass and comparison mass for each branch."""
    honest = []
    comparison = []
    for jump, a, b in action:
        ensure(-128 <= jump < 128 and 0 <= a <= ONE and 0 <= b <= ONE, "stencil")
        honest.append(F(a + b, ONE))
        comparison.append(RATIO**jump * (a + b * RATIO) / ONE)
    ensure(honest[0] + honest[1] <= P and honest[2] <= 1 - P, "honest mass")
    ensure((not last) or honest[1] == 0, "excess marks")
    normal = max(F(4, 3) * comparison[0], 4 * comparison[2])
    ensure(normal + comparison[1] / payment <= 1, "insufficient comparison")


def rows(raw):
    items = raw.splitlines()
    ensure(len(items) == 3 + K * (J - M), "length")
    ensure(
        list(map(int, items[0].split())) == [D, J - M + 1, 2 * R + 1, K], "dimensions"
    )
    terminal = list(map(int, items[1].split()))
    ensure(
        len(terminal) == 2 * R + 1
        and all(
            0 <= v <= min(ONE, ONE * RATIO ** (i - R)) for i, v in enumerate(terminal)
        ),
        "terminal",
    )
    data = []
    # A different positive lower enclosure for exp(1).
    e = sum(F(1, 2**k * math.factorial(k)) for k in range(25)) ** 2
    for m in range(M, J + 1):
        section = []
        a = e * M * m**m / (m + 1) ** (m + 1)
        for j in range(1 if m == J else K):
            v = list(map(int, items[2 + (m - M) * K + j].split()))
            ensure(len(v) == 9, "columns")
            decision = [v[i : i + 3] for i in (0, 3, 6)]
            validate(decision, a, m == J)
            section.append(decision)
        data.append(section)
    return terminal, data


def packed(steps, terminal, data):
    """64-bit lanes in unbounded Python integers. No C code or foreign modules."""
    n = len(terminal)
    ones = ((1 << (64 * n)) - 1) // ((1 << 64) - 1)
    top = ones << 63
    mask = ones * ((1 << 32) - 1)
    highest = (n - 1) * 64
    repeat = ((1 << (64 * 128)) - 1) // ((1 << 64) - 1) << (64 * n)
    init = int.from_bytes(b"".join(v.to_bytes(8, "little") for v in terminal), "little")
    now = [init] * len(data)
    for _ in range(steps):
        ext = [v + (v >> highest) * repeat for v in now] + [0]
        nxt = []
        for r, moves in enumerate(data):
            best = 0
            for move in moves:
                total = 0
                for k, (jump, a, b) in enumerate(move):
                    v = ext[r + (k == 1)]
                    # Retain the first knot as an upper neighbor when
                    # the lower interpolation cell is just outside.
                    scaled = ((a * v) << 64) + b * v
                    jump += 1
                    total += (
                        scaled >> (64 * jump) if jump >= 0 else scaled << (-64 * jump)
                    )
                # All unshifted lanes are at most 2^62, so no carry.
                candidate = (total >> 31) & mask
                # Use a guard bit in each lane. Subtraction cannot borrow
                # across guard bits. Select the larger lane independently.
                guard = ((candidate | top) - best) & top
                choose = guard - (guard >> 63)
                best ^= (best ^ candidate) & choose
            nxt.append(best)
        now = nxt
    return [(now[0] >> (64 * i)) % 2**64 for i in range(n)]


def evaluate(v):
    """Compute prefix masses from exact integer binomials, without sharing recurrences."""
    ensure(len(v) == 2 * R + 1 and all(0 <= x <= ONE for x in v), "row")
    grid = [RATIO**i for i in range(-R, R + 1)]
    den = 1 << 224
    n = N - D
    # All counts outside this interval are ignored, even if favorable.
    start = 500
    a = int(P * 2**64)
    b = 2**64 - a
    atom = math.comb(n, start) * b**start * a ** (n - start)
    combined = 0
    for j in range(start, 1051):
        x = (atom * den) >> (64 * n)
        y = (math.comb(n - M, j) * 3 ** (n - M - j) * den) >> (2 * (n - M))
        atom, rem = divmod(atom * (n - j) * b, a * (j + 1))
        ensure(rem == 0, "atom")
        if not x or not y:
            continue
        z = F(y * 2**64, x * 160)
        i = bisect_right(grid, z) - 1
        if i < 0:
            continue
        if i == len(grid) - 1:
            q = v[-1]
        else:
            lo, hi = grid[i], grid[i + 1]
            q = math.floor(((hi - z) * v[i] + (z - lo) * v[i + 1]) / (hi - lo))
        combined += x * q
    upper = 1 + F(1, 160) - F(combined, den * ONE) + F(N, 1 << 64)
    ensure(upper < F(3909, 4000), "independent comparison")
    return math.ceil(upper * 10**12)


def audit(full):
    spec = json.loads(CERT.read_bytes())
    ensure(
        spec["slots"] == N
        and spec["prefix_marks"] == M
        and spec["cap"] == J
        and spec["tail_slots"] == D
        and spec["step"] == [49, 48]
        and spec["radius"] == R
        and spec["factor"] == [1, 160]
        and spec["unit"] == ONE,
        "statement",
    )
    ensure(8 * (P - F(1, 2)) ** 2 < 1 < 8 * (P + F(1, 2**64) - F(1, 2)) ** 2, "law")
    with gzip.open(MOVES, "rb") as f:
        raw = f.read(500001)
    ensure(
        len(raw) <= 500000 and hashlib.sha256(raw).hexdigest() == spec["input_sha256"],
        "action file",
    )
    terminal, data = rows(raw)
    print("Independently funded all comparison actions.", flush=True)
    if full:
        v = packed(D, terminal, data)
        ensure(
            hashlib.sha256(canonical(v)).hexdigest() == spec["row_sha256"],
            "propagation",
        )
        value = evaluate(v)
        print("Independent upper in trillionths", value, flush=True)
        ensure(value <= spec["upper_ppt"], "comparison precision")
    else:
        print("Weights only. Supply --full to recompute the overlap and upper bound.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--full", action="store_true")
    audit(cli.parse_args().full)
