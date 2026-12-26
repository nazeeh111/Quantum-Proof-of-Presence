"""Pure verification of the fixed ETH request calendar. All clocks are in ns."""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import ceiling, digest, require, wire
from scripts import eth_policy as p

MODES = ("warm", "ready", "cold", "disk")
SECOND = 10**9
HISTORY_PACKET = 50_000
TICK = SECOND // p.CFG["source_rate_hz"]
N = len(p.CFG["blocks"])
SCHEDULE = N * len(MODES)
STAGES = (
    "dispatch",
    "history_gate",
    "history_read",
    "history_work",
    "plan_and_register",
    "test_gate",
    "test_read",
    "score_and_write",
    "check",
    "publish",
    "return",
)


def order(i):
    j, k = divmod(i, N)
    require(type(i) is int and 0 <= i < SCHEDULE, "ordinal")
    t = (j + k) % len(p.ARMS)
    return {
        "index": i,
        "mode": MODES[j],
        "block": p.CFG["blocks"][k],
        "order": list(p.ARMS[t:] + p.ARMS[:t]),
    }


def ns(n):
    require(type(n) is int and n >= 0, "clock field")
    return n


def elapsed(a, b):
    require(ns(a) <= ns(b), "reversed event")
    return b - a


def bounds(mono, utc):
    high = max(ns(mono), ns(utc))
    pad = 1_000_000 + ceiling(high, 10_000)
    return [max(0, min(mono, utc) - pad), high + pad]


def floor(mode, count):
    require(mode in MODES and 0 < count <= p.CFG["evaluation"], "test extent")
    if mode == "disk":
        return 0
    return (p.CFG["history"] if mode == "cold" else 0) * TICK + count * TICK


def stage(rows, start, mode, total, calibration):
    seen = wait = reading = 0
    after = start
    limit = HISTORY_PACKET if calibration else p.PACKET
    require(len(rows) == ceiling(total, limit), "packet count")
    for amount, requested, opened, end in rows:
        require(
            type(amount) is int and amount == min(total - seen, limit), "receipt size"
        )
        seen += amount
        target = (
            (seen * TICK if mode == "cold" else 0) if calibration else floor(mode, seen)
        )
        elapsed(after, requested)
        require(opened >= target, "premature application read")
        wait += elapsed(requested, opened)
        reading += elapsed(opened, end)
        after = end
    return after, wait, reading


def cost(row, mode, arm, expected):
    require(
        set(row)
        == {
            "start",
            "utc",
            "loaded",
            "history",
            "history_end",
            "registered",
            "test",
            "decision",
            "checked",
            "published",
            "receipt",
            "wall",
            "certificate_sha256",
            "plan_sha256",
        },
        "clock fields",
    )
    require(
        row["certificate_sha256"] == expected["certificate_sha256"]
        and row["plan_sha256"] == expected["plan_sha256"],
        "released receipt",
    )
    h = p.CFG["history"] if mode in ("ready", "cold") and arm != "reference" else 0
    last, hw, hr = stage(row["history"], row["loaded"], mode, h, True)
    elapsed(last, row["history_end"])
    last, tw, tr = stage(
        row["test"], row["registered"], mode, expected["consumed"], False
    )
    elapsed(last, row["decision"])
    stages = [
        ns(row["loaded"]),
        hw,
        hr,
        elapsed(row["loaded"], row["history_end"]) - hw - hr,
        elapsed(row["history_end"], row["registered"]),
        tw,
        tr,
        elapsed(row["registered"], row["decision"]) - tw - tr,
        elapsed(row["decision"], row["checked"]),
        elapsed(row["checked"], row["published"]),
        elapsed(row["published"], row["receipt"]),
    ]
    require(min(stages) >= 0 and sum(stages) == row["receipt"], "stage partition")
    ns(row["start"])
    ns(row["utc"])
    interval = bounds(row["receipt"], row["wall"])
    return interval, dict(zip(STAGES, stages, strict=True))


def check_group(row, i, decisions, previous=0):
    header = order(i)
    require(
        set(row) == set(header) | {"enrolled", "settled", "arms", "interrupted"}
        and all(wire(row[k]) == wire(v) for k, v in header.items()),
        "group header",
    )
    elapsed(previous, row["enrolled"])
    arms = row["arms"]
    order_keys = row["order"]
    require(
        type(row["interrupted"]) is bool
        and type(arms) is dict
        and set(arms) == set(order_keys[: len(arms)])
        and (row["interrupted"] or len(arms) == len(order_keys)),
        "missing services",
    )
    key = row["block"]
    latest = row["enrolled"]
    last_monotone = 0
    estimates = {}
    for arm in order_keys[: len(arms)]:
        entry = arms[arm]
        expected = decisions[key][arm]
        iv, stages = cost(entry, row["mode"], arm, expected)
        elapsed(last_monotone, entry["start"])
        last_monotone = entry["start"] + entry["receipt"]
        elapsed(latest, entry["utc"])
        latest = entry["utc"] + entry["wall"]
        released = floor(row["mode"], expected["consumed"])
        estimates[arm] = {
            "stages_ns": stages,
            "elapsed_ns": iv,
            "status": expected["status"],
            "release_low_ns": bounds(released, released)[0],
        }
    elapsed(latest, row["settled"])
    return {} if row["interrupted"] else estimates


