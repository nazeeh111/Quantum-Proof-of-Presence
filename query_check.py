#!/usr/bin/env python3
"""Independent reader for adaptive pilot access, delivery batches and scored prefixes."""

import argparse
import bisect
import copy
import sys
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import bits_check
import channel_check as basic
import check
from check import canonical, ensure
from scripts.memory_independent import log_bounds

BASE = "2d8033146b515019e2cbccf52ea09e9b565f823b81c32bf6b2bf86845d2889f7"
CAP = 1803
COINS = 1 << 48
COMMON = COINS * 416**CAP
PPM = 10**6
DEFAULT = ROOT / "data/adaptive-pilot.json"
TIGHT = (974639097148050, 1994595125752598710252, 1741235744499791121849)
GENERAL = (960000000000000, 1370312 * 10**15, 1196257 * 10**15)
SCOPE = "two fixed visibility laws, adaptive individual pilot outcomes, one D or F continuation"


def limits(parent):
    e, f, a, b = (F(x, check.UNIT) for x in parent["probability_ticks"])
    risk = 1 - F(parent["target_ppm"], PPM)
    return (risk - e, risk - f), (risk / (1 - a), risk / (1 - b))


def dual_bound(parameters, errors):
    """Price every word under H. All rounding is down, including the likelihood."""
    u = 10**15
    w, h, l = parameters
    ensure(0 <= w <= u and min(h, l) > 0, "invalid prices")
    # Above 101 errors even completing the word with only successes favors F.
    ensure(l * 28**102 * 388**1701 > h * 19**102 * 397**1701, "pruned terminal cone")
    unit = 10**52
    value = [h * unit] * 103
    for n in range(CAP, -1, -1):
        ratio = unit * 388**n // 397**n
        for k in range(min(n, 101) + 1):
            hit = min(h * unit, l * ratio)
            if n < CAP:
                more = (
                    w * unit
                    + (u - w) * ratio
                    + (397 * value[k] + 19 * value[k + 1]) // 416
                )
                hit = min(hit, more)
            value[k] = hit
            ratio = ratio * (28 * 397) // (19 * 388)
    return (F(value[0], unit) - h * errors[0] - l * errors[1]) / u


def thresholds(knots, n, branch):
    # The base table contains inclusive boundaries for D and F.
    _, a, b = knots[bisect.bisect_right(knots, [n, CAP + 1]) - 1]
    if branch == 1 and n == 1086:
        b = 81
    elif branch == 2 and n == 1362:
        a = 61
    elif branch == 3 and n == 1802:
        a = 100
    return a, b


def distribution(knots, weights, p):
    """Integer probability flow. survivors[i] counts tapes needing draw i+1."""
    scale = 416**CAP
    survivors = [0] * (CAP + 1)
    error = 0
    for branch, share in enumerate(weights):
        live = {0: share}
        wrong = 0
        padding = scale
        survivors[0] += share * padding
        for n in range(1, CAP + 1):
            padding //= 416
            a, b = thresholds(knots, n, branch)
            ensure(-1 <= a < b <= 102, "improper action intervals")
            nex = {}
            wrong *= 416
            for k, mass in live.items():
                for j, part in ((k, (416 - p) * mass), (k + 1, p * mass)):
                    if a < j < b:
                        nex[j] = nex.get(j, 0) + part
                    elif (j >= b) == (p == 19):
                        wrong += part
            live = nex
            survivors[n] += sum(live.values()) * padding
        ensure(not live, "unfinished decision")
        error += wrong
    ensure(
        survivors[0] == COMMON and survivors[-1] == 0 and survivors[-2] > 0, "support"
    )
    return survivors, F(error, COMMON)


