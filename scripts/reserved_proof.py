"""Check the signed records for five separated CURBy-Q files.

Use the same pinned public keys as the original segment. Each round forms a
separate segment. No uninterrupted predecessor chain across gaps is assumed.
"""

import argparse
import itertools
import json
import sys
from hashlib import sha3_512, sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import beacon_proof as b
from scripts import reserved_curby as rep
from scripts.beacon_proof import BELL, CURBY, link, milliseconds, mix, require, stamp

PREFIX = "https://api.entwine.me/chains/"
OUT = ROOT / "results/reserved-signatures.json"


def segment(folder, entry, keys, fetch):
    i = entry["round"]
    base = entry["url"].removesuffix("/data")
    series_path = folder / f"round-{i}.json"
    series = b.read_json(series_path, fetch, base)
    require(type(series) is list and len(series) == 3, "stage count")
    chain = []
    previous = None
    for item, stage, time in zip(
        series,
        ("request", "precommit", "randomness"),
        ("requested", "precommitted", "released"),
        strict=True,
    ):
        node, previous = b.checked_pulse(
            item, link(item["cid"]), CURBY, keys[CURBY], previous
        )
        p = node["payload"]
        require(
            p["round"] == i
            and p["stage"] == stage
            and p["timestamp"] == entry[time + "_utc"],
            "stage identity",
        )
        chain.append(node)
    request, commit, release = chain
    ref = link(series[0]["cid"])
    params = request["payload"]["parameters"]
    require(
        params["stoppingCriteria"] == rep.LENGTH and params["isQuantum"] is False,
        "criteria",
    )
    result_id = mix(commit, BELL)
    require(mix(release, BELL) == result_id, "Bell reference")

    def pulse(identifier, j):
        b.cid_bytes(identifier)
        path = folder / f"bell-{i}-{j}.json"
        data = b.read_json(path, fetch, PREFIX + BELL + "/pulses/" + identifier)
        return path, data

    result_path, response = pulse(result_id, 0)
    result, _ = b.checked_pulse(response, result_id, BELL, keys[BELL], None)
    # Round 26000 has a signed instrument status between queue and result.
    # Follow links backwards, never skip a predecessor or use index search.
    events = [result]
    records = [(result_path, response)]
    for action in ("status", "queued") if i == 26000 else ("queued",):
        previous_id = link(events[0]["links"][0])
        dest, item = pulse(previous_id, len(events))
        event, _ = b.checked_pulse(item, previous_id, BELL, keys[BELL], None)
        require(
            event["index"] + 1 == events[0]["index"]
            and event["payload"]["type"] == action
            and mix(event, CURBY) == ref,
            "Bell predecessor",
        )
        if action == "status":
            require(event["payload"]["status"] == "ACTIVE", "instrument status")
        events.insert(0, event)
        records.insert(0, (dest, item))
    waiting = events[0]
    require(
        link(waiting["links"][0]) == mix(request, BELL),
        "Bell sequence",
    )
    for msg, action in ((waiting, "queued"), (result, "result")):
        val = msg["payload"]
        require(
            val["type"] == action and link(val["ref"]) == mix(msg, CURBY) == ref,
            "request reference",
        )
    require(result["payload"]["status"] == 0, "result status")
    path = folder / f"{i}.bin"
    require(not path.is_symlink(), "binary link")
    blob = b.read_source(path, fetch, entry["url"], entry["bytes"])
    h = sha3_512(blob).hexdigest()
    require(
        sha256(blob).hexdigest() == entry["sha256"]
        and len(blob) == entry["bytes"]
        and all(node["payload"]["dataHash"] == h for node in (result, commit, release)),
        "signed data commitment",
    )
    sequence = [request, *events, commit, release]
    times = list(map(stamp, sequence))
    gaps = [milliseconds(x, y) for x, y in itertools.pairwise(times)]
    require(sum(gaps) == milliseconds(times[0], times[-1]), "clock closure")
    for dest, doc in [(series_path, series), *records]:
        b.save_record(dest, doc)
    b.store_new(path, blob)
    return {
        "round": i,
        "order": [
            "request",
            *(q["payload"]["type"] for q in events),
            "precommit",
            "randomness",
        ],
        "indices": [q["index"] for q in sequence],
        "cids": [
            ref,
            *(link(q["cid"]) for _, q in records),
            link(series[1]["cid"]),
            link(series[2]["cid"]),
        ],
        "sha3_512": h,
        "gaps_ms": gaps,
    }


def audit(folder, fetch=False):
    keys = {}
    for name, anchor in (("curbyq", CURBY), ("bell", BELL)):
        path = folder.parent / "beacon" / (name + "-chain.json")
        record = b.read_json(path, fetch, PREFIX + anchor)
        keys[anchor] = b.chain_key(record, anchor)
        b.save_record(path, record)
    rows = [segment(folder, e, keys, fetch) for e in rep.pins()]
    for a, c in itertools.pairwise(rows):
        require(
            a["indices"][-1] < c["indices"][0] and a["indices"][-3] < c["indices"][1],
            "cross-round order",
        )
    expected = json.loads(rep.OUT.read_bytes(), object_pairs_hook=b.distinct)
    require(
        [(r["round"], r["sha3_512"]) for r in rows]
        == [(r["round"], r["sha3_512"]) for r in expected["files"]],
        "different replay inputs",
    )
    return {
        "anchors": [CURBY, BELL],
        "segments": rows,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--source",
        type=Path,
        required=True,
        help="original round files, with the two chain records in ../beacon",
    )
    p.add_argument("--fetch", action="store_true")
    p.add_argument(
        "--save", type=Path, help="write a new receipt with exclusive creation"
    )
    args = p.parse_args()
    receipt = audit(args.source, args.fetch)
    raw = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    if args.save:
        with args.save.open("xb") as out:
            out.write(raw)
    else:
        require(raw == OUT.read_bytes(), "different signed receipt")
    print(
        "Verified 2 chain signatures, 26 signed pulses and all five file commitments. Five separated segments."
    )
    for row in receipt["segments"]:
        print(row["round"], row["indices"], row["gaps_ms"], sum(row["gaps_ms"]), "ms")


if __name__ == "__main__":
    main()
