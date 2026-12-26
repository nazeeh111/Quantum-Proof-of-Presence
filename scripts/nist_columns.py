"""Recheck the NIST processed optical columns without imputing any records."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import optical as frozen
from scripts.optical import require

ROWS = 6_000_000
MASKS = [32, 112, 248, 508]
CREDIT = "National Institute of Standards and Technology. September 2015. Derived column and optical load calculations, 26 December 2026 UTC. No endorsement."
NOTICE = "File_Folder_Descriptions_Addendum_2017_02.pdf"
NOTICE_SHA = "4612b2e223f8bc6e5e88ff151c29fa45be6b381a6c79bd8836d6d56ec1d5cf28"
REPORT = ROOT / "results/nist-columns.json"
PINS = ROOT / "data/nist-columns.json"
BLIND_REPORT = ROOT / "results/nist-blind.json"
BLIND_PINS = ROOT / "data/nist-blind.json"


def checked(group, key, category):
    """Follow only internal hard links to expected, self-contained objects."""
    import h5py

    require(isinstance(group.get(key, getlink=True), h5py.HardLink), "unsafe link")
    x = group[key]
    if category == "group":
        require(isinstance(x, h5py.Group), "not a station")
        return x
    require(
        isinstance(x, h5py.Dataset)
        and x.dtype.str == category
        and not x.is_virtual
        and not x.external,
        "unrecognized data",
    )
    plist = x.id.get_create_plist()
    require(
        all(
            plist.get_filter(i)[0] == h5py.h5z.FILTER_DEFLATE
            for i in range(plist.get_nfilters())
        ),
        "unrecognized filter",
    )
    return x


def layout(group, *, blind=False):
    a = checked(group, "settings", "|u1")
    b = checked(group, "clicks", "<u2")
    # The two later releases use unsigned 64-bit words for this column.
    c = checked(group, "badSyncInfo", "<u8" if blind else "<i8")
    require(
        a.ndim == b.ndim == 1
        and c.ndim == 2
        and c.shape[0] == 4
        and max(a.size, b.size) <= 500_000_000
        and c.shape[1] <= 1_000_000,
        "shape",
    )
    return a, b, c


def remeasure(arrays, reference):
    """Use direct bit tests and comparisons, independent of the frozen histograms."""
    import numpy as np

    a, b, c = arrays
    invalid = hashlib.sha256()
    hist = {}
    first = None
    blocks = []
    for lo in range(0, len(a), ROWS):
        x = a[lo : lo + ROWS]
        flags = np.nonzero((x != 1) & (x != 2))[0] + lo
        if flags.size:
            invalid.update(flags.astype("<i8").tobytes())
            if first is None:
                first = int(flags[0])
        # Count the two valid codes directly and preserve the full invalid alphabet.
        for k in (1, 2):
            hist[str(k)] = hist.get(str(k), 0) + int(np.count_nonzero(x == k))
        if flags.size:
            rare, counts = np.unique(x[flags - lo], return_counts=True)
            for k, n in zip(rare, counts, strict=True):
                hist[str(k)] = hist.get(str(k), 0) + int(n)
        blocks.append([len(x), len(flags)])
    hist = {k: v for k, v in hist.items() if v}
    loads = []
    for lo in range(0, len(b), ROWS):
        y = b[lo : lo + ROWS]
        loads.append(
            [
                len(y),
                int(np.count_nonzero(y)),
                *[int(np.count_nonzero(y & m)) for m in MASKS],
            ]
        )
    # Keep duplicates, source order and signedness, including a possible high bit.
    idx = c[0, :]
    independent = {
        "settings": len(a),
        "settings_histogram": hist,
        "first_invalid_setting": first,
        "click_words": len(b),
        "nonzero_words": sum(r[1] for r in loads),
        "pulse_masks": {
            str(m): sum(r[j] for r in loads) for j, m in enumerate(MASKS, 2)
        },
        "reported_sync_anomalies": len(idx),
        "minimum_reported_sync_index": int(min(map(int, idx))) if len(idx) else None,
    }
    require(independent == reference, "independent station totals differ")
    return {
        "totals": independent,
        "settings_blocks": blocks,
        "click_blocks": loads,
        "invalid_index_sha256": invalid.hexdigest(),
        "sync_index_sha256": hashlib.sha256(idx.tobytes()).hexdigest(),
    }


def reasons(stations):
    totals = [v["totals"] for v in stations.values()]
    issues = []
    if len({t[k] for t in totals for k in ("settings", "click_words")}) != 1:
        issues.append("unequal-column-lengths")
    if any(t["first_invalid_setting"] is not None for t in totals):
        issues.append("unresolved-setting")
    if any(t["reported_sync_anomalies"] for t in totals):
        issues.append("sync-anomalies")
    return issues


def one(folder, record, *, blind=False):
    os.environ["HDF5_PLUGIN_PRELOAD"] = "::"
    import h5py

    path = folder / record["file"]
    require(not path.is_symlink(), "source link")
    frozen.pinned(path, record["sha256"], record["bytes"])
    with h5py.File(path, "r") as h:
        stations = {}
        for name in ("alice", "bob"):
            station = checked(h, name, "group")
            arrays = layout(station, blind=blind)
            stations[name] = remeasure(arrays, frozen.health(station))
    return {
        "sha256": record["sha256"],
        "stations": stations,
        "issues": reasons(stations),
        "eligible_for_qpv": False,
    }


def totals(station):
    t = station["totals"]
    for k, key, width in (
        ("settings_blocks", "settings", 2),
        ("click_blocks", "click_words", 6),
    ):
        rows = station[k]
        size = t[key]
        require(
            type(size) is int and size >= 0 and len(rows) == (size + ROWS - 1) // ROWS,
            "coverage",
        )
        for j, row in enumerate(rows):
            require(
                len(row) == width
                and all(type(x) is int and 0 <= x <= row[0] for x in row)
                and row[0] == min(ROWS, size - j * ROWS),
                "block",
            )
    hist = t["settings_histogram"]
    bad = sum(n for k, n in hist.items() if k not in ("1", "2"))
    require(
        all(
            str(int(k)) == k and 0 <= int(k) < 256 and type(n) is int and n > 0
            for k, n in hist.items()
        )
        and sum(hist.values()) == t["settings"],
        "setting totals",
    )
    require(
        sum(row[1] for row in station["settings_blocks"]) == bad, "invalid settings"
    )
    first = t["first_invalid_setting"]
    if bad:
        j = next(j for j, r in enumerate(station["settings_blocks"]) if r[1])
        require(
            type(first) is int
            and j * ROWS <= first < min((j + 1) * ROWS, t["settings"]),
            "first invalid",
        )
    else:
        require(first is None, "unexpected invalid setting")
    n = t["reported_sync_anomalies"]
    require(
        type(n) is int
        and n >= 0
        and (
            type(t["minimum_reported_sync_index"]) is int
            if n
            else t["minimum_reported_sync_index"] is None
        ),
        "sync report",
    )
    for k, count in (("invalid_index_sha256", bad), ("sync_index_sha256", n)):
        h = station[k]
        require(
            len(h) == 64
            and bytes.fromhex(h).hex() == h
            and (h == hashlib.sha256().hexdigest()) == (count == 0),
            "index commitment",
        )
    rows = station["click_blocks"]
    require(all(r[2] <= r[3] <= r[4] <= r[5] <= r[1] for r in rows), "nested masks")
    require(sum(r[1] for r in rows) == t["nonzero_words"], "click accounting")
    require(
        {str(m): sum(r[i] for r in rows) for i, m in enumerate(MASKS, 2)}
        == t["pulse_masks"],
        "mask totals",
    )


def audit(result, records):
    require(
        result["credit"] == CREDIT
        and result["rows_per_block"] == ROWS
        and result["masks"] == MASKS,
        "conventions",
    )
    require(list(result["files"]) == [r["file"] for r in records], "source order")
    for row in records:
        f = result["files"][row["file"]]
        require(
            f["sha256"] == row["sha256"] and f["eligible_for_qpv"] is False, "identity"
        )
        stations = f["stations"]
        require(
            set(stations) == {"alice", "bob"} and f["issues"] == reasons(stations),
            "faults",
        )
        for s in stations.values():
            totals(s)
        if f["sha256"] in (frozen.MEASURE, frozen.TRAIN):
            earlier = (
                json.loads((ROOT / "results/nist-0343.json").read_bytes())
                if f["sha256"] == frozen.MEASURE
                else json.loads((ROOT / "results/optical.json").read_bytes())[
                    "training_03_31"
                ]
            )
            require(
                {
                    "station": {k: v["totals"] for k, v in stations.items()},
                    "sha256": f["sha256"],
                    "record_faults": f["issues"],
                    "eligible_for_qpv": False,
                }
                == earlier,
                "earlier frozen result",
            )


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--source", type=Path)
    p.add_argument("--save", type=Path)
    p.add_argument(
        "--blind",
        action="store_true",
        help="use the two previously blind 2015 files, with unsigned sync indices",
    )
    a = p.parse_args()
    pins, report = (BLIND_PINS, BLIND_REPORT) if a.blind else (PINS, REPORT)
    records = json.loads(pins.read_bytes())
    if a.source:
        frozen.pinned(a.source / NOTICE, NOTICE_SHA, 49394)
        files = {}
        for row in records:
            files[row["file"]] = one(a.source, row, blind=a.blind)
            print(row["file"], files[row["file"]]["issues"], flush=True)
        data = {
            "credit": CREDIT,
            "rows_per_block": ROWS,
            "masks": MASKS,
            "files": files,
        }
    else:
        require(not a.save, "original files required")
        data = json.loads(report.read_bytes())
    audit(data, records)
    raw = (json.dumps(data, indent=2) + "\n").encode()
    if a.save:
        with a.save.open("xb") as file:
            file.write(raw)
    else:
        require(raw == report.read_bytes(), "report changed")
    print(
        "NIST column checks passed." if a.source else "NIST summary accounting only.",
        "No position evidence.",
    )


if __name__ == "__main__":
    main()
