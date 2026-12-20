"""Cross-check local launch markers against the retained timing study.

The exported counts and relative seconds are descriptive. The filesystems
and timestamps are not authenticated. No absolute host timestamps are saved.
"""

import argparse
import json
import sys
from bisect import bisect_left
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import cadence
from scripts.host_tables import read_clock

DEST = ROOT / "results/launch-order.json"
NEED = cadence.require
SEC = 10**9


def crosscheck(offline, folders):
    done = offline / "complete.json"
    certified = json.loads((ROOT / "results/certificates.json").read_bytes())
    NEED(
        json.loads(done.read_bytes())["digests"]["certificates"]
        == certified["root_sha256"],
        "unmatched offline receipt",
    )
    origin = done.stat().st_mtime_ns
    batch = sorted(path.stat().st_mtime_ns for path in offline.glob("*.part"))
    NEED(len(batch) == 1216 and batch[-1] <= origin, "incomplete offline checkpoints")
    all_rows = []
    previous = 0
    for series, folder in zip(cadence.SERIES, folders, strict=True):
        NEED(
            (folder / "timing.json.gz").read_bytes()
            == (ROOT / f"results/cadence-{series}.json.gz").read_bytes(),
            "different time archive",
        )
        dataset = read_clock(series)
        names = {"spec.json", "timing.json.gz"}
        NEED(
            (folder / "spec.json").read_bytes()
            == cadence.encode({"series": series, "runtime": dataset["runtime"]}),
            "different enrollment",
        )
        for case in dataset["conditions"]:
            for j, row in enumerate(case["runs"]):
                name = case["tape"]["name"] + "-" + str(j)
                a = folder / (name + ".started")
                b = folder / (name + ".json")
                names.update((a.name, b.name))
                NEED(
                    a.read_bytes()
                    == cadence.encode(
                        {"tape": case["tape"], "interval": row["interval"]}
                    ),
                    "different marker",
                )
                NEED(b.read_bytes() == cadence.encode(row), "different launch")
                s, t = a.stat().st_mtime_ns, b.stat().st_mtime_ns
                NEED(previous <= s <= t, "launch order")
                previous = t
                all_rows.append(
                    [
                        series,
                        name,
                        (s - origin) // SEC,
                        (t - origin) // SEC,
                        bisect_left(batch, t) - bisect_left(batch, s),
                    ]
                )
        NEED(
            {p.name for p in folder.iterdir() if not p.name.startswith(".")} == names,
            "unmatched files",
        )
    return all_rows


def report(rows):
    """Verify release ordering of the reported summary, including all starts."""
    names = []
    for mode in cadence.SERIES:
        data = read_clock(mode)
        for case in data["conditions"]:
            names.extend(
                (mode, case["tape"]["name"] + "-" + str(i))
                for i in range(len(case["runs"]))
            )
    NEED(len(rows) == len(names) == 24, "partial record")
    prior = None
    for key, row in zip(names, rows, strict=True):
        series, name, s, t, k = row
        NEED(
            (series, name) == key and all(type(x) is int for x in (s, t, k)),
            "name or type",
        )
        NEED((prior is None or prior <= s) and s < t, "time reversal")
        NEED(
            (t < 0 and k > 0) if series == "shared" else (s > 0 and k == 0),
            "series classification",
        )
        prior = t
    NEED(sum(v[4] for v in rows) <= 1216, "batch count")
    return {
        "scope": "Operator-reported local file times, no attestation. Window includes retrospective audit.",
        "origin": "completion file of the 1216-batch offline regeneration",
        "fields": [
            "series",
            "launch",
            "marker_relative_second_floor",
            "row_relative_second_floor",
            "batch_files_written_during_interval",
        ],
        "rows": rows,
        "archives_sha256": {
            m: cadence.digest((ROOT / f"results/cadence-{m}.json.gz").read_bytes())
            for m in cadence.SERIES
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, nargs=3, metavar=("OFFLINE", "SHARED", "AFTER")
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.source and not args.check:
        parser.error(
            "give --source OFFLINE SHARED AFTER, or --check to verify the released summary"
        )
    if args.source:
        rows = crosscheck(args.source[0], args.source[1:])
    else:
        rows = json.loads(DEST.read_bytes())["rows"]
    record = json.dumps(report(rows), indent=2) + "\n"
    if args.check:
        NEED(record.encode() == DEST.read_bytes(), "different timing chronology")
        print(
            "Matched 24 original markers and rows."
            if args.source
            else "Checked the ordering summary and archive identities. Original marker times unavailable in report-only mode."
        )
    else:
        print(record, end="")


if __name__ == "__main__":
    main()
