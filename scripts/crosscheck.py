"""Cross-check a fixed spread of held-out batch decisions with actual streaming and certificates."""

import argparse
import csv
import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, require, verify, wire
from qpv.models import day
from qpv.policies import policies
from qpv.study import ARMS, DAYS, ENVIRONMENTS, GROUPS, METHODS, SEED


def run(trace, output):
    design = json.loads((ROOT / "data/policy.json").read_text())
    with gzip.open(trace, "rt") as f:
        rows = {
            (r["arm"], r["scenario"], int(r["day"]), int(r["instance"])): r
            for r in csv.DictReader(f)
        }
    report = []
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as folder:
        a, t, c = [Path(folder) / k for k in "atc"]
        for arm in ARMS:
            for scenario in ENVIRONMENTS:
                for index, position in ((0, 0), (DAYS - 1, GROUPS - 1)):
                    key = arm, scenario, index, position
                    row = rows[key]
                    records = day(SEED, index, arm, scenario, GROUPS)
                    tr, bins, faults, cal = next(
                        r for i, r in enumerate(records) if i == position
                    )
                    require(
                        int(row["cal_s"]) == cal and int(row["outages"]) == faults,
                        "clock or fault mismatch",
                    )
                    plans = policies(arm, tr, design)
                    plans["minute_looks"] = {**plans["range_adapt"], "block": 15000000}
                    for name in METHODS:
                        p = plans[name]
                        freq = (
                            bins
                            if name != "minute_looks"
                            else bins.reshape(-1, 60, 32).sum(axis=1)
                        )
                        a.write_bytes(wire(p))
                        with t.open("wb") as out:
                            cert = verify(p, ((b.tolist(), None) for b in freq), out)
                        c.write_bytes(wire(cert))
                        verified = check.check(a, t, c, pin=digest(wire(p)))
                        step = (
                            verified["consumed"] // 250000
                            if verified["status"] == "CROSSING"
                            else 0
                        )
                        choices = [
                            json.loads(line)["choice"]
                            for line in t.read_bytes().splitlines()
                        ]
                        changes = sum(
                            i != j for i, j in zip(choices, choices[1:], strict=False)
                        )
                        require(
                            step == int(row[name])
                            and changes == int(row[name + "_changes"]),
                            "decision drift " + str((key, name)),
                        )
                        report.append([*key, name, step, changes, cert["chain_sha256"]])
                    print(
                        arm,
                        scenario,
                        index,
                        position,
                        "checked",
                        len(METHODS),
                        flush=True,
                    )
    output.write_text(
        json.dumps(
            {
                "columns": [
                    "arm",
                    "scenario",
                    "day",
                    "instance",
                    "method",
                    "stop_or_zero_s",
                    "changes",
                    "chain_sha256",
                ],
                "checks": report,
            },
            indent=2,
        )
        + "\n"
    )
    print("independent certificate checks", len(report), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    run(args.trace, args.output)
