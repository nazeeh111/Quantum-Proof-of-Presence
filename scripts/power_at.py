"""One conservative success calculation for the fixed score, acquisition only.

Forecasting never grants a crossing or relieves any laboratory assumption.
Every parameter describes an honest law, independently of the null proof.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import deadline as d
from scripts import power as pw
from scripts import variation as v
from scripts.edgeworth import Bound, W

PPB = 10**9


def maximum_drop(ticks):
    """One port toggles between agreement and mismatch at the same x,y,a."""
    pw.require(len(ticks) == 24, "score layout")
    return max(
        abs(ticks[i + j] - ticks[i + 2]) for i in range(0, 24, 3) for j in (0, 1)
    )


def upper(core, t):
    # Move far-left cuts to a larger cut inside the certified interval.
    # Near or above the mean the trivial bound one suffices.
    if t + 2 * W >= core.mean - Q(1, 1000):
        return Q(1)
    sd = pw.sqrt_grid(core.var)[0]
    return min(Q(1), core.cdf(max(t, core.mean - Q(299, 100) * sd), True))


def forecast(seconds, outages, ppb, errors, look):
    pw.require(
        all(type(k) is int for k in (seconds, outages, ppb, errors, look)),
        "integer inputs",
    )
    pw.require(
        1 <= seconds <= 240
        and 0 <= outages <= 75
        and 0 <= ppb <= 1000
        and 0 <= errors <= 120_000_000
        and look in (20, 1000),
        "outside supported model",
    )
    ticks, c, _ = d.average(d.DATA["average"])
    law = [x / 4 for row in pw.honest()[0] for x in row]
    worst = v.envelope(law, ticks, Q(ppb, PPB))
    cost = maximum_drop(ticks) * errors
    n = max(0, seconds - outages) * d.RATE
    gate = 64 * d.LN2 + Q(480 * c + cost, pw.TICK)
    info = {
        "deadline_s": seconds,
        "max_outage_s": outages,
        "conditional_cdf_ppb": ppb,
        "extra_return_bit_errors": errors,
        "look_ms": look,
        "extra_guard_ticks": cost,
        "active_slots": n,
    }
    if n < 140 * d.RATE:
        # Use the more general iid Berry--Esseen inequality for short prefixes.
        mu = sum(a * b for a, b in zip(worst, ticks, strict=True)) / pw.TICK
        var = n * sum(
            a * (Q(b, pw.TICK) - mu) ** 2 for a, b in zip(worst, ticks, strict=True)
        )
        info["method"] = "Berry-Esseen" if n else "no guaranteed active slots"
        eps = pw.moment_bound(worst, ticks, n)[1] if n else Q(1)

        def tail(t):
            if not n:
                return Q(1)
            gap = n * mu - t
            lo, hi = pw.sqrt_grid(gap**2 / var)
            if gap < 0 and hi > 3:
                return Q(1)
            if gap < 0:
                ans = 1 - pw.normal(hi, False)
            elif lo > 0:
                ans = pw.normal(min(lo, Q(3)), True)
            else:
                ans = Q(1, 2)
            return min(Q(1), ans + eps)
    else:
        core = Bound(worst, ticks, n)
        info["method"] = "finite frequency"

        def tail(t):
            return upper(core, t)

    if not outages:
        failure = tail(gate)
    else:
        theta, m = (
            (Q(10), 3)
            if look == 20
            else (Q(19 if ppb <= 250 else 18 if ppb <= 750 else 17, 10), 16)
        )
        loss, _ = d.drawdown([Q(1, 4)] * 4, ticks[::6], theta * m, outages * d.RATE)
        extra, _ = d.drawdown(worst, ticks, theta, look * 250 - 1)
        delta = Q(pw.log_ticks(Q(8, 7))[1], pw.TICK) / theta
        failure = v.survival(96, m)
        for j in range(1, 97):
            mass = v.survival(j - 1, m) - v.survival(j, m)
            pw.require(mass > 0, "tail grid")
            failure += mass * tail(gate + loss + extra + j * delta)
    lower = math.floor((1 - failure) * PPB)
    pw.require(0 <= lower <= PPB, "probability")
    return {
        **info,
        "success_lower_1e9": lower,
        "target_met_by_bound": lower >= 977_250_000,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--deadline-s", type=int, required=True, help="whole seconds, 1 through 240"
    )
    ap.add_argument(
        "--outage-s",
        type=int,
        default=0,
        help="predictable all-zero slot budget, 0 through 75",
    )
    ap.add_argument(
        "--cdf-ppb",
        type=int,
        default=0,
        help="one-sided conditional CDF deviation, 0 through 1000 parts per billion",
    )
    ap.add_argument(
        "--reply-errors",
        type=int,
        default=0,
        help="extra wrong return bits before trusted logging, 0 through 120000000",
    )
    ap.add_argument("--look-ms", type=int, choices=[20, 1000], default=1000)
    opts = ap.parse_args()
    try:
        result = forecast(
            opts.deadline_s,
            opts.outage_s,
            opts.cdf_ppb,
            opts.reply_errors,
            opts.look_ms,
        )
    except (ArithmeticError, ValueError) as err:
        ap.error(str(err))
    print(
        json.dumps(
            {
                "scope": "Analytical power lower bound for the fixed averaged score, one attempt, 480 units, 250 kHz. No live or end-to-end inference.",
                "target_1e9": 977250000,
                "calculation": result,
                "conclusion": "Target certified under the stated model."
                if result["target_met_by_bound"]
                else "Inconclusive. This bound does not prove target failure.",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
