"""Rebuild the paired timing tables. Original wall clocks cannot be regenerated."""

import argparse
import gzip
import hashlib
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import cadence as c

NAMES = {"clean": "Active", "feedback": "Feedback", "timeout": "All zero"}
LOAD = {"shared": "Shared", "after": "After"}
MODES = ("1s", "20ms")
MED = statistics.median
OUT = ROOT / "docs/host-measurements.md"
TEX = ROOT / "paper/launches.tex"
NS = 10**9


def read_clock(series):
    file = ROOT / "results" / f"cadence-{series}.json.gz"
    body = gzip.decompress(file.read_bytes())
    data = json.loads(body)
    c.require(body == c.encode(data), "noncanonical timing record")
    c.require(data["summary"] == c.validate(data, series), "different timing summary")
    inputs = data["runtime"]["inputs"]
    expected = {
        "data/freeze.sha256",
        "docs/cadence-design.md",
        "inspector/engine.js",
        "inspector/verify.cjs",
        "math/deadline-1s.plan",
        "math/deadline-20ms.plan",
        "math/deadline.json",
        "math/power.json",
        "scripts/cadence.py",
        "scripts/power.py",
    }
    c.require(
        set(inputs) == expected
        and all(
            hashlib.sha256((ROOT / k).read_bytes()).hexdigest() == v
            for k, v in inputs.items()
        ),
        "timing source drift",
    )
    return data


