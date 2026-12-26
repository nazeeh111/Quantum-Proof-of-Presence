"""Replay the five previously reserved, nonconsecutive Colorado files.

First audit all raw identities and finish calibration. The future recording
is passive. Only the next committed packet is scored by each alternative.
"""

import argparse
import base64
import hashlib
import json
import sys
import tempfile
import zlib
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, require, wire
from scripts import paired_audit as hist
from scripts import paired_clock as clock
from scripts import recorded_replay as readers

IDS = (1000, 15000, 22000, 23000, 26000)
PINS = ROOT / "data/reserved-curby.json"
OUT = ROOT / "results/reserved-curby.json"
JOB = "CURBy-15000-to-26000-separated"
SOURCE = "CURBy-1000-history-duplicated-B-synthetic-U"
SIZE = 250000
LENGTH = 60 * SIZE
SEED = 2026122042


def pins():
    records = json.loads(PINS.read_bytes())["records"]
    require(tuple(v["round"] for v in records) == IDS, "chronology")
    prior = None
    for row in records:
        times = tuple(
            datetime.fromisoformat(row[k + "_utc"].replace("Z", "+00:00"))
            for k in ("requested", "precommitted", "released")
        )
        require(
            times[0] < times[1] < times[2] and (prior is None or prior < times[0]),
            "round order",
        )
        prior = times[2]
        require(
            row["url"]
            == f"https://random.colorado.edu/api/curbyq/round/{row['round']}/data"
            and row["criterion"] == LENGTH,
            "source",
        )
    return records


def inputs(folder, records, fetch):
    from qpv.archive import pinned

    data = []
    for e in records:
        path = folder / f"{e['round']}.bin"
        require(not path.is_symlink(), "unexpected link")
        v = pinned(path, e["sha256"], e["url"], fetch)
        require(len(v) == e["bytes"], "length")
        data.append(v)
    return data


def decode(blob):
    """Preserve every retained four-byte word and account for the full tail."""
    import numpy as np

    from qpv.archive import decode_pulse

    table, n = decode_pulse(blob)
    d = zlib.decompressobj()
    payload = d.decompress(
        base64.b64decode(b"".join(blob.split()), validate=True), 100_000_000
    )
    require(d.eof and not d.unused_data and len(payload) == 4 * n, "coding")
    words = np.frombuffer(payload, dtype="<u4")
    xx = words & 255
    yy = words >> 8 & 255
    require(np.all((xx == 1) | (xx == 2)) and np.all((yy == 1) | (yy == 2)), "settings")
    left = (words >> 16 & 255) > 0
    right = (words >> 24) > 0
    symbol = (xx - 1 + 2 * (yy - 1) + 4 * left + 24 * right).astype("u1")
    require(len(table) == 60 and n >= LENGTH, "short pulse")
    for j, c in enumerate(table):
        actual = np.bincount(symbol[j * SIZE : (j + 1) * SIZE], minlength=32)
        require(actual.tolist() == c, "different original counts")
    return symbol[:LENGTH], {
        "sha3_512": hashlib.sha3_512(blob).hexdigest(),
        "total_slots": n,
        "unused": n - LENGTH,
        "seconds": table,
        "unused_clicks": [int(np.sum(x[LENGTH:])) for x in (left, right, left & right)],
    }


def packets(symbol, rng):
    import numpy as np

    for i in range(0, LENGTH, SIZE):
        s = symbol[i : i + SIZE]
        mask = rng.integers(0, 2, SIZE, dtype=np.uint8)
        other = mask ^ ((s >> 1) & 1)
        yield ((s & 1) + 2 * mask + 4 * other + 2 * (s & 252)).tobytes()


def prior(files):
    return wire([sum(col) for col in zip(*files[0]["seconds"], strict=True)])


def collect(blobs, records):
    import numpy as np

    require(np.__version__ == "2.3.5", "use the registered sampler")
    _, history = decode(blobs[0])
    files = [dict(history, round=records[0]["round"])]
    all_plans, fallback = clock.fit_plans(prior(files), JOB, SOURCE, 240)
    plans = {a: all_plans[a] for a in clock.ARMS}
    rng = np.random.Generator(np.random.PCG64(SEED))
    blocks = []
    for blob, row in zip(blobs[1:], records[1:], strict=True):
        symbols, summary = decode(blob)
        files.append(dict(summary, round=row["round"]))
        blocks.extend(packets(symbols, rng))
    folded = hist.folded(blocks)
    require(
        [v[0] for v in folded] == [x for q in files[1:] for x in q["seconds"]],
        "transfer counts",
    )
    return {
        "files": files,
        "plans": plans,
        "fallback": fallback,
        "policy_sha256": clock.POLICY,
        "inventory_sha256": digest(PINS.read_bytes()),
        "packet_sha256": [v[1] for v in folded],
        "tape_sha256": clock.tape_hash(blocks),
        "scope": "Four separate rounds after one calibration. Synthetic challenge split, copied response. No observed position, service times or security claim.",
    }, blocks


