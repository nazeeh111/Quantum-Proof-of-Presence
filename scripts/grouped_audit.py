"""Reconstruct, seal or recheck grouped-clock requests without re-enrollment.

The independent source reader here regenerates each requested word directly
from its bits, in the original order within each setting. The statistics
can also be checked with only the released summaries.
"""

import argparse
import bisect
import csv
import gzip
import hashlib
import io
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, histogram, parse, require, verify, wire
from scripts import grouped as g
from scripts import grouped_stats as s

RAW = ROOT / "results/grouped-clock.json.gz"
SUMMARY = ROOT / "results/grouped-stats.json"
TABLE = ROOT / "results/grouped.json"
STAMP = ROOT / "data/grouped.sha256"


def fingerprint():
    data = STAMP.read_bytes()
    for line in data.decode().splitlines():
        expected, name = line.split("  ")
        require(expected == digest((ROOT / name).read_bytes()), "pinned input " + name)
    return digest(data)


def read_items(root, control):
    config = parse((root / "registered").read_bytes())
    expected = s.calendar(control)
    require(
        config["control"] == control
        and config["calendar"] == expected
        and config["pins"] == ("control" if control else fingerprint()),
        "registration",
    )
    files = {f"{i:04d}" for i in range(len(expected))} | {"lease", "registered"}
    require(
        files == {p.name for p in root.iterdir()}, "missing or additional enrollment"
    )
    events = []
    for i, (series, j, _) in enumerate(expected):
        entry, _ = s.status(root / f"{i:04d}", series, j)
        events.append(entry)
    return {"registration": config, "records": events}


