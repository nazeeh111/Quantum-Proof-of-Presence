"""Time-uniform checks of paired honest delivery over a recorded job prefix.

This is a performance monitor, not a position verifier. With no arguments
it reports sample-size calculations and an illustrative reanalysis
of known published totals. No empirical selection is a security proof.
"""

import argparse
import hashlib
import io
import json
import math
import re
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check

PPB = 10**9
TARGET = Q(3909, 4000)
ALPHA_INV = 20
TILTS = (Q(1, 4), Q(1, 2), Q(3, 4), Q(7, 8), Q(15, 16))
REPORT = ROOT / "results/honest.json"
need = check.ensure


def tilts(lower):
    return TILTS if lower else tuple(1 / z for z in TILTS)


def log_bound(q, upper):
    """Use directed log ticks on [1,2), extracting nonnegative powers of two."""
    need(type(q) is Q and q > 0, "positive logarithm argument")
    if q < 1:
        return -log_bound(1 / q, not upper)
    k = q.numerator.bit_length() - q.denominator.bit_length()
    if 2**k > q:
        k -= 1
    x = q / (2**k)
    need(1 <= x < 2, "log range")
    return k * check.ln_bounds(Q(2))[upper] + check.ln_bounds(x)[upper]


def coefficients(lower, claims):
    """One-sided tests of the average conditional success target."""
    threshold = log_bound(Q(ALPHA_INV * claims * len(TILTS)), True)
    result = []
    for z in tilts(lower):
        baseline = z + (1 - z) * TARGET
        result.append((log_bound(z, False), log_bound(baseline, True), threshold))
    return result


def score(coefs, n, success):
    """Positive or zero suffices. The value is a directed log margin."""
    need(
        type(n) is int and type(success) is int and n > 0 and 0 <= success <= n, "count"
    )
    return max((n - success) * x - n * y - b for x, y, b in coefs)


def endpoint_ppb(n, success, lower, claims):
    """Worst nonrejected grid boundary for small historical samples.

    Direct integer powers, one part per billion outward. Only used at the
    two fixed historical endpoints, not repeatedly in the live reader.
    """
    need(0 < n <= 1000 and 0 <= success <= n, "historical endpoint")

    def rejects(k):
        for z in tilts(lower):
            a, b = z.numerator, z.denominator
            if a ** (n - success) * b**success * PPB**n >= (
                ALPHA_INV * claims * len(TILTS) * (a * PPB + (b - a) * k) ** n
            ):
                return True
        return False

    lo, hi = 0, PPB
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if rejects(mid) == lower:
            lo = mid
        else:
            hi = mid
    return lo if lower else hi


def all_success(rate):
    """First all-success length satisfying rate**n <= 1/20, checked exactly."""
    need(Q(1, 2) < rate <= Q(99995, 100000), "planning grid")
    n = math.ceil(Q(log_bound(Q(ALPHA_INV), True), -log_bound(rate, True)))
    a, b = rate.numerator, rate.denominator
    need(20 * a**n <= b**n and 20 * a ** (n - 1) > b ** (n - 1), "sample size")
    return n


def planning():
    source = json.loads((ROOT / "results/endpoints.json").read_bytes())
    records = {}
    for arm in ("basic", "bounded"):
        r = source[arm]
        n, k = r["n"], r["accepted"]
        need(n - len(r["failure_ordinals_1based"]) == k, "inconsistent workbook totals")
        records[arm] = {
            "trials": n,
            "accepted": k,
            "lower_ppb": endpoint_ppb(n, k, True, 4),
            "upper_ppb": endpoint_ppb(n, k, False, 4),
        }
    threshold = ALPHA_INV * 3 * len(TILTS)
    control = min(math.ceil(Q(t, -b)) for _, b, t in coefficients(True, 3))
    need(
        control > 1
        and score(coefficients(True, 3), control - 1, control - 1)
        < 0
        <= score(coefficients(True, 3), control, control),
        "first lower decision",
    )
    return {
        "scope": "Design calculations and known historical counts. No new trial or prospective coverage claim for those counts.",
        "historical_sensitivity": records,
        "published_workbook_sha256": source["sha256"],
        "perfect_prefix_at_one_sided_5_percent": {
            "success_977250000_ppb": all_success(TARGET),
            "no_breach_at_50000_ppb": all_success(1 - Q(50000, PPB)),
        },
        "paired_monitor": {
            "tests": 3 * len(TILTS),
            "threshold": threshold,
            "earliest_perfect_lower": control,
        },
    }


def digest(s):
    need(type(s) is str and re.fullmatch("[0-9a-f]{64}", s) is not None, "digest")


def registration(raw, pin):
    digest(pin)
    need(hashlib.sha256(raw).hexdigest() == pin, "campaign pin")
    plan = check.decode(raw)
    need(
        type(plan) is dict
        and set(plan)
        == {
            "version",
            "scope",
            "campaign",
            "conditioning",
            "candidate",
            "reference",
            "protocol_sha256",
            "deadlines_ps",
        }
        and plan["version"] == "bell-performance/1",
        "registration schema",
    )
    need(
        plan["conditioning"] == "prior-resolved-pairs",
        "use enrollment-order conditioning",
    )
    need(plan["scope"] in ("recorded", "simulation", "control"), "scope")
    for k in ("campaign", "candidate", "reference"):
        need(
            type(plan[k]) is str and re.fullmatch("[a-zA-Z0-9_.-]{1,96}", plan[k]),
            "label",
        )
    need(plan["candidate"] != plan["reference"], "same method labels")
    digest(plan["protocol_sha256"])
    t = check.vector(plan["deadlines_ps"], 3, 0, 10**24)
    need(t[0] < t[1] < t[2], "deadline order")
    return plan


