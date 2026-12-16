"""Build a portable interactive view using only frozen-result summaries and CDF steps."""

import argparse
import csv
import gzip
import json
from pathlib import Path


def contents(source):
    raw = json.loads((source / "simulation.json").read_text())
    data = {}
    for k, v in raw.items():
        data[k] = {"n": v["instances"], "profiles": {}}
        for method, row in v["methods"].items():
            selected = data[k]["profiles"][method] = {}
            for case in ("warm", "cold", "shared32", "pipeline"):
                if case not in row["time"]:
                    continue
                times = row["time"][case]
                selected[case] = {
                    "time": times["q"],
                    "ci": times.get("ci"),
                    "failed": row["timeout"],
                    "mean": times["mean_spent"],
                    "points": [],
                }
    with gzip.open(source / "elapsed.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            key = row["arm"] + "_" + row["regime"]
            n = data[key]["n"]
            if row["case"] not in data[key]["profiles"][row["method"]]:
                continue
            dest = data[key]["profiles"][row["method"]][row["case"]]["points"]
            dest.append(
                [
                    float(row["elapsed_s"]),
                    int(row["accepted"]),
                    round(float(row["cluster_lo"]) * n),
                    round(float(row["cluster_hi"]) * n),
                ]
            )
    for key, sub in data.items():
        for m, profile in sub["profiles"].items():
            for case, stats in profile.items():
                series = stats["points"]
                if not series or series[-1][1] + stats["failed"] != sub["n"]:
                    raise ValueError(f"count mismatch {key}/{m}/{case}")
                threshold = next(
                    (x for x, y, _, _ in series if y / sub["n"] >= 0.97725), None
                )
                if stats["time"] != threshold:
                    raise ValueError((key, m, case, threshold, stats["time"]))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path, nargs="?", default=Path("results"))
    parser.add_argument("--out", type=Path, default=Path("output/report.html"))
    args = parser.parse_args()
    payload = json.dumps(contents(args.folder), separators=(",", ":"), allow_nan=False)
    template = Path("scripts/report.html.in").read_text()
    if template.count("__STUDY__") != 1 or "<" in payload:
        raise SystemExit("bad template or data")
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(template.replace("__STUDY__", payload))
