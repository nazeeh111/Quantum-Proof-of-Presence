"""Uniform deadlines for predictable interruptions, without a trigger.

The honest law, risk, full debit and calendars are unchanged. All maxima and
tape splits below belong to the proof, never to the acceptance rule. See
paper/outage.tex. The results concern the worst case over a class of laws.
"""

import argparse
import json
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import deadline, delivery, two_looks
from scripts import feedback as fb
from scripts import first_passage as fp
from scripts import power as pw
from scripts.edgeworth import ERROR, G_MAX, TICK, Bound, W, ceil_grid, exponential, req

SECOND, K, COUNT = 250_000, 5_000, 100
ACTIVE_TAIL = Q(1, 2**21)
FINE, SLOT_FINE = 36_100_000, 36_210_000
UP = fb.up
DOWN = fb.down


def rate(p, ticks, theta):
    """Nonnegative upper bound to log E exp(theta X) per active slot."""
    req(theta != 0, "nonzero exponent")
    signed = ticks if theta < 0 else [-v for v in ticks]
    return deadline.drawdown(p, signed, abs(Q(theta)), 1)[1]


def loss_between_looks(p, ticks):
    """Bound the missing peak via two independent first passages.

    Reversed increments on the left of a candidate peak and negated
    increments on its right are independent. Their stopped exponential
    product pays a common per-step rate for at most K steps in total on
    the event that both drops of size x fit between adjacent checks.
    """
    c = max(rate(p, ticks, 25), rate(p, ticks, -18))
    req(COUNT == 100, "number of peaks")
    log_count = 6 * deadline.LN2 + Q(pw.log_ticks(Q(COUNT + 1, 64))[1], TICK)
    expected = (1 + log_count + K * c) / 43
    req(20 - K * rate(p, ticks, -20) >= 21 * deadline.LN2, "left boundary tail")
    return expected, {
        "log_mgf_cost_upper_ppb": UP(K * c),
        "peaks": COUNT + 1,
        "mean_loss_upper_ppb": UP(expected),
        "clip_nats": 1,
    }


def maximum(n, mu, var, lower):
    """Expected drawdown and an upper bound on the variance of the maximum.

    h_j bounds the negative-part expectation of a sum of j increments.
    The joint moment with the total follows from rotating the first j
    reversed increments. Dropping the covariance correction loses power.
    """
    req(n == len(lower) and mu > 0 and var > 0, "maximum input")
    h = [max(Q(0), v - i * mu) / 2 for i, v in enumerate(lower, 1)]
    draw = sum(v / i for i, v in enumerate(h, 1))
    correction = sum(v * (mu + v / i) for i, v in enumerate(h, 1))
    req(0 <= correction <= n * var, "variance correction")
    return draw, n * var - correction