@lru_cache(maxsize=2)
def _bounds(parent_raw, knots_raw, weights_raw):
    base = check.decode(parent_raw)
    tables = bits_check.verify(base, BASE)
    knots = check.decode(knots_raw)
    weights = check.vector(check.decode(weights_raw), 4, 1, COINS)
    ensure(sum(weights) == COINS, "branch weights")
    ensure(type(knots) is list and 1 <= len(knots) <= CAP + 1, "number of knots")
    last = -1
    for item in knots:
        n, a, b = check.vector(item, 3, -1, CAP)
        ensure(last < n and -1 <= a < b <= 102, "boundary change")
        last = n
    ensure(knots[0] == [0, -1, 102], "first boundary")
    # Eligibility probability is (1 - (1-h)(1-l))/4 per slot.
    mu = bits_check.P * (1 - F(875, 64 * 2048)) / 4
    shortage = F(1, 10**60)
    ensure(
        mu > CAP and -2 * (mu - CAP) ** 2 / bits_check.P < log_bounds(shortage)[0],
        "shortage",
    )
    strict, necessary = limits(base)
    h, err_h = distribution(knots, weights, 19)
    l, err_l = distribution(knots, weights, 28)
    ensure(
        err_h + shortage <= strict[0] and err_l + shortage <= strict[1], "pilot power"
    )
    upper = F(max(sum(h), sum(l)), COMMON)
    lower = dual_bound(TIGHT, strict)
    general = dual_bound(GENERAL, necessary)
    ensure(general <= lower <= upper and upper - lower < F(1, 10**10), "minimax gap")
    return tables, h, l, (err_h, err_l), upper, lower, general


def optimal_cost(x, fee):
    """Reverse shortest path. Filter with floor estimates, compare survivors exactly."""
    n = len(x) - 1
    if fee == 0:
        return 1000 * sum(x[:-1])
    shift = max(0, x[0].bit_length() - 72)
    low = [0] * (n + 1)
    future = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        # Direct to n is always feasible. Exact arithmetic decides every tie.
        best = x[i] * ((n - i) * 1000 + fee)
        clip, rate = best >> shift, x[i] >> shift
        for j in range(i + 1, n):
            cost = (j - i) * 1000 + fee
            if low[j] + cost * rate <= clip:
                best = min(best, future[j] + cost * x[i])
                clip = best >> shift
        low[i], future[i] = clip, best
    return future[0]


def billing(x, ends):
    draws = rounds = i = 0
    for end in ends:
        draws += (end - i) * x[i]
        rounds += x[i]
        i = end
    return draws, rounds


def verify(plan, pin=None):
    raw = canonical(plan)
    if pin is not None:
        ensure(basic.sha(raw) == pin, "plan pin")
    # A session may have many requests. Never return mutable cache state.
    return copy.deepcopy(_verified(raw))


def grid(xs):
    ensure(type(xs) is list and 1 <= len(xs) <= CAP, "number of batches")
    check.vector(xs, len(xs), 1, CAP)
    ensure(xs == sorted(set(xs)) and xs[-1] == CAP, "batch order")


def transition(x):
    cut = 1
    for i in range(2, CAP):
        if (CAP - i) * (x[0] - x[i]) * x[cut] > (CAP - cut) * (x[0] - x[cut]) * x[i]:
            cut = i
    return cut, F((CAP - cut) * (x[0] - x[cut]), x[cut])


def supporting_law(h, l, fee, high, low):
    """For a tied pure schedule either workload endpoint can certify it."""
    if high >= low and optimal_cost(h, fee) == high:
        return 1
    if low >= high and optimal_cost(l, fee) == low:
        return 0
    raise ValueError("unproved single schedule")


def robust_cost(plan, h, l, fee):
    """Prove the exact randomized optimum and bound the dyadic implementation."""
    a = plan["endpoints"]
    b = plan["alternate"]
    k = basic.whole(plan["mix"], 0, COINS)
    ensure(type(b) is list, "alternate schedule")
    if b:
        grid(b)
    else:
        ensure(k == COINS, "missing schedule")
    summary = []
    charges = []
    for x in (h, l):
        first = billing(x, a)
        second = billing(x, b or a)
        charges.append([1000 * u + fee * v for u, v in (first, second)])
        summary.append(
            [
                F(k * u + (COINS - k) * v, COMMON * COINS)
                for u, v in zip(first, second, strict=True)
            ]
        )
    (ha, hb), (la, lb) = charges
    if b:
        # Opposite slopes, equal cost at a supporting workload. Reprice
        # every possible schedule there with a separate reverse recursion.
        pos, neg = ha - la, lb - hb
        d = pos + neg
        t = lb - la
        ensure(pos >= 0 and neg > 0 and 0 <= t <= d, "grid intersection")
        ensure(k == round(F(neg * COINS, d)), "wrong mixing weight")
        x = [t * u + (d - t) * v for u, v in zip(h, l, strict=True)]
        target = ha * neg + hb * pos
        ensure(
            target
            == la * neg + lb * pos
            == t * ha + (d - t) * la
            == t * hb + (d - t) * lb,
            "unbalanced optimum",
        )
        ensure(optimal_cost(x, fee) == target, "not supporting the optimum")
    else:
        d, t = 1, supporting_law(h, l, fee, ha, la)
        target = max(ha, la)
    ideal = F(target, 1000 * d * COMMON)
    realized = max(u + v * F(fee, 1000) for u, v in summary)
    ensure(ideal <= realized < ideal + F(2, 10**9), "workload regret")
    # For these curves H is limiting. The cut maximizing the single
    # split saving threshold under H helps L as well.
    cut, change = transition(h)
    ensure(h[cut] >= l[cut], "no uniform threshold proof")
    return {
        "batch": summary,
        "cost": realized,
        "optimum": ideal,
        "support": F(t, d),
        "cut": cut,
        "switch": change,
    }


