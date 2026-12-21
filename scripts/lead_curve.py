"""All integer lead probabilities using one forward and one reverse recursion.

The two shifted walks bound the same unsmoothed joint event. The main
thresholds are also checked independently against direct propagation of the
cut measure in paired_lead.py. Only the certified nominal law is used here.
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
from scripts import paired_lead as base
from scripts.edgeworth import req
from scripts.law_link import GOAL, PPB, transport

END = base.END
OUT = ROOT / "results/lead-curve.json"


def evaluate(transition, measure, reverse):
    """Integral of a measure after one step against a survival function.

    Reverse moments belong to g(y)dy/PERIOD. Positive modes have their
    conjugate partners. Return a rational without any rounding of the sum.
    """
    score = 0
    for j, ((a, b), (c, d), (x, y)) in enumerate(
        zip(transition, measure, reverse, strict=True)
    ):
        req(max(c * c + d * d, x * x + y * y) <= 4 * k.U * k.U, "moment stability")
        z = (a * c - b * d) * x + (a * d + b * c) * y
        score += 2 * z if j else z
    return Q(score, k.U**3)


def backward(f, l, h):
    """All V(d) through n-1, and the marginal crossing CDFs."""
    direct = k.Step(f, k.LOW, h)
    ungated = k.atom()
    original = []
    forward = k.Step(f, k.LOW, l)
    insert = k.Step(f, l, h)
    reverse = k.Step([(x, -y) for x, y in f], k.LOW, h)
    kept = [None]
    total = k.zero()
    state = k.atom()
    low = []
    for m in range(1, END + 1):
        total = k.add(total, state)
        state = forward.apply(state)
        low.append(k.mass(state))
        ungated = direct.apply(ungated)
        original.append(k.mass(ungated))
        injection = insert.apply(k.mean(total, m))
        combined = k.add(state, [(m * u, m * v) for u, v in injection])
        kept.append(k.mean(combined, m + 1))
        if m % 60 == 0:
            print("forward", m, flush=True)
    events = [1 - (END + 1) * k.mass(kept[END])]
    high = []
    back = [k.arc_mask(k.LOW, h, j) for j in range(k.TERMS + 1)]
    point = k.atom()
    for d in range(1, END + 1):
        high.append(evaluate(f, point, back))
        if d < END:
            m = END - d
            events.append(1 - (m + 1) * evaluate(f, kept[m], back))
            back = reverse.apply(back)
        if d % 60 == 0:
            print("reverse", d, flush=True)
    return low, original, events, high


def directed(x, lower):
    out = (math.floor if lower else math.ceil)(
        (x - k.PAD if lower else x + k.PAD) * PPB
    )
    return max(0, min(PPB, out))


def band(left, right):
    a, b = directed(left, True), directed(right, False)
    req(a <= b, "probability band")
    return [a, b]


def success(survival):
    return [PPB - survival[1], PPB - survival[0]]


def minus(a, b):
    return [max(0, a[0] - b[1]), min(PPB, a[1] - b[0])]


def transport_band(interval):
    l, h = interval
    req(0 <= l <= h <= PPB, "probability interval")
    return [
        transport(l, "lower") if l > 0 and l != PPB else l,
        transport(h, "upper") if h > 0 and h != PPB else h,
    ]


def compare(left, right, report):
    """Match every marginal to the earlier forward proof and the 3 critical lags."""
    curves = {}
    for name, a, b in (("low", left[0], right[0]), ("high", right[1], left[1])):
        curves[name] = [band(x, y) for x, y in zip(a, b, strict=True)]
        req(len(curves[name]) == END, "marginal length")
        for idx, t in report["survival_ppb"][name].items():
            req(curves[name][int(idx) - 1] == t, "critical survival calculation")
    req(
        digest(wire(curves)) == report["survival_bands_sha256"],
        "direct survival signature mismatch",
    )
    # Direct and reflected calculations perform floors in different orders.
    # Check the discrepancy *before* ppb rounding and also retain the complete
    # direct hash. Two valid outward intervals must overlap at every look.
    delta = 0
    distinct = []
    for i, (x, y) in enumerate(zip(right[3], left[3], strict=True), 1):
        b = band(x, y)
        orig = curves["high"][i - 1]
        error = max(abs(x - right[1][i - 1]), abs(y - left[1][i - 1]))
        delta = max(delta, error)
        req(
            error <= (2 * i + 6) * k.STEP and max(b[0], orig[0]) <= min(b[1], orig[1]),
            "reverse survival outside budget",
        )
        if b != orig:
            distinct.append([i, orig, b])
    diagnostic = {
        "different_rounded_survival_bands": distinct,
        "max_mass_difference_upper_1e21": math.ceil(delta * k.U),
    }
    print(
        "Rounded differences",
        len(distinct),
        "maximum (1e-21)",
        diagnostic["max_mass_difference_upper_1e21"],
        flush=True,
    )
    near = [band(a, b) for a, b in zip(left[2], right[2], strict=True)]
    req(len(near) == END, "joint horizon")
    rows = []
    for i in range(END):
        row = {
            "s": i + 1,
            "T": success(curves["low"][i]),
            "R": success(curves["high"][i]),
            "both": minus(success(curves["high"][-1]), near[i]),
            "credit": minus(success(curves["low"][-1]), near[i]),
        }
        for field in ("T", "R", "both", "credit"):
            l, h = row[field]
            req(0 <= l <= h <= PPB, "invalid band")
            if i:
                v, w = rows[-1][field]
                req(v <= h if field in ("T", "R") else l <= w, "not monotone")
        rows.append(row)
        if i in base.LAGS:
            known = report["lead_seconds"][str(i + 1)]
            req(
                known["both_cross_lag_at_most_d"] == near[i]
                and known["both_return"] == row["both"]
                and known["allow_slower_timeout"] == row["credit"],
                "different exact-horizon evaluation",
            )
    # Finite ordered hits within 1..END cannot differ by END. The other
    # convention continues to count reference timeouts at this endpoint.
    req(rows[-1]["both"][0] == 0, "impossible terminal lag")
    rows[-1]["both"] = [0, 0]
    for field in ("T", "R", "both", "credit"):
        # Intersect the outward bounds implied by nesting. Do this after
        # checking the raw forward and reverse outputs, so a bad digest or
        # a discrepancy at a crossing cannot be hidden by this tightening.
        ordered = rows if field in ("T", "R") else rows[::-1]
        for i in range(1, END):
            ordered[i][field][0] = max(ordered[i - 1][field][0], ordered[i][field][0])
        for i in reversed(range(END - 1)):
            ordered[i][field][1] = min(ordered[i + 1][field][1], ordered[i][field][1])
        req(all(r[field][0] <= r[field][1] for r in rows), "empty nested band")
    return rows, diagnostic


def summarize(rows):
    def gate(field, q):
        best = max(
            (row["s"] for row in rows if transport_band(row[field])[0] >= q), default=0
        )
        req(
            0 < best < len(rows) and transport_band(rows[best][field])[1] < q,
            "unresolved lead",
        )
        return best

    margins = {
        f: {
            str(q): gate(f, q)
            for q in (PPB // 2, 95 * PPB // 100, GOAL, 99 * PPB // 100)
        }
        for f in ("both", "credit")
    }
    return margins


def proof():
    data = base.OUT.read_bytes()
    summary = json.loads(data)
    p, t, l, h = base.model()
    analytic = k.budgets(p, t)
    req(
        all(summary["calculations"][a] == v for a, v in analytic.items()),
        "kernel budgets",
    )
    # Local errors in both directions are <= STEP. Normalized reverse
    # densities stay bounded by 2 and the forward total variation is <=2.
    modes = 2 * k.TERMS + 1
    req(
        Q(modes * (20 * modes + 8), k.U) + 4 * (Q(1, 10**14) + Q(1, 10**23))
        < 2 * k.STEP,
        "connecting packet error",
    )
    req((END + 1) * (END + 8) * k.STEP + Q(1, 10**13) < k.PAD, "joint error")
    f = k.kernel(p, t)
    req(digest(wire(f)) == summary["calculations"]["kernel_sha256"], "transition")
    e = END * k.WIDTH
    req(k.LOW < 0 < l + e < h - e and h + e < k.HIGH, "levels")
    left = backward(f, l - e, h + e)
    right = backward(f, l + e, h - e)
    rows, diagnostic = compare(left, right, summary)
    return {
        "meaning": "Common analytical tape only. Each band is [lower,upper] in parts per billion under P.",
        "fields": {
            "s": "whole seconds",
            "T": "coupled by s",
            "R": "setting-wise by s",
            "both": "lead >= s and both accept through 240",
            "credit": "lead >= s crediting a reference timeout only with coupled acceptance",
        },
        "direct_proof_sha256": digest(data),
        "largest_seconds_with_law_budget": summarize(rows),
        "points": rows,
        "crosscheck": diagnostic,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", type=Path)
    a = p.parse_args()
    result = proof()
    encoded = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as dest:
            dest.write(encoded)
    else:
        req(OUT.read_bytes() == encoded, "different paired curve")
    print(result["largest_seconds_with_law_budget"])
    print(result["points"][41])


if __name__ == "__main__":
    main()
