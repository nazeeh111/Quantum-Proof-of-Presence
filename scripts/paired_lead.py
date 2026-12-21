"""A finite paired lead on one common simulated law, including both timeouts.

Analytical proof only. Compares the two fixed plans with identical raw
increments, not the timings of the four-arm experiment.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, wire
from scripts import lag_kernel as k
from scripts import law_link, matched_power
from scripts.edgeworth import req

END = 240
LAGS = (24, 25, 26)  # Compare integer lags at least 25, 26 and 27 seconds.
OUT = ROOT / "results/paired-lead.json"
GOAL = law_link.GOAL
PPB = law_link.PPB


def model():
    plans = matched_power.templates()
    matched_power.check_plans(plans)
    u, p, t, low, _ = matched_power.check_policy("coupled")
    v, q, x, high, _ = matched_power.check_policy("same_score")
    req(len(t) == 17 and x == t and p == q, "different raw law")
    for name, plan in (("coupled", u), ("same_score", v)):
        req(
            plan == plans[name]
            and plan["block"] == k.RATE
            and plan["expected_slots"] == k.RATE * END,
            "wrong calendar",
        )
    req(0 < low < high < k.HIGH and END == 240 and max(LAGS) <= 26, "support")
    return p, t, low, high


def marked(f, low, high, outward):
    """Compute absorbing masses. Outward means an earlier low, a later high."""
    delta = END * k.WIDTH
    a, b = (low - delta, high + delta) if outward else (low + delta, high - delta)
    req(k.LOW < 0 < a < b < k.HIGH, "boundaries")
    h = k.Step(f, k.LOW, b)
    l = k.Step(f, k.LOW, a)
    inject = k.Step(f, a, b)
    x, y = k.atom(), k.atom()
    total = k.zero()
    sides = {}
    lo = []
    hi = []
    print("thresholds", str(a), str(b), flush=True)
    for j in range(1, END + 1):
        total = k.add(total, x)
        x = l.apply(x)
        y = h.apply(y)
        lo.append(x[0][0])
        hi.append(y[0][0])
        if j % 40 == 0:
            print("completed", j, "of", END, flush=True)
        if END - j in LAGS:
            sides[j] = (x, k.mean(total, j))
    events = {}
    for m, (not_yet, v) in sides.items():
        # At the cut m=N-d, combine survivors with first low hits by m
        # that were below the high level on the hitting step. Advance
        # this measure by d steps, with the clock reset for each hit.
        overshoot = inject.apply(v)
        combined = k.add(not_yet, [(m * r, m * s) for r, s in overshoot])
        state = k.mean(combined, m + 1)
        for _ in range(END - m):
            state = h.apply(state)
        events[END - m] = k.U - (m + 1) * state[0][0]
    req(set(events) == set(LAGS), "lag boundaries")
    return {"low": lo, "high": hi, "fast_second_hit": events}


def ppb(x, lower):
    num = Q(x, k.U) + (-k.PAD if lower else k.PAD)
    return max(0, min(PPB, (math.floor if lower else math.ceil)(PPB * num)))


def result(packed, lower, upper):
    bands = {}
    for name in ("low", "high"):
        # Raising the barrier increases survival.
        a, b = (lower, upper) if name == "low" else (upper, lower)
        bands[name] = [
            [ppb(u, True), ppb(v, False)] for u, v in zip(a[name], b[name], strict=True)
        ]
        req(all(x <= y for x, y in bands[name]), "survival ordering")
    rows = {}
    for lag in LAGS:
        near = [
            ppb(lower["fast_second_hit"][lag], True),
            ppb(upper["fast_second_hit"][lag], False),
        ]
        req(0 <= near[0] <= near[1] <= PPB, "hit bracket")
        row = {"both_cross_lag_at_most_d": near}
        for mode, gate in (("both_return", "high"), ("allow_slower_timeout", "low")):
            survive = bands[gate][-1]
            interval = [PPB - near[1] - survive[1], PPB - near[0] - survive[0]]
            req(0 < interval[0] <= interval[1] < PPB, "lead probability")
            row[mode] = interval
            row[mode + "_shift"] = [
                law_link.transport(interval[0], "lower"),
                law_link.transport(interval[1], "upper"),
            ]
        rows[str(lag + 1)] = row
    keep = {"low": [172, 173, 240], "high": [214, 215, 240]}
    summary = {
        "scope": "Analytical first crossings on a common tape. No delivery times measured.",
        "units": "integer ppb outward, d=required lag minus one",
        "survival_ppb": {
            s: {str(j): bands[s][j - 1] for j in indexes} for s, indexes in keep.items()
        },
        "survival_bands_sha256": digest(wire(bands)),
        "calculations": packed,
        "lead_seconds": rows,
    }
    return summary


def prove():
    p, t, a, b = model()
    witnesses = k.budgets(p, t)
    print("verified Fourier and arithmetic budgets", witnesses, flush=True)
    f = k.kernel(p, t)
    witnesses.update(
        {
            "gates": [str(a), str(b)],
            "kernel_sha256": digest(wire(f)),
            "horizon": END,
            "noise": str(k.WIDTH),
        }
    )
    return result(witnesses, marked(f, a, b, True), marked(f, a, b, False))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", type=Path)
    opts = cli.parse_args()
    data = prove()
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    print(text, end="")
    if opts.write:
        with opts.write.open("x", encoding="ascii") as target:
            target.write(text)
    else:
        req(text.encode("ascii") == OUT.read_bytes(), "paired proof changed")


if __name__ == "__main__":
    main()
