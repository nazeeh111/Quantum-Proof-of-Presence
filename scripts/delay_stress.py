"""Post-evaluation sensitivity to uncovered service delay and missing receipts.

The scenario takes h/280 from the bottom of the delay CDF, starting with
the fastest assignments. This simultaneously attains all allowed lower
CDF values. It is unrelated to optical loss or to the false acceptance risk.
"""

import csv
import sys
from bisect import bisect_right
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import transport_check as check


def least_timely(costs, extra, scale):
    """Ascending costs, None meaning an undelivered request."""
    check.must(type(extra) is int and 0 <= extra <= len(costs), "shift")
    check.must(type(scale) is int and scale >= 0, "scale")
    return [None if v is None else v * scale for v in costs[extra:]] + [None] * extra


def cut(xs, delays, orders):
    """Time difference in ns. The columns are lower, empirical, upper."""
    ans = []
    for column in zip(*orders, strict=True):
        candidates = [
            xs[r - 1] + d
            for r, d in zip(column, reversed(delays), strict=False)
            if d is not None and r <= len(xs)
        ]
        ans.append(min(candidates, default=None))
    return ans


def scenarios(plan, report):
    days = plan["cases"]["reference"]
    x = [check.recreate("vs_stop.completed", 1, row) for row in days]
    finite = sorted(v for v in x if v is not None)
    orders = list(check.levels())
    original = check.from_steps()[1]
    primary = report["cases"]["reference"]["cold"]["vs_stop.completed"]
    for h in range(len(orders)):
        for s, field in enumerate(("kept_failure_ns", "unit_ns", "doubled_ns")):
            d = least_timely(original, h, s)
            result = cut(finite, d, orders)
            if h == 0:
                check.must(result == primary[field], "base case")
            t = result[1]
            # Exhibit one transport that fails at t-1. Certify sufficiency at
            # t by an integer count over every finite cost, including ties.
            check.challenge(x, d, t)
            if t is not None:
                population = len(x) * len(d)
                low = max(
                    len(d) * bisect_right(finite, t - v) - j * len(x)
                    for j, v in enumerate(reversed(d))
                    if v is not None
                )
                check.must(
                    low >= (3909 * population + 3999) // 4000, "insufficient cut"
                )
            yield [h, s, *result]


def main():
    if len(sys.argv) != 1:
        raise SystemExit("Use ./transfer-check --delay-stress")
    source = ROOT / "results/service-transfer.json.gz"
    summary = ROOT / "results/service-transfer.json"
    plan, report, _ = check.inspect(source, summary)
    data = list(scenarios(plan, report))
    csv_out = csv.writer(sys.stdout, lineterminator="\n")
    csv_out.writerow(
        [
            "extra_per_280",
            "finite_scale",
            "lower_delta_ns",
            "empirical_delta_ns",
            "upper_delta_ns",
        ]
    )
    csv_out.writerows(["inf" if x is None else x for x in r] for r in data)


if __name__ == "__main__":
    main()
