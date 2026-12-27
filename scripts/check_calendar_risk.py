"""Recheck finite delivery risk without any project imports.

Default: reconstruct every counterexample by first passage, check exposure
and inspect the fixed statement. --full: also bound every upper example
by a vectorized Bernstein-polynomial recursion over unrestricted choices.
"""

import argparse
import hashlib
import json
import math
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "results/calendar-risk.json"
SHA = "c069f50edddbacb3bd4713b4bf6cbd9b5918cf03e3c3d5b592debe1b4d787367"
PP = 10**12
GOAL = Q(91, 4000)
MINIMUM = [131, 213, 286, 353, 418]


def require(ok, why):
    if not ok:
        raise ValueError(why)


def masses(n, p, m):
    require(n >= 0 and 0 < p < 1, "invalid segment")
    term = (1 - p) ** n
    ratio = p / (1 - p)
    out = [term]
    for k in range(m):
        term = term * (n - k) * ratio / (k + 1)
        out.append(term)
    return out


def independent(n, k):
    return sum(masses(n, GOAL, k))


def lower(n, m):
    # First crossing at checkpoint j needs exactly j misses. Subtract
    # paths already absorbed from the unconditional endpoint probability.
    n0 = n - 44 * m
    if n0 <= 0:
        return independent(n, m)
    p = (n * GOAL - m) / n0
    initial = masses(n0, p, m)
    tails = [masses(44 * j, Q(1, 44), j) for j in range(m + 1)]
    first = []
    for j in range(m + 1):
        require(
            n0 * p + j + (m - j) == n * GOAL and n0 + 44 * j + (m - j) <= n,
            "unpaid exposure",
        )
        full = sum(initial[j - i] * tails[j][i] for i in range(j + 1))
        charged = sum(h * tails[j - i][j - i] for i, h in enumerate(first))
        require(full >= charged, "negative hit")
        first.append(full - charged)
    return sum(first)


def counterexamples(data):
    require([r["first"] for r in data["least_lengths"]] == MINIMUM, "designs")
    for k, r in enumerate(data["least_lengths"]):
        n = r["first"]
        bound, limit = min((lower(j, k), j) for j in range(1, n))
        require(
            bound > Q(1, 20)
            and PP // 20 < r["earlier_lower_ppt"] == int(bound * PP)
            and limit == r["weakest_earlier_length"]
            and k == r["misses"],
            "earlier length",
        )
        require(lower(n, k) * PP <= r["upper_ppt"] <= PP // 20, "claimed interval")
    for r in data["examples"]:
        n, k = r["n"], r["misses"]
        prob = independent(n, k)
        require(
            r["iid_ppt"] == [math.floor(prob * PP), math.ceil(prob * PP)],
            "binomial interval",
        )
        require(
            int(max(lower(n, k), prob) * PP) == r["lower_ppt"] <= r["grid_upper_ppt"],
            "example",
        )
    require(independent(280, 2) < Q(1, 20) < lower(280, 2), "feedback example")


def advance(current, d, unit):
    # current[k,i] bounds success with k remaining misses at exposure i/d.
    # Use the two quadratic Bernstein polygons on the two halves of each
    # cell in residual exposure y. Each conditional mixture is affine in x.
    import numpy as np

    limit = current.shape[1] - 1
    require(
        current.dtype == np.int64
        and 0 < d <= limit
        and 0 < unit
        and (4 * d + 8) * unit < 2**63
        and current.min() >= 0
        and current.max() <= unit,
        "array range",
    )
    miss = np.zeros_like(current)
    miss[1:] = current[:-1]
    slope = current - miss
    drop = slope[:, :-1] - slope[:, 1:]
    old = d * current
    best = 4 * old
    for l in range(1, d + 1):
        end = limit + 1 - l
        right = old[:, 1:]
        left = d * current[:, :end] - l * slope[:, :end]
        maxedge = np.maximum(left, right)
        # Four times the larger of the two interior Bernstein controls
        # after bisection. Their average bounds the shared midpoint.
        inner = left + right + 2 * maxedge + drop[:, :end]
        best[:, l:] = np.maximum(best[:, l:], np.maximum(4 * left, inner))
        old = left
    return np.minimum(unit, (best + (4 * d - 1)) // (4 * d))


def all_upper():
    import numpy as np

    d = 128
    unit = 2**44
    stop = max(MINIMUM)
    count = math.ceil(stop * GOAL * d)
    data = np.zeros((len(MINIMUM), count + 1), dtype=np.int64)
    data[:, 0] = unit
    out = {}
    for n in range(1, stop + 1):
        data = advance(data, d, unit)
        index, t = divmod(n * 91 * d, 4000)
        for k, row in enumerate(data):
            top = (4000 - t) * int(row[index]) + t * int(row[index + 1])
            out[n, k] = Q(top, 4000 * unit)
    return out


def verify(full=False):
    raw = FILE.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SHA, "different claim")
    rows = json.loads(raw)
    counterexamples(rows)
    print("Rebuilt the explicit failure law at every smaller length.", flush=True)
    if not full:
        print(
            "This second pass checked lower bounds only. Add --full with NumPy to check sufficiency."
        )
        return
    answers = all_upper()
    for k, n in enumerate(MINIMUM):
        u = answers[n, k]
        require(
            lower(n, k) <= u <= Q(1, 20)
            and u * PP <= rows["least_lengths"][k]["upper_ppt"],
            "upper risk",
        )
        print(
            "Checked first sufficient length",
            n,
            "upper in trillionths",
            math.ceil(u * PP),
            flush=True,
        )
    for row in rows["examples"]:
        u = answers[row["n"], row["misses"]]
        require(row["lower_ppt"] <= u * PP <= row["grid_upper_ppt"], "example interval")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--full", action="store_true")
    verify(parser.parse_args().full)
