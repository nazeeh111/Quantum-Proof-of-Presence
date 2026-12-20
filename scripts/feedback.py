"""Fixed deadlines under a common score-triggered interruption law.

This calculation uses the specified honest model, not sampled tapes. It combines
separate directed numerical witnesses. The proof in paper/feedback.tex explains
why no comparison conditions on exhausting the interruption allowance.
"""

import argparse
import hashlib
import json
import math
import sys
from fractions import Fraction as Q
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import (
    cadence,
    deadline,
    delivery,
    two_looks,
)
from scripts import (
    first_passage as fp,
)
from scripts import (
    power as pw,
)
from scripts.edgeworth import ERROR, G_MAX, TICK, Bound, W, exponential, req

BILLION = 10**9
RATE = 250_000
ZERO = Q(0)
TAIL = Q(1, 2**26)
CAP = Q(8, 25)
TRIGGER = Q(18, 25)
BETA = Q(145, 1000)
TARGET = 977_250_000


def up(x):
    return math.ceil(x * BILLION)


def down(x):
    return math.floor(x * BILLION)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def normal_cdf_upper(x, var):
    """Upper bound on Phi(x/sqrt(var)), either sign."""
    a, b = pw.sqrt_grid(x * x / var)
    return pw.normal(a, True) if x <= 0 else 1 - pw.normal(b, False)


def active(p, ticks, rates):
    """One-second trigger probability and a sharpened negative tail."""
    cdf, error, detail = pw.moment_bound(p, ticks, RATE)
    bound = 1 - cdf(0, True) - error
    req(bound >= TRIGGER, "trigger rate")
    xs = [Q(t, TICK) for t in ticks]
    mu = sum(a * x for a, x in zip(p, xs, strict=True))
    var = RATE * sum(a * (x - mu) ** 2 for a, x in zip(p, xs, strict=True))
    req(normal_cdf_upper(-RATE * mu, var) == cdf(0, True), "normal scaling")
    # For any real x bound exp(x) P(Y <= -x). Outside the mesh use 1
    # on the left and the 9/5 exponential moment on the right.
    factors = [
        exponential(-Q(11, 10))[1],
        rates["9/5"] * exponential(-Q(4, 5) * Q(13, 10))[1],
    ]
    for j in range(-11, 13):
        left, right = Q(j, 10), Q(j + 1, 10)
        upper = normal_cdf_upper(-left - RATE * mu, var) + error
        factors.append(upper * exponential(right)[1])
    req(max(factors) <= Q(35, 100), "weighted cdf")
    return {
        **detail,
        "trigger_lower_ppb": down(bound),
        "weighted_cdf_upper_ppb": up(max(factors)),
        "mesh_upper_ppb": [up(v) for v in factors],
    }


@cache
def shortage(n, b):
    """Binomial bound on not having b outages after n+b seconds."""
    req(type(n) is int and type(b) is int and 0 <= b <= n, "tail range")
    # Evaluate the binomial sum with one common denominator.
    s, d = TRIGGER.numerator, TRIGGER.denominator
    return Q(sum(math.comb(n, i) * s**i * (d - s) ** (n - i) for i in range(b)), d**n)


def losses(ticks):
    p = [Q(1, 4)] * 4
    y = [Q(v, TICK) for v in ticks[::6]]
    req(len(y) == 4, "four settings")
    mean = sum(y) / 4
    var = sum((v - mean) ** 2 for v in y) / 4
    m = RATE * 75
    req(mean < 0 and var > 0, "nonpositive drift")
    shifts = []
    for sign in (1, -1):
        t = [sign * v for v in ticks[::6]]
        shift, _ = deadline.drawdown(p, t, Q(96), m)
        req(96 * (CAP - shift) >= 26 * deadline.LN2, "maximum tail")
        shifts.append(up(shift))
    return {
        "mean_loss_upper_ppb_nats": up(-m * mean),
        "variance_upper_ppb_nats2": up(m * var),
        "second_moment_upper_ppb_nats2": up(m * var + (m * mean) ** 2),
        "max_mean_upper_ppb_nats": up(pw.sqrt_grid(m * var)[1]),
        "shift_upper_ppb_nats": shifts,
        "exception_per_direction": str(TAIL),
        "cut_nats": str(CAP),
    }


