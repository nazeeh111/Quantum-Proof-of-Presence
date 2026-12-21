"""Causal use of four *separate* ordered CHSH lists.

The laboratory had neither a common setting order nor two measured replies
in these files. The interleaving, XOR split and second reply are synthetic.
Only the two outcomes at the head of the requested queue are consumed.
"""

import hashlib
import io
import os
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, histogram, parse, require, table, verify, wire

REVISION = "d45624616a57a8b98da2ad85b4aa254855ce1202"
REPO = "dorahacksglobal/quantum-randomness-generator"
# Row order x + 2y throughout. The public table instead lists 00,01,10,11.
FILES = (
    (
        "rigetti_a0b0_raw.txt",
        "a07ac8bf6a610a211b8d7406cebac4d91565a253",
        [41998, 7712, 8590, 41700],
    ),
    (
        "rigetti_a1b0_raw.txt",
        "3d2e5867037d11334c29a5119260105ed3f3f80d",
        [41091, 12469, 9505, 36935],
    ),
    (
        "rigetti_a0b1_raw.txt",
        "0cd5a8c9ac52ef364a7d358a3cfe2d6899c62dc4",
        [36513, 12554, 7498, 43435],
    ),
    (
        "rigetti_a1b1_raw.txt",
        "989065fa2883eb09d7618c0f7567ca1dc1811763",
        [9583, 44280, 35503, 10634],
    ),
)
WARMUP = 10_000
LENGTH = 22_500
BATCHES = 4
ROWS = 100_000
STEP = 500
HORIZON = 60_000
LOOKS = HORIZON // STEP
CUT = 44_361_419_555_836_544
WIN = 64_538_521_137_571
LOSS = -223_143_551_314_210
SPLIT = -68_992_871_486_952
RANGE = "averaged"
FIXED = "setting"
ENDPOINT = "endpoint"
ARMS = (RANGE, FIXED, ENDPOINT)
GATES = {RANGE: 108_361_419_555_836_864, FIXED: 140_361_419_555_836_544}
BASE = ROOT / "math/matched-coupled.plan"
WEIGHTS = [
    10**10 if (a ^ b) == (row == 3) else 7_500_000_000
    for row in range(4)
    for b in (0, 1)
    for a in (0, 1)
]
FACES = bytes((i // 2) * 8 + (i % 2) * 48 for i in range(4))
BITS = bytes(i & 7 for i in range(256))
CODES = bytes((i & 1) | (((i >> 1) ^ (i >> 2)) & 1) << 1 for i in range(256))


def read_blob(folder, index, fetch):
    """Read exact bytes and verify the recorded Git object before ingestion."""
    name, blob, _ = FILES[index]
    path = folder / name

    def checked(v):
        require(len(v) == ROWS * 4, "archive length")
        tag = b"blob " + str(len(v)).encode() + b"\0"
        require(
            hashlib.sha1(tag + v, usedforsecurity=False).hexdigest() == blob,
            "Git object differs",
        )
        return v

    if not fetch or path.exists():
        with path.open("rb") as f:
            return checked(f.read(ROWS * 4 + 1))
    folder.mkdir(exist_ok=True, parents=True)
    req = Request(
        f"https://api.github.com/repos/{REPO}/git/blobs/{blob}",
        headers={
            "Accept": "application/vnd.github.raw+json",
            "User-Agent": "Bell-record-audit/1",
        },
    )
    with urlopen(req, timeout=120) as r:
        raw = checked(r.read(ROWS * 4 + 1))
    decode(raw)
    with tempfile.NamedTemporaryFile(dir=folder) as tmp:
        tmp.write(raw)
        tmp.flush()
        os.link(tmp.name, path)
    return raw


def decode(raw):
    """Two ASCII bit columns. Index 2a+b stores the listed order."""
    require(
        len(raw) == 4 * ROWS and raw[1::4] == b" " * ROWS and raw[3::4] == b"\n" * ROWS,
        "layout",
    )
    a, b = raw[::4], raw[2::4]
    require(set(a + b) <= {48, 49}, "non-binary outcome")
    return bytes(2 * (x - 48) + y - 48 for x, y in zip(a, b, strict=True))


def load(folder, fetch=False):
    raw = [read_blob(folder, i, fetch) for i in range(4)]
    return [digest(v) for v in raw], [decode(v) for v in raw]


def controls():
    """Engineering fixture. No archive data or evaluation scheduler."""
    out = []
    for r in range(4):
        x = hashlib.shake_256(wire(["synthetic-only", r])).digest(ROWS)
        out.append(bytes(3 * (i & 1) ^ int((i >> 1) >= 102) ^ int(r == 3) for i in x))
    return [digest(v) for v in out], out


def counts(arr):
    arr = bytes(arr)
    return [arr.count(i) for i in range(4)]


def headings():
    """Report both readings. Settings are rows in the notebook dictionaries."""
    rows = [FILES[i][2] for i in (0, 2, 1, 3)]
    columns = list(zip(*rows, strict=True))

    def hits(x):
        return sum(
            n
            for r, lines in enumerate(x)
            for j, n in enumerate(lines)
            if (r == 3) == (j in (1, 2))
        )

    return {
        "notebook_per_setting": [sum(a) for a in rows],
        "notebook_wins": hits(rows),
        "readme_per_labeled_setting": [sum(a) for a in columns],
        "readme_wins_using_labels": hits(columns),
    }


def inventory(data):
    hashes, arrays = data
    detail = []
    for i, ((name, blob, published), sha, a) in enumerate(
        zip(FILES, hashes, arrays, strict=True)
    ):
        require(len(a) == ROWS and set(a) <= set(range(4)), "row integrity")
        actual = counts(a)
        first = counts(a[:WARMUP])
        bins = [counts(batch(data, j)[i]) for j in range(BATCHES)]
        require([sum(x) for x in zip(first, *bins, strict=True)] == actual, "split")
        detail.append(
            {
                "file": name,
                "blob": blob,
                "sha256": sha,
                "counts": actual,
                "reported": published,
                "difference": [x - y for x, y in zip(actual, published, strict=True)],
                "development": first,
                "held_out": bins,
            }
        )
    return {
        "repository": REPO,
        "revision": REVISION,
        "public_table": headings(),
        "files": detail,
        "matches": all(v["counts"] == v["reported"] for v in detail),
        "wins": sum(
            n
            for i, a in enumerate(arrays)
            for j, n in enumerate(counts(a))
            if (j in (1, 2)) == (i == 3)
        ),
        "total": ROWS * 4,
    }


def batch(data, j):
    require(type(j) is int and 0 <= j < BATCHES, "group number")
    offset = WARMUP + j * LENGTH
    return tuple(memoryview(a)[offset : offset + LENGTH].toreadonly() for a in data[1])


def gates():
    ref = None
    for extension in ("range", "constant", "floor", "constant_ns"):
        v, s = table(WEIGHTS, extension)
        require(
            (v, s) == check.factors(WEIGHTS, extension), "independent CHSH analysis"
        )
        if ref is None:
            ref = v
        require(v == ref and set(v) == {WIN, LOSS, SPLIT}, "different increments")
        name = RANGE if extension == "range" else FIXED
        require(CUT + 480 * s == GATES[name], "CHSH charge")
        for i, z in enumerate(v):
            a, b, c = (i >> 2) & 1, (i >> 3) & 1, i >> 4
            require(
                z == (SPLIT if b != c else (WIN if (a ^ b) == (i % 4 == 3) else LOSS)),
                "CHSH table order",
            )
    return GATES


def source_id(data, j, series, i):
    return digest(wire(["grouped-split-copy-v1", data[0], j, series, i]))


def plan(template, arm, source, j, series, i):
    require(arm in ARMS, "arm")
    out = dict(template)
    out.update(
        job=f"queue-{series}-{j}-{i}-{arm}",
        source="grouped-hypothetical-split-copied-return",
        source_sha256=source,
        evidence="packed-replay",
        block=STEP,
        expected_slots=HORIZON,
        candidates=[WEIGHTS],
        extension="range" if arm == RANGE else "constant",
        schedule="endpoint" if arm == ENDPOINT else "anytime",
    )
    return out


def challenge(series, i, k):
    # No row dependence and no service label. May replay the same schedule
    # across all four strata. This deterministic example carries no entropy claim.
    return (
        hashlib.shake_256(wire(["schedule-v1", series, i, k]))
        .digest(STEP)
        .translate(BITS)
    )


def packet(queues, cursors, settings):
    out = bytearray()
    for bits in settings:
        require(bits < 8, "setting byte")
        r = CODES[bits]
        k = cursors[r]
        if k >= len(queues[r]):
            break
        out.append(bits | FACES[queues[r][k]])
        cursors[r] = k + 1
    return bytes(out)


def stream(queues, series, i, raw, release=None):
    positions = [0, 0, 0, 0]
    for k in range(1, LOOKS + 1):
        if release:
            release(k)
        block = packet(queues, positions, challenge(series, i, k))
        if not block:
            return
        raw.write(block)
        yield histogram(block), digest(block)
        if len(block) < STEP:
            return


def check_one(work, p, trace, packed, cert):
    """Persist four inputs, require independent reconstruction from raw bytes."""
    pin = digest(wire(p))
    paths = [
        work / x for x in ("plan", "trace.jsonl", "certificate.json", "source.slots")
    ]
    for path, v in zip(paths, (wire(p), trace, wire(cert), packed), strict=True):
        with path.open("xb") as f:
            f.write(v)
    ret = check.check(*paths, pin=pin)
    require(wire(ret) == wire(cert), "different decision")
    return pin


def summary(c, trace, packed):
    return {
        **{
            k: c[k]
            for k in (
                "plan_sha256",
                "chain_sha256",
                "status",
                "reason",
                "consumed",
                "log_lower_ticks",
                "debit_upper_ticks",
            )
        },
        "certificate_sha256": digest(wire(c)),
        "trace_sha256": digest(trace),
        "raw_sha256": digest(packed),
    }


def one(data, j, series, i, arm, directory=None):
    identity = source_id(data, j, series, i)
    template = parse(BASE.read_bytes())
    p = plan(template, arm, identity, j, series, i)
    packed = io.BytesIO()
    trace = io.BytesIO()
    cert = verify(p, stream(batch(data, j), series, i, packed), trace)
    if directory:
        directory.mkdir()
        check_one(directory, p, trace.getvalue(), packed.getvalue(), cert)
    return summary(cert, trace.getvalue(), packed.getvalue())


def example(data, j, dest):
    dest.mkdir()
    return {a: one(data, j, "common", 0, a, dest / a) for a in ARMS}