def audit(data, records, directory, raw=None, node=False):
    """Recreate the packed commitments and independently verify a count projection."""
    doc = data["files"]
    require(
        data["policy_sha256"]
        == clock.POLICY
        == digest((ROOT / "data/policy.json").read_bytes())
        and data["inventory_sha256"] == digest(PINS.read_bytes()),
        "pinned policies",
    )
    require(
        len(doc) == 5 and [u["round"] for u in doc] == [e["round"] for e in records],
        "file order",
    )
    for row in doc:
        require(
            row["total_slots"] == row["unused"] + LENGTH and row["unused"] >= 0, "tail"
        )
        require(len(row["seconds"]) == 60, "packet count")
        for counts in row["seconds"]:
            require(
                len(counts) == 32
                and all(type(x) is int and x >= 0 for x in counts)
                and sum(counts) == SIZE
                and not sum(counts[8:24]),
                "copied response counts",
            )
    rows = [x for item in doc[1:] for x in item["seconds"]]
    hashes = data["packet_sha256"]
    require(set(data["plans"]) == set(clock.ARMS) and len(hashes) == 240, "workload")
    if raw is not None:
        require(
            raw.stat().st_size == 60_000_000
            and digest(raw.read_bytes()) == data["tape_sha256"],
            "full transfer",
        )
        with raw.open("rb") as f:
            require(
                all(digest(f.read(SIZE)) == k for k in hashes), "packet commitments"
            )
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "history.json").write_bytes(prior(doc))
    start = datetime.fromisoformat(records[1]["requested_utc"].replace("Z", "+00:00"))
    outcomes = {}
    for name in clock.ARMS:
        plan = data["plans"][name]
        require(
            plan["source_sha256"] == digest(prior(doc))
            and plan["source"] == SOURCE
            and plan["job"] == JOB
            and plan["evidence"] == "packed-replay"
            and plan["block"] == SIZE,
            "plan identity",
        )
        trace, cert = readers.make(plan, zip(rows, hashes, strict=True))
        n = cert["frames"]
        require(
            cert["consumed"] == n * SIZE
            and cert["risk_denominator"] == 1 << 64
            and cert["max_total_standard_robustness"] == 480
            and (name != "paper_endpoint" or n == 240),
            "decision",
        )
        projected, binned = readers.make(
            dict(plan, evidence="binned-replay"), ((r, None) for r in rows)
        )
        require(
            wire(readers.arithmetic(binned)) == wire(readers.arithmetic(cert)),
            "projection",
        )
        readers.independent(directory / ("bins-" + name), binned, projected, None, node)
        if raw is not None:
            readers.independent(directory / name, cert, trace, raw, node)
        last = records[1 + (n - 1) // 60]
        stop = datetime.fromisoformat(last["released_utc"].replace("Z", "+00:00"))
        dx = stop - start
        require(dx.microseconds % 1000 == 0, "release timing")
        outcomes[name] = {
            "status": cert["status"],
            "packets": n,
            "consumed": cert["consumed"],
            "last_round": last["round"],
            "whole_file_offset_ms": (dx.days * 86400 + dx.seconds) * 1000
            + dx.microseconds // 1000,
            "plan_sha256": cert["plan_sha256"],
            "trace_sha256": digest(trace),
            "certificate_sha256": digest(wire(cert)),
            "binned_certificate_sha256": digest(wire(binned)),
        }
    return outcomes


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--source", type=Path, help="directory holding round-number.bin files"
    )
    p.add_argument(
        "--fetch", action="store_true", help="retrieve missing original files"
    )
    p.add_argument(
        "--node",
        action="store_true",
        help="also check with the independent JavaScript reader",
    )
    p.add_argument(
        "--seal",
        type=Path,
        help="write a new summary from all pinned inputs, requires both readers",
    )
    p.add_argument(
        "--export", type=Path, help="new directory for traces, plans and certificates"
    )
    args = p.parse_args()
    if args.fetch and not args.source:
        p.error("--fetch requires --source")
    if args.seal and (not args.source or not args.node):
        p.error("sealing requires --source and --node")
    records = pins()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, ignore_cleanup_errors=True) as tmp:
        target = args.export or Path(tmp) / "export"
        raw = None
        if args.source:
            data, tape = collect(inputs(args.source, records, args.fetch), records)
            raw = Path(tmp) / "full.slots"
            with raw.open("xb") as f:
                for block in tape:
                    f.write(block)
        else:
            data = json.loads(OUT.read_bytes())
        data["decisions"] = audit(data, records, target, raw, args.node)
        encoded = wire(data)
        if args.seal:
            with args.seal.open("xb") as f:
                f.write(encoded)
        else:
            require(OUT.read_bytes() == encoded, "different transfer evidence")
        if raw is not None and args.export:
            (target / "full.slots").write_bytes(raw.read_bytes())
    print(
        "Checked raw and projected records."
        if raw
        else "Checked released bins only. Add --source for raw verification."
    )
    print(data["scope"])
    for a, d in data["decisions"].items():
        print(
            a,
            d["status"],
            d["packets"],
            "packets, last round",
            d["last_round"],
            d["plan_sha256"],
        )


if __name__ == "__main__":
    main()