def series(intervals):
    """Unknown is [0,infinity]. Timeout is [infinity,infinity]."""
    steps = []
    for t in sorted({0} | {t for iv in intervals for t in iv if t is not None}):
        steps.append(
            [
                t,
                *[
                    sum(iv[j] is not None and iv[j] <= t for iv in intervals)
                    for j in (1, 0)
                ],
            ]
        )
    return steps


def endpoint(intervals):
    return [
        max(iv[j] for iv in intervals)
        if all(iv[j] is not None for iv in intervals)
        else None
        for j in (0, 1)
    ]


def panel(groups):
    require(len(groups) == N and (3909 * N + 3999) // 4000 == N, "cohort size and rank")
    paired = {}
    arms = {}
    for arm in p.ARMS:
        valid = [g[arm] for g in groups if g]
        slots = [
            (
                [0, None]
                if not g
                else g[arm]["elapsed_ns"]
                if g[arm]["status"] == "CROSSING"
                else [None, None]
            )
            for g in groups
        ]
        arms[arm] = {
            "crossings": sum(r["status"] == "CROSSING" for r in valid),
            "timeouts": sum(r["status"] == "TIMEOUT" for r in valid),
            "intervals_ns": slots,
            "target_ns": endpoint(slots),
            "steps": series(slots),
            "total_stages_ns": {
                k: sum(r["stages_ns"][k] for r in valid) for k in STAGES
            },
        }
    for arm in p.ARMS:
        if arm == "forecast":
            continue
        values = []
        for g in groups:
            if not g or any(g[k]["status"] != "CROSSING" for k in (arm, "forecast")):
                values.append(None)
                continue
            lo, hi = g[arm]["elapsed_ns"]
            a, b = g["forecast"]["elapsed_ns"]
            values.append([lo - b, hi - a, g[arm]["release_low_ns"] - b])
        lower, other = arms[arm]["target_ns"]
        upper = arms["forecast"]["target_ns"][1]
        paired[arm] = {
            "paired_margin_and_release_ns": values,
            "wins": sum(v is not None and v[0] > 0 for v in values),
            "losses": sum(v is not None and v[1] < 0 for v in values),
            "earlier_than_release": sum(v is not None and v[2] > 0 for v in values),
            "target_margin_ns": lower - upper
            if upper is not None and other is not None
            else None,
        }
    return {
        "enrolled": N,
        "unknown": sum(not g for g in groups),
        "arms": arms,
        "forecast_vs": paired,
    }


def report(data, decisions, pin):
    require(set(data) == {"registration", "setup", "rows"}, "archive format")
    meta = data["registration"]
    require(
        set(meta) == {"manifest", "host", "index_sha256", "preparation"}
        and meta["manifest"] == pin
        and type(meta["host"]) is list
        and len(meta["host"]) == 4
        and all(type(t) is str and len(t) <= 100 for t in meta["host"])
        and len(meta["index_sha256"]) == 64
        and bytes.fromhex(meta["index_sha256"]).hex() == meta["index_sha256"],
        "calendar identity",
    )
    provision = meta["preparation"]
    require(
        set(provision) == {"per_block", "total_ns", "wall_ns"}
        and len(provision["per_block"]) == N,
        "preparation",
    )
    items = [0, 0, 0]
    for line in provision["per_block"]:
        require(len(line) == 3, "preparation details")
        items = [x + ns(y) for x, y in zip(items, line, strict=True)]
    rest = elapsed(sum(items), provision["total_ns"])
    setup = data["setup"]
    require(
        len(setup) >= 1
        and all(
            len(t) == 5
            and type(t[0]) is int
            and 0 <= t[0] < SCHEDULE
            and ns(t[1]) >= 0
            and ns(t[2]) >= 0
            and ns(t[3]) >= 0
            and ns(t[4]) >= 0
            for t in setup
        )
        and [v[0] for v in setup] == sorted(v[0] for v in setup)
        and setup[0][0] == 0,
        "worker startups",
    )
    rows = data["rows"]
    require(len(rows) == SCHEDULE, "incomplete calendar")
    verified = []
    for i, row in enumerate(rows):
        verified.append(
            check_group(row, i, decisions, rows[i - 1]["settled"] if i else 0)
        )
    cold_floors = [
        floor("cold", decisions[name]["reference"]["consumed"])
        for name in p.CFG["blocks"]
    ]
    return {
        "scope": "Empirical local delivery on 20 ETH suffixes. No claim of future, physical or position success.",
        "archive_sha256": digest(wire(data)),
        "provision_ns": bounds(provision["total_ns"], provision["wall_ns"]),
        "input_history_test_overhead_ns": [*items, rest],
        "startup_ns": [bounds(a, b) for _, a, b, _, _ in setup],
        "preflight_ns": [bounds(a, b) for _, _, _, a, b in setup],
        "reference_ungated_history_floor_ns": [
            f - p.CFG["history"] * TICK for f in cold_floors
        ],
        "interrupted": [r["index"] for r in rows if r["interrupted"]],
        "panels": {
            name: panel(verified[j * N : (j + 1) * N]) for j, name in enumerate(MODES)
        },
    }


def output_csv(result, path):
    with path.open("x", encoding="ascii", newline="") as f:
        out = csv.writer(f)
        out.writerow(["mode", "arm", "elapsed_ns", "certain", "possible", "enrolled"])
        for mode, group in result["panels"].items():
            for arm, v in group["arms"].items():
                out.writerows(
                    (mode, arm, *step, group["enrolled"]) for step in v["steps"]
                )
