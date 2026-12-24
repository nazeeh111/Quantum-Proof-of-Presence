"""Replay the signed-source timing study without enrolling a new request."""

import argparse
import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require, wire
from scripts import family, ingest_clock, recorded_replay
from scripts import ingest_stats as stats

LOG = "fe727ab66309c2d0cb975915e4f4e6440e151fba0aa8c0c006f5416167fddca0"
RESULT = "5da1f2d3ada807b1dfdd00ead7894dd27f5a1c3f9d0cb5ca4c7d35122937511d"
BILLION = 10**9


def interval(s):
    """Enclose both clocks independently of the study monitor."""
    a, b = sorted([s["utc_elapsed_ns"], s["receipt_ns"]])
    e = 1_000_000 - (-b // 10_000)
    return max(a - e, 0), b + e


def reconcile(rows, summary):
    """Additional checks specific to the intact 512-group release."""
    require(
        len(rows) == summary["n"] == 512 and not summary["retired"],
        "release population",
    )
    certain = {}
    for name in stats.ARMS:
        records = [p["services"][name] for p in rows]
        require(
            all(v["identity"]["status"] == "CROSSING" for v in records),
            "missing acceptance",
        )
        windows = [interval(v) for v in records]
        certain[name] = windows
        result = summary["arms"][name]
        rank = (len(windows) * 3909 + 3999) // 4000
        require(
            rank == summary["rank"] == 501
            and [sorted(col)[rank - 1] for col in zip(*windows, strict=True)]
            == result["target_ns"],
            "rank discrepancy",
        )
        for t, low, high in result["grid"]:
            require(
                (
                    sum(h <= t * BILLION for _, h in windows),
                    sum(l <= t * BILLION for l, _ in windows),
                )
                == (low, high),
                "deadline count",
            )
        require(
            sum(result["cost_totals_ns"].values())
            == sum(r["receipt_ns"] for r in records),
            "elapsed decomposition",
        )
    for r in rows:
        s = r["services"]
        require(
            wire(s["staged"]["identity"]) == wire(s["streamed"]["identity"]),
            "different answer",
        )
    minima = {}
    for a, b in stats.PAIRS:
        key = b + " minus " + a
        differences = [
            l - h for (_, h), (l, _) in zip(certain[a], certain[b], strict=True)
        ]
        m = summary["contrasts"][key]
        require(
            sum(d >= 100_000_000 for d in differences) == m["wins"]
            and sorted(differences)[255] == m["median_paired_lead_ns"][0],
            "paired receipt",
        )
        minima[key] = min(differences)
    return minima


def inspect():
    raw = recorded_replay.read_released(ingest_clock.ARCHIVE, LOG, 2_000_000)
    saved = recorded_replay.read_released(ingest_clock.SUMMARY, RESULT, 100_000)
    r = ingest_clock.audit(ingest_clock.ARCHIVE)
    require(saved == wire(r), "changed timing evidence")
    rows = json.loads(gzip.decompress(raw))["records"]
    minima = reconcile(rows, r)
    registered = family.signed_report(r, 1)
    strict = family.signed_report(r, 6)
    return r, registered, strict, minima


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--source",
        type=Path,
        help="recheck signatures, refit plans and check the raw inputs",
    )
    p.add_argument("--node", action="store_true", help="also use the JavaScript reader")
    p.add_argument(
        "--export", type=Path, help="new directory for the verified decisions"
    )
    a = p.parse_args()
    r, regular, strict, minima = inspect()
    base = ROOT / "build"
    base.mkdir(exist_ok=True)
    dest = a.export or Path(tempfile.mkdtemp(prefix="signed-", dir=base)) / "checked"
    decisions, _ = recorded_replay.audit(dest, a.source, a.node)
    print("Checked 2,048 delivery records. 512 groups, no timeouts or missing groups.")
    print(
        "Source signatures and raw inputs rechecked."
        if a.source
        else "Checked released counts and commitments. Supply --source to check original bytes."
    )
    print(
        "Arm             slots       empirical rank 501 (ns)      registered s   six-study s"
    )
    for method, name in recorded_replay.SIGNED.items():
        lo, hi = r["arms"][method]["target_ns"]
        text = []
        for report in (regular, strict):
            a1, b1 = report["open_left_s"][method]
            text.append(f"({a1}, {b1}]")
        print(
            f"{method:10s} {decisions[name][1]['consumed']:>11,d}      [{lo}, {hi}]  {text[0]:>12} {text[1]:>12}"
        )
    for key, claim in strict["comparisons"].items():
        d = claim["strict_lead_s"]
        msg = "inconclusive" if d is None else f"over {d} s"
        print(
            key,
            f"  target lead {msg}, 100 ms wins {claim['wins']}, observed minimum {minima[key]} ns",
        )
    print(
        "One two-party recording, copied return. Service time only. Physical premises unverified."
    )
    print("Reconstructed decisions", dest)


if __name__ == "__main__":
    main()
