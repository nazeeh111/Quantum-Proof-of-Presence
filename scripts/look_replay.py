"""Four registered alternatives on a common chronological two-party transfer.

Recreate every decision with no external downloads. With --source, also
derive the finer integer histograms from the four pinned public recordings.
"""

import argparse
import base64
import gzip
import io
import json
import shutil
import sys
import tempfile
import zlib
from pathlib import Path
from subprocess import run

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import Stream, digest, require, wire
from scripts.look_grids import RULES

RATE = 250_000
TOTAL = 60_000_000
PER = 15_000_000
PINS = "86575e2450afbda426556ce48e0952fe740cc17f9f11f4eac23d0b49537959ee"
OLD = "f816977e52334223365a899c73417e7e4324d98c150d59120bd69ae0592c8eee"
INPUT = ROOT / "data/look-counts.json.gz"
REPORT = ROOT / "results/look-transfer.json"
REGISTRATION = "222236f2d92ee6c08a2870387f282f86a52a606b"


def pinned(name, sha):
    raw = (ROOT / "data" / name).read_bytes()
    require(digest(raw) == sha, "source map changed")
    return json.loads(raw)


def records():
    files = pinned("curby.json", PINS)["records"][1:]
    require(
        [i["round"] for i in files] == list(range(28294, 28298)), "recording chronology"
    )
    return files


def boundaries():
    return sorted(
        {TOTAL} | {x for ms in RULES for x in range(250 * ms, TOTAL, 250 * ms)}
    )


def derive(root):
    """Decode one pulse at a time. The verifier sees only complete groups."""
    import numpy as np

    end_points = boundaries()
    out = []
    offset = 0
    for pin in records():
        file = Path(root) / "curby" / (str(pin["round"]) + ".bin")
        require(file.stat().st_size == pin["bytes"], "unexpected input size")
        raw = file.read_bytes()
        require(digest(raw) == pin["sha256"], "two-party recording digest")
        data = base64.b64decode(b"".join(raw.split()), validate=True)
        decoder = zlib.decompressobj()
        decoded = decoder.decompress(data, 100_000_000)
        require(
            decoder.eof
            and not decoder.unused_data
            and len(decoded) % 4 == 0
            and len(decoded) >= 4 * PER,
            "corrupt pulse",
        )
        x, y, a, b = (
            np.frombuffer(decoded, count=4 * PER, dtype=np.uint8).reshape(-1, 4).T
        )
        require(
            x.min() >= 1 and y.min() >= 1 and x.max() <= 2 and y.max() <= 2,
            "two-party alphabet",
        )
        symbol = x - 1 + 2 * (y - 1) + 4 * (a > 0) + 8 * (b > 0)
        past = 0
        while len(out) < len(end_points) and end_points[len(out)] <= offset + PER:
            end = end_points[len(out)] - offset
            counts = np.bincount(symbol[past:end], minlength=16).tolist()
            out.append(counts)
            past = end
        require(past == PER, "grid must include pulse boundary")
        offset += PER
    validate(out)
    return wire(out)