def attained(p, ticks, g, start, end, drawdown_min, drawdown_max, suffix_var, zero):
    """Miss bound using the independent active prefix, suffix maximum and
    sum of all b outage seconds on their full tapes. Only a union bound
    is used to remove paths that still have outages left after 142+b.
    """
    head = Bound(p, ticks, start)
    req(142 * RATE <= start <= end, "prefix length")
    s0, s1 = pw.sqrt_grid(head.var)
    req(head.mean - g - 2 * W - CAP >= Q(181, 100) * s1, "left of -1.81")
    req(0 <= drawdown_min <= drawdown_max and suffix_var >= 0, "suffix moments")
    margin = g + 2 * W - head.mean * end / start
    drop = Q(zero["mean_loss_upper_ppb_nats"], BILLION)
    req(margin + drop < 0, "placement")
    eta = 2 + (margin + drop - drawdown_min) / s1
    req(-Q(1, 10) <= 2 + (margin - drawdown_max) / s0 <= eta < 0, "mean argument")
    lo, hi = pw.pi_factor()
    a, b = exponential(Q(-2))
    h0 = pw.normal(Q(2), True) + head.gamma[1] * hi * b / 2
    dl, dh = lo * a, hi * b * (1 + head.gamma[1] / 3)
    z = Q(181, 100)
    req((z + G_MAX * 30 / 6) * hi * exponential(-z * z / 2)[1] <= BETA, "curvature")
    req(dl > BETA / 10, "monotonicity")
    far = head.mean - Q(299, 100) * s0 - 2 * W
    req(
        head.cdf(far, True)
        < Q(2, 1000)
        < Q(1, 100)
        < pw.normal(Q(2), False) - dh**2 / (2 * BETA),
        "global majorant",
    )
    variance = (suffix_var + Q(zero["variance_upper_ppb_nats2"], BILLION)) / head.var
    failure = (
        h0
        + dl * eta
        + BETA * (eta**2 + variance) / 2
        + ERROR
        + TAIL
        + shortage(142, 75)
    )
    req(1 - failure > pw.ETA, "did not certify target")
    return {
        "first_active_slot": start,
        "last_active_slot": end,
        "eta_upper_ppb": up(eta),
        "variance_upper_ppb": up(variance),
        "success_lower_ppb": down(1 - failure),
    }


def shifted_whole(p, ticks, g, source, rates, zero):
    """Allow every old look to receive the maximum positive outage sum."""
    req(
        fp.LAST == 144 and fp.BACK == 24 and source["slots"] == 144 * RATE,
        "reference proof",
    )
    for j in range(25):
        h = Bound(p, ticks, (144 - j) * RATE)
        req(h.on_left(g - CAP - Q(1, TICK) - 2 * W)[1] <= Q(21, 10), "downward shift")
        req(h.on_left(g + 2 * W)[0] > 0, "upper shift")
    # |z^3-3z| <= 3 on [-2.1,0]. The derivative upper bound in the
    # original last-hit sum therefore also works at a lower gate.
    req(1 + G_MAX * 3 / 6 <= Q(101, 100), "derivative factor")
    h = Bound(p, ticks, 144 * RATE)
    s = pw.sqrt_grid(h.var)[0]
    z = h.on_left(g - Q(1, TICK) - 2 * W)[0]
    deriv = Q(101, 100) * pw.pi_factor()[1] * exponential(-z * z / 2)[1] / s
    extra = deriv * Q(zero["max_mean_upper_ppb_nats"], BILLION)
    rho = rates["1"]
    req(0 < rho < 1, "exponential decay")
    early = Q(35, 100) * rho**24
    total = Q(source["final_upper_1e9"] + source["last_hits_upper_1e9"], BILLION)
    total += extra + early + TAIL + shortage(144, 75)
    req(total < pw.ETA, "inconclusive last-hit bound")
    return {
        "end_active_slots": 144 * RATE,
        "density_upper_ppb": up(deriv),
        "endpoint_increase_upper_ppb": up(extra),
        "earliest_hits_upper_ppb": up(early),
        "success_upper_ppb": up(total),
    }


