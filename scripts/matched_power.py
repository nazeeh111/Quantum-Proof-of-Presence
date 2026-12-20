"""Finite quantile certificates for fixed, executable one-second Bell policies.

Every reported comparison uses a worst-case 480-unit prefix charge. Search
parameters never enter the proof. The stored laws, plans and directed integer
bounds suffice. This analysis does not use any reserved recording or job time.
"""

import argparse
import hashlib
import json
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv import core, design
from scripts import delivery, two_looks
from scripts import first_passage as fp
from scripts import law_link as bridge
from scripts import power as pw
from scripts.edgeworth import ERROR, TICK, Bound, W, exponential, req

RATE = 250_000
PPB = 10**9
U = 10**30
HALVES = 128
TERMS = 600
NOISE = 10**12
DNOISE = 10**18
STAMP = "math/coupled.proposal.json"
CHOICES = {
    "reference": ("constant", 216, 35),
    "same_score": ("constant", 215, 34),
    "coupled": ("constant_ns", 173, 30),
}
REPORT = ROOT / "results/matched-power.json"


def phase(tick, r):
    """Complex exp(i*r*x/4) at scale U. Reduce the angle before squaring."""
    a = tick * r
    b = 4 * TICK * HALVES
    req(2 * abs(a) <= b, "Taylor radius")
    x, y = U, 0
    for j in range(32, 0, -1):
        x, y = U + (-a * y) // (b * j), (a * x) // (b * j)
    return fp.power((x, y), HALVES)


