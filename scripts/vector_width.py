"""Directed proofs of finite-width power limits and two achievability results.

The implementation needs no floating-point operations or recordings.
Every displayed probability is an integer multiple of 10^-12.
"""

import argparse
import json
import sys
from collections import Counter
from fractions import Fraction as F
from math import ceil, floor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.design import GATES
from scripts import task_power as t
from scripts.task_factors import RISK, SCALE, need, tick
from scripts.vector_link import link

FILE = ROOT / "results/vector-width.json"
BUDGET = 480
WIDTH = 236
TARGET = F(3909, 4000)
PPB = 10**9
PSCALE = 10**12
RECOVERY = (280, 270, 560)
SCHEDULE = (
    1522,
    1748,
    2009,
    2309,
    2654,
    3052,
    3510,
    4039,
    4650,
    5355,
    6171,
    7117,
    8213,
    9486,
    10969,
    12698,
    14721,
    17095,
    19891,
    23198,
    27130,
    31835,
    37505,
    44403,
    52887,
    63473,
    76919,
    94407,
    117893,
    150926,
    200903,
    286332,
    460585,
    987130,
)
PACKING = (
    ((59, 59, 59, 59), 7772),
    ((60, 60, 58, 58), 10500),
    ((61, 59, 58, 58), 10392),
    ((62, 58, 58, 58), 5032),
    ((63, 57, 58, 58), 2384),
    ((64, 57, 57, 58), 1104),
    ((65, 57, 57, 57), 500),
)


def assignment(errors, counts):
    """Exhibit four local responses, in edge order 00,01,10,11."""
    e, f, g, h = errors
    mask = (1 << WIDTH) - 1
    ax = (0, e ^ g)
    by = (e, f)
    actual = [
        ax[x] ^ by[y] ^ (mask if x * y else 0) for x in range(2) for y in range(2)
    ]
    need(
        actual == [e, f, g, h] and max(actual) <= mask and min(actual) >= 0,
        "parity obstruction",
    )
    need(tuple(a.bit_count() for a in actual) == counts, "degree mismatch")


def partition(counts):
    need(
        len(counts) == 4 and min(counts) >= 0 and sum(counts) == WIDTH,
        "not a partition",
    )
    end = 0
    rows = []
    for k in counts:
        rows.append(((1 << k) - 1) << end)
        end += k
    assignment(rows, counts)


