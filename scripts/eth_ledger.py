"""Independent reading of the released ETH chronology and delivery intervals.

No policy, timing or experiment code is imported. This rechecks arithmetic
on retained marks. Clocks, elapsed-time honesty and the optics remain external.
"""

import gzip
import hashlib
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def need(ok, label):
    if not ok:
        raise ValueError(label)


def identity(data):
    return hashlib.sha256(data).hexdigest()


def interval(t, u):
    pad = 1_000_000 + (max(t, u) + 9999) // 10000
    return [max(0, min(t, u) - pad), max(t, u) + pad]


def readings(v, expected, arm, mode):
    need(
        v["plan_sha256"] == expected["plan_sha256"]
        and v["certificate_sha256"] == expected["certificate_sha256"]
        and expected["status"] == "CROSSING",
        "observed service",
    )
    need(v["receipt"] > 0 and v["wall"] > 0, "positive clock durations")
    events = [0, v["loaded"]]
    prior = mode in ("cold", "ready") and arm != "reference"
    need(len(v["history"]) == (20 if prior else 0), "history count")
    for j, (n, w, t, e) in enumerate(v["history"], 1):
        need(n == 50_000 and (mode != "cold" or t >= j * 10**9), "calibration release")
        events.extend([w, t, e])
    events.extend([v["history_end"], v["registered"]])
    need(
        len(v["test"]) == expected["consumed"] // 1000
        and expected["consumed"] % 1000 == 0,
        "actual packet count",
    )
    for j, (n, w, t, e) in enumerate(v["test"], 1):
        floor = (
            0
            if mode == "disk"
            else 20_000_000 * j + (20_000_000_000 if mode == "cold" else 0)
        )
        need(n == 1000 and t >= floor, "evaluation release")
        events.extend([w, t, e])
    events.extend([v[k] for k in ("decision", "checked", "published", "receipt")])
    need(
        all(type(t) is int for t in events) and sorted(events) == events, "event order"
    )
    start, h, o = v["loaded"], v["history_end"], v["registered"]
    d, k, z = v["decision"], v["checked"], v["published"]
    parts = {
        "dispatch": start,
        "plan_and_register": o - h,
        "check": k - d,
        "publish": z - k,
        "return": v["receipt"] - z,
    }
    for phase, total, key in (
        ("test", d - o, "score_and_write"),
        ("history", h - start, "history_work"),
    ):
        wait = sum(b - a for _, a, b, _ in v[phase])
        read = sum(end - start for _, _, start, end in v[phase])
        parts[phase + "_gate"] = wait
        parts[phase + "_read"] = read
        parts[key] = total - wait - read
    need(
        min(parts.values()) >= 0 and sum(parts.values()) == v["receipt"], "stage totals"
    )
    return interval(v["receipt"], v["wall"]), interval(floor, floor)[0], parts


def source(results):
    totals = [0] * 16
    for block in results["source"]["records"]:
        hist = block["counts"]
        need(len(hist) == 16 and min(hist) >= 0 and sum(hist) == 2**26, "raw bins")
        totals = [a + b for a, b in zip(totals, hist, strict=True)]
    groups = [totals[i::4] for i in range(4)]
    s = 0
    for i, group in enumerate(groups):
        diff = 2 * (group[0] + group[3]) - sum(group)
        s += Fraction(diff if i != 3 else -diff, sum(group))

    def idx(x, y, a, b):
        return int(f"{b}{a}{y}{x}", 2)

    bad = totals[idx(0, 1, 0, 1)] + totals[idx(1, 0, 1, 0)] + totals[idx(1, 1, 0, 0)]
    weight = Fraction(3, 400)
    mdl = (
        (Fraction(1, 2) - weight) ** 2 * totals[0]
        - (Fraction(1, 2) + weight) ** 2 * bad
    ) / sum(totals)
    numbers = results["source_statistics"]
    need(
        Fraction(numbers["chsh"]) == s
        and Fraction(numbers["mdl"]) == mdl
        and sum(totals) == numbers["trials"] == 20 * 2**26,
        "CHSH and MDL",
    )
    need(round(s * 1000) == 2271 and round(mdl * 100000) == 296, "printed rounding")


