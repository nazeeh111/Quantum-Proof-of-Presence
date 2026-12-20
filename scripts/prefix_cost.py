"""Compute and verify capped prefix debits. This program cannot issue acceptances."""

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TICK = 10**15


def need(test, msg):
    if not test:
        raise ValueError(msg)


@dataclass(frozen=True)
class Rate:
    count: int
    c: Q
    cap: Q

    def __post_init__(self):
        need(
            type(self.count) is int
            and self.count > 0
            and isinstance(self.c, Q)
            and isinstance(self.cap, Q)
            and 0 <= self.c <= 1
            and 1 <= self.cap <= 3,
            "group",
        )

    def limit(self):
        return (self.cap - 1) / self.c if self.c else Q(0)


def validate(groups, B):
    need(
        isinstance(B, Q)
        and B >= 0
        and 1 <= len(groups) <= 12
        and sum(q.count for q in groups) <= 60_000_000,
        "budget or group count",
    )


def solve(groups, B):
    """Sweep rational breakpoints. Return one allocation per slot of each group."""
    validate(groups, B)
    capacity = sum(q.count * q.limit() for q in groups)
    if B >= capacity:
        return Q(0), [q.limit() for q in groups]
    if B == 0:
        return max(q.c for q in groups), [Q(0)] * len(groups)
    events = defaultdict(int)
    for q in groups:
        if q.c and q.cap > 1:
            events[1 / q.c] += q.count
            events[q.cap / q.c] -= q.count
    previous = Q(0)
    given = Q(0)
    active = 0
    for at, delta in sorted(events.items()):
        total = given + active * (at - previous)
        if active > 0 and B <= total:
            height = previous + (B - given) / active
            return 1 / height, [
                min(q.limit(), max(Q(0), height - 1 / q.c)) if q.c else Q(0)
                for q in groups
            ]
        given, active, previous = total, active + delta, at
    raise ArithmeticError("missing breakpoint")


def support(groups, B, price, allocation):
    """Check complementary slackness and local support. No reliance on solve()."""
    validate(groups, B)
    need(
        isinstance(price, Q) and price >= 0 and len(groups) == len(allocation), "price"
    )
    spent = Q(0)
    for q, x in zip(groups, allocation, strict=True):
        need(isinstance(x, Q) and x >= 0, "negative or inexact allocation")
        u = 1 + q.c * x
        need(u <= q.cap, "beyond saturation")
        need(price * u <= q.c or x == 0, "left derivative")
        need(q.c <= price * u or u == q.cap, "right derivative")
        spent += q.count * x
    need(spent <= B and price * (B - spent) == 0, "budget or slackness")
    return spent


def log_interval(value):
    """64 positive odd atanh terms and a geometric tail, all rational."""
    need(isinstance(value, Q) and 1 <= value <= 3, "factor")
    z = (value - 1) / (value + 1)
    total = Q(0)
    power = z
    for i in range(1, 128, 2):
        total += 2 * power / i
        power *= z * z
    return total, total + 2 * power / (129 * (1 - z * z))


def outward(groups, allocation):
    lo = hi = Q(0)
    for q, x in zip(groups, allocation, strict=True):
        a, b = log_interval(min(q.cap, 1 + q.c * x))
        lo += q.count * a
        hi += q.count * b
    return [int(lo * TICK), int(-(-hi * TICK // 1))]


def record(groups, B):
    price, x = solve(groups, B)
    spent = support(groups, B, price, x)
    n = sum(q.count for q in groups)
    return {
        "groups": [[q.count, str(q.c), str(q.cap)] for q in groups],
        "budget": str(B),
        "price": str(price),
        "per_slot": [str(y) for y in x],
        "spent": str(spent),
        "slots": n,
        "old_nats": str(B * max(q.c for q in groups)),
        "uniform_ticks": outward(groups, [B / n] * len(groups)),
        "optimal_ticks": outward(groups, x),
    }


def check_entry(entry, groups, B):
    price = Q(entry["price"])
    xs = list(map(Q, entry["per_slot"]))
    spent = support(groups, B, price, xs)
    need(
        entry["groups"] == [[q.count, str(q.c), str(q.cap)] for q in groups],
        "unbound groups",
    )
    n = sum(q.count for q in groups)
    need(
        n == entry["slots"]
        and str(B) == entry["budget"]
        and str(spent) == entry["spent"],
        "budget",
    )
    need(
        outward(groups, xs) == entry["optimal_ticks"]
        and outward(groups, [B / n] * len(groups)) == entry["uniform_ticks"],
        "directed rounding",
    )
    old = B * max(q.c for q in groups)
    need(
        str(old) == entry["old_nats"]
        and entry["uniform_ticks"][0] <= entry["optimal_ticks"][1]
        and entry["optimal_ticks"][0] <= old * TICK,
        "sandwich",
    )


def average(values, n):
    """Separable extrema for the average and its exact pointwise maximum."""
    d = values
    need(
        len(d) == 16
        and all(type(v) is int and 5 * 10**9 <= v <= 15 * 10**9 for v in d),
        "table",
    )
    totals = [
        sum(
            d[4 * (x + 2 * y) + a[x] + 2 * a[2 + y]] for x in range(2) for y in range(2)
        )
        for a in product((0, 1), repeat=4)
    ]
    u = max(totals)
    return Rate(n, Q(u - min(totals), u), Q(4 * max(d), u))


def examples():
    fixed = json.loads((ROOT / "math/deadline-20ms.plan").read_bytes())["candidates"][0]
    full = [
        v
        for row in json.loads((ROOT / "data/reference.json").read_bytes())["diagonal"]
        for v in row
    ]
    n = 36_100_000
    for name, rows in (
        ("first_slot", [average(fixed, 1)]),
        ("first_20ms", [average(fixed, 5000)]),
        ("active_deadline", [average(fixed, n)]),
        ("one_steep_then_fixed", [average(full, 1), average(fixed, n - 1)]),
        ("one_steep_block_then_fixed", [average(full, 5000), average(fixed, n - 5000)]),
        (
            "one_steep_second_then_fixed",
            [average(full, 250000), average(fixed, n - 250000)],
        ),
        ("neutral", [Rate(n, Q(0), Q(1))]),
    ):
        yield name, rows, Q(480)


def produce():
    return {key: record(xs, B) for key, xs, B in examples()}


def audit(data):
    need(set(data) == {k for k, _, _ in examples()}, "case list")
    for key, xs, B in examples():
        check_entry(data[key], xs, B)
    need(
        average(
            json.loads((ROOT / "math/deadline-20ms.plan").read_bytes())["candidates"][
                0
            ],
            1,
        ).c
        == Q(530377972, 10**10),
        "fixed slope",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", type=Path)
    p.add_argument("--check", type=Path, default=ROOT / "results/prefix-cost.json")
    a = p.parse_args()
    if a.write:
        data = produce()
        audit(data)
        with a.write.open("x") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
    else:
        data = json.loads(a.check.read_bytes())
        audit(data)
        need(data == produce(), "noncanonical optimizer receipt")
    for name, row in data.items():
        saved = Q(row["old_nats"]) - Q(row["optimal_ticks"][1], TICK)
        print(f"{name:30s} guaranteed debit saving {saved * TICK // 1} ticks")
    print(
        "Theoretical envelope only. The original verifier keeps its full peak-slope gate."
    )


if __name__ == "__main__":
    main()