def endpoint(p, ticks, g, source, zero, early):
    """Apply tangent lower bounds to the CDF, using the signed outage sum."""
    req(source["through_slots"] == 1449 * RATE // 10, "endpoint comparison")
    # On the entire active interval, including +/- CAP, H'' > 0 and
    # 0 < H'/s <= 0.1. Check both extremes of the decreasing argument.
    for n in (139 * RATE, source["through_slots"]):
        h = Bound(p, ticks, n)
        req(
            h.on_left(g - CAP - Q(1, TICK) - 2 * W)[1] <= Q(21, 10),
            "endpoint lower domain",
        )
        req(h.on_left(g + CAP)[0] > 1, "endpoint upper domain")
    req(
        G_MAX * 30 / 6 < 1 and Q(101, 100) * pw.pi_factor()[1] / 8 < Q(1, 10), "tangent"
    )
    # Drop the two clipped tails. Cauchy-Schwarz pays for their first moment.
    tail = 2 * TAIL
    moment = Q(zero["second_moment_upper_ppb_nats2"], BILLION)
    residual = pw.sqrt_grid(tail * moment)[1] / 10
    late = Q(source["success_upper_1e9"], BILLION) + tail + residual + shortage(139, 75)
    req(max(late, early) < pw.ETA, "one fixed opportunity")
    return {
        "through_active_slots": source["through_slots"],
        "truncation_cost_upper_ppb": up(residual + tail),
        "late_upper_ppb": up(late),
        "success_upper_ppb": up(max(late, early)),
    }


def independent_inputs(recompute):
    saved = {}
    for name, module in (
        ("first_passage", fp),
        ("two_looks", two_looks),
        ("deadline", deadline),
    ):
        reported = json.loads((ROOT / "results" / (name + ".json")).read_bytes())
        if recompute:
            req(reported == module.proof(), "different proof inputs: " + name)
        saved[name] = reported
    return saved["first_passage"], saved["two_looks"], saved["deadline"]


def probability(recompute=True):
    timing, pairs, deadlines = independent_inputs(recompute)
    fp.constants()
    p, ticks, g = fp.model()
    rates = {k: Q(v, 10**12) for k, v in timing["one_second_mgf_upper_1e12"].items()}
    req(pairs["gate"] == timing["gate_ticks"] == g * TICK, "different thresholds")
    # 24 cells with the two unordered mismatch orientations merged.
    oracle, gate = cadence.expected("feedback", "1s")
    req(gate == g * TICK, "cadence threshold")
    for i, t in enumerate(oracle):
        x, y, a, b, c = ((i >> j) & 1 for j in range(5))
        req(
            t == ticks[(x + 2 * y) * 6 + 3 * a + (b if b == c else 2)],
            "feedback statistic",
        )
    req(rates["9/5"] < 1, "drawdown upper bound")
    zero = losses(ticks)

    def achievable(n, last, floor, ceiling, var):
        return attained(p, ticks, g, n, last, floor, ceiling, var, zero)

    head = timing["fine"]["prefix"]["n"]
    end = timing["fine"]["slots"]
    req(head == 35_600_000 and end == 36_100_000, "fine calendar")
    fine = achievable(
        head,
        end,
        Q(timing["fine"]["drawdown_lower_1e9"], BILLION),
        Q(5, 9),
        Bound(p, ticks, head).var * (end - head) / head,
    )
    single = achievable(145 * RATE, 145 * RATE, ZERO, ZERO, ZERO)
    double = []
    for row in pairs["pairs"]:
        req(row["first"] + row["gap"] == row["second"], "two-look interval")
        double.append(
            achievable(
                row["first"],
                row["second"],
                Q(row["negative_part_lower_1e9"], BILLION),
                Q(5, 9),
                Q(row["suffix_variance_upper_1e9"], BILLION),
            )
        )
    classes = {}
    for name, n in (("general_class", 139), ("constant_class", 165)):
        data = deadlines[name]
        req(data["n"] == n * RATE, "active comparison")
        cap = Q(data["success_upper_1e9"], BILLION) + shortage(n, 75)
        req(cap < pw.ETA, "threshold gap closed")
        classes[name] = {"active_seconds": n, "success_upper_ppb": up(cap)}
    return {
        "scope": "Ideal feedback law for every integer cap b from 0 through 75. Add b seconds to each active deadline. No experimental inference.",
        "gate_ticks": int(g * TICK),
        "trigger": active(p, ticks, rates),
        "trigger_used": str(TRIGGER),
        "shortage_upper_1e15": {
            str(n): math.ceil(shortage(n, 75) * 10**15) for n in (139, 142, 144, 165)
        },
        "outage_tape": zero,
        **classes,
        "fine": fine,
        "whole": single,
        "whole_early": shifted_whole(p, ticks, g, timing["coarse"], rates, zero),
        "single": endpoint(
            p,
            ticks,
            g,
            timing["endpoint"],
            zero,
            Q(classes["general_class"]["success_upper_ppb"], BILLION),
        ),
        "pairs": double,
    }


def finish(profile, kind, g, ms, slots):
    """Exact unrolling of the upper service recurrence for equal-spaced arrivals."""
    width = ms * 250
    n, rem = divmod(slots, width)
    req(
        ms in (20, 1000) and n >= 1 and rem == 0 and slots <= 60_000_000,
        "scheduled looks",
    )
    _, hi, producer, checker = delivery.origin(profile, kind)
    arrival = hi + delivery.last_slot(g, width)[1] + profile["transport"][1]
    stride = width * g["period_ps"]
    req(stride * g["drift_ppb"] % BILLION == 0, "fractional spacing")
    stride += stride * g["drift_ppb"] // BILLION
    req(
        arrival + (n - 1) * stride
        == hi + delivery.last_slot(g, slots)[1] + profile["transport"][1],
        "release grid",
    )
    a = delivery.service(profile["producer"], width)
    b = delivery.service(profile["checker"], width)
    return (
        max(
            checker + n * b,
            producer + a + b + (n - 1) * max(a, b),
            arrival + a + b + (n - 1) * max(stride, a, b),
        )
        + profile["close"]
    )


def comparison(prob, raw):
    spec = delivery.profile(raw)
    g = delivery.plans()
    req(
        prob["fine"]["last_active_slot"] == 36_100_000
        and prob["whole"]["last_active_slot"] == 145 * RATE
        and prob["whole_early"]["end_active_slots"] == 144 * RATE,
        "wrong comparison",
    )
    bad = spec["bad_ppb"]
    cap = min(
        prob["fine"]["success_lower_ppb"] - TARGET,
        prob["whole"]["success_lower_ppb"] - TARGET,
        TARGET - 1 - prob["whole_early"]["success_upper_ppb"],
    )
    modes = {}
    for kind in ("cold", "warm"):
        low = delivery.origin(spec, kind)[0]
        rows = []
        for b in range(76):
            ref = (145 + b) * RATE
            floor = low + delivery.last_slot(g, ref)[0] + spec["transport"][0]
            full = finish(spec, kind, g, 1000, ref)
            fine = finish(spec, kind, g, 20, 36_100_000 + b * RATE)
            rows.append(
                {
                    "cap_seconds": b,
                    "fine_finish_upper_ps": fine,
                    "reference_floor_ps": floor,
                    "reference_finish_upper_ps": full,
                    "margin_ps": floor - fine,
                }
            )
        modes[kind] = {
            "minimum_margin_ps": min(r["margin_ps"] for r in rows),
            "all_caps_earlier": bad <= cap and all(r["margin_ps"] > 0 for r in rows),
            "rows": rows,
        }
    return {
        "scope": "Hypothetical service envelope. Cold and warm are separate comparisons.",
        "profile_sha256": sha(raw),
        "templates_sha256": {
            str(k): v[1] for k, v in delivery.RULES.items() if k in (20, 1000)
        },
        "target_ppb": TARGET,
        "exception_ppb": bad,
        "maximum_exception_ppb": cap,
        "probability_conditions_met": bad <= cap,
        **modes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=delivery.EXAMPLE)
    parser.add_argument(
        "--cap", type=int, default=75, help="integer outage seconds from 0 through 75"
    )
    parser.add_argument(
        "--json", action="store_true", help="all caps and numerical witnesses"
    )
    args = parser.parse_args()
    if not 0 <= args.cap <= 75:
        parser.error("the outage cap must be from 0 to 75")
    with args.profile.open("rb") as f:
        raw = f.read(65537)
    prob = probability()
    clock = comparison(prob, raw)
    if args.json:
        print(json.dumps({"probability": prob, "delivery": clock}, indent=2))
        return
    b = args.cap
    print(
        f"Analytical score-triggered outages, cap {b} s. Target 97.725%. No measured clocks."
    )
    for method, n, kind in (
        ("20 ms", 144.4, "fine"),
        ("1 s", 144, "whole_early"),
        ("1 s", 145, "whole"),
        ("General class", 139, "general_class"),
        ("Common disagreement", 165, "constant_class"),
    ):
        item = prob[kind]
        direction = "upper" if "success_upper_ppb" in item else "lower"
        value = delivery.fixed(item[f"success_{direction}_ppb"], 7)
        print(f"{method:<20} by {b + n:5.1f} s    {direction} bound {value}%")
    print("Conditional delivery under the supplied service bounds")
    for kind in ("cold", "warm"):
        row = clock[kind]["rows"][b]
        ok = clock["probability_conditions_met"] and row["margin_ps"] > 0
        amount = delivery.fixed(row["margin_ps"], 9)
        print(
            f"{kind:<5} signed margin {amount} ms    strict lead {'proved in model' if ok else 'unproved'}"
        )
    print("A negative margin alone cannot establish a reversal.")


if __name__ == "__main__":
    main()
