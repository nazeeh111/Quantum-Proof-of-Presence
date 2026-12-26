"""Certify a larger delivery lead by controlling gains at a comparison stop.

This module is for an honest-law calculation only. Neither lower comparison
gate is authorized for accepting a claim. See docs/advance-power.md.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core
from qpv.core import UNIT, digest, require, wire
from scripts import advance_power as ap
from scripts import delivery
from scripts import lag_kernel as k
from scripts import lead_curve as curve
from scripts.edgeworth import exponential
from scripts.law_link import GOAL, PPB, laws, transport

H = Q(18, 25)
THETA = Q(101, 500)
LAMBDA = Q(59, 5)
LEAD = 44
LOOK = 5
WALK_SHA = "1cf474d62f438093a0deab752c5895b06efcba1187823aa19ebd9a2f117a73d1"
OUT = ROOT / "results/advance-credit.json"


def cap():
    """Bound a shortfall at the first old walk crossing of a-H (nominal iid law)."""
    plan, p, t, a, _, x, _ = ap.parameters()
    old, _ = core.table(plan["candidates"][0], plan["extension"])
    collapsed = {}
    mgf = Q()
    for u, v, w in zip(old, x, laws()[0], strict=True):
        require(v >= u, "score gain")
        collapsed[u] = collapsed.get(u, Q()) + w
        power = (THETA * u - LAMBDA * (v - u)) / UNIT
        mgf += w * exponential(power)[1]
    require(collapsed == dict(zip(t, p, strict=True)) and mgf <= 1, "tilt")
    e = LAMBDA * H - THETA * (a - H)
    require(0 < H < a and THETA > 0 and LAMBDA > 0 and -5 <= e < 0, "parameters")
    return {
        "gain_nats": str(H),
        "theta": str(THETA),
        "lambda": str(LAMBDA),
        "mgf_upper_1e15": math.ceil(mgf * UNIT),
        "shortfall_upper_ppb": math.ceil(exponential(e)[1] * PPB),
    }


def survival(f, barrier, n, upper):
    """Upper or lower survival bound for an independent fresh walk."""
    h = barrier + (1 if upper else -1) * n * ap.WIDTH
    require(k.LOW < 0 < h < k.HIGH and 1 <= n <= ap.END, "suffix support")
    step = k.Step(f, k.LOW, h)
    state = k.atom()
    for _ in range(n):
        state = step.apply(state)
    return curve.directed(k.mass(state), not upper)


def short_lag(f, a, b, d):
    """Direct cut-law propagation. Upper bound for P(R<=N, R-T<=d)."""
    m = ap.END - d
    edge = ap.END * ap.WIDTH
    low, high = a + edge, b - edge
    require(0 < low < high < k.HIGH and min(m, d) > 0, "cut")
    forward = k.Step(f, k.LOW, low)
    insert = k.Step(f, low, high)
    later = k.Step(f, k.LOW, high)
    total = k.zero()
    x = k.atom()
    for j in range(m):
        total = k.add(total, x)
        x = forward.apply(x)
        if (j + 1) % 60 == 0:
            print("cut law", m, "step", j + 1, flush=True)
    mark = insert.apply(k.mean(total, m))
    z = k.mean(k.add(x, [(m * r, m * s) for r, s in mark]), m + 1)
    for _ in range(d):
        z = later.apply(z)
    require(
        (2 * (ap.END + 1) + (m + 1) * (m + d + 5)) * k.STEP + Q(1, 10**13) < k.PAD,
        "cut error",
    )
    return curve.directed(1 - (m + 1) * k.mass(z), False)


def compute(base):
    _, p, t, a, b, _, _ = ap.parameters()
    proof = base["walk"]
    ap.budgets(p, t)
    f = k.kernel(p, t, width=ap.WIDTH)
    require(digest(wire(f)) == proof["budget"]["kernel"], "transition")
    d = LEAD - 1
    # Cross-check an existing lag using forward propagation only.
    near = short_lag(f, a, b, d)
    old = proof["reference"][-1][0]
    row = proof["paired_proxy"][d]
    require(row[0] == LEAD and row[1] <= old - near <= row[2], "direct vs reflected")
    print("Original direct lower", old - near, flush=True)
    shifted = short_lag(f, a - H, b, d)
    print("Shifted direct lower", old - shifted, flush=True)
    return {
        "previous_proxy_direct_lower_ppb": old - near,
        "shifted_short_lag_upper_ppb": shifted,
        "suffix_lag_upper_ppb": short_lag(f, H, b - a, d),
        "slow_suffix_upper_ppb": survival(f, H, LOOK, True),
        "fast_suffix_upper_ppb": PPB - survival(f, b - a, d + LOOK, False),
    }


def summarize(base, walk):
    risk = cap()
    old = base["walk"]["reference"][-1][0]
    proxy = old - walk["shifted_short_lag_upper_ppb"]
    suffix = sum(walk[k] for k in ("slow_suffix_upper_ppb", "fast_suffix_upper_ppb"))
    require(all(type(v) is int and 0 <= v <= PPB for v in walk.values()), "walk")
    loose = math.ceil(Q(suffix * risk["shortfall_upper_ppb"], PPB))
    loose_result = (
        transport(proxy - loose, "lower")
        - 2 * delivery.profile(delivery.EXAMPLE.read_bytes())["bad_ppb"]
    )
    # Compare both suffix barriers on the same 240-step auxiliary walk.
    loss = math.ceil(Q(walk["suffix_lag_upper_ppb"] * risk["shortfall_upper_ppb"], PPB))
    nominal = proxy - loss
    changed = transport(nominal, "lower")
    raw = delivery.EXAMPLE.read_bytes()
    exp = delivery.profile(raw)["bad_ppb"]
    lower = changed - 2 * exp
    print("Proxy, penalty, delivered lower", proxy, loss, lower, flush=True)
    require(loose_result < GOAL and loss < loose, "ablation")
    require(
        LEAD > base["paired_seconds_at_least"] and lower >= GOAL, "credit qualification"
    )
    services = {}
    for mode in ("cold", "warm"):
        early, late = ap.clock(raw, mode)
        services[mode] = min(early[j + LEAD] - late[j] for j in range(ap.END - LEAD))
        require(
            services[mode] > base["service"][mode]["paired_lead_at_least_ps"], "no gain"
        )
    return {
        "scope": "Conditional on the model, common recording and illustrative service assumptions. Both services must accept.",
        "base_sha256": digest(wire(base)),
        "tilt": risk,
        "walk": walk,
        "lead_at_least_seconds": LEAD,
        "suffix_seconds": LOOK,
        "shifted_paired_lower_ppb": proxy,
        "separate_suffix_lower_ppb": loose_result,
        "penalty_upper_ppb": loss,
        "nominal_lower_ppb": nominal,
        "changed_lower_ppb": changed,
        "delivered_lower_ppb": lower,
        "paired_lead_at_least_ps": services,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--write", type=Path)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    base = json.loads(ap.OUT.read_bytes())
    require(digest(wire(base["walk"])) == ap.WALK_SHA, "base walk")
    require(
        digest(wire(base))
        == "16080738c038aae30e99521217330e1f38da0f9576017e034acc5151807a8689",
        "base report",
    )
    print(cap(), flush=True)
    if args.full or args.write:
        walk = compute(base)
    else:
        walk = json.loads(OUT.read_bytes())["walk"]
        print("Using saved suffix and cut probabilities. --full regenerates them.")
    require(digest(wire(walk)) == WALK_SHA, "credit walk commitment")
    proof = summarize(base, walk)
    payload = wire(proof)
    if args.write:
        with args.write.open("xb") as f:
            f.write(payload)
    else:
        require(OUT.read_bytes() == payload, "credit result changed")
    print("Required common-tape lead in s", LEAD)
    print(
        "Guaranteed lead in ps under the example profile",
        proof["paired_lead_at_least_ps"],
    )


if __name__ == "__main__":
    main()
