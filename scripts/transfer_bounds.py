"""Projection under a specified empirical delay law, never a live claim.

Rebuild from public inputs using the Python standard library. All times are
integer nanoseconds. None means positive infinity, including at delay scale 0.
"""

import argparse
import gzip
import hashlib
import json
import math
import sys
from bisect import bisect_right
from fractions import Fraction
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import march_ledger as ledger

REPORT = ROOT / "results/service-transfer.json"
ARCHIVE = ROOT / "results/service-transfer.json.gz"
PINS = ROOT / "data/service-transfer.sha256"
CASES = ("reference", "drift", "stress")
CLOCKS = ("cold", "ready", "share")
ARMS = (
    "paper_endpoint",
    "paper_stop",
    "completed",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
)
COMPARE = tuple("vs_stop." + m for m in ARMS[2:])
FLOOR = "stopped_floor"
FIELDS = (*ARMS, FLOOR, *COMPARE)
N = 2048
M = 280
ETA = Fraction(3909, 4000)
LEVELS = tuple(ETA + Fraction(j, M) for j in range(1 + math.floor((1 - ETA) * M)))
INVERSE = 20 * 2 * len(LEVELS) * len(CASES) * len(CLOCKS) * len(FIELDS)
NS = 10**9
BLOCK = 250000


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(data):
    return (
        json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode("ascii")


def whole(x):
    return type(x) is int


def digest(s):
    return type(s) is str and len(s) == 64 and set(s) <= set("0123456789abcdef")


def frozen():
    pin = PINS.read_bytes()
    for line in pin.decode("ascii").splitlines():
        value, source = line.split("  ")
        path = Path(source)
        need(
            not path.is_absolute()
            and ".." not in path.parts
            and sha((ROOT / path).read_bytes()) == value,
            "study input " + source,
        )
    return sha(pin)


def read_rows(archive):
    with gzip.open(archive, "rb") as f:
        raw = f.read(2000001)
    need(len(raw) <= 2000000, "large archive")
    data = json.loads(raw)
    need(
        raw == encode(data)
        and set(data) == {"format", "pin", "seed", "arms", "cases", "controls"}
        and data["seed"] == 2026122717
        and data["pin"] == frozen()
        and tuple(data["arms"]) == ARMS
        and data["format"] == "simulation-transfer-1"
        and set(data["cases"]) == set(CASES),
        "study identity",
    )
    stamps = set()
    controls = set()
    for label, jobs in data["cases"].items():
        need(len(jobs) == N, "lost days")
        for i, row in enumerate(jobs):
            span, err, fallback, t, cs, s, stamp = row
            need(
                all(map(whole, [span, err, fallback, cs, s, *t]))
                and span >= 600
                and span % 60 == 0
                and err in range(5)
                and fallback in (0, 1)
                and 0 <= s < 240
                and 0 <= cs < 240
                and len(t) == len(ARMS)
                and all(
                    0 <= v <= 60000000 and (j == 2 or v % BLOCK == 0)
                    for j, v in enumerate(t)
                ),
                "malformed job",
            )
            need(
                t[0] in (0, 60000000)
                and (not t[0] or t[1])
                and (not t[1] or 0 < t[2] <= t[1]),
                "inconsistent crossing",
            )
            need(
                (s or t[4] == t[5]) and digest(stamp) and stamp not in stamps,
                "lock or identity",
            )
            stamps.add(stamp)
            if i in (0, 1, 1023, 2047):
                key = f"{label}.{i}"
                controls.add(key)
                proof = data["controls"][key]
                need(
                    set(proof) == (set(ARMS) if i == 0 else set(ARMS) - {"completed"})
                    and all(
                        len(x) == 2 and all(map(digest, x)) for x in proof.values()
                    ),
                    "independent control",
                )
    need(set(data["controls"]) == controls, "control roster")
    return data, sha(raw)


def delays():
    """Each assigned group has equal weight. Ignore no discordant clocks."""
    checked = ledger.audit(ledger.PAIR)
    need(
        checked["summary_sha256"]
        == "120475b2b57cafcef7e4a4c3ba9dbfac31136ee948d70a6ef5f4f910851fe5f6"
        and checked["enrolled"] == M
        and checked["unknown"] == [31],
        "observed clock population",
    )
    path = ROOT / "results/paired-delivery.json.gz"
    data = gzip.decompress(path.read_bytes())
    need(sha(data) == checked["archive_content_sha256"], "different timing archive")
    costs = {}
    for name, release in (("completed", 138), ("paper_stop", 168)):
        values = []
        for row in json.loads(data)["records"]:
            if not row["interrupted"]:
                v = row["arms"][name]
                end = ledger.bracket(v["receipt_ns"], v["utc_elapsed_ns"])[1]
                values.append(max(0, end - release * NS))
        need(len(values) == M - 1, "clock count")
        costs[name] = sorted(values) + [None]
    return costs


def clock_ns(span, slots, mode):
    """Whole packet releases. Include both clock margins in the paired comparison."""
    if not slots:
        return None, None
    setup = (span + 30) * NS
    prior = {"cold": setup, "ready": 0, "share": setup // 32}[mode]
    arrival = prior + ((slots + BLOCK - 1) // BLOCK) * NS + 52000000
    error = 1000000 + (arrival + 9999) // 10000
    return arrival - error, arrival + error


def quantities(row, mode):
    span, _, _, stops, *_ = row
    pairs = {a: clock_ns(span, n, mode) for a, n in zip(ARMS, stops, strict=True)}
    out = {a: b for a, (_, b) in pairs.items()}
    left = pairs["paper_stop"][0]
    out[FLOOR] = left
    for name in ARMS[2:]:
        t = out[name]
        out["vs_stop." + name] = None if t is None or left is None else t - left
    return out


def law_of_delay(key):
    if key == FLOOR:
        return None
    return "paper_stop" if key in ARMS[:2] else "completed"


@cache
def ranks(n, p, inverse):
    """One-based exact order limits. Ties need no correction."""
    a, b = p.numerator, p.denominator
    need(0 < a < b and n >= 1 and inverse >= 2, "binomial parameters")
    den = b**n
    term = a**n
    tail = 0
    lo, hi = 0, n + 1
    for k in range(n, 0, -1):
        tail += term
        if tail * inverse <= den:
            hi = k
        if (den - tail) * inverse <= den:
            lo = k
            break
        term, r = divmod(term * k * (b - a), (n - k + 1) * a)
        need(r == 0, "inexact tail")
    return lo, math.ceil(n * p), hi


def sorted_finite(v):
    return sorted(x for x in v if x is not None)


def point(xs, k):
    need(k > 0, "no lower rank for this experiment")
    return xs[k - 1] if k <= len(xs) else None


def add(a, b):
    return None if a is None or b is None else a + b


def envelopes(v, d, t, n):
    """Counts on the n * len(d) product scale at inclusive finite time t.

    v is the sorted finite part of the simulated variable. d is sorted and
    retains infinities at the right. Return worst, independent and best counts.
    """
    m = len(d)
    low, typ, high = 0, 0, n * m
    for i, x in enumerate(d):
        k = 0 if x is None else bisect_right(v, t - x)
        low = max(low, m * k - n * (m - 1 - i))
        high = min(high, m * k + n * i)
        typ += k
    return low, typ, high


def independent(v, d, n, p=ETA):
    finite = sorted_finite(d)
    required = math.ceil(p * n * len(d))
    if len(v) * len(finite) < required:
        return None
    lo = v[0] + finite[0] - 1
    hi = v[-1] + finite[-1]
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        mass = sum(bisect_right(v, mid - z) for z in finite)
        if mass >= required:
            hi = mid
        else:
            lo = mid
    return hi


def worst(values, d, scale):
    """Combine the seven quantiles. An infinite delay stays infinite at scale zero."""
    candidates = []
    for j, row in enumerate(values):
        z = d[-1 - j]
        if z is not None:
            candidates.append([add(x, scale * z) for x in row])
    return [
        min((r[i] for r in candidates if r[i] is not None), default=None)
        for i in range(3)
    ]


def analyze(values, d):
    finite = sorted_finite(values)
    entry = [[point(finite, k) for k in ranks(N, q, INVERSE)] for q in LEVELS]
    result = {"scheduled_ns": entry[0]}
    if d is None:
        return result
    result.update(
        kept_failure_ns=worst(entry, d, 0),
        unit_ns=worst(entry, d, 1),
        doubled_ns=worst(entry, d, 2),
        independent_ns=independent(finite, d, N),
    )
    # A second computation through the inclusive CDF at and just before
    # the claimed crossing. It also catches mistakes at atoms.
    t = result["unit_ns"][1]
    required = math.ceil(N * M * ETA)
    if t is None:
        need(
            len(finite) * M + len(sorted_finite(d)) * N - N * M < required,
            "unbounded quantile",
        )
    else:
        need(
            envelopes(finite, d, t - 1, N)[0]
            < required
            <= envelopes(finite, d, t, N)[0],
            "wrong worst-coupling quantile",
        )
    return result


def score_summary(rows):
    by_arm = {}
    for j, arm in enumerate(ARMS):
        stops = [r[3][j] for r in rows]
        hit = sorted(v for v in stops if v)
        by_arm[arm] = {
            "crossings": len(hit),
            "timeouts": N - len(hit),
            "scored_on_crossings": sum(hit),
            "charged_packets": sum(
                (x + BLOCK - 1) // BLOCK if x else 240 for x in stops
            ),
            "target_slots": point(hit, math.ceil(N * ETA)),
        }
    ablation = []
    for r in rows:
        adaptive, locked = r[3][-2:]
        ablation.append(
            ((adaptive or 60000001) > (locked or 60000001))
            - ((adaptive or 60000001) < (locked or 60000001))
        )
    return {
        "methods": by_arm,
        "fallbacks": sum(r[2] for r in rows),
        "calibration_seconds": sum(r[0] for r in rows),
        "days_with_test_errors": sum(r[1] > 0 for r in rows),
        "common_changed": sum(r[4] > 0 for r in rows),
        "adaptive_changed": sum(r[5] > 0 for r in rows),
        "adaptive_earlier_equal_later": [ablation.count(i) for i in (-1, 0, 1)],
    }


def summarize(data, hash_value, costs):
    experiments = {}
    need(INVERSE == 27720 and len(LEVELS) == 7, "risk family")
    for case in CASES:
        rows = data["cases"][case]
        panel = score_summary(rows)
        for mode in CLOCKS:
            days = [quantities(r, mode) for r in rows]
            panel[mode] = {
                k: analyze([day[k] for day in days], costs.get(law_of_delay(k)))
                for k in FIELDS
            }
        experiments[case] = panel
    return {
        "format": "service-projection-1",
        "simulation_sha256": hash_value,
        "target": [3909, 4000],
        "risk_denominator": INVERSE,
        "orders": [list(ranks(N, q, INVERSE)) for q in LEVELS],
        "delay_order_ns": {
            k: [d[-1 - j] for j in range(len(LEVELS))] for k, d in costs.items()
        },
        "cases": experiments,
    }


def curve(rows, costs, mode, key):
    """Return exact count envelopes at every elapsed second. No new files."""
    d = costs[law_of_delay(key)]
    x = sorted_finite([quantities(r, mode)[key] for r in rows])
    print("second,worst_count,independent_count,best_count,denominator")
    for sec in range(
        max(0, max(x, default=0) + max(sorted_finite(d), default=0)) // NS + 2
    ):
        print(sec, *envelopes(x, d, sec * NS, N), M * N, sep=",")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--archive", type=Path, default=ARCHIVE)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument(
        "--write", type=Path, help="new projected summary, after frozen generation"
    )
    modes.add_argument(
        "--curve",
        nargs=3,
        metavar=("CASE", "CLOCK", "ARM"),
        help="print certain and possible empirical coupling counts in CSV",
    )
    args = cli.parse_args()
    if args.curve:
        case, mode, arm = args.curve
        if case not in CASES or mode not in CLOCKS or arm not in ARMS:
            cli.error(f"choose from {CASES}, {CLOCKS} and {ARMS}")
    data, h = read_rows(args.archive)
    costs = delays()
    report = summarize(data, h, costs)
    payload = encode(report)
    if args.write:
        with args.write.open("xb") as f:
            f.write(payload)
    else:
        need(REPORT.read_bytes() == payload, "projection differs")
    if args.curve:
        curve(data["cases"][case], costs, mode, arm)
        return
    print("Projected timings only. No live QPV. Null upper time means infinity.")
    print("Six policies on", len(CASES) * N, "simulated days. Ranks", report["orders"])
    for label in CASES:
        panel = report["cases"][label]
        print(
            label,
            "cold completed time minus stopped floor, ns [lower, estimate, upper]",
            panel["cold"]["vs_stop.completed"]["unit_ns"],
        )
    print("Summary SHA-256", sha(payload))


if __name__ == "__main__":
    main()
