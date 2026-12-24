"""Outward integer certificates for shared-setting task deadlines.

No device records, fit, simulation or floating-point arithmetic are used.
Probabilities in the calculations are on the dyadic grid 2**-100.
All plotted and displayed bands round outwards at the declared precision.
"""

import argparse
import json
import sys
from fractions import Fraction as F
from functools import lru_cache
from math import ceil, comb, floor, isqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.task_factors import BIT, RISK, SCALE, log_limits, need, tick

OUT = ROOT / "results/task-power.json"
Q = F(3909, 4000)
BITS = 100
U = 1 << BITS
DISPLAY = 10**12
LOG = 10**22
HORIZON = 4000
SQ = isqrt(2 * U * U)
ROOT2 = (F(SQ, U), F(SQ + 1, U))
STAKE = (12, 25, 53, 119, 332, 346, 754)
BASE = F(999999999, 10**9)
LAMBDA = F(1615, 1615 + 480)


def up(v, unit):
    return F(ceil(v * unit), unit)


def picoband(lo, hi):
    need(0 <= lo <= hi <= 1, "probability band")
    return [floor(lo * DISPLAY), ceil(hi * DISPLAY)]


@lru_cache(None)
def logs(x):
    lo, hi = log_limits(F(x), 28)
    return F(floor(lo * LOG), LOG), up(hi, LOG)


def upper_exp(y):
    """Upper bound on min(1,exp(y)), in integer units of 1/DISPLAY."""
    if y >= 0:
        return DISPLAY
    z = min(-y, F(40))
    # z <= -y and the Taylor partial sum is <= exp(z).
    a = F(1)
    for k in range(110, 0, -1):
        a = 1 + z * a / k
    return min(DISPLAY, ceil(DISPLAY / a))


@lru_cache(None)
def masses(m):
    """Coordinate successes. Lower and upper weights by positive products."""
    need(type(m) is int and 1 <= m <= 2048, "batch size")
    a = (2 * U + SQ) // 4
    b = (2 * U + SQ + 4) // 4
    need(
        4 * a <= 2 * U + SQ and 4 * b >= 2 * U + SQ + 1 and a > 0 and b < U,
        "win bounds",
    )
    shift = (m - 1) * BITS
    out = []
    for k in range(m + 1):
        q = comb(m, k)
        lo = (q * a**k * (U - b) ** (m - k)) >> shift
        hi = ((q * b**k * (U - a) ** (m - k) - 1) >> shift) + 1
        out.append((lo, hi))
    need(sum(a for a, _ in out) <= U <= sum(b for _, b in out), "mass enclosure")
    return out


def indicator(m):
    w = masses(m)
    l = sum(a for k, (a, b) in enumerate(w) if 4 * k > 3 * m)
    h = sum(a for k, (a, b) in enumerate(w) if 4 * k <= 3 * m)
    need(l > 0 and h >= 0 and l + h <= U, "task probabilities")
    return l, h


def ratio_upper(n, b, s, cap, convention):
    """Log bound before the risk, for every predictable selection and stop."""
    if convention == "max":
        c = cap if not b else min(cap, max(F(0), F(n, b) - 1 / s))
        return n * logs(1 + s * c)[1] - b * c
    need(convention == "exact", "unknown debit")
    return max(F(0), n * logs((1 + s * cap) / (1 + F(b, n) * cap))[1])


def restriction(b, group, convention):
    # Honest comparison, optimizing the given upper bound, not an
    # optimization over pointwise feasible physically implementable games.
    if group == "additive":
        s, cap = (ROOT2[1] - 1) / 2, F(2, 3)
    else:
        need(group == "all", "unknown class")
        s, cap = F(1, 3), F(1)
    low, high = 0, HORIZON

    def log_bound(n):
        return ratio_upper(n, b, s, cap, convention) - 64 * logs(2)[0]

    y = logs(Q)[0]
    need(log_bound(high) >= y, "horizon")
    while high - low > 1:
        mid = (high + low) // 2
        if log_bound(mid) < y:
            low = mid
        else:
            high = mid
    u = upper_exp(log_bound(low))
    need(u < Q * DISPLAY, "class bound precision")
    return {
        "minimum_tasks": high,
        "previous_cap_up": u,
        "previous_log_nats_up_1e15": ceil(log_bound(low) * SCALE),
    }


