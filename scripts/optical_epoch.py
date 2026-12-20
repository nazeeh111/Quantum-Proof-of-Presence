"""Document and reproduce the nonzero counter epoch in the 2015 click export.

The unchanged original reader must reject the export. Keep every click and
preserve integer-second boundaries. The relative split is exploratory.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import optical as o


def base_tick(origins):
    t = min(origins)
    o.require(type(t) is int and t >= 0, "invalid tick origin")
    return t // o.TICKS * o.TICKS


def rebase(t, base):
    o.require(
        0 <= base <= int(t.min()) and int(t.max()) - base < 3601 * o.TICKS,
        "relative timebase",
    )
    return t - base


def events(path):
    import numpy as np

    try:
        o.event_load(path)
    except ValueError as exc:
        o.require(str(exc) == "bad clock extent", "unexpected original error")
    else:
        raise ValueError("original epoch discrepancy was not detected")
    with np.load(path, allow_pickle=False) as z:
        marks = {
            name: tuple(
                z[name + "_" + k]
                for k in ("click_t", "click_setting", "click_delay", "pps_t")
            )
            for name in o.STATIONS
        }
        o.require(
            z["seconds_per_timetag"].item() == 1 / o.TICKS
            and z["max_seconds"].item() == 3600,
            "time metadata",
        )
        offset = int(z["offset_counts"].item())
    base = base_tick([int(b.min()) for t, _, _, p in marks.values() for b in (t, p)])
    result = {}
    for station, (ticks, a, d, pps) in marks.items():
        o.require(
            ticks.shape == a.shape == d.shape
            and ticks.ndim == pps.ndim == 1
            and [b.dtype.str for b in (ticks, a, d, pps)]
            == ["<u8", "|u1", "<u8", "<u8"],
            "mark schema",
        )
        t = rebase(ticks, base)
        p = rebase(pps, base)
        intervals = np.diff(p.astype(np.int64))
        o.require(
            np.array_equal(t + base, ticks) and np.array_equal(p + base, pps),
            "counter lost",
        )
        r = {
            "count": len(t),
            "pps_records": len(pps),
            "reversals": int((t[1:] < t[:-1]).sum()),
            "pps_reversals": int((intervals < 0).sum()),
            "pps_gaps_over_1_5s": int((intervals > 3 * o.TICKS // 2).sum()),
            "pps_largest_gap_ticks": int(intervals.max()),
            "initial": o.ranges(t, a, d, 0, 60 * o.TICKS),
            "later": o.ranges(t, a, d, 60 * o.TICKS, 3601 * o.TICKS),
        }
        # Cross-check every one-minute aggregate and peak from absolute ticks,
        # without subtracting the base from individual observations.
        for key, left in (("initial", 0), ("later", 60)):
            answer = r[key]
            right = 60 if key == "initial" else 3601
            raw = ticks[
                (ticks >= base + left * o.TICKS) & (ticks < base + right * o.TICKS)
            ]
            o.require(len(raw) == answer["events"] > 0, "absolute segment")
            for width, expected in (
                (o.TICKS, "peak_per_second"),
                (o.TICKS // 1000, "peak_per_millisecond"),
            ):
                b = raw // width
                o.require(not np.any(b[1:] < b[:-1]), "unsorted input")
                changes = np.flatnonzero(b[1:] != b[:-1]) + 1
                peak = int(np.diff(np.r_[0, changes, len(b)]).max())
                o.require(peak == answer[expected], "absolute histogram")
            boundaries = base + o.TICKS * np.arange(left, right, 60, dtype=np.uint64)
            starts = np.searchsorted(raw, boundaries)
            totals = np.diff(np.r_[starts, len(raw)]).tolist()
            o.require(
                answer["per_minute"] == totals[: len(answer["per_minute"])]
                and sum(totals) == len(raw),
                "minute totals",
            )
        result[station] = r
    return {
        "sha256": o.EVENTS,
        "ticks_per_second": o.TICKS,
        "offset_metadata_ticks": offset,
        "original_reader": "REJECTED bad clock extent",
        "counter_origin_ticks": base,
        "relative_segments": "exploratory after epoch rejection",
        "station": result,
        "eligible_for_qpv": False,
        "complete_setting_sequence": False,
    }


def audit(data):
    o.audit(data)
    x = data["click_export_03_43"]
    o.require(
        x["original_reader"] == "REJECTED bad clock extent"
        and x["counter_origin_ticks"] % o.TICKS == 0
        and x["counter_origin_ticks"] > 3601 * o.TICKS,
        "epoch",
    )
    for r in x["station"].values():
        o.require(r["reversals"] == 0 and r["pps_reversals"] == 0, "order")
        o.require(
            r["initial"]["first_tick"] < 60 * o.TICKS <= r["later"]["first_tick"]
            and r["later"]["last_tick"] < 3601 * o.TICKS,
            "relative time",
        )
        o.require(r["pps_gaps_over_1_5s"] < r["pps_records"], "pulse gap accounting")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path)
    ap.add_argument("--save", type=Path)
    a = ap.parse_args()
    path = ROOT / "results/optical.json"
    if a.source:
        data = {
            "credit": "National Institute of Standards and Technology. 2015 Bell tests, 18 September. Diagnostic processing 2026-12-20 UTC.",
            "training_03_31": o.hdf(a.source / "train.hdf5", True),
            "click_export_03_43": events(a.source / "click2015.npz"),
        }
        audit(data)
        if a.save:
            with a.save.open("x") as f:
                json.dump(data, f, sort_keys=True, indent=2)
                f.write("\n")
        else:
            o.require(data == json.loads(path.read_bytes()), "changed source result")
    else:
        o.require(not a.save, "provide original sources")
        data = json.loads(path.read_bytes())
        audit(data)
    t = data["click_export_03_43"]
    print(
        t["original_reader"],
        "base",
        t["counter_origin_ticks"],
        "clicks",
        sum(r["count"] for r in t["station"].values()),
        "raw checked" if a.source else "summary audit only",
    )


if __name__ == "__main__":
    main()
