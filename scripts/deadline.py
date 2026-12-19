"""Verify finite-time power and feedback-outage certificates using rational arithmetic.

This is a post-evaluation theorem. No empirical samples are generated or fitted.
"""

import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import local_response as local
from scripts import power as pw
from scripts import power_limits as limits
from scripts.edgeworth import ERROR, TICK, Bound, ceil_grid, exponential, req

DATA = json.loads((ROOT / "math/deadline.json").read_bytes())
RATE = 250_000
OUTAGES = 75 * RATE
LN2 = Q(pw.log_ticks(Q(2))[1], TICK)
PPB = 10**9


def average(rows):
    req(
        DATA["units"] == pw.UNIT
        and len(rows) == 4
        and all(len(row) == 4 for row in rows),
        "units and rows",
    )
    req(
        all(
            type(v) is int and pw.UNIT // 2 <= v <= 3 * pw.UNIT // 2
            for row in rows
            for v in row
        ),
        "factor range",
    )
    totals = [
        sum(rows[i][v[x] + 2 * v[2 + y]] for i, (x, y) in enumerate(pw.SETTINGS))
        for v in pw.MENUS
    ]
    hi = max(totals)
    slope = math.ceil((1 - Q(min(totals), hi)) * TICK)
    ticks = []
    for row in rows:
        for a, z in pw.CELLS:
            value = 2 * (row[a] + row[a + 2]) if z == 2 else 4 * row[a + 2 * z]
            ticks.append(pw.log_ticks(Q(value, hi))[0])
    return ticks, slope, hi


def deadline(p, ticks, slope, seconds):
    core = Bound(p, ticks, seconds * RATE)
    gate = 64 * LN2 + Q(480 * slope, TICK)
    failure = core.cdf(gate, True)
    req(1 - failure > pw.ETA, "uncertified clean deadline")
    return {
        **core.record,
        "slope_ticks": slope,
        "log_ticks": ticks,
        "threshold_ticks": int(gate * TICK),
        "success_lower_1e9": math.floor((1 - failure) * PPB),
    }


def compare(p, positive, negative, seconds, delta):
    n = seconds * RATE
    r = Q(480, n)
    q = [(1 + r) * a - r * b for a, b in zip(positive, negative, strict=True)]
    req(min(q) > 0 and sum(q) == 1, "strictly positive comparison")
    ticks = [pw.log_ticks(x / y)[1] for x, y in zip(p, q, strict=True)]
    cdf = Bound(p, ticks, n)
    miss = cdf.miss(delta)
    req(1 - miss < pw.ETA, "inconclusive class bound")
    return {
        **cdf.record,
        "tilt_delta": str(delta),
        "comparison": list(map(str, q)),
        "upper_log_ratio_ticks": ticks,
        "success_upper_1e9": math.ceil((1 - miss) * PPB),
    }


def drawdown(p, ticks, theta, m):
    """Dominate the largest negative excursion by d + Exp(theta)."""
    req(m >= 0 and theta > 0 and sum(p) == 1 and min(p) > 0, "drawdown distribution")
    v = sum(
        a * exponential(-theta * Q(t, TICK))[1] for a, t in zip(p, ticks, strict=True)
    )
    kappa = max(Q(), v - 1)
    return ceil_grid(m * kappa / theta), ceil_grid(kappa)


def feedback(p, ticks, slope, seconds, block, theta):
    """Schedules are predictable, all-zero slots remain in the transcript."""
    req(RATE % block == 0 and (seconds + 75) * RATE <= 60_000_000, "unavailable look")
    core = Bound(p, ticks, seconds * RATE)
    gate = 64 * LN2 + Q(480 * slope, TICK)
    lost, loss_rate = drawdown([Q(1, 4)] * 4, ticks[::6], Q(96), OUTAGES)
    loss_cap = Q(1, 4)
    req(96 * (loss_cap - lost) >= 16 * LN2, "outage tail")
    extra, clean_rate = drawdown(p, ticks, theta, block - 1)
    # Round an Exp(theta) upward on a geometric survival grid. Independence
    # is between the first n clean events and the two bounding tails.
    grid = Q(pw.log_ticks(Q(8, 7))[1], TICK) / theta
    ratio = Q(7, 8)
    m = 96
    failure = Q(1, 2**16) + ratio**m
    for j in range(1, m + 1):
        failure += (
            (1 - ratio)
            * ratio ** (j - 1)
            * core.cdf(gate + loss_cap + extra + j * grid, True)
        )
    req(1 - failure > pw.ETA, "uncertified outage tolerance")
    return {
        **core.record,
        "block": block,
        "theta": str(theta),
        "extra_drift_upper_1e12": int(clean_rate * 10**12),
        "extra_shift_upper_1e12": int(extra * 10**12),
        "loss_drift_upper_1e12": int(loss_rate * 10**12),
        "loss_shift_upper_1e12": int(lost * 10**12),
        "outage_cap_slots": OUTAGES,
        "success_lower_1e9": math.floor((1 - failure) * PPB),
    }


def proof():
    law, _, _ = pw.honest()
    joint = [v / 4 for row in law for v in row]
    # Verify membership in the deterministic hull afresh for both positive parts.
    pos, neg = limits.local_laws()
    assignments = [
        (*v[:4], Q(v[4], limits.INPUTS["denominator"]))
        for v in limits.INPUTS["local_plus"]
    ]
    req(local.recover(assignments) == pos, "local constant positive")
    req(local.recover([(0, 0, 1, 2, Q(1))]) == neg, "local negative")
    simple = compare(pw.collapse(law), pw.collapse(pos), pw.collapse(neg), 165, Q(1, 5))
    aux, positive, negative, _ = limits.general_law(
        139 * RATE, DATA["general_agreement_coordinates"]
    )
    req(negative == neg, "general negative")
    joint_assignment = local.reconstruct(positive)
    req(local.recover(joint_assignment) == positive, "general positive")
    general = compare(
        joint,
        [v / 4 for row in positive for v in row],
        [v / 4 for row in negative for v in row],
        139,
        Q(3, 10),
    )
    req(
        list(map(Q, general["comparison"])) == [v / 4 for row in aux for v in row],
        "signed identity",
    )
    general["local_assignments"] = [[*z[:4], str(z[-1])] for z in joint_assignment]
    _, old, old_slope = pw.averaged()
    ticks, slope, hi = average(DATA["average"])
    return {
        "scope": "Analytical power for one attempt under the specified law. Acquisition only. No lab inference.",
        "fourier_error_upper": str(ERROR),
        "constant_class": simple,
        "general_class": general,
        "original_score": deadline(joint, old, old_slope, 146),
        "max_local_numerator": hi,
        "new_score": deadline(joint, ticks, slope, 145),
        "feedback_1s": feedback(joint, ticks, slope, 147, RATE, Q(19, 10)),
        "feedback_20ms": feedback(joint, ticks, slope, 146, 5000, Q(10)),
    }


if __name__ == "__main__":
    print(json.dumps(proof(), indent=2))
