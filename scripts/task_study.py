"""Replay shared-setting tasks on all configurations. The device clock is unknown."""

import argparse
import collections
import io
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import task_factors as f
from scripts import task_source as source

FREEZE = ROOT / "data/tasks.sha256"
OUTPUT = ROOT / "results/tasks.json"
TOTAL = f.HISTORY + f.TEST
BUDGETS = (0, 480)


def frozen():
    from scripts.task_source import sha

    seen = set()
    for line in FREEZE.read_text(encoding="ascii").splitlines():
        h, name = line.split("  ")
        p = Path(name)
        f.need(
            not p.is_absolute()
            and ".." not in p.parts
            and name not in seen
            and sha((ROOT / p).read_bytes()) == h,
            "changed frozen file " + name,
        )
        seen.add(name)
    f.need(
        {
            "docs/task-design.md",
            "docs/task-reservation.md",
            "data/task-archive.json",
            "scripts/task_study.py",
            "scripts/task_factors.py",
            "scripts/task_source.py",
            "scripts/task_check.py",
        }
        <= seen,
        "incomplete source pins",
    )
    return sha(FREEZE.read_bytes())


def arrays(blob, shots):
    """Accept only the pinned Level 5 dense uint8 vector or matrix layout."""
    f.need(type(shots) is int and shots in (1, 100), "matrix role")
    f.need(
        len(blob) > 136
        and blob.startswith(b"MATLAB 5.0 MAT-file")
        and blob[124:128] == b"\x00\x01IM",
        "MAT-file header",
    )
    f.need(
        struct.unpack_from("<II", blob, 128) == (15, len(blob) - 136),
        "compressed stream",
    )
    n = TOTAL * shots
    dec = zlib.decompressobj()
    v = dec.decompress(blob[136:], n + 73)
    f.need(
        dec.eof
        and not dec.unused_data
        and not dec.unconsumed_tail
        and len(v) == n + 72,
        "matrix size",
    )
    expected = struct.pack(
        "<12I",
        14,
        n + 64,
        6,
        8,
        9,
        0,
        5,
        4 if shots == 1 else 8,
        TOTAL,
        0 if shots == 1 else shots,
        1,
        11,
    )
    f.need(
        v[:48] == expected
        and v[48:64] == b"Expression1" + bytes(5)
        and struct.unpack_from("<II", v, 64) == (2, n),
        "array structure",
    )
    data = v[72:]
    f.need(max(data) <= 3, "nonbinary pair")
    return data


def pairs(data, inventory):
    inputs = [name for name in inventory["members"] if name.endswith("Input.mat")]
    pattern = r"DIcert_ibmqdata/([a-z]+)/([A-Z][a-z]+)([0-9]+)_([0-9]+)Circuit(13|4)Input\.mat"
    seen = set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in sorted(inputs):
            parsed = re.fullmatch(pattern, name)
            f.need(parsed and parsed[1] == parsed[2].lower(), "input name")
            outcome = name.removesuffix("Input.mat") + "Output.mat"
            seen.update([name, outcome])
            yield (
                name.split("/")[-1].removesuffix("Input.mat"),
                name,
                outcome,
                arrays(z.read(name), 1),
                arrays(z.read(outcome), f.SHOTS),
            )
    f.need(
        len(inputs) == 27
        and seen == {p for p, o in inventory["members"].items() if o["type"] == "file"},
        "unpaired matrix",
    )


def rows(x, y):
    f.need(len(x) == TOTAL and len(y) == TOTAL * f.SHOTS, "task dimensions")
    return [bytes((k,)) + y[i::TOTAL] for i, k in enumerate(x)]


def profile(tasks):
    return {
        "n": len(tasks),
        "setting_counts": [sum(v[0] == j for v in tasks) for j in range(4)],
        "wins": sum(f.mark(v) for v in tasks),
        "above_three_quarters": sum(f.mark(v) > 75 for v in tasks),
        "ordered_sha256": source.sha(b"".join(tasks)),
    }


def record(x, y):
    tasks = rows(x, y)
    prior, test = tasks[: f.HISTORY], tasks[f.HISTORY :]
    res = {"history": profile(prior), "test": profile(test)}
    for b in BUDGETS:
        res[str(b)] = {k: f.Stream(k, b, prior).run(test) for k in f.METHODS}
        cols = f.shot_columns(test, b)
        res[str(b)]["single_columns"] = {
            "crossings": len(cols) - cols.count(None),
            "first_hits_sha256": source.sha(source.canonical(cols)),
        }
    return res


def summary(entries):
    n = len(entries)
    rank = (3909 * n + 3999) // 4000
    results = {}
    for b in BUDGETS:
        section = {}
        for method in f.METHODS:
            times = []
            by_device = collections.defaultdict(lambda: [0, 0])
            for label, r in entries.items():
                item = r[str(b)][method]
                name = re.match("[A-Za-z]+", label)[0]
                by_device[name][1] += 1
                if item["status"] in ("CROSSING", "INVALID_HIT"):
                    times.append(item["tasks"])
                    by_device[name][0] += 1
            counter = collections.Counter(times)
            section[method] = {
                "eligible_score": method != "invalid_product",
                "events": len(times),
                "no_event": n - len(times),
                "by_device": dict(by_device),
                "target_task": sorted(times)[rank - 1]
                if len(times) >= rank and method != "invalid_product"
                else None,
                "steps_task_events": [
                    [t, sum(v for k, v in counter.items() if k <= t)]
                    for t in sorted(counter)
                ],
            }
        results[str(b)] = section
    return {"n": n, "rank": rank, "curves": results}


def produce(data, index, pin):
    entries = {}
    for label, inp, out, x, y in pairs(data, index):
        f.need(label not in entries, "duplicate circuit")
        entries[label] = {"input": inp, "output": out, **record(x, y)}
        print("Checked task dimensions", label, flush=True)
    return {
        "format": "task-replay-v1",
        "manifest_sha256": pin,
        "source_sha256": source.sha(data),
        "task_width": f.SHOTS,
        "risk_ticks": f.RISK,
        "tick_unit": f.SCALE,
        "scope": "Descriptive archive. No position, independent settings or device times asserted. The invalid product is ineligible.",
        "entries": entries,
        "summary": summary(entries),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT / "raw/ibm")
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--write", type=Path)
    a = p.parse_args()
    pin = frozen()
    data, index = source.load(a.source, a.fetch)
    result = produce(data, index, pin)
    encoded = source.canonical(result)
    if a.write:
        with a.write.open("xb") as g:
            g.write(encoded)
    else:
        f.need(OUTPUT.read_bytes() == encoded, "recomputed results differ")
    print("Each task counts once. No evidence of location or wall-clock advantage.")


if __name__ == "__main__":
    main()