def validate(rows):
    """Pin every earlier one-second result before disaggregating its looks."""
    want = pinned("curby-bins.json", OLD)[1:]
    require([r["round"] for r in want] == [v["round"] for v in records()], "old order")
    seconds = [y for r in want for y in r["seconds"]]
    require(len(seconds) == TOTAL // RATE, "second count")
    edges = boundaries()
    require(type(rows) is list and len(rows) == len(edges), "incomplete grid")
    prev = 0
    hist = [0] * 16
    for edge, row in zip(edges, rows, strict=True):
        require(
            type(row) is list
            and len(row) == 16
            and all(type(x) is int and x >= 0 for x in row)
            and sum(row) == edge - prev,
            "fractional bin",
        )
        hist = [x + y for x, y in zip(hist, row, strict=True)]
        if edge % RATE == 0:
            require(
                expand(hist) == seconds[edge // RATE - 1], "one-second disagreement"
            )
            hist = [0] * 16
        prev = edge


def expand(row):
    """The single recorded reply occupies both hypothetical return fields."""
    return row[:8] + [0] * 16 + row[8:]


def read():
    raw = INPUT.read_bytes()
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        data = f.read(2_000_001)
    require(len(data) <= 2_000_000, "excess aggregate data")
    require(
        digest(data)
        == "afd0c52dbcd7a4ba6e16feb4ed43255d9643f34d4a8d63a2bf7341c372aad1e2",
        "unregistered counts",
    )
    obj = json.loads(data)
    require(wire(obj) == data, "noncanonical rows")
    validate(obj)
    return obj, digest(data)


def plans(aggregate):
    pin = digest(
        wire([REGISTRATION, PINS, aggregate, *[r["sha256"] for r in records()]])
    )
    result = {}
    for ms, (name, sha) in RULES.items():
        raw = (ROOT / "math" / (name + ".plan")).read_bytes()
        require(digest(raw) == sha, "changed scored calendar")
        p = json.loads(raw)
        p.update(
            evidence="two-party-surrogate",
            source="curby-28294-28297-duplicated-return",
            source_sha256=pin,
            job=f"transfer-looks-{ms}ms",
        )
        require(
            p["block"] == ms * 250
            and p["slots"] == 1
            and p["expected_slots"] == TOTAL
            and p["arm"] == "bounded",
            "calendar",
        )
        require(
            all(
                p[k] == v
                for alt in result.values()
                for k, v in alt.items()
                if k not in ("job", "block")
            ),
            "unmatched plans",
        )
        result[ms] = p
    return result


def blocks(edges, rows, width):
    """Issue only the next requested scheduled block, never a future score."""
    h = [0] * 16
    for end, row in zip(edges, rows, strict=True):
        h = [a + b for a, b in zip(h, row, strict=True)]
        if end % width == 0 or end == TOTAL:
            yield end, expand(h)
            h = [0] * 16


def replay_one(rows, p, folder, node):
    folder.mkdir(exist_ok=False)
    plan, trace, certificate = [
        folder / k for k in ("plan.json", "trace.jsonl", "certificate.json")
    ]
    plan.write_bytes(wire(p))
    pin = digest(plan.read_bytes())
    stream = Stream(p)
    reader = blocks(boundaries(), rows, p["block"])
    with trace.open("xb") as sink:
        while not stream.accepted and stream.n < TOTAL:
            choice = stream.next_choice()
            end, freq = next(reader)
            frame = stream.take(freq, None, choice)
            require(stream.n == end and not stream.short, "calendar coverage")
            sink.write(wire(frame))
    obj = stream.finish()
    certificate.write_bytes(wire(obj))
    require(check.check(plan, trace, certificate, pin=pin) == obj, "independent check")
    if node:
        result = run(
            [
                node,
                str(ROOT / "inspector/verify.cjs"),
                plan,
                trace,
                certificate,
                "--pin",
                pin,
                "--json",
            ],
            check=True,
            stdout=-1,
        )
        require(
            json.loads(result.stdout)
            == {"arithmetic": "checked", "certificate": obj, "physical": "unverified"},
            "JavaScript check",
        )
    return {
        "interval_ms": p["block"] // 250,
        "plan_sha256": pin,
        "status": obj["status"],
        "slots": obj["consumed"],
        "frames": obj["frames"],
        "elapsed_ms": obj["consumed"] // 250,
        "accepted_ms": obj["consumed"] // 250 if obj["status"] == "CROSSING" else None,
        "gross_ticks": obj["log_lower_ticks"],
        "debit_ticks": obj["debit_upper_ticks"],
        "threshold_ticks": obj["threshold_upper_ticks"],
        "trace_sha256": obj["chain_sha256"],
        "certificate_sha256": digest(certificate.read_bytes()),
    }


def assess(base, node=False, source=None):
    rows, pin = read()
    if source is not None:
        require(derive(source) == wire(rows), "finer recording mismatch")
    calendar = plans(pin)
    outputs = [replay_one(rows, p, base / str(ms), node) for ms, p in calendar.items()]
    for other in outputs[1:3]:
        at = other["accepted_ms"]
        if at is not None:
            require(
                outputs[0]["accepted_ms"] is not None
                and outputs[0]["accepted_ms"] <= at,
                "nested grids",
            )
    # Separate retrospective statistic. No second crossing or certificate.
    totals = expand([sum(c) for c in zip(*rows, strict=True)])
    score, cost = check.factors(calendar[20]["candidates"][0], "range")
    last = sum(a * b for a, b in zip(totals, score, strict=True))
    require(
        all(
            r["debit_ticks"] == 480 * cost
            and r["threshold_ticks"] == 64 * 693147180559946
            for r in outputs
        ),
        "gate identity",
    )
    return {
        "scope": "One post-evaluation two-party transfer with a duplicated reply. Virtual 250 kHz timing only.",
        "registration": REGISTRATION,
        "rounds": [r["round"] for r in records()],
        "union_bins": len(rows),
        "counts_sha256": pin,
        "endpoint_gross_ticks": last,
        "endpoint_hit": last >= 480 * cost + 64 * 693147180559946,
        "calendars": outputs,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, help="also rederive counts from DIR/curby")
    ap.add_argument(
        "--node", action="store_true", help="require JavaScript certificate checks"
    )
    args = ap.parse_args()
    node = shutil.which("node") if args.node else None
    require(not args.node or node, "Node is required by --node")
    (ROOT / "build").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=ROOT / "build", prefix="looks-"))
    record = assess(folder, node, args.source)
    require(record == json.loads(REPORT.read_bytes()), "changed diagnostic")
    print("Same two-party tape with copied return, virtual clock only.")
    for r in record["calendars"]:
        print(
            f"{r['interval_ms']:>4} ms  {r['status']:>8}  {r['slots']:>10,} slots  {r['frames']:>5} looks  {r['elapsed_ms'] / 1000:.3f} s"
        )
    print(
        "At the full endpoint the score is",
        "above the gate." if record["endpoint_hit"] else "below the gate.",
    )
    print("Checked outputs in", folder.relative_to(ROOT))


if __name__ == "__main__":
    main()
