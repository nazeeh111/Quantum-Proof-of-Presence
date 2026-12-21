"""Bounds for any four fixed, ordered CHSH queues under a fair scheduler.

This file has no physical randomness premise on the shots. The sole law
in the calculation is a hypothetical stream of uniform setting choices.
See docs/grouped-design.md for the two distinct probability statements.
"""

import argparse
import itertools
import json
import math
import sys
import tempfile
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, require, wire
from scripts import grouped as g

D = 10**27  # binomial mass lower bounds
Q = 10**9  # reported probability scale
TARGET = 977_250_000
DATES = range(g.STEP, g.HORIZON + 1, g.STEP)
PATH = ROOT / "results/grouped.json"
ZERO = (0, 0)
S = 1000


def ceiling(a, b):
    return -((-a) // b)


def prefix(queues):
    require(len(queues) == 4 and all(len(z) == g.LENGTH for z in queues), "queues")
    return [
        list(
            itertools.accumulate(
                (int((x in (1, 2)) == (r == 3)) for x in arr), initial=0
            )
        )
        for r, arr in enumerate(queues)
    ]


def interval(t):
    b = math.isqrt(96 * t)
    return max(0, ceiling(t - b, 4)), min(t, (t + b) // 4)


def score(t, wins):
    return g.WIN * wins + g.LOSS * (t - wins)


def needed(t, gate):
    return ceiling(gate - t * g.LOSS, g.WIN - g.LOSS)


@lru_cache(None)
def outside(t):
    """Bernstein plus union over both tails of each queue. Upward ppb."""
    require(t in DATES, "look")
    upper = math.isqrt(6 * t) + 1
    # Use rounded UP deviation only in the denominator.
    x = F(3) / (F(3, 16) + F(upper, 3 * t))
    subtotal = term = F(1)
    for j in range(1, 60):
        term = term * x / j
        subtotal += term
    return math.ceil(8 * Q / subtotal)


def supports(curves, t):
    """Sharpest integer slope in 0..S, verified by its own support value."""
    a, b = interval(t)
    require(b <= g.LENGTH, "available prefix")
    data = [row[a : b + 1] for row in curves]

    def extremum(sign):
        @lru_cache(None)
        def f(q):
            adjusted = [sign * q * i for i in range(b - a + 1)]
            return sign * q * (t - 4 * a) + sum(
                max(sign * S * u - v for u, v in zip(row, adjusted, strict=True))
                for row in data
            )

        l, h = 0, S
        while l < h:
            m = (l + h) // 2
            if f(m) <= f(m + 1):
                h = m
            else:
                l = m + 1
        return sign * (f(l) // S), l

    low, ql = extremum(-1)
    high, qh = extremum(1)
    require(0 <= low <= high <= t, "score support")
    return [low, high], [ql, qh]


def segment_high(curves, a, b):
    """Upper increment from an ordered pair of allowed prefixes.

    Any fixed slope suffices. Scan admissible start indices once per list.
    """
    l, h = interval(a)
    L, H = interval(b)
    require(0 <= a <= b and H <= g.LENGTH, "segment")
    best = b - a
    for q in (780, 800, 820):
        z = q * (b - a)
        for row in curves:
            i = l
            part = None
            floor = None
            for j in range(L, H + 1):
                while i <= min(h, j):
                    v = S * row[i] - q * i
                    floor = v if floor is None else min(v, floor)
                    i += 1
                if floor is not None:
                    x = S * row[j] - q * j - floor
                    part = x if part is None else max(x, part)
            require(part is not None, "feasible end")
            z += part
        best = min(best, z // S)
    return score(b - a, best)


@lru_cache(None)
def centers(n):
    """Downward centers of Bin(k,1/2) for all k<=n."""
    x = [D]
    for k in range(1, n + 1):
        x.append(x[-1] * k // (2 * ((k + 1) // 2)))
    return x


@lru_cache(512)
def weights(n, a, b):
    """Binomial mass lower bounds only. Error per entry <= (n+1)/D."""
    require(0 <= a <= b <= n <= g.HORIZON, "count support")
    i = n // 2
    part = [centers(g.HORIZON)[n]]
    for j in range(i, min(a, n - b), -1):
        part.append(part[-1] * j // (n - j + 1))
    return tuple(part[i - min(j, n - j)] for j in range(a, b + 1))


def pair_counts(s, a, b, f, h):
    left = max(a, s - b)
    right = min(b, s - a)
    w = weights(s, left, right)
    out = defaultdict(int)
    for i, p in enumerate(w, left):
        out[f[i] + h[s - i]] += p
    return out


def terminal(curves, t, marks, bounds=None):
    """Mass at ONE look with four in-range counts and enough wins.

    Split the multinomial at the first two settings and convolve two
    small conditional distributions on numbers of wins. No independence
    across looks is used when converting these to first-hit bounds.
    """
    a, b = interval(t) if bounds is None else bounds
    l = max(2 * a, t - 2 * b)
    h = min(2 * b, t - 2 * a)
    require(0 <= a <= b <= len(curves[0]) - 1 and l <= h, "nonempty interval")
    reached = [0 for _ in marks]
    for s, p in enumerate(weights(t, l, h), l):
        v = pair_counts(s, a, b, curves[0], curves[1])
        w = pair_counts(t - s, a, b, curves[2], curves[3])
        # Accumulate exactly, including all ties with the required count.
        for x, q in v.items():
            for y, z in w.items():
                mass = p * q * z
                for k, gate in enumerate(marks):
                    if x + y >= gate:
                        reached[k] += mass
    terms = (h - l + 1) * (b - a + 1) ** 2
    budget = terms * 3 * (t + 1) * D * D
    return [[x * Q // D**3, min(Q, ceiling((x + budget) * Q, D**3))] for x in reached]


def at_look(curves, t):
    support, prices = supports(curves, t)
    lo, hi = support
    marks = [needed(t, gate) for gate in g.GATES.values()]
    unresolved = [m for m in marks if lo < m <= hi]
    refined = iter(terminal(curves, t, unresolved)) if unresolved else iter(())
    masses = []
    for m in marks:
        if hi < m:
            masses.append([0, 0])
        elif lo >= m:
            masses.append([Q - outside(t), Q])
        else:
            masses.append(next(refined))
    return {"t": t, "wins": support, "prices": prices, "mass": masses}


def delay(curves, points):
    """Deterministic lead on the simultaneous count event.

    For a possible first low hit at u, the score at u-STEP is strictly
    below the low threshold. Test every later look, including u, using
    the intervening segment. A later score can decrease.
    """
    low, high = g.GATES.values()
    spread = high - low
    feasible = lambda v, a: score(v["t"], v["wins"][0]) >= a
    possible = lambda v, a: score(v["t"], v["wins"][1]) >= a
    top = next((v["t"] for v in points if feasible(v, high)), None)
    times = []
    for i, u in enumerate(points):
        if possible(u, low):
            delays = []
            for v in points[i:]:
                if not possible(v, high):
                    continue
                ceiling_tick = segment_high(curves, u["t"] - g.STEP, v["t"])
                delays.append([v["t"], ceiling_tick])
                if ceiling_tick > spread:
                    break
            e = next((t for t, x in delays if x > spread), None)
            times.append([u["t"], e, delays])
        if feasible(u, low):
            break
    if top is None:
        return {"paired_lead_slots": None, "candidates": times}
    leads = [v[1] - v[0] for v in times if v[1] is not None]
    require(leads, "inconsistent necessary condition")
    return {
        "paired_lead_slots": [min(leads), top - min(v[0] for v in times)],
        "candidates": times,
    }


def analyse(points, proof):
    require([v["t"] for v in points] == list(DATES), "out-of-order")
    results = {}
    for k, (name, gate) in enumerate(g.GATES.items()):
        certain = 0
        possible = 0
        cdf = []
        band = []
        for row in points:
            t = row["t"]
            m = needed(t, gate)
            a, b = row["wins"]
            l, h = row["mass"][k]
            require(0 <= l <= h <= Q and 0 <= a <= b <= t, "bound")
            require(
                len(row["prices"]) == 2 and all(0 <= s <= S for s in row["prices"]),
                "slope witness",
            )
            if b < m:
                require(h == 0, "impossible look")
            if a >= m:
                require(l >= Q - outside(t), "guaranteed look")
            certain = max(certain, l)
            possible = min(Q, possible + h + outside(t))
            require(certain <= possible, "CDF enclosure")
            cdf.append([certain, possible])
            band.append([t, b >= m, a >= m])
        quantile = [
            next((t for t, p in zip(DATES, cdf, strict=True) if p[j] >= TARGET), None)
            for j in (1, 0)
        ]
        hit = [next((v[0] for v in band if v[j]), None) for j in (1, 2)]
        results[name] = {
            "quantile_slots": quantile,
            "count_event_slots": hit,
            "endpoint_mass_ppb": [
                points[-1]["mass"][k][0],
                min(Q, points[-1]["mass"][k][1] + outside(g.HORIZON)),
            ],
            "first_ppb": cdf,
        }
    t = results[g.RANGE]["quantile_slots"]
    r = results[g.FIXED]["quantile_slots"]
    gap = None if None in t + r else [max(0, r[0] - t[1]), r[1] - t[0]]
    return {"arms": results, "quantile_difference_slots": gap, "lead": proof}


def derive(data):
    report = {
        "input": g.inventory(data),
        "gates": g.gates(),
        "scope": "Ordered setting strata. Synthetic scheduling only. Two-party recorded outputs.",
        "failure_ppb": sum(outside(t) for t in DATES),
        "batches": [],
    }
    require(report["failure_ppb"] < Q - TARGET, "law target")
    with tempfile.TemporaryDirectory(
        prefix="grouped-", dir=ROOT / "build", ignore_cleanup_errors=True
    ) as d:
        for i in range(g.BATCHES):
            print("Processing disjoint group", i, flush=True)
            arrays = prefix(g.batch(data, i))
            points = [at_look(arrays, t) for t in DATES]
            proof = delay(arrays, points)
            result = analyse(points, proof)
            examples = g.example(data, i, Path(d) / str(i))
            report["batches"].append(
                {"points": points, "result": result, "examples": examples}
            )
            print(
                "Quantiles",
                [v["quantile_slots"] for v in result["arms"].values()],
                "paired",
                proof["paired_lead_slots"],
                "example",
                [v["consumed"] for v in examples.values()],
                flush=True,
            )
    return report


def audit(data):
    require(
        data["failure_ppb"] == sum(outside(t) for t in DATES)
        and data["gates"] == g.gates()
        and len(data["batches"]) == g.BATCHES,
        "frozen bounds",
    )
    info = data["input"]
    require(
        info["repository"] == g.REPO
        and info["public_table"] == g.headings()
        and info["revision"] == g.REVISION
        and info["total"] == g.ROWS * 4,
        "source",
    )
    wins = 0
    same = True
    for i, (r, (name, blob, pub)) in enumerate(
        zip(info["files"], g.FILES, strict=True)
    ):
        require(
            (r["file"], r["blob"], r["reported"]) == (name, blob, pub),
            "record identity",
        )
        require(
            len(r["held_out"]) == g.BATCHES
            and sum(r["development"]) == g.WARMUP
            and all(sum(v) == g.LENGTH for v in r["held_out"]),
            "chronological groups",
        )
        require(
            r["counts"]
            == [sum(v) for v in zip(r["development"], *r["held_out"], strict=True)]
            and r["difference"]
            == [a - b for a, b in zip(r["counts"], pub, strict=True)],
            "cell totals",
        )
        same &= r["counts"] == pub
        wins += sum(c for j, c in enumerate(r["counts"]) if (j in (1, 2)) == (i == 3))
    require(same == info["matches"] and wins == info["wins"], "total")
    for row in data["batches"]:
        proof = row["result"]["lead"]
        require(wire(row["result"]) == wire(analyse(row["points"], proof)), "crossing")
        good = row["result"]["arms"]
        fast, slow = (good[z]["count_event_slots"] for z in (g.RANGE, g.FIXED))
        paired = proof["paired_lead_slots"]
        if slow[1] is not None:
            require(
                None not in fast + slow
                and paired is not None
                and 0 <= paired[0] <= paired[1] == slow[1] - fast[0],
                "lead",
            )
            gap = g.GATES[g.FIXED] - g.GATES[g.RANGE]
            curves = row["points"]
            expected = [
                x["t"]
                for x in curves
                if x["t"] <= fast[1] and score(x["t"], x["wins"][1]) >= g.GATES[g.RANGE]
            ]
            require(expected == [c[0] for c in proof["candidates"]], "low hit support")
            diffs = []
            for t, v, marks in proof["candidates"]:
                prior = [
                    p["t"]
                    for p in curves
                    if t <= p["t"] <= (g.HORIZON if v is None else v)
                    and score(p["t"], p["wins"][1]) >= g.GATES[g.FIXED]
                ]
                require(
                    [p for p, _ in marks] == prior
                    and next((p for p, h in marks if h > gap), None) == v,
                    "high hit support",
                )
                if v is not None:
                    diffs.append(v - t)
            require(min(diffs) == paired[0], "earliest feasible lead")
        else:
            require(paired is None, "possible slower timeout")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument(
        "--control", action="store_true", help="synthetic engineering fixture only"
    )
    cli.add_argument(
        "--write", type=Path, help="save under a fresh name for comparison"
    )
    cli.add_argument(
        "--example", type=Path, help="fresh directory for all three decisions"
    )
    cli.add_argument("--batch", type=int, choices=range(4), default=0)
    args = cli.parse_args()
    if args.control and args.source or args.fetch and not args.source:
        cli.error("select exactly one input mode, fetching only with --source")
    if not args.control and not args.source:
        if args.write or args.example:
            cli.error("use an input for regeneration")
        body = json.loads(PATH.read_bytes())
        audit(body)
        print(
            "Verified derived summary from the saved count bounds. Raw measurements were not read."
        )
    else:
        (ROOT / "build").mkdir(exist_ok=True)
        data = g.controls() if args.control else g.load(args.source, args.fetch)
        if args.example:
            if args.write:
                cli.error("use --write separately")
            if not args.control:
                require(
                    wire(g.inventory(data))
                    == wire(json.loads(PATH.read_bytes())["input"]),
                    "different files",
                )
            observed = g.example(data, args.batch, args.example)
            if not args.control:
                require(
                    wire(observed)
                    == wire(
                        json.loads(PATH.read_bytes())["batches"][args.batch]["examples"]
                    ),
                    "different example",
                )
            for name, r in observed.items():
                print(name, r["status"], r["consumed"], r["plan_sha256"])
            return
        body = derive(data)
        audit(body)
        print("SHA-256", digest(wire(body)))
        if args.write:
            if args.control and args.write.resolve() == PATH.resolve():
                cli.error("cannot use the control as the result")
            with args.write.open("xb") as f:
                f.write(wire(body))
        elif not args.control:
            require(wire(body) == PATH.read_bytes(), "raw record or analysis changed")
    print(
        "Total CHSH wins",
        body["input"]["wins"],
        "Notebook cells match",
        body["input"]["matches"],
    )
    print("Common scheduler failure upper bound (ppb)", body["failure_ppb"])
    for j, x in enumerate(body["batches"]):
        r = x["result"]
        print(
            j,
            "97.725th percentiles, slots",
            [r["arms"][a]["quantile_slots"] for a in (g.RANGE, g.FIXED)],
            "paired bounds",
            r["lead"]["paired_lead_slots"],
        )


if __name__ == "__main__":
    main()
