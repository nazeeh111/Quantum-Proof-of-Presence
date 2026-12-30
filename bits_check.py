#!/usr/bin/env python3
"""Independent certificate reader for individual pilot queries and a fresh test."""

import argparse
import hashlib
import math
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import channel_check as basic
import check
import visibility_check as power
from check import UNIT, canonical, ensure
from scripts.memory_independent import log_bounds

PARENT = "4ffe2eb655377eb945d765ee3e0867233d558a5f470cab54d09a849fbc9ed8a8"
DEFAULT = ROOT / "data" / "pilot-bits.json"
FEE = F(1, 10**9)
SCOPE = "individual isolated pilot outcomes only, adaptive queries permitted, commit to D or F"
P = 12500
MAX = 60000000


def cdf(n, t, p):
    """P[sum<t] and P[sum=t], integer numerator sums then one division."""
    a = p.numerator
    b = p.denominator - a
    z = p.denominator**n

    def term(k):
        return math.comb(n, k) * a**k * b ** (n - k)

    return F(sum(term(k) for k in range(t)), z), F(term(t), z)


def points(n, t):
    basic.whole(t, 0, n)
    return cdf(n, t, F(19, 416)), cdf(n, t, F(7, 104))


def check_limits(parent, days, limits):
    menu = power.verify(parent, PARENT)
    check.vector(limits, 4, 1, UNIT)
    for k, index in enumerate((0, 1, 4, 2)):
        law, name, sign = power.JOBS[index]
        test = days[law == "faint"] - P
        log = power.exponent(
            parent["witnesses"][index],
            menu[name][1],
            parent["tables"][name],
            law,
            sign > 0,
            test,
        )
        if limits[k] < UNIT:
            ensure(
                log <= log_bounds(F(limits[k], UNIT))[0],
                "conditional probability bound",
            )
    return menu


def verify(p, pin=None):
    basic.fields(
        p,
        "schema scope parent deadlines target_ppm probability_ticks necessary separating_count query",
    )
    if pin is not None:
        ensure(basic.sha(canonical(p)) == pin, "plan pin")
    ensure(p["schema"] == "individual-pilot/1" and p["scope"] == SCOPE, "query model")
    target = F(basic.whole(p["target_ppm"], 1, 999999), 10**6)
    times = check.vector(p["deadlines"], 2, 2 * P, MAX)
    ensure(all(t % P == 0 for t in times), "deadlines off grid")
    prices = check_limits(p["parent"], times, p["probability_ticks"])
    e, f, a, b = [F(v, UNIT) for v in p["probability_ticks"]]
    lower = basic.whole(p["necessary"], 0, 2701)
    if lower:
        # A threshold supporting line for the experiment with one fewer draw.
        # Positive likelihood surplus is attained precisely below the boundary.
        n = lower - 1
        (h, h0), (l, l0) = points(n, p["separating_count"])
        ensure(a < target and b < target, "trivial comparator")
        want = (target - a) / (1 - a)
        allow = (1 - target) / (1 - b)
        ensure((want - h) * l0 > (allow - l) * h0, "insufficient separation")
    else:
        ensure(p["separating_count"] is None, "unexpected lower witness")
    if p["query"] is not None:
        k, t, coins = check.vector(p["query"], 3, 0, 2700)
        ensure(k >= lower and coins <= 1024, "query count")
        (h, h0), (l, l0) = points(k, t)
        chance = F(coins, 1024)
        # z=1, y=0, at least one delivered one. Uniformly valid through k.
        prob = (1 - F(1, 64) * F(875, 2048)) / 4
        gap = P * prob - k
        ensure(gap > 0 and -2 * gap**2 / P <= log_bounds(FEE)[0], "shortage bound")
        ensure(
            h + h0 * chance - e - FEE >= target
            and 1 - l - l0 * chance - f - FEE >= target,
            "insufficient power",
        )
    return prices


def request(p, receivers):
    """Indices determined before seeing any pilot outcome at the isolated station."""
    ensure(p["query"] is not None, "no certified policy")
    ensure(
        len(receivers) == P and all(v < 64 and not v & 8 for v in receivers),
        "expected 12500 packed receiver slots with isolated bit cleared",
    )
    k = p["query"][0]
    return [
        i
        for i, v in enumerate(receivers)
        if v & 48 and ((v >> 1) & 1) == ((v >> 2) & 1)
    ][:k]


