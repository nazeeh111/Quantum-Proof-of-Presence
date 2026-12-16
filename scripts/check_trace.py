"""No NumPy or production imports. Check pairing, grids and all first-order target calculations."""

import collections
import csv
import gzip
import json
import math
import sys
from pathlib import Path

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results")
buckets = collections.defaultdict(list)
with gzip.open(base / "simulation.csv.gz", "rt") as f:
    for row in csv.DictReader(f):
        arm = row.pop("arm")
        scenario = row.pop("scenario")
        data = {k: int(v) for k, v in row.items()}
        buckets[arm + "_" + scenario].append(data)
        horizon = 120 if arm == "basic" else 240
        if (
            data["day"] * 32 + data["instance"]
            != len(buckets[arm + "_" + scenario]) - 1
        ):
            raise ValueError("day ordering")
        if data["cal_s"] < 600 or data["cal_s"] % 60 or data["minute_looks"] % 60:
            raise ValueError("impossible clock")
        if not all(
            data[k] in (0, horizon) for k in ["paper_endpoint", "range_endpoint"]
        ):
            raise ValueError("early endpoint")

        def finish(k):
            return data[k] or math.inf

        for x, y in [
            ("paper_stop", "paper_endpoint"),
            ("range_fixed", "range_endpoint"),
            ("constant_ns_stop", "paper_stop"),
        ]:
            if finish(x) > finish(y):
                raise ValueError(f"failed dominance {x} over {y}")
        if (
            not data["range_adapt_changes"]
            and data["range_adapt"] != data["range_fixed"]
        ):
            raise ValueError("divergence without changes")
        if arm == "basic":
            cols = ["constant_adapt", "constant_ns", "constant_ns_tuned"]
            if (
                len({data[k] for k in cols}) != 1
                or data["constant_ns_stop"] != data["paper_stop"]
            ):
                raise ValueError("nonzero effect of a zero allowance")
        if data["outages"] > horizon // 60:
            raise ValueError("impossible number of outages")
        if not all(
            0 <= v <= horizon
            for k, v in data.items()
            if k not in ("cal_s", "day", "instance")
        ):
            raise ValueError("invalid prefix")
if len(buckets) != 6 or {len(a) for a in buckets.values()} != {2048}:
    raise ValueError("incomplete")
summary_path = base / "simulation.json"
summary = json.loads(summary_path.read_text()) if summary_path.is_file() else {}
for label, rows in buckets.items():
    print(
        label,
        "outages",
        sum(r["outages"] for r in rows),
        "fallbacks",
        sum(r["fallback"] for r in rows),
    )
    for k in [
        col.removesuffix("_changes") for col in rows[0] if col.endswith("_changes")
    ]:
        times = sorted(r[k] or math.inf for r in rows)
        q = times[math.ceil(97725 * len(rows) / 100000) - 1]
        failed = times.count(math.inf)
        switched = sum(r[k + "_changes"] > 0 for r in rows)
        if summary:
            record = summary[label]["methods"][k]
            if (failed, switched, q) != (
                record["timeout"],
                record["changed"],
                record["target_s"] or math.inf,
            ):
                raise ValueError("summary mismatch " + label + "/" + k)
        if k in [
            "paper_endpoint",
            "paper_stop",
            "constant_ns_tuned",
            "range_fixed",
            "range_adapt",
        ]:
            print(" ", k, "miss", failed, "target", q, "changed", switched)
if summary:
    count = 0
    with gzip.open(base / "elapsed.csv.gz", "rt") as f:
        prev = {}
        for row in csv.DictReader(f):
            key = (row["arm"] + "_" + row["regime"], row["method"], row["case"])
            t = float(row["elapsed_s"])
            hits = int(row["accepted"])
            if key in prev and (prev[key][0] > t or prev[key][1] > hits):
                raise ValueError("nonmonotonic curve")
            if hits / 2048 != float(row["fraction"]):
                raise ValueError("inconsistent unconditional denominator")
            prev[key] = (t, hits)
            count += 1
    print("checked", count, "projected curve points")