def weighted_cf(p, ticks, r):
    den = math.lcm(*(v.denominator for v in p))
    sums = [0, 0, 0, 0]
    for mass, t in zip(p, ticks, strict=True):
        x, y = phase(t, r)
        m = mass.numerator * (den // mass.denominator)
        sums[0] += m * x
        sums[1] += m * y
        sums[2] += m * t * x
        sums[3] += m * t * y
    return (
        (sums[0] // den, sums[1] // den),
        (sums[2] // (den * TICK), sums[3] // (den * TICK)),
    )


def moments(p, ticks, rates):
    """First and second moments of negative suffix parts for one to eight seconds."""
    fp.constants()
    req(U == fp.U and U < 2**33 * math.factorial(33), "fixed-point unit")
    req(
        sum(p) == 1
        and min(p) > 0
        and len(p) == len(ticks)
        and max(map(abs, ticks)) < TICK,
        "atoms",
    )
    nmax = 8 * RATE
    # Taylor leaves cost <5 units. A rounded complex product adds <3.
    E = 8 * HALVES + 8
    req(
        (nmax * E) ** 2 < U and nmax * E <= NOISE and nmax**2 * E <= DNOISE,
        "error budget",
    )
    mu = sum(a * v for a, v in zip(p, ticks, strict=True)) / TICK
    var = sum(a * (Q(v, TICK) - mu) ** 2 for a, v in zip(p, ticks, strict=True))
    req(mu > 0 and var > 0, "moments")
    low = [0] * 8
    high = [0] * 8
    mixed = [0] * 8
    sizes = range(RATE, 8 * RATE + 1, RATE)
    means = [math.floor(U * n * mu) for n in sizes]
    for r in range(1, 2 * TERMS, 2):
        phi, weight = weighted_cf(p, ticks, r)
        step = fp.power(phi, RATE)
        v = step
        w = fp.mult(fp.power(phi, RATE - 1), weight)
        for j, n in enumerate(sizes):
            if j:
                v = fp.mult(v, step)
                w = fp.mult(w, step)
            gap = U - v[0]
            req(-NOISE <= gap <= 2 * U + NOISE, "characteristic range")
            low[j] += max(0, gap - NOISE) // (r * r)
            high[j] -= (-gap - NOISE) // (r * r)
            # E Y - Re(n phi^(n-1) E X e^(itX)). Terms may be negative.
            mixed[j] += (means[j] - n * w[0] - DNOISE) // (r * r)
    eta = Q(1, 2 * TERMS - 1)
    rho = rates[Q(1)]
    left, right = fp.PI
    inv_e = exponential(-Q(1))[1]
    far = exponential(-Q(5, 2))[1] ** 5
    ans = []
    for i, n in enumerate(sizes):
        j = i + 1
        r = n * mu
        ell = Q(16 * low[i], U) / right
        h = 16 * (Q(high[i], U) + eta) / left
        m1 = min(inv_e * rho**j, (h - r) / 2 + far * (rho**j + rates[-1] ** j))
        req(m1 >= max(Q(0), (ell - r) / 2), "negative-part bounds")
        # For omitted frequencies, Y(1-cos vY) >= -2 negative_part(Y).
        raw = Q(mixed[i], U) - eta * m1
        mixed_low = 16 * raw / (right if raw >= 0 else left)
        correction = far * (Q(25, 2) * inv_e + 4 * inv_e**2) * rho**j
        m2 = (n * var + r * r - mixed_low) / 2 + correction
        req(m2 >= max(Q(0), (ell - r) / 2) ** 2, "square bound")
        ans.append((fp.floor_grid(ell), fp.ceil_grid(m1), fp.ceil_grid(m2)))
    return ans


def prior_hit(p, ticks, gate, last, back, bounds, rates):
    """Union over the last hit. Include hits undone by a later negative suffix."""
    rho = rates[1]
    req(0 < rho < 1 and last > back >= 10, "walk tail")
    final = fp.endpoint(p, ticks, gate, last * RATE)
    early = rho ** (back + 1)
    extra = Q(0)
    inv_e = exponential(-Q(1))[1]
    parts = []
    for j in range(1, back + 1):
        head = Bound(p, ticks, (last - j) * RATE)
        lower_sd = pw.sqrt_grid(head.var)[0]
        x = head.on_left(gate + 2 * W)[0]
        req(head.on_left(gate - Q(1, TICK) - 2 * W)[1] <= 2, "CDF arc")
        a = Q(101, 100) * pw.pi_factor()[1] * exponential(-x * x / 2)[1] / lower_sd
        remainder = 2 * ERROR + (4 * W + Q(1, TICK)) * a
        prob = rho**j
        if j <= 10:
            tail, err, _ = pw.moment_bound(p, ticks, j * RATE)
            prob = min(prob, tail(0, True) + err)
        first = inv_e * rho**j
        second = min(4 * inv_e**2 * rates[t] ** j / t**2 for t in fp.THETAS)
        if j <= len(bounds):
            _, u, v = bounds[j - 1]
            first = min(first, u)
            second = min(second, v)
        add = remainder * prob + (a * first + Q(13, 100) * second / head.var) / j
        extra += add
        parts.append([j, *(math.ceil(u * 10**12) for u in (prob, first, second, add))])
    return {
        "seconds": last,
        "max_suffix_seconds": back,
        "final_upper_ppb": math.ceil(final * PPB),
        "early_upper_ppb": math.ceil(early * PPB),
        "last_hit_upper_ppb": math.ceil(extra * PPB),
        "upper_ppb": math.ceil((final + early + extra) * PPB),
        "terms_1e12": parts,
    }


def proposed(name):
    template = json.loads((ROOT / "math/deadline-1s.plan").read_bytes())
    raw = (ROOT / STAMP).read_bytes()
    design_input = json.loads(raw)
    if name == "reference":
        d = design.mix(design.DIAG, design_input["printed_permille"])
    else:
        d = design_input["optimized_diagonal"]
    template.update(
        candidates=[d],
        extension=CHOICES[name][0],
        job="analytic-" + name,
        source="published-reference-and-fixed-witness",
        source_sha256=hashlib.sha256(raw).hexdigest(),
    )
    core.validate(template)
    return template


def check_policy(name):
    plan = proposed(name)
    diag = plan["candidates"][0]
    ext = CHOICES[name][0]
    ticks, c = check.factors(diag, ext)
    req((ticks, c) == core.table(diag, ext), "checker discrepancy")
    z = {}
    for w, t in zip(bridge.laws()[0], ticks, strict=True):
        z[t] = z.get(t, Q(0)) + w
    gate = 64 * fp.d.LN2 + Q(480 * c, TICK)
    return plan, list(z.values()), list(z), gate, c


def probability(name):
    plan, p, ticks, gate, c = check_policy(name)
    _, seconds, back = CHOICES[name]
    rates = {t: fp.one_second(p, ticks, t) for t in (*fp.THETAS, Q(-1))}
    bounds = moments(p, ticks, rates)
    detail = prior_hit(p, ticks, gate, seconds - 1, back, bounds, rates)
    print(name, "upper", detail["upper_ppb"], flush=True)
    final = Bound(p, ticks, seconds * RATE)
    single = math.floor((1 - final.cdf(gate, True)) * PPB)
    pair = two_looks.pair(p, ticks, gate, (seconds - 1) * RATE, RATE, bounds[0][0])
    lower = max(single, pair["success_lower_1e9"])
    print(name, "single and pair lower", single, pair["success_lower_1e9"], flush=True)
    # Endpoint-only schedule. Bound the tail even where its z-score exceeds three.
    m = 60_000_000
    _, err, info = pw.moment_bound(p, ticks, m)
    avg = sum(t * v for t, v in zip(ticks, p, strict=True))
    variance = sum(v * (t - avg) ** 2 for t, v in zip(ticks, p, strict=True))
    req(m * avg > gate * TICK, "right of mean")
    arg = min(Q(3), pw.sqrt_grid((m * avg - gate * TICK) ** 2 / (m * variance))[0])
    delivered = math.floor((1 - err - pw.normal(arg, True)) * PPB)
    robust_low = bridge.transport(lower, "lower")
    robust_up = bridge.transport(detail["upper_ppb"], "upper")
    print(name, "robust", robust_up, robust_low, "endpoint", delivered, flush=True)
    req(
        robust_up < bridge.GOAL <= robust_low and delivered > bridge.GOAL,
        "quantile unresolved",
    )
    return {
        "plan_sha256": core.digest(core.wire(plan)),
        "slope_ticks": c,
        "gate_ticks": int(gate * TICK),
        "prior": detail,
        "single_lower_ppb": single,
        "pair": pair,
        "seconds": seconds,
        "endpoint_240": {"z_floor": str(arg), "moments": info, "lower_ppb": delivered},
        "robust_lower_ppb": robust_low,
        "robust_prior_upper_ppb": robust_up,
        "suffix_moments_1e12": [[int(v * 10**12) for v in row] for row in bounds],
        "bound": final.record,
    }


def active_bounds(proofs):
    r = {}
    for name, row in proofs.items():
        r[name] = (
            row["seconds"],
            row["robust_prior_upper_ppb"],
            row["robust_lower_ppb"],
        )
    data = bridge.prove()["bounds"]
    r["average"] = (
        145,
        data["active.whole.144s"]["robust_ppb"],
        data["active.whole.145s"]["robust_ppb"],
    )
    r["endpoint"] = (
        240,
        0,
        bridge.transport(proofs["reference"]["endpoint_240"]["lower_ppb"], "lower"),
    )
    return r


def checker_ceiling(spec, kind, g, seconds, floor):
    """Exact largest per-block checker service cap allowing strict separation.

    Unroll C_i=max(C_{i-1},P_i)+h. A negative result means the remaining
    work already consumes the permitted time, even with free checking.
    """
    _, start, p, c = delivery.origin(spec, kind)
    room = floor - 1 - spec["close"]
    limit = (room - c) // seconds
    for i in range(1, seconds + 1):
        a = start + delivery.last_slot(g, i * RATE)[1] + spec["transport"][1]
        p = max(p, a) + delivery.service(spec["producer"], RATE)
        limit = min(limit, (room - p) // (seconds + 1 - i))
    return limit


def elapsed(raw, proofs):
    """Same detector, calendar, gates and stage envelopes for every alternative."""
    spec = delivery.profile(raw)
    g = delivery.plans()
    bounds = active_bounds(proofs)
    caps = {}
    for name, (t, a, b) in bounds.items():
        req(a < bridge.GOAL <= b, "not matched")
        caps[name] = min(bridge.GOAL - a - 1, b - bridge.GOAL)
    allowed = min(caps.values())
    rows = {}
    for kind in ("warm", "cold"):
        low, _, _, _ = delivery.origin(spec, kind)
        intervals = {}
        for name, (sec, _, _) in bounds.items():
            late = delivery.pipeline(spec, kind, g, 1000, sec * RATE)["finish_upper_ps"]
            early = low + delivery.last_slot(g, sec * RATE)[0] + spec["transport"][0]
            req(0 <= early <= late, "clock inversion")
            intervals[name] = [early, late]
        diffs, ceilings, leads = {}, {}, {}
        for baseline, updated in (
            ("endpoint", "average"),
            ("reference", "average"),
            ("coupled", "average"),
            ("same_score", "coupled"),
            ("endpoint", "reference"),
            ("reference", "coupled"),
        ):
            x, y = intervals[baseline], intervals[updated]
            key = baseline + " minus " + updated
            diffs[key] = [x[0] - y[1], x[1] - y[0]]
            ceilings[key] = checker_ceiling(spec, kind, g, bounds[updated][0], x[0])
            separated = diffs[key][0] > 0
            req(
                (delivery.service(spec["checker"], RATE) <= ceilings[key]) == separated,
                "strict queue inversion",
            )
            leads[key] = (
                spec["bad_ppb"] <= min(caps[baseline], caps[updated]) and separated
            )
        rows[kind] = {
            "envelopes_ps": intervals,
            "differences_ps": diffs,
            "strict_lead_under_profile": leads,
            "max_checker_ps_per_block_for_separation": ceilings,
        }
    return {
        "scope": "Conditional intervals, apply only if all envelope assumptions and success tests pass.",
        "profile_sha256": delivery.sha(raw),
        "allowance_ppb": caps,
        "common_max_ppb": allowed,
        "specified_bad_ppb": spec["bad_ppb"],
        "all_probability_conditions_met": spec["bad_ppb"] <= allowed,
        "clocks": rows,
    }


def templates():
    plans = {label: proposed(label) for label in CHOICES}
    plans["endpoint"] = {
        **plans["reference"],
        "schedule": "endpoint",
        "job": "analytic-endpoint",
    }
    return plans


def check_plans(plans):
    fixed = json.loads((ROOT / "math/deadline-1s.plan").read_bytes())
    for name, plan in plans.items():
        core.validate(plan)
        for key in fixed.keys() - {
            "source",
            "source_sha256",
            "job",
            "extension",
            "candidates",
            "schedule",
        }:
            req(plan[key] == fixed[key], "not matched: " + key)
        req(
            plan["schedule"] == ("endpoint" if name == "endpoint" else "anytime"),
            "calendar",
        )
    req(
        plans["coupled"]["candidates"] == plans["same_score"]["candidates"],
        "input mismatch",
    )
    f = plans["coupled"]["candidates"][0]
    req(
        check.factors(f, "constant")[0] == check.factors(f, "constant_ns")[0],
        "raw factors changed",
    )


def prove():
    plans = templates()
    check_plans(plans)
    for name, plan in plans.items():
        req(
            (ROOT / "math" / ("matched-" + name + ".plan")).read_bytes()
            == core.wire(plan),
            "template bytes",
        )
    proofs = {k: probability(k) for k in CHOICES}
    return {
        "scope": "Post-evaluation fixed procedures. Analytical power, no field trials.",
        "plans": {k: core.digest(core.wire(v)) for k, v in plans.items()},
        "proofs": proofs,
        "quantiles": {k: list(v) for k, v in active_bounds(proofs).items()},
        "delivery": elapsed(delivery.EXAMPLE.read_bytes(), proofs),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path)
    parser.add_argument(
        "--profile", type=Path, help="hypothetical bell-delivery/1 costs"
    )
    parser.add_argument(
        "--templates", type=Path, help="new directory for a plan generation cross-check"
    )
    a = parser.parse_args()
    if a.templates:
        plans = templates()
        check_plans(plans)
        a.templates.mkdir(exist_ok=False, parents=True)
        for key, p in plans.items():
            (a.templates / ("matched-" + key + ".plan")).write_bytes(core.wire(p))
        return
    result = prove()
    if a.write:
        with a.write.open("x") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        req(result == json.loads(REPORT.read_bytes()), "matched bound drift")
    print(
        "quantiles in acquisition seconds",
        {k: x[0] for k, x in result["quantiles"].items()},
    )
    example = (
        result["delivery"]
        if not a.profile
        else elapsed(a.profile.read_bytes(), result["proofs"])
    )
    print(json.dumps(example, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
