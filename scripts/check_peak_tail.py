"""Independent affordability and power audit for the peak-tail computation.

The proposed transitions supply no trusted probabilities. No project imports.
"""

import argparse
import gzip
import hashlib
import itertools
import json
import math
import subprocess
import tempfile
from bisect import bisect_right
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROWFILE = ROOT / "data/peak-transitions.txt.gz"
REPORT = ROOT / "results/peak-tail.json"
SOURCE = ROOT / "native/check_peak.c"
N = 1 << 336
L = 1 << 31
R = Fraction(89, 88)
D = 2316
M = 605
P = Fraction(2**63 + math.isqrt(2**125), 2**64)
C = 4 * P - 3
COUNT = 8097
CHOICES = 9
SAMPLES = [5400, 5404, 5405, 5406, 5407]
# Fix the public statement independently of any workbook, generator or CAS.
# This names the claim. It is never used to compute the numerical upper bound.
CLAIM = "59f2ae533d0b4653c5516efa62ae31a35338df9ffc5adffb433356196a651d6e"
TARGET = 977250000000


def ensure(test, why):
    if not test:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ranges():
    # Entries are excesses over one in hundred-thousandths.
    start = 600
    for limit, width in (
        (2400, 100),
        (5000, 95),
        (6200, 40),
        (7400, 15),
        (9500, 10),
        (10500, 15),
        (11700, 30),
        (13000, 60),
        (15000, 150),
    ):
        while start < limit:
            stop = min(start + width, limit)
            yield (1 + Fraction(start, 100000), 1 + Fraction(stop, 100000))
            start = stop


def rate(t):
    return 1 + C * (t - 1)


def certified_price(a, b):
    # A slightly higher hold price remains sound. Check its two end conditions.
    proposed = rate(b) * D / (D + (b - a) * (960 - M / a))
    s = Fraction(math.ceil(proposed * 2**180), 2**180)
    ensure(
        s >= 1 and D * (rate(b) / s - 1) <= (960 - M / a) * (b - a), "price coverage"
    )
    return s


def allowance(k, m, n, powers):
    ensure(-128 <= k < 128 and 0 <= m <= L and 0 <= n <= L, "bad shifted mass")
    return Fraction(m + n, L), powers[k] * (m + n * R) / L


def check_action(row, theta, s, powers):
    ensure(len(row) == 6, "rule size")
    x, dx = allowance(*row[:3], powers)
    y, dy = allowance(*row[3:], powers)
    ensure(x <= P and y <= 1 - P, "overspent honest law")
    ensure(dx <= P * (1 - theta) + theta * 3 * s / 4, "overspent win branch")
    ensure(dy <= (1 - P) * (1 - theta) + theta * s / 4, "overspent loss branch")


def check_input(data):
    ensure(
        8 * (P - Fraction(1, 2)) ** 2
        < 1
        < 8 * (P - Fraction(1, 2) + Fraction(1, 2**64)) ** 2,
        "law",
    )
    ensure(0 < M < 960 and D * C <= 960, "tail length")
    t = Fraction(4, 3)
    ensure((960 - M / t) * rate(t) < D * C, "end derivative")
    rows = data.splitlines()
    intervals = list(ranges())
    ensure(len(rows) == 2 + len(intervals) * CHOICES, "file extent")
    ensure(data == b"\n".join(rows) + b"\n", "line endings")
    ensure(rows[0] == b"509 2316 8097 9" and len(intervals) == 509, "dimensions")
    base = list(map(int, rows[1].split()))
    ensure(len(base) == COUNT and base[-1] == L, "terminal extent")
    ensure(
        rows[1] == b" ".join(str(z).encode("ascii") for z in base), "terminal spelling"
    )
    ensure(
        all(0 <= 89 * a <= 88 * b for a, b in itertools.pairwise(base)),
        "terminal payment",
    )
    powers = {i: R**i for i in range(-128, 128)}
    count = 2
    thresholds = []
    for a, b in intervals:
        s = certified_price(a, b)
        thresholds.append((a, s))
        for policy in range(1, CHOICES + 1):
            row = list(map(int, rows[count].split()))
            ensure(
                rows[count] == b" ".join(str(z).encode("ascii") for z in row),
                "integer spelling",
            )
            check_action(row, Fraction(policy, CHOICES), s, powers)
            count += 1
    ensure(count == len(rows), "trailing actions")
    return thresholds


def checked_rows():
    with gzip.open(ROWFILE, "rb") as f:
        raw = f.read(300001)
    ensure(len(raw) < 300001, "large action file")
    return raw, check_input(raw)


