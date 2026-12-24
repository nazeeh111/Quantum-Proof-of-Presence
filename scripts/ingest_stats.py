"""Prespecified contrasts for request-to-exit delivery directly from the signed files."""

import itertools
from fractions import Fraction as F
from functools import lru_cache

from qpv.core import digest, require, wire
from scripts import paired_stats as ps

ARMS = ("streamed", "staged", "stopped", "endpoint")
PAIRS = (
    ("streamed", "staged"),
    ("streamed", "stopped"),
    ("streamed", "endpoint"),
    ("stopped", "endpoint"),
)
N = 512
SEED = 2026122402
CONTROL = 2026122403
GRID = (
    2,
    3,
    4,
    5,
    6,
    8,
    10,
    12,
    15,
    18,
    22,
    26,
    32,
    40,
    50,
    64,
    80,
    100,
    125,
    160,
    200,
    250,
    320,
    640,
)
LOW = F(1, 11), F(3, 100 * len(GRID) * len(ARMS))
HIGH = F(3), F(15, 1000 * len(GRID) * len(ARMS))
WIN = F(1, 2), F(5, 1000 * len(PAIRS))
NS = 10**9
LIMIT = 1500
PROTECTED = len(GRID) * len(ARMS) * (LOW[1] + HIGH[1]) + len(PAIRS) * WIN[1]


def order(seed, index):
    return sorted(ARMS, key=lambda a: digest(wire([seed, index, a])))


def integer(x):
    return type(x) is int and x >= 0


def timing(r, name):
    if r.get("interrupted"):
        return 0, None
    v = r["services"][name]
    return ps.bracket(v) if v["identity"]["status"] == "CROSSING" else (None, None)


def parts(v):
    marks = v["stamps"]
    begin = marks["entry"]
    starts = []
    for field in ("libraries", "authentication", "build"):
        l, h = marks[field]
        require(
            integer(l) and integer(h) and begin <= l <= h <= marks["ready"],
            "startup interval",
        )
        starts.append((l, h))
    checkpoints = [
        0,
        begin,
        marks["ready"],
        marks["available"],
        marks["fit"],
        marks["registered"],
        marks["published"],
        v["receipt_ns"],
    ]
    require(
        all(integer(t) for t in checkpoints) and checkpoints == sorted(checkpoints),
        "timeline",
    )
    previous = marks["registered"]
    reading = 0
    for l, h in v["reads"]:
        require(
            integer(l) and integer(h) and previous <= l <= h <= marks["published"],
            "source order",
        )
        previous = h
        reading += h - l
    require(len(v["reads"]) == v["identity"]["frames"], "unreconciled frame")
    launch, prep, loading, fit, reg, active, transport = [
        y - x for x, y in itertools.pairwise(checkpoints)
    ]
    # Integral of simultaneous setup occupancy in excess of one.
    finish = covered = 0
    for l, h in sorted(starts):
        covered += max(0, h - max(finish, l))
        finish = max(h, finish)
    duplicate = sum(h - l for l, h in starts) - covered
    split = {
        "process_start": launch,
        "startup": prep,
        "source": loading,
        "fit": fit,
        "registration": reg,
        "on_request_reads": reading,
        "production_and_checking": active - reading,
        "delivery_exit": transport,
    }
    require(
        covered <= prep
        and duplicate >= 0
        and min(split.values()) >= 0
        and sum(split.values()) == v["receipt_ns"],
        "cost accounting",
    )
    return split, duplicate