def check(archive, report, results, names):
    methods = ["reference", "adaptive", "locked", "forecast"]
    need(len(archive["rows"]) == 80 and report["interrupted"] == [], "cohort identity")
    source(results)
    need(names == [v["block"] for v in results["evaluation"]], "time order")
    finished = 0
    stats = {}
    for k, mode in enumerate(("warm", "ready", "cold", "disk")):
        times = {a: [] for a in methods}
        floor = {a: [] for a in methods}
        stages = {a: {} for a in methods}
        panel = report["panels"][mode]
        need(panel["enrolled"] == 20 and panel["unknown"] == 0, "enrollments")
        for j, block in enumerate(names):
            i = k * 20 + j
            r = archive["rows"][i]
            order = [methods[(i + k + h) % 4] for h in range(4)]
            need(
                (r["index"], r["block"], r["mode"], r["order"])
                == (i, block, mode, order)
                and r["interrupted"] is False
                and set(r["arms"]) == set(methods),
                "group",
            )
            need(finished <= r["enrolled"], "group order")
            t, mono = r["enrolled"], 0
            for a in order:
                v = r["arms"][a]
                need(t <= v["utc"] and mono <= v["start"], "overlap")
                ref = results["evaluation"][j]["services"][a]
                iv, lo, parts = readings(v, ref, a, mode)
                times[a].append(iv)
                floor[a].append(lo)
                for name, ns in parts.items():
                    stages[a][name] = stages[a].get(name, 0) + ns
                t = v["utc"] + v["wall"]
                mono = v["start"] + v["receipt"]
            need(t <= r["settled"], "settlement")
            finished = r["settled"]
        for a in methods:
            vals = times[a]
            q = panel["arms"][a]
            need(
                vals == q["intervals_ns"]
                and q["target_ns"] == [max(v) for v in zip(*vals)]
                and q["total_stages_ns"] == stages[a]
                and q["timeouts"] == 0
                and q["crossings"] == 20,
                "timing statistics",
            )
            jumps = sorted({0} | {edge for v in vals for edge in v})
            path = [
                [t, sum(hi <= t for _, hi in vals), sum(lo <= t for lo, _ in vals)]
                for t in jumps
            ]
            need(q["steps"] == path, "delivery curve")
            if a == "forecast":
                continue
            pairs = [
                [v[0] - f[1], v[1] - f[0], z - f[1]]
                for v, f, z in zip(vals, times["forecast"], floor[a], strict=True)
            ]
            ranks = max(v[0] for v in vals) - max(v[1] for v in times["forecast"])
            checkrow = {
                "wins": sum(r[0] > 0 for r in pairs),
                "losses": sum(r[1] < 0 for r in pairs),
                "target_margin_ns": ranks,
                "earlier_than_release": sum(r[2] > 0 for r in pairs),
                "paired_margin_and_release_ns": pairs,
            }
            need(checkrow == panel["forecast_vs"][a], "contrast")
            if a == "reference":
                # Removing a single paired block is a sensitivity calculation.
                loo = []
                for i in range(20):
                    left = max(v[0] for j, v in enumerate(vals) if j != i)
                    right = max(v[1] for j, v in enumerate(times["forecast"]) if j != i)
                    loo.append(left - right)
                stats[mode] = {
                    "margin_ns": ranks,
                    "drop_one_ns": loo,
                    "earlier": checkrow["wins"],
                    "later": checkrow["losses"],
                }
    prep = archive["registration"]["preparation"]
    costs = [sum(col) for col in zip(*prep["per_block"])]
    need(
        costs + [prep["total_ns"] - sum(costs)]
        == report["input_history_test_overhead_ns"]
        and interval(prep["total_ns"], prep["wall_ns"]) == report["provision_ns"],
        "setup",
    )
    need(
        [interval(u, v) for _, u, v, _, _ in archive["setup"]] == report["startup_ns"]
        and [interval(u, v) for _, _, _, u, v in archive["setup"]]
        == report["preflight_ns"],
        "startup clocks",
    )
    return stats


def load():
    def payload(file):
        return json.loads((RESULTS / file).read_bytes())

    with gzip.open(RESULTS / "eth-clock.json.gz", "rb") as f:
        raw = f.read(30_000_001)
    report = payload("eth-clock.json")
    need(
        len(raw) <= 30_000_000 and identity(raw) == report["archive_sha256"],
        "clock binding",
    )
    names = json.loads((ROOT / "data/eth26.json").read_bytes())["blocks"]
    return json.loads(raw), report, payload("eth26.json"), names


if __name__ == "__main__":
    for name, v in check(*load()).items():
        vals = v["drop_one_ns"]
        print(
            name,
            v["earlier"],
            "earlier,",
            v["later"],
            "later. Marginal rank lead (ns)",
            v["margin_ns"],
            "Leave-one-out lead range",
            min(vals),
            max(vals),
        )
    print(
        "Verified the complete chronology and empirical comparisons of all 320 ETH services."
    )