def full_tape(data, series, i):
    """Second implementation of the response queues and setting packing."""
    start = 10_000 + 22_500 * (i % 4)
    seen = [0, 0, 0, 0]
    out = bytearray()
    for k in range(120):
        challenge = hashlib.shake_256(wire(["schedule-v1", series, i, k + 1])).digest(
            500
        )
        for byte in challenge:
            x, u, v = (byte % 2, (byte // 2) % 2, (byte // 4) % 2)
            z = x + 2 * (u ^ v)
            if seen[z] == 22_500:
                return bytes(out)
            first, last = divmod(data[1][z][start + seen[z]], 2)
            seen[z] += 1
            out.append(x + 2 * u + 4 * v + 8 * first + 16 * last + 32 * last)
    return bytes(out)


def recheck(item, data, stored=None):
    row = item["row"]
    if "retired" in row:
        return 0
    series, i, j = row["series"], row["index"], row["batch"]
    raw = full_tape(data, series, i)
    f = [raw[k : k + 500] for k in range(0, len(raw), 500)]
    counts = [(histogram(b), digest(b)) for b in f]
    template = parse(g.BASE.read_bytes())
    ticket = g.source_id(data, j, series, i)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as name:
        for clock, a in row["order"]:
            p = g.plan(template, a, ticket, j, series, i)
            p["job"] += "-" + clock
            info = row["arms"][clock][a]
            trace = io.BytesIO()
            c = verify(p, counts, trace)
            tape = raw[: c["consumed"]]
            expect = g.summary(c, trace.getvalue(), tape)
            require(
                wire(expect) == wire({k: info[k] for k in expect}),
                "raw schedule decision",
            )
            if stored:
                work = stored / (clock + "-" + a)
                names = ("plan", "trace", "certificate", "packed", "used")
                files = [work / x for x in names]
                materials = (
                    wire(p),
                    trace.getvalue(),
                    wire(c),
                    tape,
                    wire(expect["plan_sha256"]),
                )
                require(
                    all(
                        f.read_bytes() == b
                        for f, b in zip(files, materials, strict=True)
                    ),
                    "saved bytes",
                )
                result = check.check(*files[:4], pin=expect["plan_sha256"])
                require(wire(result) == wire(c), "saved certificate")
            else:
                d = Path(name) / (clock + "-" + a)
                d.mkdir()
                g.check_one(d, p, trace.getvalue(), tape, c)
    return len(row["order"])


def init(source):
    global STATE
    STATE = g.controls() if source is None else g.load(source)


def job(pair):
    return recheck(pair[0], STATE, pair[1])


def repeat(raw, source, stored, workers):
    """No sleep and no attempt issuance. Fresh processes do numerical replay."""
    (ROOT / "build").mkdir(exist_ok=True)
    data = g.controls() if source is None else g.load(source)
    require(raw["registration"]["inputs"] == data[0], "file hashes")
    pairs = [
        (v, None if stored is None else stored / f"{i:04d}")
        for i, v in enumerate(raw["records"])
    ]
    n = 0
    with ProcessPoolExecutor(
        max_workers=workers, initializer=init, initargs=(source,)
    ) as pool:
        for i, k in enumerate(pool.map(job, pairs, chunksize=4), 1):
            n += k
            if i % 100 == 0:
                print(
                    i,
                    "complete or conservatively retired,",
                    n,
                    "raw checks",
                    flush=True,
                )
    print("Independently reconstructed and checked", n, "consumed prefixes", flush=True)


def steps(raw, control):
    out = {}
    n = 4 if control else s.N
    for label, obs in [("warm", raw["records"][:n]), ("cold", raw["records"][n:])]:
        for mode in s.MODES:
            for a in g.ARMS:
                bounds = [s.timing(v["row"], mode, a) for v in obs]
                lo, hi = [
                    sorted(v[j] for v in bounds if v[j] is not None) for j in (0, 1)
                ]
                out[(label, mode, a)] = [
                    (
                        t,
                        bisect.bisect_right(hi, t),
                        bisect.bisect_right(lo, t),
                        len(obs),
                    )
                    for t in sorted(set(lo + hi + [0]))
                ]
    return out


def write_steps(path, curves):
    with path.open("x", encoding="ascii", newline="") as f:
        rows = csv.writer(f)
        rows.writerow(["service", "release", "test", "ns", "certain", "possible", "n"])
        for key, values in curves.items():
            for v in values:
                rows.writerow([*key, *v])


def unpack(content):
    # The archive contains thousands of individually delimited enrollment
    # records. Do not relax the 64 KiB rule on protocol lines.
    limit = 128 * 1024 * 1024
    with gzip.GzipFile(fileobj=io.BytesIO(content), mode="rb") as z:
        buf = z.read(limit + 1)
    require(len(buf) <= limit, "clock archive exceeds cap")
    data = json.loads(buf)
    require(wire(data) == buf, "noncanonical timing archive")
    return data


def encode(report):
    return (json.dumps(report, sort_keys=True, indent=2) + "\n").encode("ascii")


def summary(raw, control):
    conf = raw["registration"]
    require(
        conf["control"] == control
        and conf["calendar"] == s.calendar(control)
        and conf["pins"] == ("control" if control else fingerprint()),
        "registration",
    )
    if not control:
        ids = [v["sha256"] for v in json.loads(TABLE.read_bytes())["input"]["files"]]
        require(conf["inputs"] == ids, "archive reference identity")
    result = s.analyse(raw["records"], control)
    result["scope"] = (
        "Hypothetical schedule on pre-recorded strata. Actual software timings only."
    )
    curves = steps(raw, control)
    result["steps_sha256"] = digest(wire([[list(k), v] for k, v in curves.items()]))
    return result, curves


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--seal",
        type=Path,
        help="only after enrollment. Supply the private measurement directory",
    )
    p.add_argument(
        "--output", type=Path, help="write new measurements to this new directory"
    )
    p.add_argument("--control", action="store_true")
    p.add_argument(
        "--source",
        type=Path,
        help="regenerate every available request from the four source files",
    )
    p.add_argument("--workers", type=int, choices=range(1, 17), default=2)
    p.add_argument("--csv", type=Path)
    a = p.parse_args()
    if a.seal:
        if not a.output or (a.source is None) != a.control:
            p.error("need --output, plus --source or --control")
        data = read_items(a.seal, a.control)
        report, curves = summary(data, a.control)
        repeat(data, a.source, a.seal, a.workers)
        a.output.mkdir()
        f = a.output / RAW.name
        with (
            f.open("xb") as file,
            gzip.GzipFile(fileobj=file, mode="wb", filename="", mtime=0) as z,
        ):
            z.write(wire(data))
        require(data == unpack(f.read_bytes()), "round trip")
        report["archive_sha256"] = digest(f.read_bytes())
        with (a.output / SUMMARY.name).open("xb") as file:
            file.write(encode(report))
    else:
        if a.control or a.output:
            p.error("only with --seal")
        content = RAW.read_bytes()
        expected = json.loads(SUMMARY.read_bytes())
        require(digest(content) == expected["archive_sha256"], "archive hash")
        data = unpack(content)
        report, curves = summary(data, False)
        report["archive_sha256"] = digest(content)
        require(encode(report) == SUMMARY.read_bytes(), "timing report")
        if a.source:
            repeat(data, a.source, None, a.workers)
    print(report["scope"], "n", report["panels"]["warm"]["paced"]["arms"][g.RANGE]["n"])
    for name, val in report["panels"]["warm"].items():
        print(name, {k: v["qualifies"] for k, v in val["comparisons"].items()})
    if a.csv:
        write_steps(a.csv, curves)


if __name__ == "__main__":
    main()
