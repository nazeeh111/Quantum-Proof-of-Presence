"""History-dependent honest power from a one-sided conditional CDF envelope.

Only the envelope draws are iid. No post-selection on whether a trial
clicked, or on realized active counts, is used. These are sufficient bounds
for the single fixed score in math/deadline.json.
"""

import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import deadline as d
from scripts import power as pw
from scripts.edgeworth import Bound

GRID = ((250, 150, 19), (500, 155, 18), (750, 160, 18), (1000, 165, 17))


def envelope(probabilities, ticks, epsilon):
    """Move epsilon from the highest scored symbol to the lowest."""
    pw.require(
        len(probabilities) == len(ticks) and sum(probabilities) == 1, "active law"
    )
    i = min(range(len(ticks)), key=ticks.__getitem__)
    j = max(range(len(ticks)), key=ticks.__getitem__)
    pw.require(ticks[i] < ticks[j] and 0 <= epsilon < probabilities[j], "envelope mass")
    worst = list(probabilities)
    worst[i] += epsilon
    worst[j] -= epsilon
    for level in set(ticks):
        P = sum(x for x, y in zip(probabilities, ticks, strict=True) if y <= level)
        W = sum(x for x, y in zip(worst, ticks, strict=True) if y <= level)
        pw.require(W == min(1, P + epsilon), "envelope CDF")
    return worst


def survival(j, m):
    """Tail at j log(8/7)/theta for independent Exp(theta) + Exp(m theta)."""
    pw.require(j >= 0 and type(m) is int and m > 1, "exponential grid")
    v = Q(7, 8) ** j
    return (m * v - v**m) / (m - 1)


def compute(p, ticks, slope, sec, theta, block, m, bmax):
    rate = d.RATE
    pw.require(
        0 <= bmax <= 75 and (sec + bmax) * rate <= 60_000_000 and rate % block == 0,
        "deadline",
    )
    core = Bound(p, ticks, sec * rate)
    gate = 64 * d.LN2 + Q(480 * slope, pw.TICK)
    loss, loss_rate = d.drawdown([Q(1, 4)] * 4, ticks[::6], theta * m, bmax * rate)
    extra, clean_rate = d.drawdown(p, ticks, theta, block - 1)
    delta = Q(pw.log_ticks(Q(8, 7))[1], pw.TICK) / theta
    # Independently round the dominating sum up. Keep the entire tail.
    tail = survival(0, m)
    failure = Q(0)
    for j in range(1, 97):
        after = survival(j, m)
        pw.require(0 <= after < tail, "survival weights")
        failure += (tail - after) * core.cdf(gate + loss + extra + j * delta, True)
        tail = after
    failure += tail
    pw.require(1 - failure > pw.ETA, "power not certified")
    return {
        **core.record,
        "theta": str(theta),
        "rate_multiplier": m,
        "active_seconds": sec,
        "max_outage_seconds": bmax,
        "block": block,
        "loss_shift_upper": str(loss),
        "extra_shift_upper": str(extra),
        "loss_drift_upper": str(loss_rate),
        "extra_drift_upper": str(clean_rate),
        "success_lower_1e9": math.floor((1 - failure) * 10**9),
    }


def proof():
    ticks, c, _ = d.average(d.DATA["average"])
    p = [x / 4 for row in pw.honest()[0] for x in row]
    rows = []
    for ppb, sec, lam in GRID:
        lower = envelope(p, ticks, Q(ppb, 10**9))
        rows.append(
            {
                "conditional_cdf_tolerance_ppb": ppb,
                "one_second": compute(
                    lower, ticks, c, sec + 1, Q(lam, 10), d.RATE, 16, min(75, 239 - sec)
                ),
                "twenty_ms": compute(lower, ticks, c, sec, Q(10), 5000, 3, 75),
            }
        )
    return {
        "scope": "One-sided conditional CDF tolerances for the fixed log score on active slots. Assumptions only, no empirical drift estimate.",
        "from_symbol": ticks.index(max(ticks)),
        "to_symbol": ticks.index(min(ticks)),
        "rows": rows,
    }


if __name__ == "__main__":
    print(json.dumps(proof(), indent=2))