def check(rows, seed, target, final, *, appended=False):
    """Check everything on resume, closure and audit. Keep the last
    resolved clock if only the newly appended record needs checking.
    """
    limit = N if seed == SEED else 1
    require(
        seed in (SEED, CONTROL)
        and len(rows) <= limit
        and (not final or len(rows) == limit),
        "enrollment count",
    )
    first = 0
    if appended and not final:
        require(bool(rows), "missing enrollment")
        first = max(0, len(rows) - 2)
        while first and "interrupted" in rows[first]:
            first -= 1
    prev = clock = 0
    for i in range(first, len(rows)):
        r = rows[i]
        require(
            type(r["index"]) is int
            and i == r["index"]
            and r["seed"] == seed
            and r["order"] == order(seed, i),
            "schedule",
        )
        require(
            integer(r["enrolled"])
            and prev <= r["enrolled"] <= r["settled"]
            and integer(r["settled"]),
            "group calendar",
        )
        prev = r["settled"]
        if "interrupted" in r:
            require(
                set(r)
                == {"index", "seed", "order", "interrupted", "enrolled", "settled"}
                and r["interrupted"] is True,
                "censoring",
            )
            continue
        require(
            set(r)
            == {
                "index",
                "seed",
                "order",
                "enrolled",
                "settled",
                "services",
                "start",
                "utc",
                "session",
            }
            and set(r["services"]) == set(ARMS),
            "service census",
        )
        require(
            integer(r["start"])
            and integer(r["session"])
            and integer(r["utc"])
            and r["session"] <= r["enrolled"] <= r["utc"] <= r["settled"],
            "time origin",
        )
        spawn = arrival = release = 0
        for name in r["order"]:
            v = r["services"][name]
            require(
                set(v)
                == {
                    "identity",
                    "cpu_ns",
                    "receipt_ns",
                    "utc_elapsed_ns",
                    "spawn_ns",
                    "arrival_ns",
                    "release_ns",
                    "reads",
                    "stamps",
                    "fallback",
                },
                "receipt fields",
            )
            require(
                wire(v["identity"]) == wire(target[name]) and v["fallback"] is False,
                "different independent certificate",
            )
            require(
                all(
                    integer(t)
                    for t in (
                        v["cpu_ns"],
                        v["receipt_ns"],
                        v["utc_elapsed_ns"],
                        v["spawn_ns"],
                        v["arrival_ns"],
                        v["release_ns"],
                    )
                )
                and v["cpu_ns"] > 0
                and min(v["receipt_ns"], v["utc_elapsed_ns"]) > 0
                and v["receipt_ns"] <= LIMIT * NS,
                "invalid elapsed",
            )
            require(
                spawn <= v["spawn_ns"] <= v["arrival_ns"]
                and arrival <= v["arrival_ns"] <= v["release_ns"]
                and release <= v["release_ns"] <= v["stamps"]["entry"],
                "dispatch order",
            )
            spawn, arrival, release = v["spawn_ns"], v["arrival_ns"], v["release_ns"]
            require(
                r["utc"] + v["utc_elapsed_ns"] <= r["settled"],
                "delivery outside enrollment",
            )
            require(
                set(v["stamps"])
                == {
                    "entry",
                    "ready",
                    "available",
                    "registered",
                    "fit",
                    "published",
                    "libraries",
                    "authentication",
                    "build",
                },
                "timestamps",
            )
            parts(v)
        first_arm = r["services"][r["order"][0]]
        require(
            spawn <= first_arm["arrival_ns"]
            and arrival <= first_arm["release_ns"]
            and max(a["stamps"]["entry"] for a in r["services"].values())
            < min(a["stamps"]["published"] for a in r["services"].values()),
            "missing barrier or nonoverlapping services",
        )
        if clock and clock[0] == r["session"]:
            require(clock[1] <= r["start"], "overlapping groups")
        elif clock:
            require(clock[0] < r["session"], "session reversal")
        clock = (
            r["session"],
            r["start"] + max(a["receipt_ns"] for a in r["services"].values()),
        )


@lru_cache(None)
def cut(direction, divisor=1):
    z, a = LOW if direction == "low" else HIGH
    l, h = -1, N + 1
    while h - l > 1:
        mid = (l + h) // 2
        if ps.reaches(N, mid, (z, a / divisor)) == (z < 1):
            h = mid
        else:
            l = mid
    return h if z < 1 else l


def ranks(a, b):
    return [ps.rank_end(a), ps.rank_end(b)]


def limits(counts, divisor=1):
    lower = [t for t, l, _ in counts if l >= cut("low", divisor)]
    upper = [t for t, _, u in counts if u <= cut("high", divisor)]
    return [max(upper, default=None), min(lower, default=None)]


