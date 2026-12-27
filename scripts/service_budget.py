"""Residual service budgets for the fixed fresh-history projection.

Given a required lead in nanoseconds, invert the same seven rank cuts.
The multiplier acts only on finite residuals, rounded up in nanoseconds.
No interruption or missing statistical crossing disappears at zero cost.
"""

import argparse
import csv
import math
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import transport_check as proof


def limits(xs, tail, ranks, lead):
    """Return guaranteed, empirical and possible delay multipliers, inclusive.

    None is the empty set. A finite answer s denotes [0,s].
    A zero-cost row may make the answer unbounded.
    """
    result = []
    for col in (2, 1, 0):
        fits = []
        for d, indices in zip(tail, ranks, strict=True):
            k = indices[col]
            if d is None or k > len(xs):
                continue
            spare = -lead - xs[k - 1]
            if spare >= 0:
                fits.append(Fraction(spare, d) if d else math.inf)
        result.append(max(fits, default=None))
    return result


def budget(plan, report, lead):
    ranks = list(proof.levels())
    costs = proof.from_steps()[1][-1:-8:-1]
    for case in proof.CASES:
        for clock, den in (("cold", 1), ("ready", 0), ("share", 32)):
            for name in proof.ARMS[2:]:
                field = "vs_stop." + name
                differences = (
                    proof.recreate(field, den, day) for day in plan["cases"][case]
                )
                xs = sorted(x for x in differences if x is not None)
                fit = limits(xs, costs, ranks, lead)
                # Check all columns against the separately reported discrete scales,
                # including the off-by-one boundary at the requested lead.
                row = report["cases"][case][clock][field]
                for s, label in enumerate(("kept_failure_ns", "unit_ns", "doubled_ns")):
                    for t, cut in zip(reversed(row[label]), fit, strict=True):
                        proof.must(
                            (cut is not None and s <= cut)
                            == (t is not None and t <= -lead),
                            "inconsistent multiplier",
                        )
                yield [
                    case,
                    clock,
                    name,
                    lead,
                    *("empty" if f is None else str(f) for f in fit),
                ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lead_ns", type=int, nargs="?", default=1)
    args = parser.parse_args()
    if args.lead_ns < 1:
        parser.error("lead_ns must be positive")
    archive = ROOT / "results/service-transfer.json.gz"
    summary = ROOT / "results/service-transfer.json"
    plan, report, _ = proof.inspect(archive, summary)
    rows = list(budget(plan, report, args.lead_ns))
    proof.must(len(rows) == 36, "missing comparisons")
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(
        [
            "case",
            "clock",
            "method",
            "lead_ns",
            "guaranteed",
            "empirical",
            "possible_upper",
        ]
    )
    w.writerows(rows)


if __name__ == "__main__":
    main()
