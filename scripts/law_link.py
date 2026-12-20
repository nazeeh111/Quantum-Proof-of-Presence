"""Finite product-law sensitivity with exact arithmetic on 32 outcomes.

The calculation concerns ideal draws at the specified probabilities. It makes
no assertion that a PRNG is an independent source or that an instrument has
the specified law. Confidence in the source is separate from null validity.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as F
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.design import law

PPB = 10**9
GOAL = 977_250_000
CAP = F(3, 100_000_000)


def need(test, reason):
    if not test:
        raise ValueError(reason)


def data(key):
    return json.loads((ROOT / key).read_bytes())


def exact(matrix):
    """Normalize each agreement row as a rational. Split mismatches fairly."""
    d = F(1, 500_000)
    return [
        (1 - d) * F(matrix[u % 4][u // 4 % 4], 4 * sum(matrix[u % 4]))
        if u // 8 % 2 == u // 16
        else d / 16
        for u in range(32)
    ]


def laws():
    matrix = data("data/reference.json")["estimate"]
    normalized = exact(matrix)
    for row, col, step in data("math/power.json")["reference_edits"]:
        matrix[row][col] += step
    need(all(sum(row) == 10**10 for row in matrix), "reference row sums")
    p = exact(matrix)
    fp = list(map(F, law()))
    residual = fp[:-1] + [1 - sum(fp[:-1])]
    grid = [F(0)] * 32
    edges = []
    for xy in range(4):
        cuts = [
            round(x * (1 << 62)) for x in accumulate(4 * a for a in fp[xy + 4 :: 4])
        ]
        need(
            sorted(cuts) == cuts and 0 <= cuts[0] <= cuts[-1] <= 1 << 53,
            "mask probability",
        )
        edges.append(cuts)
        grid[xy] = (F(1) - F(cuts[-1], 1 << 62)) / 4
        for j, (a, b) in enumerate(zip([0, *cuts[:-1]], cuts, strict=True), 1):
            grid[4 * j + xy] = F(b - a, 1 << 64)
    return (
        p,
        {"renormalized": normalized, "binary64_remainder": residual, "mask": grid},
        edges,
    )


def divergence(p, q):
    need(min(p) > 0 and min(q) >= 0 and sum(p) == sum(q) == 1, "probabilities")
    return sum((x - y) ** 2 / x for x, y in zip(p, q, strict=True))


def ceiling_sqrt(x):
    need(x >= 0, "negative variance")
    if not x:
        return 0
    k = math.isqrt((x.numerator - 1) // x.denominator) + 1
    need((k - 1) ** 2 < x <= k * k, "sqrt")
    return k


def transport(bound, direction, cap=CAP):
    """Nearest outward 1e-9 bound by projection onto an event."""
    need(
        type(bound) is int
        and 0 < bound < PPB
        and direction in ("lower", "upper")
        and 0 <= cap < 1,
        "probability or direction",
    )
    correction = ceiling_sqrt(bound * (PPB - bound) * cap / (1 - cap))
    return (
        max(0, bound - correction)
        if direction == "lower"
        else min(PPB, bound + correction)
    )


def base_bounds():
    d = data("results/deadline.json")
    h = data("results/first_passage.json")
    f = data("results/feedback.json")["probability"]
    o = data("results/outage.json")["probability"]
    rows = [
        ("active.averaged.144400ms", "lower", h["fine"]["success_lower_1e9"]),
        ("active.whole.144s", "upper", h["coarse"]["success_upper_1e9"]),
        ("active.whole.145s", "lower", h["terminal_145_lower_1e9"]),
        ("active.single.144900ms", "upper", h["endpoint"]["success_upper_1e9"]),
        (
            "active.constant_class.165s",
            "upper",
            d["constant_class"]["success_upper_1e9"],
        ),
        ("active.general_class.139s", "upper", d["general_class"]["success_upper_1e9"]),
    ]
    for pair in data("results/two_looks.json")["pairs"]:
        rows.append(
            (f"active.two.{pair['second']}slots", "lower", pair["success_lower_1e9"])
        )
    for key, side in (
        ("constant_class", "upper"),
        ("general_class", "upper"),
        ("fine", "lower"),
        ("whole", "lower"),
        ("whole_early", "upper"),
        ("single", "upper"),
    ):
        rows.append(("feedback." + key, side, f[key]["success_" + side + "_ppb"]))
    for pair in f["pairs"]:
        rows.append(
            (
                f"feedback.two.{pair['last_active_slot']}slots",
                "lower",
                pair["success_lower_ppb"],
            )
        )
    for mode in ("seconds", "slots"):
        for key in ("fine", "whole"):
            rows.append(
                (f"outage.{mode}.{key}", "lower", o[mode][key]["success_lower_ppb"])
            )
    return rows


def prove():
    p, alternatives, cuts = laws()
    distances = {k: divergence(p, v) for k, v in alternatives.items()}
    need(max(distances.values()) * 210_000_000 <= CAP, "exceeds envelope")
    rows = {}
    for name, side, x in base_bounds():
        y = transport(x, side)
        need((y > GOAL if side == "lower" else y < GOAL), "target not resolved")
        rows[name] = {"side": side, "baseline_ppb": x, "robust_ppb": y}
    return {
        "scope": "Theoretical probabilities at the stated laws, conditional on the divergence budget. No guarantee about a PRNG, elapsed time or a laboratory.",
        "slot_chi2": {k: str(v) for k, v in distances.items()},
        "training_plus_test": str(
            150_000_000 * distances["binary64_remainder"]
            + 60_000_000 * distances["mask"]
        ),
        "path_cap": str(CAP),
        "mask_edges": cuts,
        "bounds": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path)
    a = parser.parse_args()
    record = prove()
    if a.write:
        with a.write.open("x") as f:
            json.dump(record, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        need(record == data("results/law-link.json"), "law comparison drift")
    print(len(record["bounds"]), "bounds still resolve the target at path budget", CAP)


if __name__ == "__main__":
    main()
