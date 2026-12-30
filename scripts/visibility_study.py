"""Shared chronological inputs for a visibility control. No timing measurements."""

import argparse
import ctypes as ct
import gzip
import hashlib
import io
import json
import sys
from fractions import Fraction as F
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import check
import visibility_check as reader
from qpv import core
from qpv.core import digest, require, wire
from scripts import memory_records as records
from scripts import ports, visibility
from scripts.broadcast_report import interval

SEED = 2026123031
FIRST = 70000
END = FIRST + 64
CONTROL = (FIRST, FIRST + 1, END - 1)
PIN = "4ffe2eb655377eb945d765ee3e0867233d558a5f470cab54d09a849fbc9ed8a8"
RESULT = ROOT / "results/visibility-pairs.json.gz"
P = 12500
N = 60000000
CASES = ("finite", "fog")
ORDER = ("D", "P", "F")


@cache
def config():
    p, raw = check.single(visibility.PLAN)
    require(digest(raw) == PIN, "different rule")
    independent = reader.verify(p, PIN)
    tables = [ports.table(p["tables"][key]) for key in ORDER]
    require(tables == [independent[k] for k in ORDER], "prices")
    return p, tables


def ordered(api, i, chunk):
    """Share each PCG word, retain just the pilot and packet sufficient statistics."""
    import numpy as np

    from scripts import memory_source as gen

    require(np.__version__ == "2.3.5" and 0 < chunk <= 500000, "generator setup")
    rng = np.random.PCG64([SEED, i])
    states = [gen.State(), gen.State()]
    stats = [np.zeros((N // P, 3, 32), dtype=np.uint16) for _ in CASES]
    pilot = [np.empty(P, dtype="u1") for _ in CASES]
    seen = 0
    rawhash = hashlib.sha256()
    while seen < N:
        target = P if seen < P else N
        words = rng.random_raw(min(chunk, target - seen))
        rawhash.update(words.astype("<u8", copy=False).tobytes())
        for j, case in enumerate(CASES):
            data = pilot[j].ctypes.data if target == P else None
            used = api(
                ct.byref(states[j]),
                words,
                len(words),
                stats[j],
                target,
                data,
                *gen.SCENARIOS[case],
            )
            require(used == len(words), "word order")
        require(states[0].seen == states[1].seen, "desynchronized pair")
        seen = states[0].seen
    require((pilot[0] & 55 == pilot[1] & 55).all(), "different receiver records")
    for j in (0, 1):
        require((stats[j][:, 0, :].sum(axis=1) == P).all(), "packet")
        require(
            stats[j][0, 0, :].tolist()
            == [pilot[j].tobytes().translate(core.INDEX).count(s) for s in range(32)],
            "pilot checks",
        )
        require(states[j].seen == N, "horizon")
    require(bytes(states[0]) == bytes(states[1]), "different switches or losses")

    def mask(z):
        return z.reshape(-1, 4, 2, 4).sum(axis=2)

    require(
        np.array_equal(mask(stats[0]), mask(stats[1])),
        "different observed counts apart from a",
    )
    return rawhash.hexdigest(), pilot, stats


def stops(bins, tables):
    """At each packet use only the prefix available to each still running test."""
    hits = [0, 0, 0]
    scores = [0, 0, 0]
    for j, hist in enumerate(bins[1:, 1, :], 2):
        count = hist.tolist()
        for k, (table, price) in enumerate(tables):
            if hits[k]:
                continue
            scores[k] += core.dot(table, count)
            if scores[k] >= reader.base.GATE + 480 * price:
                hits[k] = P * j
        if all(hits):
            break
    return hits, scores


def raw_control(i, case, original, hit, selected, ticks):
    """Separate vector decoder, streaming verifier and independent first crossing."""
    import numpy as np

    from scripts.memory_vectors import Source

    plan, _ = config()
    src = Source(case, 0)
    src.random = np.random.PCG64([SEED, i])
    with io.BytesIO() as sink:
        record = visibility.issue(plan, src, sink)
        require(sink.getbuffer()[:P] == original.tobytes(), "pilot bytes")
        require(
            record["consumed"] == (hit or N) == src.count
            and (record["status"] == "CROSSING") == bool(hit),
            "independent decoder",
        )
        sink.seek(0)
        got = reader.evidence(plan, PIN, sink)
        require(
            wire(got) == wire(record)
            and got["lower_log_ticks"] == ticks
            and got["selection"] == selected,
            "independent reader and native score",
        )
        return [got["raw_sha256"], digest(wire(got))]


def sample(api, i, chunk, control=False):
    _, tables = config()
    word_hash, pilots, stats = ordered(api, i, chunk)
    pair = []
    for case, pilot, bins in zip(CASES, pilots, stats, strict=True):
        packed = pilot.tobytes()
        cells = packed.translate(core.INDEX)
        rule = visibility.select(cells)
        require(rule == reader.pilot(cells), "selection")
        disagreements = sum(8 <= j < 24 for j in cells)
        hits, scores = stops(bins, tables)
        selected = hits[ORDER.index(rule[0])]
        row = {
            "selection": rule,
            "hits": hits,
            "log_ticks": scores,
            "disagreements": disagreements,
            "pilot_sha256": digest(packed),
            "counts_sha256": digest(bins.astype("<u2", copy=False).tobytes()),
        }
        if control:
            row["control"] = raw_control(
                i, case, pilot, selected, rule, scores[ORDER.index(rule[0])]
            )
        pair.append(row)
    return {"id": i, "words_sha256": word_hash, "pair": pair}


def check_pair(row, i, controls):
    _, tables = config()
    require(
        set(row) == {"id", "words_sha256", "pair"}
        and records.stamp(row["words_sha256"])
        and type(row["id"]) is int
        and row["id"] == i,
        "identity",
    )
    require(type(row["pair"]) is list and len(row["pair"]) == 2, "two arms")
    for member in row["pair"]:
        keys = {
            "selection",
            "hits",
            "disagreements",
            "log_ticks",
            "pilot_sha256",
            "counts_sha256",
        }
        if i in controls:
            keys.add("control")
            require(
                len(member["control"]) == 2
                and all(map(records.stamp, member["control"])),
                "control pair",
            )
        require(
            set(member) == keys
            and records.stamp(member["pilot_sha256"])
            and records.stamp(member["counts_sha256"]),
            "member commitments",
        )
        chosen, k, e = member["selection"]
        require(
            type(k) is int
            and type(e) is int
            and 0 <= e <= k <= 5900
            and chosen == ("D" if k == 5900 and e < 341 else "F"),
            "contrast rule",
        )
        require(
            records.vector([member["disagreements"]], 1, P)
            and records.vector(member["hits"], 3, N),
            "terminal slots",
        )
        require(len(member["log_ticks"]) == 3, "log scale")
        for stop, z, (_, price) in zip(
            member["hits"], member["log_ticks"], tables, strict=True
        ):
            require(
                (stop == 0 or (stop > P and stop % P == 0))
                and type(z) is int
                and bool(stop) == (z >= reader.base.GATE + 480 * price),
                "terminal inequality",
            )
    high, low = row["pair"]
    require(
        high["disagreements"] == low["disagreements"]
        and high["selection"][1] == low["selection"][1],
        "paired calibration",
    )


def analyze(rows):
    need = records.need
    need(len(rows) == 64, "assigned pair count")
    results = {}
    for i, row in enumerate(rows, FIRST):
        check_pair(row, i, CONTROL)
    for j, case in enumerate(CASES):
        items = [r["pair"][j] for r in rows]
        cut = (reader.HIGH, reader.LOW)[j]
        method = {}
        for name in ("contrast", "original", *ORDER):
            ts = []
            for item in items:
                key = name
                if name == "contrast":
                    key = item["selection"][0]
                if name == "original":
                    key = "P" if item["disagreements"] >= 2907 else "D"
                ts.append(item["hits"][ORDER.index(key)])
            observed = sorted(t for t in ts if t)
            method[name] = {
                "in_time": sum(t <= cut for t in observed),
                "timeouts": len(ts) - len(observed),
                "rank63": observed[62] if len(observed) >= 63 else None,
                "restricted_mean_seconds": str(
                    F(sum(t or N for t in ts), len(ts) * 250000)
                ),
            }
        results[case] = {
            "deadline": cut,
            "arms": method,
            "choices_D": sum(item["selection"][0] == "D" for item in items),
        }
    results["joint"] = sum(
        all(
            0 < item["hits"][ORDER.index(item["selection"][0])] <= limit
            for limit, item in zip((reader.HIGH, reader.LOW), r["pair"], strict=True)
        )
        for r in rows
    )
    results["paired_interval_ppm"] = interval(results["joint"], 64)
    return results


def archive(blob):
    data = json.loads(blob)
    require(
        wire(data) == blob
        and set(data) == {"schema", "seed", "pin", "roster", "manifest"},
        "archive fields",
    )
    require(
        data["schema"] == "paired-visibility/1"
        and type(data["seed"]) is int
        and data["seed"] == SEED
        and data["pin"] == PIN
        and data["manifest"] == records.manifest("visibility"),
        "freeze or registration",
    )
    return analyze(data["roster"])


def generate(chunk):
    from scripts import memory_source as source

    pin = records.manifest("visibility")
    rows = []
    with source.compiled() as api:
        for i in range(FIRST, END):
            row = sample(api, i, chunk, control=i in CONTROL)
            check_pair(row, i, CONTROL)
            rows.append(row)
            if (i + 1 - FIRST) % 4 == 0:
                print(
                    "Paired visibility control",
                    i + 1 - FIRST,
                    "of",
                    END - FIRST,
                    flush=True,
                )
    require(pin == records.manifest("visibility"), "changed prerequisites")
    return wire(
        {
            "schema": "paired-visibility/1",
            "seed": SEED,
            "pin": PIN,
            "roster": rows,
            "manifest": pin,
        }
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    g = cli.add_mutually_exclusive_group()
    g.add_argument("--development", action="store_true")
    g.add_argument("--generate", type=Path)
    g.add_argument("--verify", type=Path)
    g.add_argument("--archive", type=Path)
    opt = cli.parse_args()
    if opt.development:
        from scripts import memory_source as source

        with source.compiled() as api:
            a = sample(api, 2398, 123001, control=True)
            b = sample(api, 2398, 250000)
            check_pair(a, 2398, [2398])
            check_pair(b, 2398, [])
            for member in a["pair"]:
                del member["control"]
            require(a == b, "development regeneration")
            print(
                "Paired development only",
                [(m["selection"], m["hits"]) for m in b["pair"]],
            )
        return
    if opt.generate:
        require(not opt.generate.exists(), "new destination required")
        data = generate(250000)
        archive(data)
        with opt.generate.open("xb") as f:
            f.write(gzip.compress(data, mtime=0))
        print("Closed", len(data), "bytes", digest(data))
        return
    with gzip.open(opt.verify or opt.archive or RESULT, "rb") as f:
        raw = f.read(1500001)
    require(len(raw) <= 1500000, "archive size")
    results = archive(raw)
    if opt.verify:
        require(generate(123001) == raw, "different re-generation")
        print("Recomputed all 64 pairs", digest(raw))
    print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    main()
