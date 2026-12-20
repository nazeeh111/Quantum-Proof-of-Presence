"""Reconstruct fixed study clocks and first hits, without measured delays.

No retained receipt, interruption or inspection is optional.
"""

import argparse
import gzip
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, verify, wire
from scripts import fixed_clock as c
from scripts import fixed_stats as f
from scripts import paired_audit as audit
from scripts.paired_clock import tape_hash

LIMIT = 40_000_000


def read(path):
    if path.is_dir():
        profile = parse((path / "profile.json").read_bytes())
        return {"profile": profile, "rows": c.enrolled(path, profile["mode"])}
    with gzip.open(path, "rb") as z:
        b = z.read(LIMIT + 1)
    require(len(b) <= LIMIT, "oversized archive")
    doc = json.loads(b)
    require(wire(doc) == b and doc["profile"]["mode"] == "study", "encoding or control")
    return doc


def receipts(row):
    return row["partial"] if row.get("interrupted") else row["arms"]


def recover(row, plans):
    seen = receipts(row)
    if not seen:
        return
    source = c.source(row["seed"], row["index"], row["blocks"])
    if not row.get("interrupted"):
        require(tape_hash(source) == row["tape_sha256"], "tape changed")
    frames = audit.folded(source)
    traces = {}
    for name, result in seen.items():
        out = io.BytesIO()
        cert = verify(plans[name], iter(frames), out)
        require(
            cert["max_total_standard_robustness"] == 480
            and cert["risk_denominator"] == 1 << 64,
            "adversary or risk mismatch",
        )
        require(
            digest(wire(cert)) == result["certificate_sha256"]
            and digest(out.getvalue()) == result["trace_sha256"],
            "different evidence",
        )
        for k in ("frames", "status", "chain_sha256", "plan_sha256"):
            require(wire(cert[k]) == wire(result[k]), "different receipt field")
        traces[name] = out.getvalue()
    if "same_score" in traces and "coupled" in traces:
        require(
            traces["same_score"].startswith(traces["coupled"]), "raw prefix differs"
        )


def verify_row(row, mode, i):
    header = c.header(i, mode)
    require(wire({k: row[k] for k in header}) == wire(header), "enrollment")
    tick = {"session_utc_ns", "enroll_utc_ns"}
    if "enroll_utc_ns" in row:
        audit.ordered(row["session_utc_ns"], row["enroll_utc_ns"])
    seen = receipts(row)
    if row.get("interrupted"):
        required = set(header) | {"interrupted", "partial"}
        require(
            row["interrupted"] is True
            and (set(row) == required | tick or (set(row) == required and not seen))
            and set(seen) <= set(f.ARMS),
            "incomplete fields",
        )
    else:
        require(
            set(row)
            == set(header)
            | tick
            | {
                "arms",
                "tape_sha256",
                "generation_ns",
                "launch_ns",
                "end_ns",
                "launch_utc_ns",
                "end_utc_ns",
            }
            and set(seen) == set(f.ARMS),
            "missing arms or metadata",
        )
        audit.natural(row["generation_ns"])
        require(re.fullmatch("[a-f0-9]{64}", row["tape_sha256"]), "tape digest")
        audit.ordered(row["launch_ns"], row["end_ns"])
        audit.ordered(row["enroll_utc_ns"], row["launch_utc_ns"], row["end_utc_ns"])
    plans = c.templates(row["seed"], i, row["blocks"])
    audit.ordered(*(seen[n]["spawned_ns"] for n in row["order"] if n in seen))
    for name, r in seen.items():
        audit.timing(name, r, row["blocks"], row["fast"])
        require(
            r["fallback"] is False and r["plan_sha256"] == digest(wire(plans[name])),
            "policy",
        )
        if not row.get("interrupted"):
            audit.ordered(row["launch_ns"] + r["exited_ns"], row["end_ns"])
            audit.ordered(row["launch_utc_ns"] + r["utc_elapsed_ns"], row["end_utc_ns"])
    if {"same_score", "coupled"} <= seen.keys():
        a, b = seen["same_score"], seen["coupled"]
        require(
            a["frames"] >= b["frames"]
            and (a["status"] != "CROSSING" or b["status"] == "CROSSING"),
            "violation of pathwise order",
        )
    return plans


def inspect(doc, regenerate=False):
    require(set(doc) == {"profile", "rows"}, "archive fields")
    profile, rows = doc["profile"], doc["rows"]
    mode = profile["mode"]
    require(
        mode in c.MODES
        and set(profile)
        == {"mode", "host", "manifest", "compile_ns", "kernel", "kernel_sha256"}
        and profile["kernel"] in ("packed.dylib", "packed.so")
        and re.fullmatch("[a-f0-9]{64}", profile["kernel_sha256"])
        and profile["manifest"] == c.freeze(),
        "build identity",
    )
    audit.natural(profile["compile_ns"])
    last = None
    for i, row in enumerate(rows):
        plans = verify_row(row, mode, i)
        if last and "enroll_utc_ns" in row:
            audit.ordered(last["end_utc_ns"], row["enroll_utc_ns"])
            if row["session_utc_ns"] != last["session_utc_ns"]:
                audit.ordered(last["end_utc_ns"], row["session_utc_ns"])
            elif not row.get("interrupted"):
                audit.ordered(last["end_ns"], row["launch_ns"])
        if not row.get("interrupted"):
            last = row
        if regenerate:
            recover(row, plans)
            print("reconstructed", i, flush=True)
    if mode == "study":
        return f.review(rows, final=True)
    require(len(rows) == 1 and not rows[0].get("interrupted"), "missing control")
    return {n: [v["status"], v["frames"]] for n, v in receipts(rows[0]).items()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path, help="archive or completed study directory")
    cli.add_argument(
        "--regenerate", action="store_true", help="repeat all raw draws and decisions"
    )
    cli.add_argument(
        "--seal", type=Path, help="write new public archive, implies regeneration"
    )
    a = cli.parse_args()
    d = read(a.input)
    report = inspect(d, a.regenerate or a.seal is not None)
    if a.seal:
        require(a.input.is_dir() and d["profile"]["mode"] == "study", "study only")
        with (
            a.seal.open("xb") as out,
            gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0) as z,
        ):
            z.write(wire(d))
        require(read(a.seal) == d, "archive round trip")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