def selection(p, receivers, answers):
    needed = request(p, receivers)
    n = len(needed)
    value = int.from_bytes(answers, "little")
    ensure(
        len(answers) == (n + 7) // 8 and value < 1 << n,
        "missing, extra or noncanonical answer bits",
    )
    k, t, u = p["query"]
    errors = n - value.bit_count()
    coin = sum(((receivers[i] >> 1) & 1) << i for i in range(10))
    use_d = n == k and (errors < t or (errors == t and coin < u))
    return ["D" if use_d else "F", n, errors, coin]


def evidence(plan, pin, receivers, answers, test):
    tables = verify(plan, pin)
    chosen = selection(plan, receivers, answers)
    return {
        "schema": "individual-prefix/1",
        "plan": plan,
        "pin": pin,
        "selection": chosen,
        "receiver_sha256": basic.sha(receivers),
        "answers_sha256": basic.sha(answers),
        "indices_sha256": basic.sha(canonical(request(plan, receivers))),
        **score_test(plan, chosen[0], tables, test),
    }


def score_test(plan, name, tables, test):
    """Score a fresh post-pilot stream from a reset predictor."""
    price, cost = tables[name]
    path = hashlib.sha256()
    count = P
    score = active = previous = 0
    while count < MAX:
        buf = bytearray()
        while len(buf) < P:
            chunk = test.read(P - len(buf))
            ensure(chunk and len(chunk) <= P - len(buf), "truncated scored packet")
            buf.extend(chunk)
        path.update(buf)
        symbols = buf.translate(basic.DECODE)
        ensure(max(symbols) < 32, "invalid test input")
        for j in symbols:
            if previous:
                score += price[j if previous == 1 else basic.flip(j)]
                active += 1
            previous = (0, 1, -1, 0)[j // 8]
        count += P
        if score >= basic.GATE + 480 * cost:
            break
    ensure(test.read(1) == b"", "unexpected trailing test slots")
    return {
        "scored_sha256": path.hexdigest(),
        "consumed": count,
        "active": active,
        "status": "CROSSING" if score >= basic.GATE + 480 * cost else "TIMEOUT",
        "lower_log_ticks": score,
        "debit_upper_ticks": 480 * cost,
        "threshold_upper_ticks": basic.GATE,
        "unit": UNIT,
        "risk_denominator": 1 << 64,
        "budget": 480,
        "physical_verified": False,
        "enclosure": check.enclosure(plan["parent"]["geometry"], count),
    }


def require_deadline(plan, record, model):
    ensure(model in ("normal", "faint"), "unknown model")
    limit = plan["deadlines"][int(model == "faint")]
    ensure(
        record["status"] == "CROSSING" and record["consumed"] <= limit,
        "no acceptance by the requested slot deadline",
    )
    return limit


def main():
    arg = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    arg.add_argument("plan", type=Path, nargs="?", default=DEFAULT)
    arg.add_argument("--pin")
    arg.add_argument(
        "--evidence",
        type=Path,
        help="directory containing the three inputs and certificate",
    )
    arg.add_argument(
        "--require-crossing", action="store_true", help="acceptance by the horizon"
    )
    arg.add_argument(
        "--require-deadline",
        choices=("normal", "faint"),
        help="also require acceptance by the selected model deadline",
    )
    opt = arg.parse_args()
    plan, raw = check.single(opt.plan)
    ensure(
        not (opt.require_crossing or opt.require_deadline) or opt.evidence,
        "missing evidence directory",
    )
    if opt.evidence:
        ensure(opt.pin, "expected registration digest")
        folder = opt.evidence
        with (folder / "receiver.bin").open("rb") as f:
            data = f.read(P + 1)
        with (folder / "answers.bin").open("rb") as f:
            bits = f.read(340)
        with (folder / "test.bin").open("rb") as stream:
            got = evidence(plan, opt.pin, data, bits, stream)
        ensure(
            canonical(got) == check.single(folder / "certificate.json")[1],
            "receipt mismatch",
        )
        ensure(not opt.require_crossing or got["status"] == "CROSSING", "no acceptance")
        if opt.require_deadline:
            limit = require_deadline(plan, got, opt.require_deadline)
            print("CHECKED within", limit, "slots. Model label supplied externally.")
        print(
            "CHECKED",
            got["status"],
            got["consumed"],
            "slots and",
            got["selection"][1],
            "queried pilot outcomes",
        )
    else:
        verify(plan, opt.pin)
        print("Checked necessary individual pilot queries", plan["necessary"])
        if plan["query"] is None:
            print("No verified upper construction in this plan.")
        else:
            print("Checked sufficient queries", plan["query"][0])
        print("Design SHA-256", basic.sha(raw))
    print("Restricted two-score model. No physical or input-custody facts checked.")


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        ArithmeticError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
        RecursionError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