def binomial(n, win, first, end):
    """Integer binomial coefficients by an exact recurrence from zero losses."""
    a, b = win.numerator, win.denominator - win.numerator
    den = (a + b) ** n
    term = a**n
    out = []
    for j in range(end + 1):
        if j >= first:
            out.append(term * N // den)
        term, rem = divmod(term * b * (n - j), a * (j + 1))
        ensure(not rem, "nonexact binomial update")
    return out


def up(base, power):
    """Upper bound for N*base^power using a left-to-right binary power."""
    v = N
    for bit in bin(power)[2:]:
        v = -(-(v * v) // N)
        if bit == "1":
            v = -(-(v * base.numerator) // base.denominator)
    return v


def coeff(t, s, steps=D):
    # A different exponent split, degree and scale than the generator.
    r = Fraction(960, 128) * (t - 1)
    v = Fraction(1)
    for i in range(25, 0, -1):
        v = 1 + v * r / i
    lower = math.floor(N * v)
    for _ in range(7):
        lower = lower * lower // N
    return lower * N * N // (up(t, M) * up(s, steps))


def grid():
    """Exact powers, rounded up only at the requested abscissa."""
    a, b = N, 1
    axis = []
    for _ in range(COUNT):
        axis.append(-(-a // b))
        a *= 88
        b *= 89
    axis.reverse()
    ensure(axis == sorted(set(axis)), "independent grid")
    return axis


def put(weight, budget, axis, values):
    # Interpolate on mass before rounding.
    j = bisect_right(axis, budget // weight) - 1
    if j < 0:
        return 0
    if j == len(axis) - 1:
        return weight * values[j]
    delta = budget - weight * axis[j]
    return weight * values[j] + delta * (values[j + 1] - values[j]) // (
        axis[j + 1] - axis[j]
    )


def prefix_atoms(n):
    honest = binomial(n - D, P, 240, 775)
    other = binomial(n - D - M, Fraction(3, 4), 240, 775)
    return [(x, (31 * y) << 64) for x, y in zip(honest, other, strict=True) if x and y]


def init(atoms, high, low, tail):
    values = []
    for a, b in atoms:
        # a is honest weight in units of 1/N. The covered mass is in
        # units of 1/(N*L). Discarding either tail of the sum is safe.
        low_payment = b * low * L // (5000 * N)
        budget = b * high // 5000
        same = sum(min(a * N * x, budget * y) for x, y in tail)
        values.append(min(a * L, low_payment, same * L // (N * N)))
    return values


def audit_mass(raw, thresholds, samples=SAMPLES):
    axis = grid()
    low = coeff(Fraction(1006, 1000), rate(Fraction(1006, 1000)))
    high = coeff(Fraction(115, 100), Fraction(1), 0)
    tail = list(
        zip(
            binomial(D, P, 120, 740), binomial(D, Fraction(3, 4), 120, 740), strict=True
        )
    )
    atom = {n: prefix_atoms(n) for n in samples}
    best = {n: init(atom[n], high, low, tail) for n in samples}
    for row, (t, s) in zip(raw.splitlines(), thresholds, strict=True):
        v = list(map(int, row.split()))
        ensure(len(v) == COUNT and all(0 <= x <= L for x in v), "bad computed row")
        c = coeff(t, s)
        for n in samples:
            for j, (a, b) in enumerate(atom[n]):
                best[n][j] = min(best[n][j], put(a, b * c // 5000, axis, v))
    answers = {}
    for n in samples:
        value = (
            1 + Fraction(31, 5000) + Fraction(n, 2**64) - Fraction(sum(best[n]), N * L)
        )
        answers[n] = math.ceil(value * 10**12)
    return answers


def run_kernel(raw):
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as folder:
        exe = Path(folder) / "recheck"
        subprocess.run(
            ["cc", "-O3", "-std=c11", "-Wextra", "-Wall", "-Werror", SOURCE, "-o", exe],
            check=True,
        )
        return subprocess.check_output([exe], input=raw)


def statement(payload, actions, limits):
    ensure(digest(payload) == CLAIM, "changed published statement")
    report = json.loads(payload)
    ensure(report["input_sha256"] == digest(actions), "different actions")
    expected = {
        "actions_per_interval": CHOICES,
        "charge": "peak",
        "intervals": len(limits),
        "p": [P.numerator, P.denominator],
        "factor": [31, 5000],
        "marks": M,
        "width": COUNT - 1,
        "scale": L,
        "tail": D,
        "grid": [89, 88],
    }
    ensure(all(report[k] == v for k, v in expected.items()), "statement differs")
    ensure([v["slots"] for v in report["bounds"]] == SAMPLES, "horizon list")
    return report


def compare(bounds, recomputed):
    ensure(set(recomputed) == set(SAMPLES), "incomplete independent calculation")
    for row in bounds:
        n = row["slots"]
        upper = recomputed[n]
        ensure(type(upper) is int and 0 < upper <= row["upper_ppt"], "upper bound")
    ensure(recomputed[5406] < TARGET, "no separation by 5406")


def verify(full):
    actions, limits = checked_rows()
    report = statement(REPORT.read_bytes(), actions, limits)
    print(
        "Verified 509 intervals, 4,581 action budgets and terminal minorant.",
        flush=True,
    )
    if not full:
        print(
            "Actions only. Use --full for independent propagation and power verification."
        )
        return
    raw = run_kernel(actions)
    ensure(digest(raw) == report["rows_sha256"], "independent propagation differs")
    print("Independent reverse-grid recurrence matched every final row.", flush=True)
    values = audit_mass(raw, limits)
    compare(report["bounds"], values)
    for n in SAMPLES:
        print("Independent upper in trillionths at", n, values[n], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--full", action="store_true")
    verify(parser.parse_args().full)
