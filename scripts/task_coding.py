"""Post-evaluation consistency checks on archived coding. Never select a score."""

import argparse
import io
import json
import os
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import task_source as src
from scripts import task_study as primary
from scripts.task_source import demand, sha

OUTPUT = ROOT / "results/task-coding.json"
EXAMPLE = "Data_Washington_91_98_CircNL_BellTest15.mat"
PIN = "2a49c88863ca015495692d5a770edcb54d38b933ab8d1e20cb2ecf83f0161fd0"
MASKS = (1, 2, 4, 8, 7, 11, 13, 14)


def reference(folder, fetch):
    loc = folder / EXAMPLE
    demand(not loc.is_symlink(), "example symlink")
    if loc.is_file():
        demand(loc.stat().st_size == 1415, "example size")
        raw = loc.read_bytes()
    else:
        demand(fetch, "missing public coding example")
        url = src.URL.removesuffix(src.FILE) + EXAMPLE
        with urlopen(url, timeout=60) as r:
            demand(r.status == 200 and r.geturl() == url, "different response")
            raw = r.read(1416)
    demand(sha(raw) == PIN, "example changed")
    if not loc.exists():
        with tempfile.NamedTemporaryFile(dir=folder) as tmp:
            tmp.write(raw)
            tmp.flush()
            os.link(tmp.name, loc)
    payload = zlib.decompress(raw[136:])
    demand(
        len(payload) == 7272
        and struct.unpack("<12I", payload[:48])
        == (14, 7264, 6, 8, 6, 0, 5, 8, 1800, 4, 1, 12)
        and payload[48:64] == b"BellTestData" + bytes(4)
        and struct.unpack("<II", payload[64:72]) == (2, 7200)
        and set(payload[72:]) == {1, 2},
        "example structure",
    )
    return raw, payload[72:]


def counts(x, y, a, b):
    out = [[0, 0] for j in range(4)]
    for i in range(a, b):
        v = y[i::1800]
        out[x[i]][0] += v.count(0) + v.count(3)
        out[x[i]][1] += len(v)
    return out


def orientations(rows):
    return [
        sum((n - e if mask >> k & 1 else e) for k, (e, n) in enumerate(rows))
        for mask in MASKS
    ]


def diagnostics(data, meta, raw, control, scipy=False):
    if scipy:
        from scipy.io import loadmat

        def external(v, name):
            return loadmat(io.BytesIO(v))[name].tobytes(order="F")

        demand(external(raw, "BellTestData") == control, "independent example decoder")
    result = {}
    examples = {}
    with ZipFile(io.BytesIO(data)) as z:
        for label, i, o, x, y in primary.pairs(data, meta):
            if scipy:
                for key, decoded in ((i, x), (o, y)):
                    demand(
                        external(z.read(key), "Expression1") == decoded,
                        "independent MATLAB reader",
                    )
            if label.startswith("Washington91_98Circuit"):
                sample = y[14 * 1800 : 15 * 1800]
                expected = [
                    bytes(1 + ((v >> shift) & 1) for v in arr)
                    for arr in (sample, x)
                    for shift in (1, 0)
                ]
                examples[label] = [
                    sum(
                        i != j
                        for i, j in zip(
                            r, control[t * 1800 : (t + 1) * 1800], strict=True
                        )
                    )
                    for t, r in enumerate(expected)
                ]
            result[label] = {}
            for key, a, b in (("history", 0, 600), ("test", 600, 1800)):
                result[label][key] = {"equal": counts(x, y, a, b)}
    return {
        "example_sha256": PIN,
        "archive_sha256": sha(data),
        "disagreements_abxy": examples,
        "counts": result,
    }


def aggregate(report):
    ref = json.loads(primary.OUTPUT.read_bytes())
    demand(
        report["example_sha256"] == PIN
        and report["archive_sha256"] == ref["source_sha256"]
        and set(report["counts"]) == set(ref["entries"]),
        "different sample",
    )
    totals = {}
    for phase in ("history", "test"):
        rows = []
        for k, item in sorted(report["counts"].items()):
            data = item[phase]
            registered = ref["entries"][k][phase]
            cells = data["equal"]
            demand(
                [n for _, n in cells]
                == [100 * z for z in registered["setting_counts"]],
                "unpaired settings",
            )
            demand(
                all(
                    type(e) is int and type(n) is int and 0 <= e <= n for e, n in cells
                ),
                "invalid parity count",
            )
            data["orientations"] = orientations(cells)
            demand(
                data["orientations"][MASKS.index(8)] == registered["wins"],
                "declared predicate changed",
            )
            rows.append(data["orientations"])
        totals[phase] = [sum(vals) for vals in zip(*rows, strict=True)]
    report.update(
        {
            "masks": list(MASKS),
            "total": totals,
            "scope": "Post-evaluation coding diagnostic only. No re-selection, first hit or alternate performance result.",
        }
    )
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path)
    p.add_argument("--fetch", action="store_true")
    p.add_argument(
        "--scipy", action="store_true", help="optional third decoder. Requires SciPy."
    )
    p.add_argument("--write", type=Path)
    a = p.parse_args()
    if a.fetch and not a.source:
        a.source = ROOT / "raw/ibm"
    if not a.source:
        if a.scipy or a.write:
            p.error("give the input directory with --source")
        result = json.loads(OUTPUT.read_bytes())
        print("Saved tables only. Add --source to verify all arrays.")
    else:
        data, meta = src.load(a.source, a.fetch)
        raw, control = reference(a.source, a.fetch)
        result = diagnostics(data, meta, raw, control, a.scipy)
    v = src.canonical(aggregate(result))
    if a.write:
        with a.write.open("xb") as h:
            h.write(v)
    else:
        demand(OUTPUT.read_bytes() == v, "diagnostic changed")
    demand(
        result["disagreements_abxy"]["Washington91_98Circuit13"] == [0, 0, 0, 0],
        "example consistency",
    )
    print(
        "Declared 11-odd predicate retained. All eight counts shown as a coding check."
    )


if __name__ == "__main__":
    main()
