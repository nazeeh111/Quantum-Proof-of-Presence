"""Model-only lower bound on a paired advance by coupling to a delayed proxy.

The proxy is not a legal verifier. It is used only under the stated honest law.
Every score in the actual stopping rule dominates the corresponding proxy score.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import advance_check
from qpv.core import UNIT, digest, require, wire
from scripts import (
    advance,
    delivery,
)
from scripts import (
    lag_kernel as k,
)
from scripts import (
    lead_curve as curve,
)
from scripts import (
    matched_power as original,
)
from scripts.edgeworth import Bound
from scripts.law_link import GOAL, PPB, laws, transport

WIDTH = Q(1, 10**7)
LAST = 90_000_000_000
WALK_SHA = "eeb1457226921637f510378db205ce58e4a3b2d00bafe3be604f9a9cec0d788d"
END = 240
SINGLE = 147
EXTRA = 10**11
OUT = ROOT / "results/advance-power.json"


def parameters():
    plan, p, t, high, old = original.check_policy("reference")
    table = plan["candidates"][0]
    mode = plan["extension"]
    x, c, _ = advance.complete(table, mode)
    require(advance_check.normal_form(table, mode) == (x, c), "completed reference")
    require(
        plan["schedule"] == "anytime"
        and plan["geometry"] == delivery.plans()
        and plan["block"] == k.RATE == 250_000
        and plan["slots"] == 1
        and plan["expected_slots"] == END * k.RATE
        and plan["arm"] == "bounded"
        and 0 <= c < old
        and mode == "constant"
        and (ROOT / "math/matched-reference.plan").read_bytes() == wire(plan),
        "wrong comparison",
    )
    require(
        high * UNIT == 480 * old + 64 * advance_check.oracle.ln_bounds(Q(2))[1],
        "threshold",
    )
    low = high - Q(480 * (old - c), UNIT)
    return plan, p, t, low, high, x, c


def marginal():
    plan, _, _, a, b, x, slope = parameters()
    enclose = Bound(laws()[0], x, SINGLE * k.RATE)
    nominal = math.floor((1 - enclose.cdf(a, True)) * PPB)
    changed = transport(nominal, "lower")
    require(changed > GOAL, "insufficient marginal")
    return {
        "one_look_seconds": SINGLE,
        "nominal_ppb": nominal,
        "changed_ppb": changed,
        "numerics": enclose.record,
        "plan_sha256": digest(wire(plan)),
        "advance_rate_ticks": slope,
        "proxy_gate_ticks": int(a * UNIT),
        "reference_gate_ticks": int(b * UNIT),
    }


def budgets(p, t):
    result = k.budgets(p, t, width=WIDTH, largest=LAST)
    modes = 2 * k.TERMS + 1
    require(
        Q(modes * (20 * modes + 8), k.U) + 4 * (Q(1, 10**14) + Q(1, 10**23))
        < 2 * k.STEP,
        "one joining step",
    )
    require(
        (END + 1) * (END + 8) * k.STEP + Q(1, 10**13) < k.PAD and END == curve.END,
        "accumulated error",
    )
    return result


def walk():
    _, p, t, a, b, _, _ = parameters()
    metadata = budgets(p, t)
    f = k.kernel(p, t, width=WIDTH)
    metadata.update(width=str(WIDTH), kernel=digest(wire(f)))
    edge = END * WIDTH
    require(k.LOW < 0 < a + edge < b - edge and b + edge < k.HIGH, "barriers")
    print("Checked spectral budgets", metadata, flush=True)
    # Earlier low and later high make an insufficient lead less likely.
    left = curve.backward(f, a - edge, b + edge)
    right = curve.backward(f, a + edge, b - edge)
    old = []
    proxy = []
    delta = Q(0)
    for j in range(END):
        lo = curve.band(left[0][j], right[0][j])
        hi = curve.band(right[1][j], left[1][j])
        rev = curve.band(right[3][j], left[3][j])
        require(max(hi[0], rev[0]) <= min(hi[1], rev[1]), "survival discrepancy")
        for side in (left, right):
            e = abs(side[1][j] - side[3][j])
            require(e <= (2 * (j + 1) + 6) * k.STEP, "forward/reverse error")
            delta = max(delta, e)
        old.append(curve.success(hi))
        proxy.append(curve.success(lo))
    metadata["forward_reverse_gap_upper_1e21"] = math.ceil(delta * k.U)
    joint = []
    for i, (l, r) in enumerate(zip(left[2], right[2], strict=True)):
        short = curve.band(l, r)
        event = curve.minus(old[-1], short)
        require(0 <= event[0] <= event[1] <= PPB, "paired interval")
        joint.append([i + 1, *event])
    for j in range(len(joint) - 2, -1, -1):
        joint[j][1] = max(joint[j][1], joint[j + 1][1])
    for j in range(1, len(joint)):
        joint[j][2] = min(joint[j][2], joint[j - 1][2])
        require(joint[j][2] >= joint[j][1], "nested events")
    require(joint[0][1] <= joint[0][2] and joint[-1][1] == 0, "support")
    return {"budget": metadata, "reference": old, "proxy": proxy, "paired_proxy": joint}


def clock(raw, mode):
    """Conservative envelope. Queue both fragments at the original last slot."""
    spec = delivery.profile(raw)
    g = delivery.plans()
    low, high, prod, checker = delivery.origin(spec, mode)
    # A split adds one fixed cost to each stage. Both lengths sum to RATE.
    step = k.RATE
    pc = delivery.service(spec["producer"], step) + spec["producer"]["fixed"]
    cc = delivery.service(spec["checker"], step) + spec["checker"]["fixed"]
    early = []
    late = []
    for j in range(1, END + 1):
        first, last = delivery.last_slot(g, step * j)
        early.append(low + first + spec["transport"][0])
        arrival = high + last + spec["transport"][1]
        prod = max(prod, arrival) + pc
        checker = max(checker, prod) + cc
        late.append(checker + spec["close"] + EXTRA)
    return early, late


def summarize(result, raw):
    single = marginal()
    exp = delivery.profile(raw)["bad_ppb"]
    qualified = []
    for sec, lo, hi in result["paired_proxy"]:
        require(0 <= lo <= hi <= PPB and 1 <= sec <= END, "paired proxy bound")
        if lo and transport(lo, "lower") >= GOAL + 2 * exp:
            qualified.append(sec)
    require(qualified and len(qualified) < END, "joint target")
    best = max(qualified)
    paired = curve.transport_band(result["paired_proxy"][best - 1][1:])
    n = next(
        i + 1
        for i, b in enumerate(result["reference"])
        if b[0] > 0 and transport(b[0], "lower") >= GOAL + exp
    )
    require(
        n > 1 and transport(result["reference"][n - 2][1], "upper") + exp < GOAL,
        "not an exact reference deadline",
    )
    require(single["changed_ppb"] >= GOAL + exp, "unmatched success")
    services = {}
    for mode in ("cold", "warm"):
        early, late = clock(raw, mode)
        # Both lists are indexed at whole original packets. All T<=proxy.
        margins = [early[j + best] - late[j] for j in range(END - best)]
        require(min(margins) > 0 and n > SINGLE, "service bound")
        services[mode] = {
            "reference_earliest_quantile_ps": early[n - 1],
            "advanced_latest_quantile_ps": late[SINGLE - 1],
            "quantile_lead_at_least_ps": early[n - 1] - late[SINGLE - 1],
            "paired_lead_at_least_ps": min(margins),
        }
    return {
        "scope": "Model and service hypotheses only. The lower gate on old increments is a comparison process for power, never a verifier.",
        "marginal": single,
        "profile_sha256": digest(raw),
        "exceptions_ppb_each": exp,
        "extra_ps": EXTRA,
        "reference_whole_seconds": n,
        "advanced_by_seconds": SINGLE,
        "advanced_delivered_lower_ppb": single["changed_ppb"] - exp,
        "paired_seconds_at_least": best,
        "paired_changed_lower_ppb": paired[0],
        "paired_delivered_lower_ppb": paired[0] - 2 * exp,
        "service": services,
        "walk": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--write", type=Path, help="new file after full regeneration")
    parser.add_argument(
        "--full", action="store_true", help="rerun both absorbing calculations"
    )
    a = parser.parse_args()
    if a.full or a.write:
        walk_result = walk()
    else:
        # The lightweight audit checks the published tables, marginal and service
        # derivation only. It makes no claim to have redone the walk.
        walk_result = json.loads(OUT.read_bytes())["walk"]
        _, p, t, _, _, _, _ = parameters()
        expected = budgets(p, t)
        require(
            all(walk_result["budget"][k] == v for k, v in expected.items()),
            "error budget",
        )
        print(
            "Using saved joint-walk coefficients. --full recalculates the joint events."
        )
    require(digest(wire(walk_result)) == WALK_SHA, "paired walk commitment")
    proof = summarize(walk_result, delivery.EXAMPLE.read_bytes())
    payload = wire(proof)
    if a.write:
        with a.write.open("xb") as out:
            out.write(payload)
    else:
        require(OUT.read_bytes() == payload, "advance result changed")
    print("Under the specified model and service assumptions only.")
    print(
        "Marginal acquisition seconds",
        proof["advanced_by_seconds"],
        proof["reference_whole_seconds"],
    )
    print("Paired lead at least", proof["paired_seconds_at_least"], "s acquisition")
    for name, row in proof["service"].items():
        print(name, "paired delivery at least", row["paired_lead_at_least_ps"], "ps")


if __name__ == "__main__":
    main()
