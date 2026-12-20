"""Delft spin experiments. Two-party CHSH diagnostics only. No position certificates."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from datetime import datetime
from decimal import Decimal, localcontext
from fractions import Fraction as F
from math import isqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGESTS = (
    "c28eb0f075759aef620a0b2e00a70fd675ce712bc8214d11c103f5a3d29492c0",
    "876967e1cbe402b775d25392b773386325499b2343b18bf401d1825f2008a176",
)
PARTS = (
    ("bell_open_data.txt",),
    ("bell_open_data_2_old_detector.txt", "bell_open_data_2_new_detector.txt"),
)
# start times on channels 0,1 and ordinary window width, all picoseconds
GATES = (
    (5426350, 5425700, 52450),
    (5426000, 5425100, 50000),
    (5425300, 5425100, 50000),
)
Q = F(3909, 4000)
ALPHA = F(1, 2**64)
GRID = 10**15
LO = isqrt(2 * GRID**2)
IDEAL = (F(2 * GRID + LO, 4 * GRID), F(2 * GRID + LO + 1, 4 * GRID))
LIMIT = F(3, 4)


def ensure(ok, why):
    if not ok:
        raise ValueError(why)


def display(x, places=12):
    with localcontext() as ctx:
        ctx.prec = 50
        return format(Decimal(x.numerator) / Decimal(x.denominator), f".{places}f")


def beats(n, wins):
    """Exact sign in Q(sqrt(2)). Compare (2+sqrt2)^W (2-sqrt2)^L to 3^W 2^64."""
    ensure(0 <= wins <= n, "results")
    a, b = 1, 0
    for j in range(n):
        sign = 1 if j < wins else -1
        a, b = 2 * a + 2 * sign * b, 2 * b + sign * a
    a -= (3**wins) << 64
    if b >= 0:
        return a >= 0 or 2 * b * b >= a * a
    return a >= 0 and a * a >= 2 * b * b


def bits(n, w):
    with localcontext() as ctx:
        ctx.prec = 55
        root = Decimal(2).sqrt()
        return (w * ((2 + root) / 3).ln() + (n - w) * (2 - root).ln()) / Decimal(2).ln()


def tail(n, start, p):
    """Exact upper binomial tail for rational p."""
    a, d = p.numerator, p.denominator
    ensure(0 < a < d and 0 <= start <= n + 1, "binomial")
    mass = a**n
    tot = 0
    for k in range(n, start - 1, -1):
        tot += mass
        mass = mass * k * (d - a) // ((n - k + 1) * a)
    return F(tot, d**n)


def np_cut(n, alpha=ALPHA):
    """Accept above k, and at k with randomized probability rho under the size cap."""
    ensure(n >= 0 and 0 < alpha < 1, "test size")
    used = 0
    mass = 3**n
    capacity = (4**n) * alpha
    for k in range(n, -1, -1):
        if used + mass >= capacity:
            return k, (capacity - used) / mass
        used += mass
        mass = mass * k // (3 * (n - k + 1))
    raise ValueError("no cutoff")


def optimal_power(n, p):
    """Exact simple-alternative power bound via the randomized likelihood cutoff."""
    k, rho = np_cut(n)
    a, d = p.numerator, p.denominator
    term = a**n
    tot = 0
    for i in range(n, k, -1):
        tot += term
        term = term * i * (d - a) // ((n - i + 1) * a)
    return F(tot * rho.denominator + term * rho.numerator, d**n * rho.denominator)


def power_row(n):
    k, rho = np_cut(n)
    low, high = (optimal_power(n, p) for p in IDEAL)
    return {
        "n": n,
        "boundary_wins": k,
        "boundary_fraction_rounded": display(rho, 20),
        "power_floor_1e21": low.numerator * 10**21 // low.denominator,
        "power_ceiling_1e21": -(-high.numerator * 10**21 // high.denominator),
        "all_wins_bits_rounded": format(bits(n, n), ".8f"),
    }


def minimum():
    lo, hi = 0, 4096
    while lo + 1 < hi:
        n = (lo + hi) // 2
        if optimal_power(n, IDEAL[0]) >= Q:
            hi = n
        else:
            lo = n
    ensure(
        optimal_power(lo, IDEAL[1]) < Q <= optimal_power(hi, IDEAL[0]),
        "uncertain integer boundary",
    )
    return hi


def herald(part, t, u, s, v, exc_a, exc_b, bad_a, bad_b):
    """No setting or spin output participates in this decision."""
    ensure(part in (0, 1, 2) and u in (0, 1) and v in (0, 1), "detector")
    gate = GATES[part]
    if not 0 <= t - gate[u] < gate[2]:
        return "first"
    if u == v and part == 0:
        return "same"
    second = (4000, 2500)[v] if u == v else gate[2]
    if not 0 <= s - gate[v] - 250000 < second:
        return "second"
    if any(x != 0 and x <= 250 for x in (bad_a, bad_b)):
        return "invalid"
    if exc_a or exc_b:
        return "excitation"
    return "plus" if u == v else "minus"


def output(t):
    return int(10620 < t <= 14320)


def read_archive(path, experiment):
    packed = path.read_bytes()
    ensure(
        hashlib.sha256(packed).hexdigest() == DIGESTS[experiment], "Delft ZIP digest"
    )
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        for j, name in enumerate(PARTS[experiment]):
            ensure(
                z.namelist().count(name) == 1 and z.getinfo(name).file_size <= 500000,
                "source member",
            )
            with z.open(name) as f:
                for line, cells in enumerate(
                    csv.reader(io.TextIOWrapper(f, encoding="ascii")), 1
                ):
                    ensure(len(cells) == 17, "columns")
                    stamp = datetime.fromisoformat(cells[0])
                    fields = list(map(int, cells[1:]))
                    label = herald(experiment + j, *fields[2:6], *fields[12:16])
                    a, b = fields[6:8]
                    yield (
                        j,
                        line,
                        stamp,
                        label,
                        a,
                        b,
                        output(fields[10]),
                        output(fields[11]),
                    )


def bell_summary(cells):
    result = {}
    wins = n = 0
    weighted = F(0)
    for sign, table in cells.items():
        score = F(0)
        m = 0
        for xy, row in enumerate(table):
            total = sum(row)
            ensure(
                total and len(row) == 4 and all(type(v) is int and v >= 0 for v in row),
                "setting table",
            )
            same = row[0] + row[3]
            expect_unequal = xy == (2 if sign == "plus" else 3)
            wins += total - same if expect_unequal else same
            score += F((1 - 2 * expect_unequal) * (2 * same - total), total)
            m += total
        result[sign] = {"n": m, "S": display(score)}
        n += m
        weighted += m * score
    bias = F(108, 10_000_000)
    return {
        "by_state": result,
        "n": n,
        "wins": wins,
        "S": display(weighted / n),
        "fixed_n_tail_uniform": display(tail(n, wins, LIMIT)),
        "fixed_n_tail_example_bias": display(
            tail(n, wins, LIMIT + 3 * bias * (1 + bias))
        ),
        "terminal_bits_rounded": format(bits(n, wins), ".8f"),
        "crossing_possible_even_all_wins": beats(n, n),
    }


def micros(delta):
    return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds


def analyze(folder, experiment):
    path = folder / f"delft{experiment + 1}.zip"
    counts = [Counter() for _ in PARTS[experiment]]
    cells = {}
    start = last = None
    backwards = 0
    n = w = peak = 0
    peak_w = 0
    first_hit = None
    checkpoints = []
    for j, line, stamp, sign, a, b, x, y in read_archive(path, experiment):
        if start is None:
            start = stamp
        if last is not None and stamp < last:
            backwards += 1
        last = stamp
        counts[j][sign] += 1
        if sign not in ("plus", "minus"):
            continue
        ensure(a in (0, 1) and b in (0, 1), "invalid selected setting")
        table = cells.setdefault(sign, [[0] * 4 for _ in range(4)])
        table[2 * a + b][2 * (1 - x) + 1 - y] += 1
        win = (x ^ y) == (a & (b ^ (sign == "plus")))
        w += int(win)
        n += 1
        if first_hit is None and beats(n, w):
            first_hit = n
        if bits(n, w) > bits(peak, peak_w):
            peak, peak_w = n, w
        if n % 25 == 0:
            checkpoints.append([n, w, j, line, micros(last - start)])
    desc = bell_summary(cells)
    ensure((n, w) == (desc["n"], desc["wins"]), "tally mismatch")
    return {
        "sha256": DIGESTS[experiment],
        "rows": sum(sum(d.values()) for d in counts),
        "first_reason_per_file": [dict(d) for d in counts],
        "file_clock_span_us": micros(last - start),
        "file_clock_reversals": backwards,
        "cells": cells,
        "summary": desc,
        "first_crossing": first_hit,
        "peak_prefix": [peak, peak_w],
        "peak_bits_rounded": format(bits(peak, peak_w), ".8f"),
        "cumulative_25": checkpoints,
    }


def report(folder):
    data = [analyze(folder, j) for j in (0, 1)]
    ns = [r["summary"]["n"] for r in data]
    m = minimum()
    return {
        "scope": "Two distinct Delft event-ready experiments. CHSH diagnostic only. No position test.",
        "series": data,
        "ideal_required": m,
        "power": [power_row(t) for t in [*ns, m - 1, m]],
    }


def check_report(data):
    ensure(len(data["series"]) == 2, "series")
    for x, d in enumerate(data["series"]):
        ensure(
            d["sha256"] == DIGESTS[x]
            and len(d["first_reason_per_file"]) == len(PARTS[x]),
            "experiment",
        )
        combined = sum((Counter(a) for a in d["first_reason_per_file"]), Counter())
        ensure(sum(combined.values()) == d["rows"], "accounting")
        desc = bell_summary(d["cells"])
        n, w = desc["n"], desc["wins"]
        ensure(
            desc == d["summary"] and n == combined["minus"] + combined["plus"],
            "state counts",
        )
        ensure(not beats(n, n) and d["first_crossing"] is None, "unexpected crossing")
        pn, pw = d["peak_prefix"]
        ensure(
            0 <= pw <= pn <= n
            and d["peak_bits_rounded"] == format(bits(pn, pw), ".8f"),
            "reported peak",
        )
        last = k = 0
        for count, hits, period, line, _ in d["cumulative_25"]:
            ensure(
                count == last + 25
                and k <= hits <= k + 25
                and period in range(len(PARTS[x]))
                and line > 0,
                "checkpoint",
            )
            last, k = count, hits
        ensure(0 <= w - k <= n - last < 25, "success totals")
    m = data["ideal_required"]
    ensure(
        1 <= m <= 4096
        and optimal_power(m - 1, IDEAL[1]) < Q <= optimal_power(m, IDEAL[0]),
        "power threshold",
    )
    sizes = [d["summary"]["n"] for d in data["series"]]
    ensure(data["power"] == [power_row(t) for t in [*sizes, m - 1, m]], "power audit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--design-only", action="store_true")
    parser.add_argument("--save", type=Path)
    a = parser.parse_args()
    if a.design_only:
        ensure(
            a.source is not None and a.save is None, "specify development inputs only"
        )
        print(json.dumps(analyze(a.source, 0), indent=2))
        print("minimum", minimum())
        return
    path = ROOT / "results/delft.json"
    if a.source:
        data = report(a.source)
        check_report(data)
        if a.save:
            with a.save.open("x") as f:
                json.dump(data, f, indent=2, sort_keys=True)
                f.write("\n")
        else:
            ensure(data == json.loads(path.read_bytes()), "source differs")
    else:
        ensure(a.save is None, "raw inputs required for new report")
        data = json.loads(path.read_bytes())
        check_report(data)
    print(
        "CHSH controls",
        [(r["summary"]["wins"], r["summary"]["n"]) for r in data["series"]],
        "ideal minimum",
        data["ideal_required"],
        "raw checked" if a.source else "summary audit only",
    )


if __name__ == "__main__":
    main()
