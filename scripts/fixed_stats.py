"""Preregistered paired scheduling decisions for the fixed, model-based scores."""

from fractions import Fraction as F

from scripts import paired_stats as p

ARMS = ("reference", "same_score", "coupled", "average")
CHECKS = (208, 240, 272, 304)
LOW = (F(4, 25), F(21, 1000))
HIGH = (F(5), F(8, 1000))
SEED = 2026122101
CONTROL = 2026122100


def indicators(row):
    times = {a: p.acceptance(row, a) for a in ARMS}

    def certain(a, t):
        hi = times[a][1]
        return hi is not None and hi <= t * p.NS

    def possible(a):
        lo = times[a][0]
        return lo is not None and lo <= 200 * p.NS

    return (
        int(certain("average", 168) and certain("reference", 300)),
        int(certain("coupled", 194) and certain("same_score", 300)),
        int(possible("reference") or possible("same_score")),
    )


def inspect(rows):
    n = len(rows)
    if n not in CHECKS or any(
        row["index"] != i or row["seed"] != SEED for i, row in enumerate(rows)
    ):
        raise ValueError("wrong inspection")
    totals = list(map(sum, zip(*(indicators(row) for row in rows), strict=True)))
    tests = list(zip(totals, (LOW, LOW, HIGH), strict=True))
    first, second, upper = (p.reaches(n, k, z) for k, z in tests)
    return {
        "n": n,
        "L1_L2_U": totals,
        "lower_lower_upper_ppm": [p.confidence_ppm(n, k, z) for k, z in tests],
        "gates": [first, second, upper],
        "average_vs_reference": first and upper,
        "coupled_vs_same_score": second and upper,
        "both": first and second and upper,
        "unresolved": [r["index"] for r in rows if r.get("interrupted")],
        "target_ns": {a: p.quantiles(rows, a) for a in ARMS},
    }


def stop(rows):
    n = len(rows)
    return n in CHECKS and (n == CHECKS[-1] or inspect(rows)["both"])


def review(rows, final):
    if len(rows) > CHECKS[-1]:
        raise ValueError("extra enrollment")
    history = []
    for n in CHECKS:
        if n > len(rows):
            break
        h = inspect(rows[:n])
        history.append(h)
        if h["both"] and n < len(rows):
            raise ValueError("continued past success")
    if final and not stop(rows):
        raise ValueError("incomplete fixed timing study")
    return history