def indicators(row, t):
    a, b = row["candidate_ps"], row["reference_ps"]
    for obs in (a, b):
        if obs is not None:
            lo, hi = check.vector(obs, 2, 0, 10**24)
            need(lo <= hi, "reversed uncertainty")
    # Less favorable for each direction, including equality at the deadline.
    return (
        a is not None and a[1] <= t[0],
        b is not None and b[0] <= t[1],
        b is not None and b[1] <= t[2],
    )


def monitor(raw, pin, source):
    plan = registration(raw, pin)
    deadlines = plan["deadlines_ps"]
    coefs = [coefficients(side, 3) for side in (True, False, True)]
    chain = hashlib.sha256(b"bell-performance/1\x00" + raw)
    seen = set()
    count = [0, 0, 0]
    n = 0
    supported = False
    while True:
        data = source.readline(65537)
        if not data:
            break
        row = check.decode(data)
        need(
            type(row) is dict
            and set(row) == {"ordinal", "pair_sha256", "candidate_ps", "reference_ps"}
            and type(row["ordinal"]) is int
            and row["ordinal"] == n + 1,
            "job order",
        )
        digest(row["pair_sha256"])
        need(row["pair_sha256"] not in seen, "duplicate pair")
        seen.add(row["pair_sha256"])
        chain.update(data)
        flags = indicators(row, deadlines)
        n += 1
        count = [k + int(x) for k, x in zip(count, flags, strict=True)]
        margins = [score(c, n, k) for c, k in zip(coefs, count, strict=True)]
        # All three conclusions must hold at this very same prefix.
        supported = min(margins) >= 0
        if supported:
            break
    need(n > 0, "no pairs")
    return {
        "version": "bell-performance-result/1",
        "registration": plan,
        "registration_sha256": pin,
        "prefix_sha256": chain.hexdigest(),
        "jobs": n,
        "events": ["candidate-by-first", "reference-by-second", "reference-by-third"],
        "conservative_counts": count,
        "log_margin_lower_ticks": margins,
        "ticks_per_nat": check.UNIT,
        "target_ppb": 977250000,
        "simultaneous_error_upper": "1/20",
        "decision": "EARLIER-ON-PREFIX" if supported else "INCONCLUSIVE",
        "scope": "Quantiles of prefix-average honest delivery distributions given all earlier resolved rows in enrollment order, including timeouts. No prelaunch interpretation for overlapping pairs.",
        "external_trust": "Prior protocol pin, complete paired enrollment, valid observations and elapsed-time bounds.",
        "position_evidence": False,
    }


def control():
    """A manufactured diagnostic that has no link to measured throughput."""
    rule = {"candidate_ps": [90, 100], "reference_ps": [111, 120], "pairs": 400}
    plan = check.canonical(
        {
            "version": "bell-performance/1",
            "conditioning": "prior-resolved-pairs",
            "campaign": "synthetic-complete-pairs",
            "scope": "control",
            "candidate": "A",
            "reference": "B",
            "protocol_sha256": hashlib.sha256(check.canonical(rule)).hexdigest(),
            "deadlines_ps": [100, 110, 120],
        }
    )
    tape = io.BytesIO()
    for i in range(1, 401):
        tape.write(
            check.canonical(
                {
                    "ordinal": i,
                    "candidate_ps": rule["candidate_ps"],
                    "reference_ps": rule["reference_ps"],
                    "pair_sha256": hashlib.sha256(f"control-{i}".encode()).hexdigest(),
                }
            )
        )
    tape.seek(0)
    result = monitor(plan, hashlib.sha256(plan).hexdigest(), tape)
    need(
        result["jobs"] == 332 and result["decision"] == "EARLIER-ON-PREFIX",
        "wrong control stop",
    )
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", nargs="?", type=Path)
    ap.add_argument("pairs", nargs="?")
    ap.add_argument("--pin")
    ap.add_argument("--check", action="store_true")
    ap.add_argument(
        "--demo", action="store_true", help="stop a manufactured 400-pair control"
    )
    args = ap.parse_args()
    if args.demo:
        need(not any((args.plan, args.pairs, args.pin, args.check)), "use --demo alone")
        obj = control()
    elif args.plan is None and args.pairs is None and args.pin is None:
        obj = planning()
        if args.check:
            need(json.loads(REPORT.read_bytes()) == obj, "changed release calculations")
            control()
            print(
                "Verified honest campaign limits and illustrative endpoint sensitivity"
            )
            return
    else:
        need(
            args.plan and args.pairs and args.pin and not args.check,
            "supply PLAN PAIRS --pin DIGEST",
        )
        with args.plan.open("rb") as f:
            raw = f.read(65537)
        if args.pairs == "-":
            obj = monitor(raw, args.pin, sys.stdin.buffer)
        else:
            with open(args.pairs, "rb") as f:
                obj = monitor(raw, args.pin, f)
    print(json.dumps(obj, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        IndexError,
        ArithmeticError,
        OSError,
        RecursionError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