@lru_cache(None)
def debit(t, b, c, kind):
    """Constant coefficient. Upper rounding checked at one tick."""
    need(t >= 1 and 0 <= c <= 1 and b in (0, 480), "invalid charge")
    if not b or not c:
        return 0
    if kind == "max":
        return ceil(SCALE * b * c)
    need(kind == "exact", "unknown pricing")
    a, h = log_limits(1 + F(b, t) * c, 30)
    need(ceil(t * SCALE * a) == ceil(t * SCALE * h), "undecided constant prefix debit")
    return ceil(t * SCALE * h)


def first_hit(b, kind, bits=64):
    """First passage of the m=100 threshold, d=1/4. Delete hit paths."""
    hit, miss = indicator(100)
    success, failure = tick(F(5, 4)), tick(F(1, 4))
    alive = [U] + [0] * 95
    dead = 0
    previous = [0, 0]
    for t in range(1, HORIZON + 1):
        limit = bits * BIT + debit(t, b, F(3, 4), kind)
        permitted = (t * success - limit) // (success - failure)
        for k in range(min(t, len(alive) - 1), -1, -1):
            count = (hit * alive[k] + (miss * alive[k - 1] if k else 0)) >> BITS
            if k <= permitted:
                dead += count
                alive[k] = 0
            else:
                alive[k] = count
        band = picoband(F(dead, U), F(U - sum(alive), U))
        if band[0] >= Q * DISPLAY:
            need(previous[1] < Q * DISPLAY, "unresolved threshold quantile")
            return {
                "tasks": t,
                "previous": previous,
                "hit": band,
                "debit_ticks": limit - bits * BIT,
                "misses_allowed": permitted,
            }
        previous = band
    raise ArithmeticError("incomplete horizon")