@lru_cache(maxsize=4)
def _verified(raw):
    plan = check.decode(raw)
    ensure(
        type(plan) is dict
        and plan.get("schema") in ("adaptive-minimax/1", "adaptive-pilot/1"),
        "query schema",
    )
    robust = plan["schema"] == "adaptive-minimax/1"
    basic.fields(
        plan,
        "schema scope parent knots weights price_milli endpoints "
        + ("alternate mix" if robust else "prior_ppm"),
    )
    ensure(plan["scope"] == SCOPE, "query contract")
    cost = basic.whole(plan["price_milli"], 0, 10**9)
    ends = plan["endpoints"]
    grid(ends)
    tables, h, l, errs, hi, lo, gen = _bounds(
        *(canonical(plan[k]) for k in ("parent", "knots", "weights"))
    )
    stats = {"errors": errs, "upper": hi, "lower": lo, "general": gen}
    if robust:
        stats.update(robust_cost(plan, h, l, cost))
    else:
        prior = basic.whole(plan["prior_ppm"], 0, PPM)
        x = [prior * a + (PPM - prior) * b for a, b in zip(h, l, strict=True)]
        queries, rounds = billing(x, ends)
        total = queries * 1000 + cost * rounds
        ensure(total == optimal_cost(x, cost), "suboptimal fixed batches")
        cut, switch = transition(x)
        stats.update(
            cost=F(total, 1000 * x[0]),
            cut=cut,
            switch=switch,
            batch=[[F(v, COMMON) for v in billing(s, ends)] for s in (h, l)],
        )
    return copy.deepcopy(tables), stats


def selection(plan, receivers, answers):
    ids = bits_check.request(plan["parent"], receivers)
    # x,u,v are the three lowest bits. The u shares are independent of all
    # parity bits and of the error draws under either registered honest law.
    coin = sum(((receivers[j] >> 1) & 1) << j for j in range(48))
    idx = 0
    while coin >= plan["weights"][idx]:
        coin -= plan["weights"][idx]
        idx += 1
    extra = {}
    ends = plan["endpoints"]
    if plan["schema"] == "adaptive-minimax/1":
        coin2 = sum(((receivers[j + 48] >> 1) & 1) << j for j in range(48))
        extra["grid"] = int(coin2 >= plan["mix"])
        if extra["grid"]:
            ends = plan["alternate"]
    value = int.from_bytes(answers, "little")
    if len(ids) < CAP:
        ensure(not answers, "shortage requests no answers")
        return {
            **extra,
            "score": "F",
            "branch": idx,
            "decisive": 0,
            "errors": 0,
            "requested": 0,
            "batches": 0,
            "shortage": True,
        }, []
    failures = 0
    for n in range(1, CAP + 1):
        ensure(n <= len(answers) * 8, "answers end before boundary")
        failures += 1 - ((value >> (n - 1)) & 1)
        a, b = thresholds(plan["knots"], n, idx)
        if a < failures < b:
            continue
        r = bisect.bisect_left(ends, n)
        end = ends[r]
        ensure(
            len(answers) == (end + 7) // 8 and value < 1 << end,
            "answer length or padding",
        )
        return {
            **extra,
            "score": "D" if failures <= a else "F",
            "branch": idx,
            "decisive": n,
            "errors": failures,
            "requested": end,
            "batches": r + 1,
            "shortage": False,
        }, ids[:end]
    raise ValueError("no decision")


