"""Audit the fixed two-party timing calendar without reading clocks from the host."""

import csv
from pathlib import Path

from qpv.core import digest, parse, require, wire
from scripts import march2017 as m
from scripts import march_packets as pins
from scripts import paired_stats as clocks

N = 30
NS = 10**9
METHODS = m.ARM
TARGET = "range_adapt"
REF = "paper_stop"
MODES = ("cold", "ready", "disk")
PARTS = (
    "startup",
    "calibration_hold",
    "calibration_io",
    "calibration_decode",
    "fit",
    "registration",
    "test_hold",
    "test_io",
    "test_decode",
    "other_stream_work",
    "receipt",
)
# Fixed cumulative cut, in nanoseconds, for the primary comparison.
LEAD = 5 * NS


def schedule(i):
    require(type(i) is int and 0 <= i < N, "enrollment range")
    r, c = divmod(i, 3)
    base = list(METHODS[:: -1 if r >= 5 else 1])
    shift = r % 5
    return MODES[(c + r) % 3], base[shift:] + base[:shift]


def record():
    data = parse(m.RESULT.read_bytes())
    require(
        data["prefit_sha256"] == digest(m.PREFIT.read_bytes())
        and data["scope"] == m.SCOPE
        and set(data["decisions"]) == set(METHODS)
        and data["decisions"][REF]["consumed"] == 37_000_000
        and data["decisions"][TARGET]["consumed"] == 29_750_000
        and len(data["frames"]) == pins.N,
        "original controls",
    )
    return data


def identity(ref):
    return {
        k: ref[k]
        for k in (
            "consumed",
            "packets",
            "status",
            "certificate_sha256",
            "trace_sha256",
            "plan_sha256",
        )
    }


def integer(t):
    return type(t) is int and 0 <= t < 2**63


def ordered(times, desc):
    require(all(integer(v) for v in times) and list(times) == sorted(times), desc)


def earliest(mode, cal, n):
    """Independent release reconstruction. n includes the last partial frame exactly."""
    require(mode in MODES and type(n) is int and n > 0, "unknown calendar")
    if mode == "disk" or (mode == "ready" and cal):
        return 0
    return (20 * NS if mode == "cold" and not cal else 0) + n * NS // 250_000


