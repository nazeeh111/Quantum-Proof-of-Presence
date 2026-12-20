"""NIST 2015 source compatibility and optical load. No reconstructed position scores."""

import argparse
import hashlib
import json
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRAIN = "c471ae6ebac7178d4a74d228872aee9ab2f54db85a1079fb94f2ec84c06f8e57"
MEASURE = "94af31f6f8cadda9ed21fdf1adb7d6154a05a33bba551c11619e5df70b800f06"
EVENTS = "66245906c0fa7f7f7b46bb9d8ffd9f4d1579ae1d737c87fb75e27b2cc4edb5b8"
TICKS = 12_800_000_000
STATIONS = ("alice", "bob")
MASKS = (32, 112, 248, 508)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(path, digest, size):
    h = hashlib.sha256()
    require(path.stat().st_size == size, "size")
    with path.open("rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    require(h.hexdigest() == digest, "digest")


def health(station):
    import numpy as np

    def dataset(key, width):
        ds = station[key]
        require(
            ds.dtype.itemsize == width
            and ds.dtype.kind in "ui"
            and not ds.external
            and not ds.is_virtual
            and ds.compression in (None, "gzip"),
            "HDF5 layout",
        )
        return ds

    settings = dataset("settings", 1)
    clicks = dataset("clicks", 2)
    bad = dataset("badSyncInfo", 8)
    require(
        len(bad.shape) == 2 and bad.shape[0] == 4 and settings.ndim == clicks.ndim == 1,
        "axes",
    )
    hist = np.zeros(256, dtype=np.int64)
    hit = np.zeros(65536, dtype=np.int64)
    first = len(settings)
    for j in range(0, len(settings), 1_000_000):
        block = settings[j : j + 1_000_000]
        hist += np.bincount(block, minlength=256)
        invalid = np.flatnonzero((block != 1) & (block != 2))
        if invalid.size:
            first = min(first, j + int(invalid[0]))
    for j in range(0, len(clicks), 1_000_000):
        hit += np.bincount(clicks[j : j + 1_000_000], minlength=65536)
    masks = np.arange(65536, dtype=np.uint32)
    return {
        "settings": len(settings),
        "settings_histogram": {str(i): int(n) for i, n in enumerate(hist) if n},
        "first_invalid_setting": None if first == len(settings) else first,
        "click_words": len(clicks),
        "nonzero_words": len(clicks) - int(hit[0]),
        "pulse_masks": {str(m): int(hit[(masks & m) != 0].sum()) for m in MASKS},
        "reported_sync_anomalies": bad.shape[1],
        "minimum_reported_sync_index": int(bad[0, :].min()) if bad.shape[1] else None,
    }


def hdf(path, training):
    os.environ["HDF5_PLUGIN_PRELOAD"] = "::"
    import h5py

    sha, size = (TRAIN, 87_774_101) if training else (MEASURE, 736_902_908)
    pinned(path, sha, size)
    with h5py.File(path, "r") as f:
        data = {station: health(f[station]) for station in STATIONS}
    flaws = []
    if len({r[k] for r in data.values() for k in ("settings", "click_words")}) != 1:
        flaws.append("unequal-column-lengths")
    if any(r["first_invalid_setting"] is not None for r in data.values()):
        flaws.append("unresolved-setting")
    if any(r["reported_sync_anomalies"] for r in data.values()):
        flaws.append("sync-anomalies")
    return {
        "sha256": sha,
        "station": data,
        "record_faults": flaws,
        "eligible_for_qpv": False,
    }


def ranges(ticks, settings, delay, lower, upper):
    import numpy as np

    selected = (ticks >= lower) & (ticks < upper)
    t = ticks[selected]
    a = settings[selected]
    d = delay[selected]
    answer = {
        "events": len(t),
        "settings": [int((a == k).sum()) for k in (0, 1)],
        "other_marks": int(((a != 0) & (a != 1)).sum()),
    }
    if not len(t):
        return answer
    # Half-open bins anchored to the file timebase. Cover up to the final observed
    # click, without adding a putative unobserved tail after that click.
    require(int(t.max()) < 3601 * TICKS, "outside export duration")
    observed = t.astype(np.int64) - lower
    per_sec = np.bincount(observed // TICKS)
    per_ms = np.bincount(observed // (TICKS // 1000))
    intervals = np.diff(observed)
    answer.update(
        first_tick=int(t[0]),
        last_tick=int(t[-1]),
        backwards=int((intervals < 0).sum()),
        ties=int((intervals == 0).sum()),
        largest_forward_gap_ticks=max(0, int(intervals.max())) if len(intervals) else 0,
        max_delay_ticks=int(d.max()),
        clock_bins=len(per_sec),
        empty_seconds=int((per_sec == 0).sum()),
        peak_per_second=int(per_sec.max()),
        peak_per_millisecond=int(per_ms.max()),
        per_minute=np.add.reduceat(per_sec, np.arange(0, len(per_sec), 60)).tolist(),
    )
    return answer


def event_load(path):
    import numpy as np

    pinned(path, EVENTS, 63_857_671)
    with path.open("rb") as source, zipfile.ZipFile(source) as z:
        require(
            len(z.infolist()) == 11
            and sum(i.file_size for i in z.infolist()) == 160_404_961,
            "NPZ extent",
        )
    data = {}
    with np.load(path, allow_pickle=False) as z:
        require(
            z["seconds_per_timetag"].item() == 1 / TICKS
            and z["max_seconds"].item() == 3600,
            "timebase",
        )
        offset = int(z["offset_counts"].item())
        for station in STATIONS:
            t, a, d, pps = (
                z[station + "_" + k]
                for k in ("click_t", "click_setting", "click_delay", "pps_t")
            )
            require(
                t.shape == a.shape == d.shape
                and t.ndim == pps.ndim == 1
                and [arr.dtype.str for arr in (t, a, d, pps)]
                == ["<u8", "|u1", "<u8", "<u8"],
                "mark schema",
            )
            # Never sort, pair by nearest timestamp or impute settings at missed trials.
            require(len(t) > 0 and int(t.max()) < 3601 * TICKS, "bad clock extent")
            data[station] = {
                "count": len(t),
                "pps_records": len(pps),
                "reversals": int((t[1:] < t[:-1]).sum()),
                "pps_reversals": int((pps[1:] < pps[:-1]).sum()),
                "initial": ranges(t, a, d, 0, 60 * TICKS),
                "later": ranges(t, a, d, 60 * TICKS, 3601 * TICKS),
            }
    return {
        "sha256": EVENTS,
        "ticks_per_second": TICKS,
        "offset_metadata_ticks": offset,
        "station": data,
        "eligible_for_qpv": False,
        "complete_setting_sequence": False,
    }


def summarize(folder):
    return {
        "credit": "National Institute of Standards and Technology. 2015 Bell tests, 18 September. Diagnostic processing 2026-12-20.",
        "training_03_31": hdf(folder / "train.hdf5", True),
        "click_export_03_43": event_load(folder / "click2015.npz"),
    }


def audit(data):
    training = data["training_03_31"]
    events = data["click_export_03_43"]
    require(training["sha256"] == TRAIN and events["sha256"] == EVENTS, "source pins")
    require(
        not training["eligible_for_qpv"]
        and not events["eligible_for_qpv"]
        and not events["complete_setting_sequence"],
        "attribution",
    )
    require(events["ticks_per_second"] == TICKS, "clock")
    for name in STATIONS:
        t = training["station"][name]
        require(
            sum(t["settings_histogram"].values()) == t["settings"]
            and t["click_words"] < t["settings"]
            and t["reported_sync_anomalies"] > 0,
            "incomplete training run",
        )
        require(
            t["click_words"] == t["minimum_reported_sync_index"] == 363
            and t["nonzero_words"] == 0,
            "mode-lock control",
        )
        require(all(t["pulse_masks"][str(m)] == 0 for m in MASKS), "pulse masks")
        r = events["station"][name]
        require(
            r["initial"]["events"] + r["later"]["events"] == r["count"],
            "event accounting",
        )
        for key in ("initial", "later"):
            s = r[key]
            require(
                sum(s["settings"]) + s["other_marks"] == s["events"], "mark accounting"
            )
            if s["events"]:
                require(
                    sum(s["per_minute"]) == s["events"]
                    and 0
                    < s["peak_per_millisecond"]
                    <= s["peak_per_second"]
                    <= s["events"],
                    "bin accounting",
                )
                require(
                    (s["first_tick"] >= 60 * TICKS) == (key == "later"), "period split"
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path)
    p.add_argument("--save", type=Path)
    p.add_argument("--training-only", action="store_true")
    p.add_argument(
        "--inspect-full", type=Path, help="optional separately pinned 03_43 HDF5 file"
    )
    a = p.parse_args()
    if a.inspect_full:
        print(json.dumps(hdf(a.inspect_full, False), indent=2))
        return
    if a.training_only:
        require(a.source and not a.save, "training folder")
        print(json.dumps(hdf(a.source / "train.hdf5", True), indent=2))
        return
    path = ROOT / "results/optical.json"
    if a.source:
        data = summarize(a.source)
        audit(data)
        if a.save:
            with a.save.open("x") as f:
                json.dump(data, f, indent=2, sort_keys=True)
                f.write("\n")
        else:
            require(json.loads(path.read_bytes()) == data, "acquisition difference")
    else:
        require(not a.save, "source required")
        data = json.loads(path.read_bytes())
        audit(data)
    print(
        "NIST 2015",
        data["training_03_31"]["record_faults"],
        "click export",
        [r["count"] for r in data["click_export_03_43"]["station"].values()],
        "raw checked" if a.source else "summary audit only",
    )


if __name__ == "__main__":
    main()