def inverse_sqrt_upper(f):
    z = f.denominator * LOG**2
    k = isqrt(z // f.numerator)
    if k * k * f.numerator < z:
        k += 1
    need(k * k * f.numerator >= z, "root")
    return F(k, LOG)


@lru_cache(None)
def moment(m, s):
    """log E[(1/4+R)^s] upper bound, for m independent groups of equal size."""
    total = 0
    for k, (_, h) in enumerate(masses(m)):
        f = F(1, 4) + F(k, m)
        if s == F(-1, 2):
            v = inverse_sqrt_upper(f)
        else:
            need(type(s) is int, "moment order")
            v = up(f**s, LOG)
        total += F(h, U) * v
    return logs(up(total, LOG))[1]


def late(n, m, b, lam, bits=64):
    # Timeout implies the final true log is < h + n / SCALE.
    return upper_exp(lam * (F(bits * BIT + n, SCALE) + F(b, 2)) + n * moment(m, -lam))


def early(n, m, b, lam):
    # Divide G^lam by a constant upper mean. Ville applies to first passage.
    return upper_exp(max(0, n * moment(m, lam)) - lam * (F(RISK, SCALE) + F(b, 2)))


def cantelli(b):
    mean = second = F(0)
    for k, (l, h) in enumerate(masses(100)):
        x = tick(F(1, 4) + F(k, 100))
        mean += F((l if x >= 0 else h) * x, U)
        second += F(h * x**2, U)
    var = second - mean**2
    need(mean > 0 and var > 0, "frequency moment")
    for n in range(1, HORIZON + 1):
        margin = n * mean - RISK - b * SCALE // 2
        if margin > 0:
            p = margin**2 / (margin**2 + n * var)
            if p >= Q:
                return {"tasks": n, "lower": floor(p * DISPLAY)}
    raise ArithmeticError("Cantelli bound insufficient")


def comparison(b):
    """Use the same test tasks in both policies. Do not assume independence of hits."""
    threshold = first_hit(b, "max")
    precise = first_hit(b, "exact")
    seconds = 2952 if b else 473
    inverse = 2 if b else 4
    confidence = DISPLAY - late(seconds, 100, b, inverse)
    need(confidence >= Q * DISPLAY, "frequency success")
    competitor = 3912 if b else 696
    reversal = DISPLAY - late(competitor, 4, b, F(1, 2))
    need(reversal >= Q * DISPLAY, "copy control")

    # Minimize the upper bound, never a data-dependent choice of test.
    def upper(n):
        return min((early(n, 100, b, t), t) for t in range(1, 9))

    timeout = late(HORIZON, 100, b, 1)
    lo, hi = 0, HORIZON
    while hi - lo > 1:
        t = (lo + hi) // 2
        if threshold["hit"][0] - upper(t)[0] - timeout >= Q * DISPLAY:
            lo = t
        else:
            hi = t
    early_bound, order = upper(lo)
    joint = threshold["hit"][0] - early_bound - timeout
    need(joint >= Q * DISPLAY and lo + 1 > threshold["tasks"], "paired lead")
    prior = 2885 if b else 449
    short = early(prior, 100, b, 1)
    need(short < Q * DISPLAY, "frequency lower deadline")
    hedge = first_hit(b, "max", bits=65)
    hedge_copy = DISPLAY - late(HORIZON, 4, b, F(1, 2), bits=65)
    need(hedge_copy >= Q * DISPLAY, "portfolio sensitivity")
    return {
        "threshold": threshold,
        "threshold_product_envelope": precise,
        "frequency": {
            "cantelli": cantelli(b),
            "necessary": prior + 1,
            "upper_one_before": short,
            "sufficient": seconds,
            "lower": confidence,
            "inverse_order": inverse,
        },
        "paired": {
            "by": HORIZON,
            "frequency_early_task": lo,
            "positive_order": order,
            "early_upper": early_bound,
            "no_hit_upper": timeout,
            "lead_tasks_at_least": lo + 1 - threshold["tasks"],
            "lower": joint,
        },
        "copy_4_frequency": {
            "sufficient": competitor,
            "lower": reversal,
            "inverse_order": "1/2",
        },
        "two_half_risks": {
            "threshold": hedge,
            "copy_4_frequency_at_4000_lower": hedge_copy,
        },
        "classes": {
            g: {k: restriction(b, g, k) for k in ("max", "exact")}
            for g in ("all", "additive")
        },
    }


def dual_ticks(c, price=LAMBDA):
    """Ceiling of sup_r>=0 log(1+c r)-price*r, scaled by 10^15."""
    need(0 < price and 0 <= c <= 1, "domain for dual price")
    if c <= price:
        return 0
    u, v = log_limits(c / price, 32)
    a, h = (ceil(SCALE * (z - 1 + price / c)) for z in (u, v))
    need(a == h, "price ambiguity")
    return h


def stake(i, positive_seen, x, y):
    """Commit the rule before receiving x,y. Output the setting score and its blend."""
    need(
        type(i) is int
        and i >= 1
        and type(positive_seen) is bool
        and x in (0, 1)
        and y in (0, 1),
        "task",
    )
    if i > 7 or positive_seen:
        return F(0), 0
    return F(STAKE[i - 1], 1000), (2 * int(x == 0) if i <= 5 else 4 * int(x == y == 0))


def adaptive_certificate():
    """All seven first-positive branches, plus the uncovered all-negative case."""
    n = 1615
    records = []
    left = F(1)
    proved = F(0)
    pure = 1 + BASE / 3
    rate = tick(pure)
    tail = dual_ticks(BASE)
    for j in range(1, 9):
        net = 0
        cost = ceil(SCALE * 480 * LAMBDA)
        for i in range(1, 8):
            s, w = stake(i, i > j, 0 if i == j else 1, 0)
            c = BASE * (1 - s)
            # W has null mean exactly one for a fresh pair of settings.
            need(
                sum(stake(i, i > j, x, y)[1] for x in range(2) for y in range(2))
                == (0 if s == 0 else 4),
                "setting mean",
            )
            net += tick((1 - s) * pure + s * w)
            cost += dual_ticks(c)
        net += (n - 7) * rate
        cost += (n - 7) * tail
        mass = left * (F(1, 2) if j <= 5 else F(1, 4) if j <= 7 else 1)
        left -= mass
        margin = net - cost - RISK
        need((margin >= 0) == (j <= 7), "branch margin")
        if margin >= 0:
            proved += mass
        records.append(
            {
                "first": j if j <= 7 else None,
                "weight": str(mass),
                "gross_ticks": net,
                "debit_upper_ticks": cost,
                "margin_ticks": margin,
            }
        )
    need(left == 0 and proved == F(503, 512), "setting probability")
    miss = 1 - F(indicator(512)[0], U)
    prob = proved - n * miss
    need(prob > Q, "adaptive construction")
    return {
        "tasks": n,
        "width": 512,
        "price": str(LAMBDA),
        "base": str(BASE),
        "blend_milli": list(STAKE),
        "branches": records,
        "favorable_mass": str(proved),
        "success_lower": floor(prob * DISPLAY),
    }


def constant(n, b, stake_size, kind):
    win = tick(1 + stake_size)
    c = 3 * stake_size
    cost = debit(n, b, c, kind)
    margin = n * win - cost - RISK
    prob = 1 - n * (1 - F(indicator(512)[0], U))
    need(0 < c < 1 and margin > 0 and prob >= Q, "constant construction")
    return {
        "tasks": n,
        "budget": b,
        "d": str(stake_size),
        "convention": kind,
        "width": 512,
        "margin_ticks": margin,
        "debit_upper_ticks": cost,
        "success_lower": floor(prob * DISPLAY),
    }


def proof():
    need(SQ**2 < 2 * U**2 < (SQ + 1) ** 2, "sqrt")
    rates = {}
    for m in (4, 100, 512):
        p, r = indicator(m)
        rates[str(m)] = picoband(F(p, U), 1 - F(r, U))
    need(rates["4"][1] < DISPLAY * 3 // 4, "threshold reversal")
    budgets = {str(b): comparison(b) for b in (0, 480)}
    sharp = {
        "basic": constant(155, 0, F(333, 1000), "max"),
        "bounded": constant(1812, 480, F(31, 120), "max"),
        "bounded_adaptive": adaptive_certificate(),
        "bounded_constant_control": constant(1616, 480, F(333, 1000), "exact"),
    }
    for b, k, which in (
        ("0", "max", "basic"),
        ("480", "max", "bounded"),
        ("480", "exact", "bounded_adaptive"),
    ):
        need(
            budgets[b]["classes"]["all"][k]["minimum_tasks"] == sharp[which]["tasks"],
            "sharp deadline",
        )
    return {
        "probability_unit": DISPLAY,
        "tick_unit": SCALE,
        "threshold_task": rates,
        "scope": "Finite analytical comparison. No measurement, task rate or physical device is assumed to implement it.",
        "target": str(Q),
        "budgets": budgets,
        "optimal": sharp,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", type=Path, help="fresh result path")
    a = p.parse_args()
    result = proof()
    encoded = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as f:
            f.write(encoded)
    else:
        need(OUT.read_bytes() == encoded, "power report drift")
    for b, z in result["budgets"].items():
        print(
            "Budget",
            b,
            "100-shot threshold",
            z["threshold"]["tasks"],
            "additive lower limit",
            z["classes"]["additive"]["max"]["minimum_tasks"],
            "frequency upper limit",
            z["frequency"]["sufficient"],
        )
    print(
        "Sharp 512-coordinate horizons",
        *(
            result["optimal"][k]["tasks"]
            for k in ("basic", "bounded", "bounded_adaptive")
        ),
    )
    print("Only the stated laws and score classes. No receipt clock or live evidence.")


if __name__ == "__main__":
    main()
