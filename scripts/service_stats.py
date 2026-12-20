"""Sequential, dependence-robust service comparison on one fixed public replay."""

import hashlib
import json
from fractions import Fraction as F

from scripts import paired_stats as tests

CHANNELS = ("reference", "projected")
NS = 10**9
DEADLINES = (4, 6, 8, 10, 12, 16, 20, 25, 32, 40, 50, 64, 80, 100, 125)
CEILING = 360
FIRST = 352
LAST = 672
STEP = 32
SEED = 2026122022
LOW = (F(1, 5), F(3, 100 * len(DEADLINES)))
HIGH = (F(5, 2), F(15, 1000 * len(DEADLINES)))
GAIN = (F(1, 4), F(5, 1000))
SECTIONS = {"stopped": 32, "timeout": 4, "cold": 8}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def order(case, i):
    """Randomize the first pair of each two-pair block, then reverse."""
    msg = json.dumps([SEED, case, i // 2], separators=(",", ":")).encode("ascii")
    coin = hashlib.sha256(msg).digest()[0] & 1
    return list(CHANNELS[::-1] if coin ^ (i % 2) else CHANNELS)


def arrival(row, channel):
    if row["interrupted"]:
        return 0, None
    v = row["services"][channel]
    if v["status"] == "TIMEOUT":
        return None, None
    require(v["status"] == "CROSSING", "unknown service outcome")
    return tests.bracket(v)


def arrivals(rows):
    return [(arrival(r, "reference"), arrival(r, "projected")) for r in rows]


def conservative(rows):
    return {
        name: [tests.rank_end([arrival(r, name)[j] for r in rows]) for j in (0, 1)]
        for name in CHANNELS
    }


def gate(rows):
    n = len(rows)
    require(FIRST <= n <= LAST and n % STEP == 0, "inspection boundary")
    require(
        all(r["index"] == j and r["case"] == "endpoint" for j, r in enumerate(rows)),
        "not consecutive",
    )
    pairs = arrivals(rows)
    early = []
    late = []
    counts = []
    for s in DEADLINES:
        # lower event requires BOTH deliveries, even at the earliest grid point
        lower = sum(
            y is not None and y <= s * NS and x is not None and x <= CEILING * NS
            for (_, x), (_, y) in pairs
        )
        upper = sum(x is not None and x <= s * NS for (x, _), _ in pairs)
        counts.append([s, lower, upper])
        if tests.reaches(n, lower, LOW):
            early.append(s)
        if tests.reaches(n, upper, HIGH):
            late.append(s)
    wins = sum(
        x is not None
        and x > 0
        and y is not None
        and 5 * y <= 4 * x
        and z is not None
        and z <= CEILING * NS
        for (x, z), (_, y) in pairs
    )
    gain = tests.reaches(n, wins, GAIN, F(1, 2))
    a = min(early, default=None)
    b = max(late, default=None)
    return {
        "n": n,
        "joint_and_possible_counts": counts,
        "candidate_at_most_s": a,
        "reference_above_s": b,
        "wins": wins,
        "majority": gain,
        "qualifies": bool(a and b and 4 * b >= 5 * a and gain),
        "empirical_target_ns": conservative(rows),
        "interrupted": [r["index"] for r in rows if r["interrupted"]],
    }


def completed(rows):
    n = len(rows)
    if n < FIRST or n % STEP:
        return False
    return n == LAST or gate(rows)["qualifies"]


def audit_stop(rows):
    require(FIRST <= len(rows) <= LAST and completed(rows), "unfinished campaign")
    require(
        not any(gate(rows[:j])["qualifies"] for j in range(FIRST, len(rows), STEP)),
        "continued past stop",
    )
    return gate(rows)
