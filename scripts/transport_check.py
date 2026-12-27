"""Independent verifier for the transfer table. No issuer or study imports.

For each projected empirical quantile, construct an unfavorable transport
at the preceding nanosecond, and verify both marginals and the achieved count.
"""

import argparse
import gzip
import hashlib
import json
import math
from bisect import bisect_right
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = "83c57d824ba3bc59b27279a01b9625c7bdfb891a71ef0ed38655817edecefe17"
CLOCK = "120475b2b57cafcef7e4a4c3ba9dbfac31136ee948d70a6ef5f4f910851fe5f6"
ARMS = (
    "paper_endpoint",
    "paper_stop",
    "completed",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
)
CASES = ("reference", "drift", "stress")
FIELDS = (*ARMS, "stopped_floor", *("vs_stop." + a for a in ARMS[2:]))
S = 1000000000
ORDER = [
    (1972, 2027),
    (1982, 2032),
    (1992, 2037),
    (2002, 2041),
    (2012, 2045),
    (2023, 2049),
    (2037, 2049),
]


def must(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(raw):
    def reject(x):
        raise ValueError("noninteger number")

    x = json.loads(raw, parse_float=reject, parse_constant=reject)
    encoded = json.dumps(x, separators=(",", ":"), sort_keys=True).encode() + b"\n"
    must(encoded == raw, "noncanonical object")

    # A boolean is neither a stop index nor a quantile.
    def check(y):
        if isinstance(y, dict):
            for z in y.values():
                check(z)
        elif isinstance(y, list):
            for z in y:
                check(z)
        else:
            must(y is None or type(y) in (str, int), "unexpected field")

    check(x)
    return x


def levels():
    n = 2048
    # Direct binomial sums indexed by misses. Verify both adjacent ranks.
    for j, (l, h) in enumerate(ORDER):
        a, b = 3909 * 7 + j * 100, 28000
        tail = 0
        score = {n + 1: 0}
        for k in range(n - l + 1):
            tail += math.comb(n, k) * (b - a) ** k * a ** (n - k)
            score[n - k] = tail
        size = b**n
        must(score[l + 1] * 27720 < 27719 * size <= score[l] * 27720, "lower order")
        must(score[h] * 27720 <= size < score[h - 1] * 27720, "upper order")
        yield [l, (a * n + b - 1) // b, h]


def late(x, d, t):
    return x is None or d is None or x + d > t


def pairing(x, d, t):
    """Sweep X in increasing order. Spend a high delay only to force a miss."""
    n, m = len(x), len(d)
    scale = math.lcm(n, m)
    a, b = scale // n, scale // m
    rem = [b] * m
    lo, hi = 0, m - 1
    for i in sorted(range(n), key=lambda i: (x[i] is None, x[i] or 0)):
        left = a
        while left:
            j = hi if late(x[i], d[hi], t) else lo
            count = min(left, rem[j])
            must(count > 0, "transport exhausted")
            yield i, j, count
            left -= count
            rem[j] -= count
            if not rem[j]:
                if j == hi:
                    hi -= 1
                else:
                    lo += 1


def count(x, d, t, triples):
    n, m = len(x), len(d)
    size = math.lcm(n, m)
    rows = [0] * n
    cols = [0] * m
    hits = 0
    for i, j, w in triples:
        must(
            all(type(v) is int for v in (i, j, w))
            and 0 <= i < n
            and 0 <= j < m
            and w > 0,
            "mass",
        )
        rows[i] += w
        cols[j] += w
        if not late(x[i], d[j], t):
            hits += w
    must(rows == [size // n] * n and cols == [size // m] * m, "wrong marginals")
    return hits


def prior_time(x, d, t):
    if t is not None:
        return t - 1
    return max((z for z in x if z is not None), default=0) + max(
        (z for z in d if z is not None), default=0
    )


def challenge(x, d, t):
    before = prior_time(x, d, t)
    table = list(pairing(x, d, before))
    k = count(x, d, before, table)
    mass = math.lcm(len(x), len(d))
    must(4000 * k < 3909 * mass, "earlier time was sufficient")
    return {
        "deadline_ns": before,
        "unit_denominator": mass,
        "on_time_units": k,
        "day_delay_rank_mass_zero_based": table,
    }


def from_steps():
    data = (ROOT / "results/paired-delivery.json").read_bytes()
    must(sha(data) == CLOCK, "clock identity")
    vectors = []
    for name, gate in (("paper_stop", 168), ("completed", 138)):
        v = []
        for time, low, _, n in json.loads(data)["arms"][name]["empirical_cdf"]:
            must(n == 280 and len(v) <= low <= n, "clock steps")
            v.extend([max(time - gate * S, 0)] * (low - len(v)))
        must(len(v) == 279 and sorted(v) == v, "missing receipts")
        vectors.append(v + [None])
    return vectors


def recreate(arm, share, row):
    history, _, _, stops, *_ = row
    setup = 0 if not share else (30 + history) * S // share

    def arrival(j, high):
        if not stops[j]:
            return None
        t = setup + (1 + (stops[j] - 1) // 250000) * S + 52_000_000
        if high:
            return (10001 * t + 9999) // 10000 + 1000000
        return 9999 * t // 10000 - 1000000

    floor = arrival(1, False)
    if arm == "stopped_floor":
        return floor
    z = arrival(ARMS.index(arm.split(".")[-1]), True)
    if arm.startswith("vs_stop."):
        return None if z is None or floor is None else z - floor
    return z


def check_row(x, d, claims, orders):
    fields = {"scheduled_ns"}
    if d is not None:
        fields.update(("kept_failure_ns", "unit_ns", "doubled_ns", "independent_ns"))
    must(set(claims) == fields, "time fields")
    xs = sorted(z for z in x if z is not None)
    nominal = [xs[i - 1] if i <= len(xs) else None for i in orders[0]]
    must(nominal == claims["scheduled_ns"], "scheduling")
    if d is None:
        return

    # Verify independent assignment by exact counting of all Cartesian pairs.
    def qualifies(t):
        hits = sum(bisect_right(xs, t - lag) for lag in d if lag is not None)
        return hits * 4000 >= 3909 * len(x) * len(d)

    t = claims["independent_ns"]
    must(
        not qualifies(prior_time(x, d, t)) and (t is None or qualifies(t)),
        "independent",
    )
    for name, factor in (("kept_failure_ns", 0), ("unit_ns", 1), ("doubled_ns", 2)):
        costs = [None if a is None else a * factor for a in d]
        lo, point, hi = claims[name]
        for order, time in enumerate((lo, point, hi)):
            # A rank cut certifies this time and no smaller integer time.
            def cut(t, costs=costs, order=order):
                for j, lag in enumerate(reversed(costs[-7:])):
                    if (
                        lag is not None
                        and bisect_right(xs, t - lag) >= orders[j][order]
                    ):
                        return True
                return False

            must(time is None or cut(time), "no covering cut")
            must(not cut(prior_time(x, costs, time)), "loose cut")
        witness = challenge(x, costs, point)
        if name == "unit_ns":
            unit_witness = witness
    return unit_witness


def counts(rows, rank):
    methods = {}
    for name, stops in zip(ARMS, zip(*(r[3] for r in rows), strict=True), strict=True):
        hits = sorted(v for v in stops if v)
        misses = len(stops) - len(hits)
        methods[name] = {
            "crossings": len(hits),
            "timeouts": misses,
            "scored_on_crossings": sum(hits),
            "charged_packets": 240 * misses + sum(1 + (v - 1) // 250000 for v in hits),
            "target_slots": hits[rank - 1] if rank <= len(hits) else None,
        }
    signs = [0, 0, 0]
    for row in rows:
        a, b = (v or math.inf for v in row[3][4:])
        signs[0 if a < b else 2 if a > b else 1] += 1
    return {
        "methods": methods,
        "fallbacks": sum(r[2] for r in rows),
        "calibration_seconds": sum(r[0] for r in rows),
        "days_with_test_errors": sum(bool(r[1]) for r in rows),
        "common_changed": sum(bool(r[4]) for r in rows),
        "adaptive_changed": sum(bool(r[5]) for r in rows),
        "adaptive_earlier_equal_later": signs,
    }


def inspect(source, summary):
    must(
        sha((ROOT / "data/service-transfer.sha256").read_bytes()) == PIN, "registration"
    )
    with gzip.open(source, "rb") as f:
        data = f.read(2000001)
    must(len(data) < 2000001, "oversized outcomes")
    plan = canonical(data)
    with summary.open("rb") as f:
        raw = f.read(200001)
    must(len(raw) <= 200000, "oversized summary")
    v = canonical(raw)
    orders = list(levels())
    ref, alt = from_steps()
    must(
        set(v)
        == {
            "format",
            "simulation_sha256",
            "target",
            "risk_denominator",
            "orders",
            "delay_order_ns",
            "cases",
        }
        and v["format"] == "service-projection-1"
        and v["target"] == [3909, 4000]
        and v["risk_denominator"] == 27720
        and set(v["cases"]) == set(plan["cases"]) == set(CASES)
        and v["delay_order_ns"]
        == {"paper_stop": ref[-1:-8:-1], "completed": alt[-1:-8:-1]}
        and plan["format"] == "simulation-transfer-1"
        and plan["seed"] == 2026122717
        and plan["pin"] == PIN
        and plan["arms"] == list(ARMS)
        and v["simulation_sha256"] == sha(data)
        and orders == v["orders"],
        "source or ranks",
    )
    num = 0
    for case in CASES:
        rows = plan["cases"][case]
        must(len(rows) == 2048, "episode count")
        summary_case = v["cases"][case]
        totals = counts(rows, orders[0][1])
        must(
            set(summary_case) == set(totals) | {"cold", "ready", "share"}
            and all(summary_case[k] == z for k, z in totals.items()),
            "crossing totals",
        )
        for clock, den in (("cold", 1), ("ready", 0), ("share", 32)):
            must(set(summary_case[clock]) == set(FIELDS), "comparison roster")
            for arm in FIELDS:
                x = [recreate(arm, den, row) for row in rows]
                d = None if arm == "stopped_floor" else ref if arm in ARMS[:2] else alt
                row = v["cases"][case][clock][arm]
                witness = check_row(x, d, row, orders)
                if d is not None:
                    num += 3
                if (case, clock, arm) == ("reference", "cold", "vs_stop.completed"):
                    example = {
                        "assignment": witness,
                        "screened_quantile_ns": row["unit_ns"][1],
                        "scenario": "projected reference cold, completed minus stopped floor",
                        "simulation_sha256": sha(data),
                        "clock_sha256": CLOCK,
                    }
    must(num == 270, "coverage")
    return plan, v, example


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--archive", type=Path, default=ROOT / "results/service-transfer.json.gz"
    )
    p.add_argument(
        "--summary", type=Path, default=ROOT / "results/service-transfer.json"
    )
    p.add_argument(
        "--save", type=Path, help="fresh file for the empirical primary coupling"
    )
    args = p.parse_args()
    _, _, example = inspect(args.archive, args.summary)
    payload = (
        json.dumps(example, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("ascii")
    if args.save:
        with args.save.open("xb") as f:
            f.write(payload)
    print("Reconstructed 270 adverse couplings and checked the confidence ranks.")
    print("Empirical primary coupling SHA-256", sha(payload))


if __name__ == "__main__":
    main()