def constant(j):
    need(WIDTH // 4 <= j <= 3 * WIDTH // 4, "unattainable constant")
    extra = j - WIDTH // 4
    rows = [0, 0, 0, 0]
    for block in range(WIDTH // 4):
        q = min(extra, 2)
        extra -= q
        # Rows at weight two have column degrees 3,3,1,1.
        template = ((1, 2, 4, 8), (6, 9, 3, 3), (14, 13, 11, 7))[q]
        for k, v in enumerate(template):
            rows[k] |= v << (4 * block)
    need(extra == 0, "failed tiling")
    assignment(rows, (j,) * 4)


def obstruction(packing=PACKING):
    """Partition the honest weights without a numerical LP solver."""
    m = WIDTH
    for j in range(59, 178):
        constant(j)
    p = list(reversed(t.masses(m)))
    need(len(p) == 237, "error support")
    withdraw = Counter()
    weight = 0
    for counts, amount in packing:
        partition(counts)
        need(
            type(amount) is int
            and amount > 0
            and amount % 4 == 0
            and min(counts) >= 57
            and max(counts) <= 65,
            "withdrawal",
        )
        weight += amount
        for j in counts:
            withdraw[j] += amount // 4
    need(weight == sum(withdraw.values()), "lost mass")
    for j, k in withdraw.items():
        need(p[j][0] * PPB >= k * t.U, "insufficient tail mass")
    # Every high count is paired with its reflection and two zero counts.
    # For j=m we need three zeros. No reflected index is used twice.
    high = 0
    for j in range(178, m + 1):
        partition((j, m - j, 0, 0))
        need(p[m - j][0] * PPB >= p[j][1] * PPB + t.U * withdraw[m - j], "reflection")
        high += p[j][1]
    need(3 * high <= p[0][0], "zero reserve")
    # A remaining small count and two 35s. Then triples of equal counts.
    low = sum(v[1] for v in p[:20])
    need(p[35][0] - p[m - 35][1] >= 2 * low, "interior reserve")
    for j in range(59):
        block = (j, 35, 35) if j < 20 else (j, j, j)
        residual = m - sum(block)
        partition((*block, residual))
        constant(residual)
    eta = F(weight, PPB)
    slope = (1 - eta) / 3
    n = 1615
    need(slope > F(BUDGET, n) > 0, "increasing ratio")
    bound = F(1, 2**64) * ((1 + slope) / (1 + F(BUDGET, n))) ** n
    need(bound < TARGET, "insufficient obstruction")
    return {
        "width_at_most": m,
        "tasks": n,
        "local_mixture_ppb": weight,
        "mean_slope_up": str(slope),
        "withdrawals_ppb": {
            str(j): withdraw[j] for j in sorted(withdraw) if withdraw[j]
        },
        "hit_upper": ceil(PSCALE * bound),
    }


def branch(n, miss, stakes, divisor, returns):
    """All top counts except one optional near miss and these setting bets."""
    need(len(stakes) == len(returns) and len(stakes) + miss <= n, "branch length")
    top = 1 + t.BASE / 3
    near = 1 - t.BASE / 9
    gross = (n - miss - len(stakes)) * tick(top) + miss * tick(near)
    debit = ceil(BUDGET * t.LAMBDA * SCALE) + (n - len(stakes)) * t.dual_ticks(t.BASE)
    for a, w in zip(stakes, returns, strict=True):
        s = F(a, divisor)
        need(0 < s < 1, "stake")
        gross += tick((1 - s) * top + s * w)
        debit += t.dual_ticks((1 - s) * t.BASE)
    margin = gross - debit - RISK
    need(margin > 0, "unpaid charge")
    return {
        "first": len(stakes),
        "gross_ticks": gross,
        "debit_ticks": debit,
        "margin_ticks": margin,
    }


def recover():
    n = 1616
    rows = [branch(n, 0, [], 1000, [])]
    miss = F(1)
    for j, w in enumerate((2, 4, 4)):
        miss *= 1 - F(1, w)
        rows.append(branch(n, 1, RECOVERY[: j + 1], 1000, [0] * j + [w]))
    p = t.masses(231)
    top = F(sum(a for a, _ in p[174:]), t.U)
    near = F(p[173][0], t.U)
    # Keep disjoint events on a continued tape, even if a path stopped.
    base = top**n
    plus = (n - 3) * near * top ** (n - 1) * (1 - miss)
    need(miss == F(9, 32) and base + plus >= TARGET, "insufficient recovery")
    return {
        "width": 231,
        "tasks": n,
        "branches": rows,
        "blend_milli": list(RECOVERY),
        "top_task_lower": floor(PSCALE * top),
        "near_task_lower": floor(PSCALE * near),
        "all_top_lower": floor(PSCALE * base),
        "additional_lower": floor(PSCALE * plus),
        "hit_lower": floor(PSCALE * (base + plus)),
    }


def compact():
    n = 1615
    branches = [
        branch(n, 0, SCHEDULE[: j + 1], 10**6, [0] * j + [8])
        for j in range(len(SCHEDULE))
    ]
    h = F(t.indicator(259)[0], t.U)
    lower = 1 - F(7, 8) ** len(SCHEDULE) - n * (1 - h)
    need(lower >= TARGET, "insufficient compact power")
    return {
        "width": 259,
        "tasks": n,
        "branches": branches,
        "blend_ppm": list(SCHEDULE),
        "miss_upper": ceil((1 - h) * PSCALE),
        "hit_lower": floor(lower * PSCALE),
    }


def calculation():
    a = link(GATES, 231, 1000, 25000, 2000, 10**6, 118000, 150, 250)
    b = link(GATES, 259, 1000, 1000, 500, 10**6, 118000, 150, 250)
    need(
        min(a["minimum_remaining_ps_down"], b["minimum_remaining_ps_down"]) > 0,
        "negative slack",
    )
    return {
        "scope": "Ideal independent CHSH pairs given one shared setting per task. Link projections only. No measured timing or physical certification.",
        "probability_unit": PSCALE,
        "log_tick_unit": SCALE,
        "risk_ticks": RISK,
        "charge": "dual",
        "price": str(t.LAMBDA),
        "budget": BUDGET,
        "target": str(TARGET),
        "obstruction": obstruction(),
        "recovery": recover(),
        "compact": compact(),
        "scenarios": [a, b],
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", type=Path, help="new output for an independent audit")
    arg = cli.parse_args()
    d = calculation()
    raw = (json.dumps(d, sort_keys=True, indent=2) + "\n").encode("ascii")
    if arg.write:
        with arg.write.open("xb") as fh:
            fh.write(raw)
    else:
        need(FILE.read_bytes() == raw, "different width certificate")
    print(
        "Hit upper at width <=236 through task 1615",
        d["obstruction"]["hit_upper"],
        "/",
        PSCALE,
    )
    for k in ("recovery", "compact"):
        r = d[k]
        print(
            r["width"],
            "bits by task",
            r["tasks"],
            "hit lower",
            r["hit_lower"],
            "/",
            PSCALE,
            "least log margin in ticks",
            min(q["margin_ticks"] for q in r["branches"]),
        )
    print(d["scope"])


if __name__ == "__main__":
    main()