def check_frames(mode, cal, rows, n, after):
    size = 250_000
    require(type(rows) is list and len(rows) == (n + size - 1) // size, "packet total")
    for j, row in enumerate(rows, 1):
        require(type(row) is list and len(row) == 4, "read shape")
        ordered([after, *row], "read chronology")
        floor = earliest(mode, cal, min(n, j * size))
        require(row[1] >= floor, "premature read")
        after = row[-1]
    return after


def series(v):
    def durations(array):
        return [sum(t[k + 1] - t[k] for t in array) for k in range(3)]

    cal = durations(v["calibration"])
    test = durations(v["test"])
    # Leave between-packet work, including interruptions, in its own stratum.
    items = [
        v["calibration"][0][0],
        *cal,
        v["fitted"] - v["calibrated"],
        v["registered"] - v["fitted"],
        *test,
        v["published"]
        - v["registered"]
        - sum(test)
        + v["calibrated"]
        - v["calibration"][0][0]
        - sum(cal),
        v["receipt_ns"] - v["published"],
    ]
    require(min(items) >= 0 and sum(items) == v["receipt_ns"], "stage sum")
    return dict(zip(PARTS, items, strict=True))


def check_arm(v, mode, ref):
    require(
        set(v)
        == {
            "spawn",
            "arrival",
            "release",
            "build",
            "calibration",
            "calibrated",
            "fitted",
            "registered",
            "test",
            "published",
            "receipt_ns",
            "utc_elapsed_ns",
            "identity",
        },
        "arm schema",
    )
    require(
        wire(v["identity"]) == wire(identity(ref)) and ref["status"] == "CROSSING",
        "decision differs",
    )
    require(type(v["build"]) is list and len(v["build"]) == 2, "compiler")
    ordered(
        [v["spawn"], v["arrival"], v["release"], *v["build"], v["registered"]],
        "build chronology",
    )
    end = check_frames(mode, True, v["calibration"], 5_000_000, v["release"])
    ordered([end, v["calibrated"], v["fitted"], v["registered"]], "fit chronology")
    end = check_frames(mode, False, v["test"], ref["consumed"], v["registered"])
    ordered([end, v["published"], v["receipt_ns"], 1500 * NS], "receipt chronology")
    require(integer(v["utc_elapsed_ns"]) and v["utc_elapsed_ns"] > 0, "UTC clock")
    series(v)


def check_one(row, i, refs, last=None, control=None):
    mode, order = schedule(i)
    if control:
        require(i == 0 and control in MODES, "control root")
        mode = control
    require(
        set(row)
        == {"index", "mode", "order", "enrolled", "interrupted", "settled", "arms"}
        and wire([row["index"], row["mode"], row["order"]]) == wire([i, mode, order])
        and type(row["interrupted"]) is bool
        and type(row["arms"]) is dict,
        "reservation changed",
    )
    ordered(
        [last["settled"] if last else 1, row["enrolled"], row["settled"]],
        "calendar order",
    )
    arms = row["arms"]
    require(
        set(arms) <= set(order) and (row["interrupted"] or set(arms) == set(order)),
        "missing or extra receipt",
    )
    for a, v in arms.items():
        check_arm(v, mode, refs[a])
        require(
            v["utc_elapsed_ns"] <= row["settled"] - row["enrolled"],
            "receipt outside group",
        )
    timeline = [
        arms[a][field]
        for field in ("spawn", "arrival", "release")
        for a in order
        if a in arms
    ]
    ordered(timeline, "worker barrier")


def low_floor(mode, ref):
    t = earliest(mode, False, ref["consumed"])
    return max(0, t - 1_000_000 - (t + 9999) // 10000)


def interval(group, arm):
    if group["interrupted"]:
        return 0, None
    v = group["arms"][arm]
    if v["identity"]["status"] != "CROSSING":
        return None, None
    return clocks.bracket(v)


def primary(group, refs):
    if group["mode"] != "cold" or group["interrupted"]:
        return False
    answer = interval(group, TARGET)[1]
    other = interval(group, REF)[0]
    return (
        answer is not None
        and other is not None
        and answer + LEAD <= min(other, low_floor("cold", refs[REF]))
    )


def steps(groups, arm):
    events = {}
    for row in groups:
        for i, t in enumerate(interval(row, arm)):
            if t is not None:
                events.setdefault(t, [0, 0])[i] += 1
    possible = certain = 0
    for t, (p, c) in sorted(events.items()):
        possible += p
        certain += c
        yield t, certain, possible, len(groups)


def export_csv(rows, dest):
    with Path(dest).open("x", newline="", encoding="ascii") as out:
        w = csv.writer(out)
        w.writerow(["mode", "arm", "ns", "certain", "possible", "enrolled"])
        for mode in MODES:
            groups = [g for g in rows if g["mode"] == mode]
            for name in METHODS:
                w.writerows((mode, name, *step) for step in steps(groups, name))


def summarize(groups, name):
    complete = [g["arms"][name] for g in groups if not g["interrupted"]]
    brackets = [interval(g, name) for g in groups]
    stages = [series(v) for v in complete]

    def maximum(values):
        return max(values) if None not in values else None

    return {
        "crossings": sum(v["identity"]["status"] == "CROSSING" for v in complete),
        "timeouts": sum(v["identity"]["status"] == "TIMEOUT" for v in complete),
        "unknown": len(groups) - len(complete),
        "target_ns": [maximum(list(column)) for column in zip(*brackets, strict=True)],
        "total_parts_ns": {part: sum(t[part] for t in stages) for part in PARTS},
        "compiler_ns": sum(v["build"][1] - v["build"][0] for v in complete),
        "compiler_intersects_calibration_ns": sum(
            max(
                0,
                min(v["build"][1], v["calibrated"])
                - max(v["build"][0], v["calibration"][0][0]),
            )
            for v in complete
        ),
        "empirical_cdf": list(steps(groups, name)),
    }


def contrast(groups, other, refs):
    floor = low_floor(groups[0]["mode"], refs[other])
    leads = []
    for g in groups:
        a, b = interval(g, TARGET), interval(g, other)
        if None in a + b:
            leads.append(None)
        else:
            leads.append([b[0] - a[1], b[1] - a[0], floor - a[1]])
    return {
        "compared_to": other,
        "other_floor_low_ns": floor,
        "target_first": sum(v is not None and v[0] > 0 for v in leads),
        "other_first": sum(v is not None and v[1] < 0 for v in leads),
        "lead_low_high_and_floor_margin_ns": leads,
    }


def report(rows):
    require(len(rows) == N, "not closed")
    refs = record()["decisions"]
    for i, g in enumerate(rows):
        check_one(g, i, refs, rows[i - 1] if i else None)
    k = sum(primary(g, refs) for g in rows)
    obj = {
        "groups": N,
        "primary_successes": k,
        "all_ten_lower_mean_exceeds_half": k == 10,
        "joint_error_limit": "1/1024",
        "index_sha256": pins.PACKETS,
        "target_fraction": "3909/4000",
        "clock": "nanoseconds",
        "design": "known two-party recording, synthetic shares and copied B, no optical timing",
    }
    for mode in MODES:
        groups = [g for g in rows if g["mode"] == mode]
        require(len(groups) == 10, "ten groups")
        obj[mode] = {
            "ordinal": [g["index"] for g in groups],
            "unknown": [g["index"] for g in groups if g["interrupted"]],
            "arms": {a: summarize(groups, a) for a in METHODS},
            "comparisons": [contrast(groups, a, refs) for a in METHODS if a != TARGET],
        }
    return obj