def evidence(plan, pin, receivers, answers, test):
    tables, _ = verify(plan, pin)
    choice, indices = selection(plan, receivers, answers)
    return {
        "schema": "adaptive-pilot-prefix/1",
        "plan": plan,
        "pin": pin,
        "selection": choice,
        "receiver_sha256": basic.sha(receivers),
        "answers_sha256": basic.sha(answers),
        "indices_sha256": basic.sha(canonical(indices)),
        **bits_check.score_test(plan["parent"], choice["score"], tables, test),
    }


def decimal(value, digits=9, *, up=False):
    """One-sided decimal for a nonnegative exact value."""
    scale = 10**digits
    q, r = divmod(value.numerator * scale, value.denominator)
    k = q + int(up and r != 0)
    return str(k // scale) + "." + str(k % scale).zfill(digits)


def report(plan, results):
    print("Individual stop, higher of two expected query counts, cap 1803.")
    print(
        "With both selector error limits  ["
        + decimal(results["lower"], 12)
        + ", "
        + decimal(results["upper"], 12, up=True)
        + "]"
    )
    print(
        "Deadline success alone requires at least",
        decimal(results["general"], 6),
        "on this criterion.",
    )
    print("Costs condition on enough eligible slots. Grids are fixed before answers.")
    fee = F(plan["price_milli"], 1000)
    robust = "optimum" in results
    if robust:
        print(
            "Unknown workload. Optimize the higher of two costs using an independent grid lottery."
        )
        print(
            "Minimax value for this selector in ["
            + decimal(results["optimum"], 10)
            + ", "
            + decimal(results["optimum"], 10, up=True)
            + "]."
        )
        print(
            "First grid weight",
            str(plan["mix"]) + "/" + str(COINS),
            "   overhead per batch",
            str(fee),
        )
    else:
        print(
            "Normal weight",
            str(F(plan["prior_ppm"], PPM)),
            "   overhead per batch",
            str(fee),
        )
    for name, (calls, turns) in zip(("normal", "faint"), results["batch"], strict=True):
        print(
            name,
            "   expected outcomes <=",
            decimal(calls, 6, up=True),
            "   expected requests <=",
            decimal(turns, 6, up=True),
        )
    print(
        "Worst expected cost of implementation <="
        if robust
        else "Optimal fixed-schedule cost for this selector <=",
        decimal(results["cost"], 6, up=True),
        "   single request minimax at or above"
        if robust
        else "   single request optimal at or above",
        decimal(results["switch"], 6, up=True),
    )
    print(
        "Statistical access only. Fees are in units of one outcome. No hardware time measured."
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("plan", type=Path, nargs="?", default=DEFAULT)
    ap.add_argument("--pin")
    ap.add_argument("--evidence", type=Path)
    ap.add_argument("--require-crossing", action="store_true")
    ap.add_argument("--require-deadline", choices=["normal", "faint"])
    args = ap.parse_args()
    ensure(
        args.evidence or not (args.require_deadline or args.require_crossing),
        "need evidence",
    )
    plan, raw = check.single(args.plan)
    if args.evidence is None:
        report(plan, verify(plan, args.pin)[1])
        print("Plan SHA-256", basic.sha(raw))
        return
    ensure(args.pin, "supply the registered digest")
    folder = args.evidence
    with (folder / "receiver.bin").open("rb") as f:
        r = f.read(bits_check.P + 1)
    with (folder / "answers.bin").open("rb") as f:
        a = f.read((CAP + 7) // 8 + 1)
    with (folder / "test.bin").open("rb") as stream:
        got = evidence(plan, args.pin, r, a, stream)
    ensure(
        canonical(got) == check.single(folder / "certificate.json")[1],
        "receipt mismatch",
    )
    ensure(not args.require_crossing or got["status"] == "CROSSING", "no crossing")
    if args.require_deadline:
        limit = bits_check.require_deadline(plan["parent"], got, args.require_deadline)
        print("CHECKED within", limit, "slots, using an external model label.")
    action = got["selection"]
    print(
        "CHECKED",
        got["status"],
        got["consumed"],
        "slots,",
        action["requested"],
        "individual pilot outcomes in",
        action["batches"],
        "batches.",
    )
    print(
        "Acquisition, physical facts, external registration and access logs remain unverified."
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        ArithmeticError,
        KeyError,
        IndexError,
        RecursionError,
        OSError,
    ) as ex:
        sys.exit("REJECTED " + str(ex))