def samples(runs):
    """Calculate costs independently of cadence.performance and count late calls."""
    for row in runs:
        m = row["interval"]
        interval = NS if m == "1s" else NS // 50
        slots = interval // 4000
        n = row["slots"] // slots
        waiting = reading = 0
        done = 0
        delay = []
        for j, (ask, start, end) in enumerate(row["reads"], 1):
            ready = j * interval + 27_000_000
            c.require(
                done <= ask <= start <= end and ready <= start, "clock or packet order"
            )
            done = end
            waiting += start - ask
            reading += end - start
            delay.append(max(0, ask - ready))
        c.require(n == len(delay) and row["slots"] == n * slots, "packet count")
        last = row["elapsed_ns"] - row["start_ns"]
        c.require(done <= row["finish_ns"] <= last, "clock order")
        yield {
            "grid": m,
            "startup": row["start_ns"],
            "nominal": n * interval,
            "wait": waiting,
            "read": reading,
            "other": last - waiting - reading,
            "tail": last - n * interval - 27_000_000,
            "total": row["elapsed_ns"],
            "extra": row["retrospective_ns"],
            "late": sum(v > 0 for v in delay),
            "calls": n,
            "p99": sorted(delay)[(99 * n - 1) // 100],
        }


def summarize(data):
    out = []
    signatures = []
    for case in data["conditions"]:
        name = case["tape"]["name"]
        statuses = [r["status"] for r in case["runs"]]
        c.require(len(set(statuses)) == 1, "report mixed decisions separately")
        stats = list(samples(case["runs"]))
        table = {}
        for mode in MODES:
            tests = [t for t in stats if t["grid"] == mode]
            c.require(len(tests) == 2, "paired trials missing")
            table[mode] = {k: MED(t[k] for t in tests) for k in tests[0] if k != "grid"}
            table[mode]["late_pc"] = (
                100 * sum(t["late"] for t in tests) / sum(t["calls"] for t in tests)
            )
            table[mode]["range"] = [
                min(t["total"] for t in tests),
                max(t["total"] for t in tests),
            ]
            rows = [r for r in case["runs"] if r["interval"] == mode]
            c.require(
                rows[0]["trace_chain"] == rows[1]["trace_chain"], "different repeat"
            )
            signatures.append(
                (
                    case["tape"],
                    mode,
                    rows[0]["certificate_sha256"],
                    rows[0]["trace_chain"],
                )
            )
        diff = []
        for j in (0, 2):
            x = {r["grid"]: r["total"] for r in stats[j : j + 2]}
            diff.append(x["1s"] - x["20ms"])
        c.require(
            diff == data["summary"][name]["paired_elapsed_savings_ns"],
            "paired difference",
        )
        out.append(
            {
                "load": LOAD[data["series"]],
                "name": NAMES[name],
                "metrics": table,
                "diff": diff,
                "status": statuses[0],
            }
        )
    return out, signatures


def read_all():
    rows = []
    prior = None
    for mode in c.SERIES:
        group, keys = summarize(read_clock(mode))
        c.require(prior is None or prior == keys, "different inputs between sessions")
        prior = keys
        rows.extend(group)
    return rows


def seconds(x):
    return f"{x / NS:.3f}"


def markdown(rows):
    lines = [
        "# Does a shorter decision interval deliver evidence sooner?",
        "",
        "These measurements use **synthetic time tags on one shared host**. The [design and seeds](cadence-design.md) were [committed before the full runs](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/79ce68b3d971fe2a764edef0c765527e44d2e193). All timing gates run against a monotone clock. The optical path, detector events and transport delay are modeled. Each pair reuses the same bytes, gates, fixed score, risk and full allowance. The verifier examines the fine grid every 5,000 slots and the coarse grid every 250,000 slots.",
        "",
        (
            "The [shared series](../results/cadence-shared.json.gz) ran during the four-worker numerical reproduction. "
            "The [second series](../results/cadence-after.json.gz) began after that background run finished. Other system workloads were uncontrolled."
        ),
        "This comparison has three distinct tapes. Repeating a tape measures software variability and cannot estimate honest success, an independent confidence interval or the 97.725% deadline.",
        "",
        "The [retained launch summary](../results/launch-order.json) uses local file modification times relative to the completion of the offline reproduction. The 24 start markers and completed rows agreed byte for byte with the two archives' input and result fields. From 6 to 15 offline batch files were written inside each first-series marker-to-row interval, and none inside the second-series intervals. These intervals include the retrospective audit and differ from the measured delivery intervals. The load labels are operator observations. File times cannot prove continuous contention or exclude unrecorded starts outside the retained directories.",
        "",
        "The gate controlled what reached the decoder. Python file buffering could fetch part of a later block into the input buffer. No later byte entered a scoring frame early. These records contain no descriptor positions. The [separate startup experiment](readiness-design.md) uses unbuffered reads and checks the descriptor at every block. The [retrospective read-time check](outages.md#testing-the-example-against-recorded-reads) examines what the older return timestamps imply.",
        "",
        "## Paired differences in seconds",
        "",
        "Each signed value subtracts the 20 ms duration from the one-second duration. Positive values favor more frequent looks. Two pairs per tape give the displayed range and median. For the all-zero control the duration ends in a timeout. Its acceptance time is infinite. A pass in either of these synthetic profiles has no physical meaning.",
        "",
        "| Host | Tape | Result | Acquisition difference | First pair | Second pair | Median | Range |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in rows:
        y = item["metrics"]
        a, b = item["diff"]
        acq = y["1s"]["nominal"] - y["20ms"]["nominal"]
        lines.append(
            f"| {item['load']} | {item['name']} | {item['status']} | {seconds(acq)} | {seconds(a)} | {seconds(b)} | {seconds(MED([a, b]))} | {seconds(min(a, b))} to {seconds(max(a, b))} |"
        )
    lines.extend(
        [
            "",
            "## From launch to process exit",
            "",
            "Entries are median seconds. Start covers process launch, loading, registration and allocation. This uses a precomputed fixed score with no new calibration. From the acquisition origin the concurrent checker overlaps the stream. Each block becomes available after its last nominal slot plus 0.027 s of transit. Tail includes any accumulated backlog beyond this final release, completion of independent Python checking and process exit. Total equals start plus nominal acquisition plus transit plus tail up to rounding. JS is a separate retrospective check against the original generated file and is excluded from total.",
            "",
            "| Host | Tape | Look | Start | Nominal | Tail | Total | Total range | JS |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for item in rows:
        for m in MODES:
            r = item["metrics"][m]
            values = " | ".join(
                seconds(r[k]) for k in ("startup", "nominal", "tail", "total")
            )
            lo, hi = r["range"]
            lines.append(
                f"| {item['load']} | {item['name']} | {m} | {values} | {seconds(lo)} to {seconds(hi)} | {seconds(r['extra'])} |"
            )
    lines.extend(
        [
            "",
            "## Queueing and reads",
            "",
            "This is another decomposition of the same elapsed times. From the acquisition origin, wait covers the interval between asking for a block and accessing it. Read covers the file read itself. Other includes Python work, concurrent checking, scheduling delays and exit. These are wall intervals. No CPU attribution follows from them. The late fraction pools both runs at that interval. A read request is late if it starts after the programmed release. P99 is the median of the two within-run nearest-rank 99th percentiles of nonnegative request lateness.",
            "",
            "| Host | Tape | Look | Wait, s | Read, s | Other, s | Late requests | P99, ms |",
            "|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for item in rows:
        for m in MODES:
            r = item["metrics"][m]
            values = " | ".join(seconds(r[k]) for k in ("wait", "read", "other"))
            lines.append(
                f"| {item['load']} | {item['name']} | {m} | {values} | {r['late_pc']:.2f}% | {r['p99'] / 1e6:.2f} |"
            )
    lines.extend(
        [
            "",
            "Every synthetic tape schedules 60 million 38-byte records. The feedback controller produced 75 seconds of common zero responses using past scores. The all-zero control lies outside the outage guarantee. A fresh trial on laboratory hardware would need independent timing, calibrated equipment, authenticated records and matched success. These software timings do not replace the [earlier empirical comparisons](results.md).",
            "",
            "Run `python3 -I scripts/host_tables.py --check` to rederive the tables. Use `python3 -I scripts/cadence.py --check results/cadence-*.json.gz --replay` with NumPy 2.3.5 and Node 18+ to regenerate the tag recordings and all distinct decisions without clock delays. Fresh wall-clock observations will vary. Original inputs and histories are checked for consistency, without claiming independent authentication of the host clock.",
        ]
    )
    return "\n".join(lines) + "\n"


def typeset(rows):
    c.require(len(rows) == 6, "incomplete timing series")
    lines = [
        r"\begin{center}",
        r"\small",
        r"\begin{tabular}{@{}llrrrr@{}}",
        r"\toprule",
        r" & & \multicolumn{2}{c}{Median time (s)} & \multicolumn{2}{c}{Savings (s)}\\",
        r"Series & Tape & 1 s & 20 ms & Pair 1 & Pair 2\\",
        r"\midrule",
    ]
    for index, row in enumerate(rows):
        if index == 3:
            lines.append(r"\addlinespace")
        a, b = (row["metrics"][m]["total"] for m in MODES)
        cells = [row["load"], row["name"], *map(seconds, (a, b, *row["diff"]))]
        lines.append(" & ".join(cells) + r"\\")
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{center}"])
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rows = read_all()
    text = markdown(rows)
    table = typeset(rows)
    if a.check:
        c.require(text.encode() == OUT.read_bytes(), "regenerate host-measurements.md")
        c.require(table.encode() == TEX.read_bytes(), "regenerate launches.tex")
    else:
        OUT.write_bytes(text.encode())
        TEX.write_bytes(table.encode())
    print("Verified paired timing records for", 4 * len(rows), "launches")


if __name__ == "__main__":
    main()
