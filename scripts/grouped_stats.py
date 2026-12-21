"""Calendar, consistency and conditional-mixture inference for the grouped benchmark."""

import itertools
from fractions import Fraction as F
from functools import lru_cache

from qpv.core import digest, parse, require, wire
from scripts import grouped as g
from scripts import paired_stats as ps

MS = 10**6
LINK = 27 * MS
CADENCE = 2 * MS
MODES = ("paced", "stored")
N = 2048
COLD = 8
COMMON = ("control", "measurement")
GRID = [10]
while GRID[-1] < 10_000:
    GRID.append((9 * GRID[-1] + 7) // 8)
ALPHA = F(1, 20 * 2 * len(GRID) * len(g.ARMS) * len(MODES))
LOWER = (F(2, 5), ALPHA)
UPPER = (F(9, 5), ALPHA)


def order(series, i):
    return sorted(
        [list(x) for x in itertools.product(MODES, g.ARMS)],
        key=lambda x: digest(wire(["dispatch-v1", series, i, *x])),
    )


def calendar(control):
    label = COMMON[int(not control)]
    return [[label, i, False] for i in range(4 if control else N)] + [
        [label + "-cold", i, True] for i in range(1 if control else COLD)
    ]


def number(x):
    return type(x) is int and 0 <= x <= 10**20


def after(x):
    return x["utc"] + x["utc_elapsed_ns"]


def clockset(r):
    require(
        all(number(r[k]) for k in ("utc", "start", "utc_elapsed_ns", "receipt_ns")),
        "clock fields",
    )
    require(
        r["start"] > 0
        and r["utc"] > 0
        and r["receipt_ns"] > 0
        and r["utc_elapsed_ns"] > 0,
        "nonpositive clock",
    )
    ps.bracket(r)


def check_row(row, series, i):
    j = i % g.BATCHES
    require(
        set(row) == {"index", "series", "batch", "order", "arms"}
        and (row["index"], row["series"], row["batch"]) == (i, series, j)
        and row["order"] == order(series, i),
        "group identity or order",
    )
    require(
        set(row["arms"]) == set(MODES)
        and all(set(r) == set(g.ARMS) for r in row["arms"].values()),
        "all alternatives",
    )
    cold = series.endswith("-cold")
    end = wall = 0
    for mode, a in row["order"]:
        r = row["arms"][mode][a]
        clockset(r)
        require(("cold" in r) == cold and ("load_ns" in r) == cold, "fresh clock")
        if cold:
            outer = r["cold"]
            clockset(outer)
            require(
                number(r["load_ns"])
                and outer["start"] + r["load_ns"] <= r["start"]
                and outer["start"] + outer["receipt_ns"] >= r["start"] + r["receipt_ns"]
                and outer["utc"] <= r["utc"]
                and after(outer) >= after(r),
                "parent lifetime",
            )
        else:
            outer = r
        require(
            outer["start"] >= end and outer["utc"] >= wall, "overlapping alternatives"
        )
        end = outer["start"] + outer["receipt_ns"]
        wall = after(outer)
        m = r["consumed"]
        require(type(m) is int and 0 < m <= g.HORIZON, "consumed")
        require(
            all(
                number(r[k])
                for k in ("cpu_ns", "registration_ns", "stream_ns", "published_ns")
            ),
            "service stages",
        )
        valid = r["reason"] == "threshold"
        gate = g.GATES[g.RANGE if a == g.RANGE else g.FIXED]
        value = r["log_lower_ticks"]
        require(
            type(value) is int
            and m * g.LOSS <= value <= m * g.WIN
            and (value - m * g.LOSS) % (g.WIN - g.LOSS) == 0
            and r["debit_upper_ticks"] == gate - g.CUT,
            "CHSH score or debit",
        )
        require(
            r["status"] == ("CROSSING" if valid else "TIMEOUT")
            and r["reason"] in ("threshold", "scheduled-end", "premature-eof"),
            "status",
        )
        if valid:
            require(
                value >= gate
                and m % g.STEP == 0
                and (a != g.ENDPOINT or m == g.HORIZON),
                "threshold",
            )
        elif r["reason"] == "scheduled-end":
            require(m == g.HORIZON and value < gate, "scheduled timeout")
        else:
            require(
                m < g.HORIZON and (a == g.ENDPOINT or m % g.STEP or value < gate),
                "incomplete source",
            )
        count = m // g.STEP + int(r["reason"] == "premature-eof")
        require(len(r["release"]) == count and 1 <= count <= g.LOOKS, "release count")
        t = reg = r["registration_ns"]
        for k, (request, delivery) in enumerate(r["release"], 1):
            require(
                number(request) and number(delivery) and t <= request <= delivery,
                "chronology",
            )
            if mode == "paced":
                require(delivery >= reg + LINK + k * CADENCE, "future access")
            t = delivery
        require(
            t <= r["stream_ns"] <= r["published_ns"] <= r["receipt_ns"], "early receipt"
        )
        for name in (
            "plan_sha256",
            "trace_sha256",
            "chain_sha256",
            "raw_sha256",
            "certificate_sha256",
        ):
            tag = r[name]
            require(
                type(tag) is str
                and len(tag) == 64
                and all(c in "0123456789abcdef" for c in tag),
                "intermediate commitment",
            )
    for a in g.ARMS:
        x, y = (row["arms"][mode][a] for mode in MODES)
        require(
            all(
                x[k] == y[k]
                for k in (
                    "status",
                    "reason",
                    "consumed",
                    "log_lower_ticks",
                    "debit_upper_ticks",
                    "raw_sha256",
                    "trace_sha256",
                )
            ),
            "clock changed decisions",
        )
    x, y, z = (row["arms"]["paced"][a] for a in g.ARMS)
    if y["status"] == "CROSSING":
        require(
            x["status"] == "CROSSING" and x["consumed"] <= y["consumed"],
            "reversed gates",
        )
    if z["status"] == "CROSSING":
        require(y["status"] == "CROSSING", "missing earlier eligible decision")
    for a, b in itertools.combinations((x, y, z), 2):
        if a["consumed"] == b["consumed"]:
            require(
                a["raw_sha256"] == b["raw_sha256"]
                and a["log_lower_ticks"] == b["log_lower_ticks"],
                "different data at common cut",
            )
    return wall


def status(d, series, i):
    enrollment = parse((d / "enroll").read_bytes())
    require(
        enrollment["index"] == i
        and enrollment["series"] == series
        and number(enrollment["enrolled"]),
        "calendar order",
    )
    a = d / "complete"
    b = d / "retired"
    require(not (d / "fault").exists() and a.exists() != b.exists(), "unresolved group")
    if a.exists():
        row = parse(a.read_bytes())
        close = check_row(row, series, i)
        mode, arm = row["order"][0]
        first = row["arms"][mode][arm]
        require(
            first.get("cold", first)["utc"] >= enrollment["enrolled"], "before marker"
        )
    else:
        row = parse(b.read_bytes())
        require(
            set(row) == {"index", "series", "retired"}
            and row["index"] == i
            and row["series"] == series
            and row["retired"] >= enrollment["enrolled"],
            "retirement",
        )
        close = row["retired"]
    return {"enrollment": enrollment, "row": row}, close


@lru_cache(None)
def limits(n):
    """Minimum certain and maximum possible counts for the two decisions."""

    def cut(bet, inc):
        left, right = -1, n + 1
        # Find the first passing lower count or the first failing upper count.
        while right - left > 1:
            mid = (left + right) // 2
            if ps.reaches(n, mid, bet) == inc:
                right = mid
            else:
                left = mid
        return right

    return cut(LOWER, True), cut(UPPER, False) - 1


def timing(row, mode, a):
    if "retired" in row:
        return 0, None
    record = row["arms"][mode][a]
    if record["status"] != "CROSSING":
        return None, None
    return ps.bracket(record.get("cold", record))


def time_at_rank(samples, k):
    finite = sorted(x for x in samples if x is not None)
    return finite[k - 1] if len(finite) >= k else None


def quantiles(samples):
    n = len(samples)
    rank = (n * 3909 + 3999) // 4000
    return [time_at_rank([r[k] for r in samples], rank) for k in (0, 1)]


def margin(rows, mode, a, fresh):
    n = len(rows)
    present = [v["arms"][mode][a] for v in rows if "retired" not in v]
    samples = [timing(r, mode, a) for r in rows]
    crossings = sum(x["status"] == "CROSSING" for x in present)
    result = {
        "n": n,
        "crossings": crossings,
        "timeouts": len(present) - crossings,
        "missing": n - len(present),
        "empirical_quantile_ns": quantiles(samples),
    }

    # Central service costs, including all complete timeouts.
    def median(xs):
        return time_at_rank(xs, (len(xs) + 1) // 2) if xs else None

    result["median_ns"] = {
        k: median([v[k] for v in present])
        for k in (
            "cpu_ns",
            "registration_ns",
            "stream_ns",
            "published_ns",
            "receipt_ns",
        )
    }
    result["median_ns"]["check_readback"] = median(
        [v["receipt_ns"] - v["published_ns"] for v in present]
    )
    result["median_ns"]["acquisition_and_stream"] = median(
        [v["stream_ns"] - v["registration_ns"] for v in present]
    )
    result["median_ns"]["release_wait"] = median(
        [sum(y - x for x, y in v["release"]) for v in present]
    )
    result["median_consumed"] = median([v["consumed"] for v in present])
    if fresh:
        result["median_ns"]["cold_receipt"] = median(
            [v["cold"]["receipt_ns"] for v in present]
        )
        result["median_ns"]["load"] = median([v["load_ns"] for v in present])
        return result
    l, u = limits(n)
    grid = []
    bounds = [None, None]
    for t in GRID:
        certain = sum(y is not None and y <= t * MS for _, y in samples)
        possible = sum(x is not None and x <= t * MS for x, _ in samples)
        grid.append([t, certain, possible])
        if certain >= l and bounds[1] is None:
            bounds[1] = t
        if possible <= u:
            bounds[0] = t
    require(None in bounds or bounds[0] < bounds[1], "inverted quantile interval")
    result.update(
        {"conditional_ms_open_left": bounds, "grid_ms_certain_possible": grid}
    )
    return result


def analyse(items, control=False):
    master = calendar(control)
    require(len(master) == len(items), "incomplete study")
    last_service = prev = monotone = 0
    n = 4 if control else N
    sessions = []
    for k, (v, (series, i, cold)) in enumerate(zip(items, master, strict=True)):
        e, r = v["enrollment"], v["row"]
        require(
            e["index"] == r["index"] == i
            and e["series"] == r["series"] == series
            and number(e["enrolled"])
            and e["enrolled"] >= prev,
            "calendar",
        )
        if e["ready"] is not None:
            ready = e["ready"]
            require(
                number(ready["start"])
                and last_service <= ready["utc"] <= e["enrolled"]
                and 0 <= ready["source_ns"] <= ready["ready_ns"],
                "preload chronology",
            )
            monotone = ready["start"] + ready["ready_ns"]
            sessions.append([k, ready])
        if "retired" in r:
            require(
                set(r) == {"index", "series", "retired"}
                and r["retired"] >= e["enrolled"],
                "retirement",
            )
            prev = r["retired"]
        else:
            last_service = prev = check_row(r, series, i)
            m, a = r["order"][0]
            start = r["arms"][m][a]
            first = start["cold"] if cold else start
            require(
                first["utc"] >= e["enrolled"] and first["start"] >= monotone,
                "late marker",
            )
            m, a = r["order"][-1]
            last = r["arms"][m][a]
            outer = last["cold"] if cold else last
            monotone = outer["start"] + outer["receipt_ns"]
    require(sessions and sessions[0][0] == 0, "missing setup")
    panels = {}
    for label, rows in [("warm", items[:n]), ("cold", items[n:])]:
        fresh = label == "cold"
        records = [v["row"] for v in rows]
        panel = {}
        for mode in MODES:
            arms = {a: margin(records, mode, a, fresh) for a in g.ARMS}
            panel[mode] = {"arms": arms, "comparisons": {}}
            for faster, reference in itertools.combinations(g.ARMS, 2):
                diffs = []
                same = 0
                for r in records:
                    l, h = timing(r, mode, faster)
                    a, b = timing(r, mode, reference)
                    if None not in (l, h, a, b):
                        diffs.append([a - h, b - l])
                        same += int(a > h)
                gap = {
                    "finite_pairs": len(diffs),
                    "certainly_earlier": same,
                    "empirical_median_lead_ns": [
                        time_at_rank([v[k] for v in diffs], (len(diffs) + 1) // 2)
                        if diffs
                        else None
                        for k in range(2)
                    ],
                }
                if not fresh:
                    x = arms[faster]["conditional_ms_open_left"]
                    y = arms[reference]["conditional_ms_open_left"]
                    gap["strict_lower_difference_ms"] = (
                        None if None in (x[1], y[0]) else y[0] - x[1]
                    )
                    gap["qualifies"] = (
                        not control and None not in (x[1], y[0], y[1]) and y[0] >= x[1]
                    )
                panel[mode]["comparisons"][reference + " minus " + faster] = gap
        panels[label] = panel
    return {
        "panels": panels,
        "sessions": sessions,
        "alpha_each": str(ALPHA),
        "warm_gates": list(limits(n)),
        "retired": [k for k, v in enumerate(items) if "retired" in v["row"]],
    }
