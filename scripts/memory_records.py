"""Offline checks for complete synthetic broadcast records and calendar joins."""

import gzip
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "finite": 320,
    "cutoff": 128,
    "white": 32,
    "fog": 32,
    "outages": 32,
    "stable": 32,
}
METHODS = (
    "predict",
    "delayed",
    "symmetric",
    "locked",
    "untuned",
    "always_directed",
    "cover",
    "paper_endpoint",
    "paper_stop",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
)
FIRST = 10000
LAST = 60000000


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def coded(x):
    return (
        json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode("ascii")


def hash_of(b):
    return hashlib.sha256(b).hexdigest()


def stamp(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def vector(v, n, top):
    return (
        type(v) is list
        and len(v) == n
        and all(type(x) is int and 0 <= x <= top for x in v)
    )


def shape(row, case, i):
    extra = set()
    if i in (FIRST, FIRST + 1):
        extra.add("raw_control")
    if case == "finite":
        extra.add("fast_identity")
    need(
        set(row)
        == {
            "id",
            "calibration",
            "selected",
            "fallback",
            "slots",
            "changes",
            "source",
            "scores_and_plans_sha256",
        }
        | extra,
        "row fields",
    )
    need(
        type(i) is int
        and FIRST <= i < FIRST + CASES[case]
        and type(row["id"]) is int
        and row["id"] == i,
        "ordinal",
    )
    p = row["calibration"]
    need(vector(p, 32, 12500) and sum(p) == 12500, "pilot")
    need(
        row["selected"] == ("plain" if sum(p[8:24]) > 2906 else "directed")
        and type(row["fallback"]) is bool,
        "fit",
    )
    steps = row["slots"]
    need(
        vector(steps, 12, LAST)
        and all(x == 0 or (x % 12500 == 0 and x > 12500) for x in steps),
        "invalid look",
    )
    need(steps[7] in (0, LAST) and (not steps[7] or steps[8]), "reference endpoints")
    need(
        vector(row["changes"], 5, 4798)
        and row["changes"][:2] == [0, 0]
        and row["changes"][-1] == 0,
        "changes",
    )
    need(stamp(row["scores_and_plans_sha256"]), "decision commitment")
    s = row["source"]
    need(
        set(s)
        == {
            "late",
            "absent",
            "switches",
            "disagreement",
            "rejected_words",
            "stats_sha256",
        }
        and stamp(s["stats_sha256"]),
        "source fields",
    )
    need(
        vector(s["late"], 2, LAST)
        and vector(s["absent"], 2, LAST)
        and all(x + y <= LAST for x, y in zip(s["late"], s["absent"])),
        "source losses",
    )
    need(
        vector([s["switches"], s["disagreement"], s["rejected_words"]], 3, LAST)
        and s["switches"] < LAST
        and sum(p[8:24]) <= s["disagreement"]
        and (case != "stable" or s["switches"] == 0),
        "source state",
    )
    for key in extra:
        v = row[key]
        need(
            type(v) is list
            and len(v) == (2 if key == "raw_control" else 3)
            and all(stamp(x) for x in v),
            "missing raw control",
        )


def archive(path, limit):
    with gzip.open(path, "rb") as stream:
        b = stream.read(limit + 1)
    need(len(b) <= limit, "large archive")
    result = json.loads(b)
    need(coded(result) == b, "ambiguous archive")
    return result


def manifest(name):
    raw = (ROOT / "data" / (name + ".sha256")).read_bytes()
    for line in raw.decode("ascii").splitlines():
        h, key = line.split("  ")
        p = Path(key)
        need(
            not p.is_absolute()
            and ".." not in p.parts
            and stamp(h)
            and hash_of((ROOT / p).read_bytes()) == h,
            "registration " + key,
        )
    return hash_of(raw)


def histories(path):
    book = archive(path, 3_000_000)
    need(
        set(book) == {"cases", "seed", "arms", "schema", "freeze"}
        and book["schema"] == "simulated-broadcast/1"
        and book["freeze"] == manifest("memory")
        and book["arms"] == list(METHODS)
        and type(book["seed"]) is int
        and book["seed"] == 2026122917,
        "registration",
    )
    need(set(book["cases"]) == set(CASES), "case roster")
    for case, n in CASES.items():
        rows = book["cases"][case]
        need(type(rows) is list and len(rows) == n, "incomplete histories")
        for j, row in enumerate(rows, FIRST):
            shape(row, case, j)
    return book["cases"]


def span(a, b):
    p = 1000000 - (-max(a, b) // 10000)
    return [max(0, min(a, b) - p), max(a, b) + p]


def check_pair(row, prior):
    need(row["id"] == prior["id"] and type(row["id"]) is int, "identity")
    if "reason" in row:
        need(
            set(row) == {"id", "reason"}
            and row["reason"] in ("interruption", "watchdog", "worker-error"),
            "unresolved",
        )
        return None
    need(
        set(row) == {"id", "service", "elapsed_ns", "utc_ns"}
        and vector([row["elapsed_ns"], row["utc_ns"]], 2, 2**63 - 1)
        and row["utc_ns"] > 0,
        "request marks",
    )
    s = row["service"]
    need(
        set(s)
        == {
            "consumed",
            "status",
            "pin",
            "prefix",
            "certificate",
            "pilot",
            "ready",
            "emitted",
            "checked",
            "packets",
            "wait",
            "decode",
        },
        "service fields",
    )
    need(
        [s["pin"], s["prefix"], s["certificate"]] == prior["fast_identity"],
        "service identity",
    )
    hit = prior["slots"][0]
    need(
        s["status"] == ("CROSSING" if hit else "TIMEOUT")
        and s["consumed"] == (hit or LAST)
        and s["pilot"] == sum(prior["calibration"][8:24]),
        "stopping decision",
    )
    need(
        vector(
            [
                s[k]
                for k in (
                    "consumed",
                    "pilot",
                    "ready",
                    "emitted",
                    "checked",
                    "wait",
                    "decode",
                )
            ],
            7,
            2**63 - 1,
        )
        and 0 <= s["ready"] <= s["emitted"] <= s["checked"] <= row["elapsed_ns"],
        "order",
    )
    packets = s["packets"]
    need(len(packets) * 12500 == s["consumed"], "packet count")
    previous = s["ready"]
    waits = reads = 0
    for j, packet in enumerate(packets, 1):
        need(vector(packet, 3, s["emitted"]), "packet")
        start, opened, end = packet
        need(
            previous <= start <= opened <= end and opened >= 50000000 * j + 27000000,
            "premature input",
        )
        previous = end
        waits += opened - start
        reads += end - opened
    need([waits, reads] == [s["wait"], s["decode"]], "sums")
    return span(row["elapsed_ns"], row["utc_ns"]) if hit else [None, None]


def decision(host, days):
    need(len(host) == len(days) == 320, "incomplete host calendar")
    misses = []
    bounds = []
    for j, (r, t) in enumerate(zip(host, days, strict=True), FIRST):
        need(j == t["id"], "host order")
        times = check_pair(r, t)
        bounds.append(times)
        release = t["slots"][2] * 4000
        if (
            not times
            or times[1] is None
            or times[1] > 64 * 10**9
            or not 80 * 10**9 <= span(release, release)[0]
            or release > 240 * 10**9
        ):
            misses.append(j)
    return misses, bounds


def calendar(path, days):
    payload = archive(path, 110_000_000)
    need(
        set(payload) == {"header", "rows"}
        and set(payload["header"]) == {"design", "runtime"}
        and payload["header"]["design"] == manifest("memory-host"),
        "calendar registration",
    )
    config = payload["header"]["runtime"]
    need(
        type(config) is list
        and len(config) == 3
        and all(type(s) is str and s for s in config),
        "runtime",
    )
    return payload["rows"], decision(payload["rows"], days)