def anchors():
    """Cover 251,...,250000 by short integer intervals (j,r]."""
    j = 250
    while j < SECOND:
        r = min(SECOND, j + j // 25)
        yield j, r
        j = r


def coarse_loss(p, ticks, mu, var):
    """Bound the mean maximum loss over one second of extra active draws."""
    req(6 * 4 - SECOND * rate(p, ticks, -6) >= 21 * deadline.LN2, "coarse tail")
    req(SECOND <= fp.BACK * fp.RATE and fp.K == 300, "triangle coverage")
    intervals = list(anchors())
    totals = [0] * len(intervals)
    for odd in range(1, 2 * fp.K, 2):
        base = fp.characteristic(p, ticks, odd)
        for index, (_, end) in enumerate(intervals):
            x = fp.power(base, end)[0]
            req(abs(x) <= fp.U + fp.PAD, "characteristic function")
            totals[index] -= (x - fp.U - fp.PAD) // (odd * odd)
    # The triangle represents |x| through 4 pi. The following term
    # bounds the expectation lost outside that range, for every r.
    outside = (
        2
        * exponential(Q(-5, 2))[1] ** 5
        * sum(max(Q(1), fp.one_second(p, ticks, Q(a))) for a in (-1, 1))
    )
    total = pw.sqrt_grid(250 * var)[1]
    bounds = []
    for (j, r), v in zip(intervals, totals, strict=True):
        error = Q(1, 2 * fp.K - 1)
        absolute = 16 * (Q(v, fp.U) + error) / fp.PI[0] + outside
        neg = (absolute - r * mu) / 2
        req(neg >= 0, "absolute moment")
        # E(-S_i)+ <= E(-S_r)+ + (r-i)mu by Jensen at S_i.
        total += ceil_grid(Q(r - j, j + 1) * (neg + (r - j - 1) * mu))
        bounds.append([r, UP(absolute)])
    req(0 <= total <= Q(42, 100), "coarse mean drawdown")
    return total, {
        "clip_nats": 4,
        "mean_loss_upper_ppb": UP(total),
        "absolute_moment_upper_ppb_by_slot": bounds,
    }


def quadratic(d, beta):
    """Certify a quadratic upper envelope for the corrected CDF on [-3,-d]."""
    req(Q(8, 5) <= d <= Q(181, 100), "curvature range")
    hi = pw.pi_factor()[1]
    phi2 = hi * exponential(Q(-2))[1]
    req((2 + 30 * G_MAX / 6) * phi2 <= beta, "left curvature")
    # On [-2,-d], z^4-6z^2+3 is negative. The derivative of
    # -z phi(z) peaks at -sqrt(3). Integrate the linear bound twice.
    req(2 * hi * exponential(Q(-3, 2))[1] <= Q(18, 100), "third derivative")
    req(2 * phi2 + Q(18, 100) * (2 - d) / 3 <= beta, "right curvature")


def sufficient(p, ticks, g, prefix, end, means, var, floor, d, beta):
    """Apply the prefix CDF bound with an independent lower bound on the suffix.

    means are bounds on the clipped suffix expectation, including outage
    loss. var is its variance upper bound. floor is its deterministic
    lower bound. Both upper clipping tails are charged if applicable.
    """
    head = Bound(p, ticks, prefix)
    s0, s1 = pw.sqrt_grid(head.var)
    req(prefix <= end <= 165 * SECOND and end % K == 0, "calendar")
    req(means[0] <= means[1] and floor <= means[0] and var >= 0, "suffix moments")
    gap = g + 2 * W - head.mean
    req(gap - floor <= -d * s1, "curvature domain")
    quadratic(d, beta)
    eta = 2 + (gap - means[0]) / s1
    req(-Q(1, 10) <= 2 + (gap - means[1]) / s0 <= eta < 0, "Taylor center")
    l, h = pw.pi_factor()
    a, b = exponential(Q(-2))
    slope = l * a
    req(slope > beta / 10, "polynomial monotonicity")
    far = head.mean - Q(299, 100) * s0 - 2 * W
    req(
        head.cdf(far, True)
        < Q(2, 1000)
        < pw.normal(Q(2), False) - (h * b * (1 + G_MAX / 3)) ** 2 / (2 * beta),
        "far left extension",
    )
    base = pw.normal(Q(2), True) + head.gamma[1] * h * b / 2
    tail = fb.TAIL + (ACTIVE_TAIL if floor < -fb.CAP else 0)
    miss = base + slope * eta + beta * (eta**2 + var / head.var) / 2 + ERROR + tail
    req(1 - miss >= pw.ETA, "uniform deadline not certified")
    return {
        "active_slots": end,
        "prefix": head.record,
        "suffix_mean_lower_ppb": DOWN(means[0]),
        "suffix_variance_upper_ppb": UP(var),
        "mean_offset_upper_ppb": UP(eta),
        "d": str(d),
        "curvature": str(beta),
        "clipping_cost": str(tail),
        "success_lower_ppb": DOWN(1 - miss),
    }


def probability(recompute=True):
    # The standalone command checks the entire chain. Unit tests can
    # separately exercise this step on previously checked intermediate data.
    prior = fb.probability(recompute)
    timing = fb.independent_inputs(False)[0]
    p, ticks, g = fp.model()
    zero = prior["outage_tape"]
    drop = Q(
        zero["mean_loss_upper_ppb_nats"] + zero["max_mean_upper_ppb_nats"], fb.BILLION
    )
    out_var = Q(zero["variance_upper_ppb_nats2"], fb.BILLION)
    req(
        prior["gate_ticks"] == g * TICK and fp.FINE == K and fp.M == COUNT,
        "common design",
    )
    ref = Bound(p, ticks, 144 * SECOND)
    mu, var = ref.mean / ref.record["n"], ref.var / ref.record["n"]
    req(fp.one_second(p, ticks, Q(9, 5)) < 1, "reversal bound")
    lower = [Q(v, timing["triangle_moment_scale"]) for v in timing["fine_lower"]]
    draw, vm = maximum(COUNT, K * mu, K * var, lower)
    lost, bridge = loss_between_looks(p, ticks)
    worst, coarse = coarse_loss(p, ticks, mu, var)

    def prove(end, length, mean_min, mean_max, variance, clip, d, beta):
        return sufficient(
            p,
            ticks,
            g,
            end - length,
            end,
            (mean_min - drop, mean_max),
            variance + out_var,
            -clip - fb.CAP,
            Q(d, 100),
            Q(beta, 1000),
        )

    # Active looks on a common grid. Use only the final two seconds
    # of fine looks, or the final two coarse looks a second apart.
    m = COUNT * K
    aligned_fine = prove(FINE, m, m * mu + draw, m * mu + Q(5, 9), vm, 0, 181, 120)
    one = two_looks.triangles(p, ticks, [SECOND])[0]
    r, v = SECOND * mu, SECOND * var
    neg = (one - r) / 2
    req(0 < neg < Q(5, 9), "negative part of one second")
    aligned_coarse = prove(
        145 * SECOND,
        SECOND,
        r + neg,
        r + Q(5, 9),
        v - 2 * neg * (r + neg),
        0,
        181,
        120,
    )

    # At arbitrary slots a virtual peak may lie between real looks.
    fine = prove(
        SLOT_FINE,
        m + K,
        (m + K) * mu + draw - lost,
        (m + K) * mu + Q(5, 9),
        (m + 2 * K) * var,
        1,
        172,
        125,
    )
    whole = prove(146 * SECOND, 0, -worst, Q(0), v, 4, 160, 134)
    return {
        "unit": "ppb of probability, nats or squared nats as indicated",
        "gate_ticks": int(g * TICK),
        "interruption_cap_seconds": [0, 75],
        "outage_maximum_loss_mean_upper_ppb": UP(drop),
        "fine_drawdown_lower_ppb": DOWN(draw),
        "fine_maximum_variance_upper_ppb": UP(vm),
        "between_looks": bridge,
        "extra_second": coarse,
        "seconds": {"fine": aligned_fine, "whole": aligned_coarse},
        "slots": {"fine": fine, "whole": whole},
        "one_witness": {
            "law": "Use all b interrupted seconds first. These are upper bounds on the infimum of success over controllers.",
            "whole_144_plus_b_upper_ppb": prior["whole_early"]["success_upper_ppb"],
            "common_disagreement_165_plus_b_upper_ppb": prior["constant_class"][
                "success_upper_ppb"
            ],
            "single_144_9_plus_b_upper_ppb": prior["single"]["success_upper_ppb"],
        },
    }


def checker_limit(spec, kind, geom, slots, lower):
    """Largest integer per-block service time giving a strict delivery gap.

    A negative result means that even zero service misses the comparison.
    With equally spaced upper arrivals, the first and last producer
    completions suffice. All intermediate terms lie below their maximum
    after adding the remaining checker work.
    """
    count, left = divmod(slots, K)
    req(count > 0 and left == 0, "fine endpoint")
    _, start, prod, check = delivery.origin(spec, kind)
    p = delivery.service(spec["producer"], K)
    first = start + delivery.last_slot(geom, K)[1] + spec["transport"][1]
    last = start + delivery.last_slot(geom, slots)[1] + spec["transport"][1]
    ready = max(check, max(first, prod) + p)
    final = max(max(first, prod) + count * p, last + p)
    room = lower - 1 - spec["close"]
    bound = min((room - ready) // count, room - final)

    def works(q):
        model = dict(spec, checker={"per_slot": 0, "fixed": q})
        return fb.finish(model, kind, geom, 20, slots) < lower

    req(not works(max(0, bound + 1)), "service upper limit")
    req(bound < 0 or works(bound), "service lower limit")
    return bound


def delivery_bounds(prob, raw):
    """Uniform upper completion and a lower bound for one admissible controller."""
    spec = delivery.profile(raw)
    geom = delivery.plans()
    bad = spec["bad_ppb"]
    result = {
        "scope": "Worst-case quantiles, hypothetical service bounds. Different extrema may use different laws.",
        "profile_sha256": fb.sha(raw),
        "plans": {str(k): v[1] for k, v in delivery.RULES.items() if k in (20, 1000)},
        "target_ppb": fb.TARGET,
        "exception_ppb": bad,
    }
    earlier = prob["one_witness"]["whole_144_plus_b_upper_ppb"]
    for grid, n, m in (
        ("seconds", FINE, 145 * SECOND),
        ("slots", SLOT_FINE, 146 * SECOND),
    ):
        fine, whole = prob[grid]["fine"], prob[grid]["whole"]
        req(fine["active_slots"] == n and whole["active_slots"] == m, "grid binding")
        maximum = min(
            fine["success_lower_ppb"] - fb.TARGET,
            whole["success_lower_ppb"] - fb.TARGET,
            fb.TARGET - 1 - earlier,
        )
        result[grid] = {"maximum_exception_ppb": maximum}
        for startup in ("cold", "warm"):
            first = delivery.origin(spec, startup)[0]
            records = []
            limits = []
            for cap in range(76):
                b = cap * SECOND
                # A one-second rule cannot hit in the open interval
                # (144+b,145+b). A lower release bound uses the latter,
                # even when uniform sufficiency requires 146+b.
                lower = (
                    first
                    + delivery.last_slot(geom, 145 * SECOND + b)[0]
                    + spec["transport"][0]
                )
                upper = fb.finish(spec, startup, geom, 1000, m + b)
                fast = fb.finish(spec, startup, geom, 20, n + b)
                limit = checker_limit(spec, startup, geom, n + b, lower)
                req(
                    (delivery.service(spec["checker"], K) <= limit) == (fast < lower),
                    "strict gap",
                )
                limits.append(limit)
                records.append([fast, lower, upper, lower - fast])
            margin = min(r[3] for r in records)
            result[grid][startup] = {
                "columns_ps_by_cap": [
                    "fine_upper",
                    "whole_lower",
                    "whole_upper",
                    "gap_lower",
                ],
                "rows": records,
                "checker_limit_ps_by_cap": [v if v >= 0 else None for v in limits],
                "common_checker_limit_ps": min(limits) if min(limits) >= 0 else None,
                "minimum_margin_ps": margin,
                "all_caps_earlier": bad <= maximum and margin > 0,
            }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=delivery.EXAMPLE)
    parser.add_argument(
        "--cap", type=int, default=75, help="outage allowance in seconds (0 to 75)"
    )
    parser.add_argument(
        "--json", action="store_true", help="numerical certificate for all caps"
    )
    args = parser.parse_args()
    if not 0 <= args.cap <= 75:
        parser.error("the cap must be from 0 to 75")
    with args.profile.open("rb") as src:
        raw = src.read(65537)
    delivery.profile(raw)
    prob = probability()
    clock = delivery_bounds(prob, raw)
    if args.json:
        print(json.dumps({"probability": prob, "delivery": clock}, indent=2))
        return
    print("Worst-case honest deadlines under the specified law. No measured clocks.")
    print(f"Cap {args.cap} s. Target 97.725%. Full allowance 480. One attempt.")
    for grid, name in (
        ("seconds", "Whole-second interruptions"),
        ("slots", "Arbitrary-slot interruptions"),
    ):
        print(name)
        for kind, label in (("fine", "20 ms"), ("whole", "1 s")):
            row = prob[grid][kind]
            t = args.cap + row["active_slots"] / SECOND
            success = delivery.fixed(row["success_lower_ppb"], 7)
            print(f"  {label:<6} by {t:.2f} s    uniform success at least {success}%")
        print(
            f"  One admissible law precludes the 1 s target before {145 + args.cap} s."
        )
        for startup in ("cold", "warm"):
            margin = clock[grid][startup]["rows"][args.cap][3]
            proved = (
                margin > 0
                and clock["exception_ppb"] <= clock[grid]["maximum_exception_ppb"]
            )
            print(
                f"  {startup:<5} service margin {delivery.fixed(margin, 9)} ms    strict lead {'proved in model' if proved else 'unproved'}"
            )
            limit = clock[grid][startup]["checker_limit_ps_by_cap"][args.cap]
            label = "infeasible" if limit is None else delivery.fixed(limit, 9) + " ms"
            print(f"        timing limit per 5,000-slot checker block    {label}")
    print(
        "The comparison allows different worst cases. A negative margin does not prove a reversal."
    )


if __name__ == "__main__":
    main()
