"""Finite-horizon risk of a count threshold under unrestricted feedback.

Uses no measurement inputs. A probability is a joint bound with the
predictable failure budget, never a conditional probability given the budget.
"""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/calendar-risk.json"
UNIT = 1 << 40
D = 128
RHO = F(91, 4000)
ALPHA = F(1, 20)
STARTS = [131, 213, 286, 353, 418]
DESIGNS = [
    (140, 0),
    (140, 1),
    (180, 0),
    (280, 1),
    (280, 2),
    (280, 3),
    (348, 2),
    (396, 3),
    (396, 4),
]
TRILLION = 10**12


def need(test, message):
    if not test:
        raise ValueError(message)


def block(n, k, p):
    """First k+1 binomial masses as numerators over a single integer."""
    a, b = p.numerator, p.denominator
    need(0 <= a <= b, "probability")
    return [
        math.comb(n, j) * a**j * (b - a) ** (n - j) if j <= n else 0
        for j in range(k + 1)
    ], b**n


def independent(n, k):
    terms, total = block(n, k, RHO)
    return F(sum(terms), total)


def construction(n, k):
    """Take a deterministic remainder on paths that reach a count boundary."""
    if n <= 44 * k:
        return independent(n, k)
    first = n - 44 * k
    p = (RHO * n - k) / first
    state, den = block(first, k, p)
    hit = state[0]
    state[0] = 0
    segment, w = block(44, k, F(1, 44))
    for j in range(1, k + 1):
        state = [
            sum(state[u] * segment[t - u] for u in range(t + 1)) for t in range(k + 1)
        ]
        hit = hit * w + state[j]
        state[j] = 0
        den *= w
    return F(hit, den)


def computed():
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as temp:
        binary = Path(temp) / "bound"
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O3",
                ROOT / "native/calendar_risk.c",
                "-o",
                binary,
            ],
            check=True,
        )
        raw = subprocess.check_output([binary])
    answers = {}
    for j, line in enumerate(raw.splitlines()):
        n, k, left, right = map(int, line.split())
        need(
            (n - 1, k) == divmod(j, 5) and 0 <= left <= UNIT and 0 <= right <= UNIT,
            "upper grid",
        )
        t = n * D * RHO
        frac = t - math.floor(t)
        answers[n, k] = ((1 - frac) * left + frac * right) / UNIT
    need(len(answers) == 5 * max(STARTS), "missing horizon")
    return answers, hashlib.sha256(raw).hexdigest()


def down(p):
    return math.floor(TRILLION * p)


def up(p):
    return math.ceil(TRILLION * p)


def report():
    values, stamp = computed()
    minima = []
    for k, n in enumerate(STARTS):
        lo, at = min((construction(j, k), j) for j in range(1, n))
        hi = values[n, k]
        need(lo > ALPHA >= hi >= construction(n, k), "first sufficient horizon")
        need(
            all(values[j, k] >= construction(j, k) for j in range(1, n)),
            "lower exceeds upper",
        )
        if k == 0:
            need(hi >= independent(n, k), "zero-miss upper")
        minima.append(
            {
                "misses": k,
                "first": n,
                "weakest_earlier_length": at,
                "earlier_lower_ppt": down(lo),
                "upper_ppt": up(hi),
            }
        )
        print(
            "Misses",
            k,
            "first length",
            n,
            "earlier lower",
            down(lo),
            "grid upper",
            up(hi),
            flush=True,
        )
    designs = []
    for n, k in DESIGNS:
        iid = independent(n, k)
        lo = max(construction(n, k), iid)
        hi = values[n, k]
        need(hi >= lo, "inconsistent enclosures")
        designs.append(
            {
                "n": n,
                "misses": k,
                "iid_ppt": [down(iid), up(iid)],
                "lower_ppt": down(lo),
                "grid_upper_ppt": up(hi),
            }
        )
    return {
        "failure_rate": [91, 4000],
        "risk": [1, 20],
        "grid": D,
        "unit": UNIT,
        "rows_sha256": stamp,
        "least_lengths": minima,
        "examples": designs,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--write", type=Path, help="save in a fresh file")
    options = cli.parse_args()
    raw = (json.dumps(report(), indent=2, sort_keys=True) + "\n").encode("ascii")
    if options.write:
        with options.write.open("xb") as f:
            f.write(raw)
    else:
        need(raw == OUT.read_bytes(), "finite risk table changed")
