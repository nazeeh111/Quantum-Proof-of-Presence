"""Protocol 2 day adapter. Provide complete canonical packed minute files and manifest."""

import argparse
import json
from collections import deque
from pathlib import Path

import numpy as np

from .core import digest, histogram, require, verify, wire
from .design import ROOT
from .policies import calibrate, policies


def load_inventory(path, strict=True):
    manifest = json.loads(path.read_text())
    require(set(manifest) == {"date", "records", "geometry"}, "day schema")
    expected = {"2024-09-20": 474, "2024-10-07": 420}
    records = manifest["records"]
    if strict:
        require(
            manifest["date"] in expected and len(records) == expected[manifest["date"]],
            "incomplete day",
        )
    seen = set()
    elapsed = last_n = 0
    g = manifest["geometry"]
    for i, r in enumerate(records):
        require(
            set(r) == {"index", "file", "sha256", "detector_error", "start_ps"},
            "record schema",
        )
        require(
            type(r["index"]) is int
            and r["index"] == i
            and type(r["start_ps"]) is int
            and type(r["detector_error"]) is bool
            and (i == 0 or r["start_ps"] > records[i - 1]["start_ps"]),
            "out of order or incomplete",
        )
        require(
            type(r["file"]) is str and r["file"] == f"{i:04d}.slots",
            "use a four-digit slot file",
        )
        raw = path.parent / r["file"]
        require(
            not raw.is_symlink()
            and raw.is_file()
            and 0 < raw.stat().st_size <= 20_000_000,
            "missing or invalid minute file",
        )
        if i:
            dt = last_n * g["period_ps"]
            slack = g["offset_ps"] + dt * g["drift_ppb"] // 10**9
            diff = r["start_ps"] - records[i - 1]["start_ps"]
            require(
                slack * 2 < g["period_ps"] and abs(diff - dt) <= slack,
                "gap or overlap between inventory files",
            )
            drift = g["offset_ps"] + elapsed * g["drift_ppb"] // 10**9
            require(
                abs(r["start_ps"] - records[0]["start_ps"] - elapsed) <= drift,
                "day clock drift outside envelope",
            )
        data = raw.read_bytes()
        last_n = len(data)
        elapsed += last_n * g["period_ps"]
        require(max(data) < 64, "bad packed slot")
        require(
            r["sha256"] not in seen and digest(data) == r["sha256"],
            "duplicate or corrupt record",
        )
        seen.add(r["sha256"])
    return manifest


def replay(directory, manifest, arm, design, out):
    """A chronological pass, precommitting each instance to a preceding calibration."""
    prior = deque(maxlen=10)
    records = manifest["records"]
    step = 2 if arm == "basic" else 4
    clock = manifest["geometry"]
    results = []

    def remember(row):
        if not row["detector_error"]:
            data = (directory / row["file"]).read_bytes()
            require(digest(data) == row["sha256"], "changed data")
            prior.append((row["sha256"], histogram(data)))

    index = 0
    while len(prior) < 10 and index < len(records):
        remember(records[index])
        index += 1
    require(index < len(records), "no test files")
    while index < len(records):
        rows = records[index : index + step]
        tr = calibrate(
            np.sum([r[1] for r in prior], axis=0), digest(wire([r[0] for r in prior]))
        )
        g = {**clock, "t0_ps": rows[0]["start_ps"]}
        g["window_ps"] = [g["t0_ps"] + dt for dt in clock["window_ps"]]
        available = sum((directory / r["file"]).stat().st_size for r in rows)
        expected = min(available, 60000000 if arm == "bounded" else 30000000)
        commitment = digest(wire({"calibration": tr.sha, "inventory": rows}))
        runs = policies(
            arm,
            tr,
            design,
            evidence="packed-replay",
            expected_slots=expected,
            source="prior-10-clean",
            job=f"{manifest['date']}-{arm}-{index}",
            geometry=g,
        )
        for name, p in runs.items():
            p["source_sha256"] = digest(wire([commitment, p["source_sha256"]]))
        location = out / str(index)
        location.mkdir(parents=True, exist_ok=False)
        merged = location / "block.slots"
        # Check clock consistency with a hard external tolerance, never squeeze away gaps.
        n = 0
        with merged.open("xb") as target:
            for r in rows:
                dt = n * g["period_ps"]
                slack = g["offset_ps"] + dt * g["drift_ppb"] // 10**9
                require(
                    abs(r["start_ps"] - g["t0_ps"] - dt) <= slack,
                    "gap or clock mismatch, requires new timing evidence",
                )
                data = (directory / r["file"]).read_bytes()
                require(
                    digest(data) == r["sha256"] and max(data) < 64, "test data invalid"
                )
                target.write(data)
                n += len(data)
        entry = {
            "first": index,
            "available": n,
            "test_files": len(rows),
            "detector_errors": sum(r["detector_error"] for r in rows),
            "fallback": tr.fallback,
            "results": {},
        }
        for name, p in runs.items():
            dst = location / name
            dst.mkdir()
            (dst / "plan.json").write_bytes(wire(p))
            from .core import packed_frames

            with merged.open("rb") as raw, (dst / "trace.jsonl").open("xb") as trace:
                c = verify(p, packed_frames(raw, p), trace)
            (dst / "certificate.json").write_bytes(wire(c))
            from check import check

            check(
                dst / "plan.json",
                dst / "trace.jsonl",
                dst / "certificate.json",
                merged,
                digest(wire(p)),
            )
            entry["results"][name] = {"status": c["status"], "prefix": c["consumed"]}
        results.append(entry)
        for row in rows:
            remember(row)
        index += len(rows)
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--swapped", action="store_true", help="secondary analysis")
    args = ap.parse_args()
    inventory = load_inventory(args.manifest)
    bounded = (inventory["date"] == "2024-10-07") != args.swapped
    arm = "bounded" if bounded else "basic"
    design = json.loads((ROOT / "data/policy.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "inventory.json").write_bytes(wire(inventory))
    results = replay(args.manifest.parent, inventory, arm, design, args.output)
    (args.output / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    print(len(results), "instances", arm)


if __name__ == "__main__":
    main()
