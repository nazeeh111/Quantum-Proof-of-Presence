"""Prespecified timing rules for three serial, fully streaming services."""

import itertools
from fractions import Fraction as F
from functools import lru_cache

from qpv.core import digest, require, wire
from scripts import family
from scripts import ingest_stats as old
from scripts import paired_stats as tests

N = 1152
SEED = 2026122481
CONTROL = 2026122480
ARMS = ("wait", "overlap", "reference")
METHODS = {"wait": "streamed", "overlap": "streamed", "reference": "stopped"}
GRID = (*range(500, 8001, 125), 9000, 10000, 12000, 15000, 20000, 30000, 60000, 120000)
MS = 1_000_000
LOW = (F(1, 3), F(3, 100 * len(ARMS) * len(GRID)))
HIGH = (F(2), F(3, 200 * len(ARMS) * len(GRID)))
MAJORITY = (F(1, 2), F(1, 800))
TIMELY = (F(1, 3), F(1, 800))
TESTS = 2 * len(ARMS) * len(GRID) + 4


@lru_cache(None)
def orders(seed, block):
    return sorted(
        itertools.permutations(ARMS), key=lambda x: digest(wire([seed, block, x]))
    )


def order(seed, index):
    return list(orders(seed, index // 6)[index % 6])


def ordered(*vals):
    require(
        all(type(t) is int and t >= 0 for t in vals) and list(vals) == sorted(vals),
        "clock order",
    )


def parts(a, v):
    """Reconstruct elapsed cost once. Include final joining even under overlap."""
    m = v["stamps"]
    require(
        set(m)
        == {
            "entry",
            "libraries",
            "build",
            "authentication",
            "prior_start",
            "prior_end",
            "fit",
            "ready",
            "registered",
            "published",
        },
        "stage names",
    )
    auth, build, lib = (m[k] for k in ("authentication", "build", "libraries"))
    for start, end in (auth, build, lib):
        ordered(m["entry"], start, end, m["ready"])
        require(start < end, "empty preparation")
    if a == "wait":
        ordered(max(auth[1], build[1]), m["prior_start"])
    stamps = (
        0,
        m["entry"],
        lib[1],
        m["prior_start"],
        m["prior_end"],
        m["fit"],
        m["ready"],
        m["registered"],
        m["published"],
        v["receipt_ns"],
    )
    ordered(*stamps)
    require(m["prior_start"] < m["prior_end"] < m["fit"], "zero work")
    durations = [y - x for x, y in itertools.pairwise(stamps)]
    latest = m["registered"]
    total = 0
    for x, y in v["reads"]:
        ordered(latest, x, y, m["published"])
        latest = y
        total += y - x
    require(len(v["reads"]) == v["identity"]["frames"] and total > 0, "packet count")
    durations[-2] -= total
    keys = [
        "launch",
        "libraries",
        "wait_before_history",
        "history",
        "fit",
        "wait_after_fit",
        "registration",
        "issue_check",
        "delivery_exit",
    ]
    elapsed = dict(zip(keys, durations, strict=True), reads=total)
    require(
        sum(elapsed.values()) == v["receipt_ns"] and min(elapsed.values()) >= 0,
        "elapsed partition",
    )
    # Overlap with signature verification during the prior processing and fit.
    overlap = max(0, min(auth[1], m["fit"]) - max(auth[0], m["prior_start"]))
    return elapsed, overlap


def check_one(r, seed, i, targets, last=None):
    require(
        wire([r["index"], r["seed"], r["order"]]) == wire([i, seed, order(seed, i)]),
        "allocation",
    )
    require(
        set(r)
        == {
            "index",
            "seed",
            "order",
            "enrolled",
            "session",
            "settled",
            "interrupted",
            "services",
        }
        and type(r["interrupted"]) is bool,
        "group schema",
    )
    if last:
        ordered(last["session"], r["session"])
        ordered(last["settled"], r["enrolled"])
    ordered(r["session"], r["enrolled"], r["settled"])
    active = r["services"]
    require(
        isinstance(active, dict) and set(active) == set(r["order"][: len(active)]),
        "missing service",
    )
    require(r["interrupted"] or len(active) == 3, "incomplete group")
    civil = r["enrolled"]
    mono = 0
    if last and last["session"] == r["session"]:
        mono = max(
            (v["start"] + v["receipt_ns"] for v in last["services"].values()), default=0
        )
    for a in r["order"][: len(active)]:
        v = active[a]
        require(
            set(v)
            == {
                "start",
                "utc",
                "cpu_ns",
                "receipt_ns",
                "utc_elapsed_ns",
                "fallback",
                "identity",
                "reads",
                "stamps",
            }
            and v["fallback"] is False
            and wire(v["identity"]) == wire(targets[METHODS[a]]),
            "workload identity",
        )
        require(
            all(
                type(v[k]) is int and v[k] > 0
                for k in ("receipt_ns", "cpu_ns", "utc_elapsed_ns")
            )
            and v["receipt_ns"] <= old.LIMIT * old.NS,
            "duration",
        )
        ordered(mono, v["start"])
        ordered(civil, v["utc"])
        civil = v["utc"] + v["utc_elapsed_ns"]
        mono = v["start"] + v["receipt_ns"]
        parts(a, v)
    ordered(civil, r["settled"])


def inference(rows, factor):
    """Two exact implementations of each inequality. No independence premise."""
    n = len(rows)
    require(n == N and factor in (1, 7), "fixed calendar")
    spent = F(0)
    count = 0

    def gate(wins, bet, q=tests.Q):
        nonlocal spent, count
        count += 1
        z, a = bet
        spent += a / factor
        cut = family.boundary(n, bet, factor, q)
        yes = tests.reaches(n, wins, (z, a / factor), q)
        require(
            yes == (cut is not None and (wins >= cut if z < 1 else wins <= cut)),
            "independent inversion",
        )
        return yes

    limits = {}
    for arm in ARMS:
        left = right = None
        pairs = [old.timing(x, arm) for x in rows]
        for t in GRID:
            lo = sum(y is not None and y <= t * MS for x, y in pairs)
            hi = sum(x is not None and x <= t * MS for x, y in pairs)
            if gate(lo, LOW) and right is None:
                right = t
            if gate(hi, HIGH):
                left = t
        require(None in (left, right) or left < right, "crossed confidence limits")
        limits[arm] = [left, right]
    comparisons = {}
    for other in ("wait", "reference"):
        leads = []
        for r in rows:
            lo, hi = old.timing(r, "overlap")
            a, b = old.timing(r, other)
            if None not in (a, b, lo, hi):
                leads.append((a - hi, b - lo))
        wins = sum(lo >= 100 * MS for lo, _ in leads)
        l, h = limits[other]
        c = limits["overlap"][1]
        comparisons[other + " minus overlap"] = {
            "strict_lead_ms": l - c if None not in (l, h, c) and l >= c else None,
            "finite_pairs": len(leads),
            "wins": wins,
            "majority": gate(wins, MAJORITY, F(1, 2)),
            "paired_target": gate(wins, TIMELY),
            "paired_median_ns": [
                old.median([pair[j] for pair in leads]) for j in (0, 1)
            ],
        }
    require(count == TESTS and spent == F(1, 20 * factor), "family allocation")
    return {
        "n": n,
        "tests": count,
        "budget": str(spent),
        "limits_ms": limits,
        "comparisons": comparisons,
        "critical": [family.boundary(n, bet, factor) for bet in (LOW, HIGH, TIMELY)]
        + [family.boundary(n, MAJORITY, factor, F(1, 2))],
    }


def report(rows, targets):
    require(
        len(rows) == N and wire(targets["streamed"]) == wire(targets["staged"]),
        "cohort",
    )
    for i, r in enumerate(rows):
        check_one(r, SEED, i, targets, rows[i - 1] if i else None)
    completed = [r for r in rows if not r["interrupted"]]
    arms = {}
    for arm in ARMS:
        obs = [r["services"][arm] for r in completed]
        stages = [parts(arm, v) for v in obs]
        pairs = [old.timing(r, arm) for r in rows]
        stamps = [v["receipt_ns"] for v in obs]
        arms[arm] = {
            "crossings": sum(v["identity"]["status"] == "CROSSING" for v in obs),
            "timeouts": sum(v["identity"]["status"] == "TIMEOUT" for v in obs),
            "target_ns": old.ranks(*zip(*pairs, strict=True)),
            "steps": old.step(pairs),
            "cost_median_ns": old.median(stamps),
            "ordered_medians_ns": [
                old.median(
                    [
                        r["services"][arm]["receipt_ns"]
                        for r in completed
                        if r["order"][k] == arm
                    ]
                )
                for k in range(3)
            ],
            "total_ns": sum(stamps),
            "total_cpu_ns": sum(x["cpu_ns"] for x in obs),
            "stage_totals_ns": {
                k: sum(x[k] for x, _ in stages)
                for k in (stages[0][0] if stages else {})
            },
            "concurrent_prior_ns": sum(y for _, y in stages),
            "concurrent_requests": sum(y > 0 for _, y in stages),
            "signature_ns": sum(
                x["stamps"]["authentication"][1] - x["stamps"]["authentication"][0]
                for x in obs
            ),
            "compiler_ns": sum(
                x["stamps"]["build"][1] - x["stamps"]["build"][0] for x in obs
            ),
            "max_clock_delta_ns": max(
                (abs(v["utc_elapsed_ns"] - v["receipt_ns"]) for v in obs), default=None
            ),
        }
    return {
        "n": N,
        "rank": 1126,
        "retired": [r["index"] for r in rows if r["interrupted"]],
        "arms": arms,
        "registered": inference(rows, 1),
        "seven": inference(rows, 7),
    }