def qualification(x, y):
    a = x[1]
    b = y[0]
    qualifies = None not in (a, b, y[1]) and b >= a
    return {
        "strict_lead_s": b - a if qualifies else None,
        "qualifies": qualifies,
    }


def median(items):
    return sorted(items)[(len(items) - 1) // 2] if items else None


def step(pairs):
    changes = {0: [0, 0]}
    for lo, hi in pairs:
        if lo is not None:
            changes.setdefault(lo, [0, 0])[1] += 1
        if hi is not None:
            changes.setdefault(hi, [0, 0])[0] += 1
    l = h = 0
    times = []
    for at, (y, x) in sorted(changes.items()):
        l += y
        h += x
        require(0 <= l <= h <= len(pairs), "step order")
        times.append([at, l, h])
    return times


def report(rows, target):
    require(PROTECTED == F(1, 20), "incorrect budget")
    check(rows, SEED, target, True)
    complete = [r for r in rows if not r.get("interrupted")]
    arms = {}
    for method in ARMS:
        pairs = [timing(r, method) for r in rows]
        counts = [
            [
                t,
                sum(hi is not None and hi <= t * NS for _, hi in pairs),
                sum(lo is not None and lo <= t * NS for lo, _ in pairs),
            ]
            for t in GRID
        ]
        obs = [r["services"][method] for r in complete]
        costs = [parts(v) for v in obs]
        fields = list(costs[0][0]) if costs else []
        arms[method] = {
            "crossing": sum(x["identity"]["status"] == "CROSSING" for x in obs),
            "timeout": sum(x["identity"]["status"] == "TIMEOUT" for x in obs),
            "target_ns": ranks(*zip(*pairs, strict=True)),
            "median_ns": median([x["receipt_ns"] for x in obs]),
            "cpu_median_ns": median([x["cpu_ns"] for x in obs]),
            "cost_totals_ns": {k: sum(p[k] for p, _ in costs) for k in fields},
            "startup_overlap_total_ns": sum(u for _, u in costs),
            "setup_observed_total_ns": {
                k: sum(v["stamps"][k][1] - v["stamps"][k][0] for v in obs)
                for k in ("authentication", "build", "libraries")
            },
            "clock_disagreement_ns": max(
                (abs(x["receipt_ns"] - x["utc_elapsed_ns"]) for x in obs), default=None
            ),
            "grid": counts,
            "steps": step(pairs),
            "limits_s": limits(counts),
            "six_limits_s": limits(counts, 6),
        }
    contrasts = {}
    for a, b in PAIRS:
        wins = 0
        diffs = []
        for r in complete:
            x, y = timing(r, a)
            u, v = timing(r, b)
            if None not in (x, y, u, v):
                wins += u - y >= 100_000_000
                diffs.append([u - y, v - x])
        z, alpha = WIN
        contrasts[b + " minus " + a] = {
            **qualification(arms[a]["limits_s"], arms[b]["limits_s"]),
            "six": qualification(arms[a]["six_limits_s"], arms[b]["six_limits_s"]),
            "wins": wins,
            "paired_lower_ppm": ps.confidence_ppm(N, wins, WIN),
            "paired_majority": ps.reaches(N, wins, WIN, F(1, 2)),
            "paired_majority_six": ps.reaches(N, wins, (z, alpha / 6), F(1, 2)),
            "finite": len(diffs),
            "median_paired_lead_ns": [median([p[j] for p in diffs]) for j in range(2)],
        }
    return {
        "n": N,
        "rank": (3909 * N + 3999) // 4000,
        "retired": [i for i, v in enumerate(rows) if v.get("interrupted")],
        "arms": arms,
        "contrasts": contrasts,
        "gates": [cut("low"), cut("high")],
        "six_gates": [cut("low", 6), cut("high", 6)],
        "scope": "Cold checked delivery on one signed archived path with four simultaneous starts. No acquisition clock, live position or new optical sample.",
    }
