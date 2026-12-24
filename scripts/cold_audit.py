"""Recheck cold-start timing, exact menus and packed receipts without launching studies.

Acquisition is separate. Only --seal and --control read private controller
records. All other operations read a sealed public aggregate archive.
"""

import argparse
import gzip
import io
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, parse, require, validate, verify, wire
from scripts import cold_stats as s
from scripts import paired_audit as audit
from scripts import paired_clock as c

STORE = ROOT / "results/cold-history.json.gz"
MAX = 128 * 1024**2


def widths(row):
    if row.get("interrupted"):
        return row["partial"]
    return row["arms"]


def menus(row):
    requested = widths(row)
    if not requested:
        return {}
    history = row.get("history")
    if history is None:
        history = _source(row)[0]
    cfg = row["start"]
    plans, fallback = c.fit_plans(
        wire(history), s.name(row["index"], cfg["seed"]), s.SOURCE, cfg["blocks"]
    )
    selected = {}
    for arm, r in requested.items():
        require(
            r["fallback"] == fallback and r["plan_sha256"] == digest(wire(plans[arm])),
            "refitting disagrees with registered integer plan",
        )
        selected[arm] = plans[arm]
    return selected


def match_plan(row, plans):
    arms = widths(row)
    require(set(plans) == set(arms), "missing or additional plan")
    shared = None
    for a, p in plans.items():
        n, _ = validate(p)
        require(digest(wire(p)) == arms[a]["plan_sha256"], "plan pin")
        cfg = row["start"]
        require(
            n == 60000000
            and p["expected_slots"] == cfg["blocks"] * c.SIZE
            and p["arm"] == "bounded"
            and p["block"] == c.SIZE
            and p["attempt"] == p["slots"] == 1
            and p["source"] == s.SOURCE
            and p["job"] == s.name(row["index"], cfg["seed"])
            and p["evidence"] == "packed-replay",
            "service configuration",
        )
        if not row.get("interrupted"):
            require(p["source_sha256"] == row["history_sha256"], "history binding")
        require(
            (p["schedule"], p["extension"])
            == {
                s.END: ("endpoint", "constant"),
                s.STOP: ("anytime", "constant"),
                s.CANDIDATE: ("adaptive", "range"),
            }[a],
            "policy",
        )
        common = {
            k: v
            for k, v in p.items()
            if k not in ("prior", "candidates", "schedule", "extension")
        }
        if shared is None:
            shared = common
        require(wire(common) == wire(shared), "different assumptions or geometry")
    if s.STOP in plans and s.END in plans:
        require(
            wire({**plans[s.STOP], "schedule": "endpoint"}) == wire(plans[s.END]),
            "different reference score",
        )


def _source(row):
    from scripts import cold_clock as clock

    cal, tape = clock.sample(row["mode"], row["index"])
    counts = [sum(v) for v in zip(*(q for q, h in audit.folded(cal)), strict=True)]
    if not row.get("interrupted"):
        require(
            counts == row["history"]
            and digest(wire(counts)) == row["history_sha256"]
            and c.tape_hash(cal) == row["calibration_sha256"]
            and c.tape_hash(tape) == row["tape_sha256"],
            "raw calibration, test or summary drift",
        )
    return counts, tape


def execute(row, plans, work, *, kernel=None, refit=False, export=False, node=False):
    """Recompute the certified decisions and raw counts without service clocks."""
    match_plan(row, plans)
    if not plans:
        return 0
    counts, tape = _source(row)
    if refit:
        require(
            wire(menus({**row, "history": counts})) == wire(plans),
            "different integer fit",
        )
    frames = audit.folded(tape)
    capture = work / "source.slots"
    with capture.open("xb") as out:
        for block in tape:
            out.write(block)
    with (work / "history.json").open("xb") as out:
        out.write(wire(counts))
    for a, p in plans.items():
        record = widths(row)[a]
        require(p["source_sha256"] == digest(wire(counts)), "changed calibration pin")
        out = io.BytesIO()
        cert = verify(p, iter(frames), out)
        encoded = wire(cert)
        require(
            all(
                cert[k] == record[k]
                for k in ("status", "frames", "chain_sha256", "plan_sha256")
            )
            and record["trace_sha256"] == digest(out.getvalue())
            and record["certificate_sha256"] == digest(encoded),
            "time record disagrees with certificate",
        )
        require(
            cert["max_total_standard_robustness"] == 480
            and cert["risk_denominator"] == 1 << 64,
            "different resource or risk",
        )
        d = work / a
        d.mkdir()
        paths = (d / "plan", d / "trace.jsonl", d / "certificate.json")
        for path, body in zip(paths, (wire(p), out.getvalue(), encoded), strict=True):
            with path.open("xb") as f:
                f.write(body)
        h = record["plan_sha256"]
        if kernel is not None:
            import packed_check

            stage = d / "verification"
            stage.mkdir()
            result = packed_check.validate(*paths, capture, h, kernel, stage)
            require(wire(result) == encoded, "independent raw counter")
        if export or kernel is None:
            require(wire(check.check(*paths, capture, h)) == encoded, "raw check")
        if node:
            raw = subprocess.check_output(
                [
                    "node",
                    ROOT / "inspector/verify.cjs",
                    *paths,
                    "--raw",
                    capture,
                    "--pin",
                    h,
                    "--json",
                ]
            )
            require(
                parse(raw)
                == {
                    "arithmetic": "checked",
                    "certificate": cert,
                    "physical": "unverified",
                },
                "separate raw checker",
            )
        if export:
            print(
                "Rebuilt",
                a,
                cert["status"],
                cert["consumed"],
                "registered pin",
                h,
                flush=True,
            )
    return len(plans)


def _init(path):
    import packed_check

    global KERNEL
    KERNEL = packed_check.Kernel(path)


def _job(task):
    row, plans, refit, node = task
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as name:
        chosen = menus(row) if plans is None else plans
        total = execute(row, chosen, Path(name), kernel=KERNEL, refit=refit, node=node)
    return total, chosen if plans is None else None


def verify_all(body, workers, refit, node=False):
    import numpy as np

    import packed_check

    require(
        np.__version__ == "2.3.5" and shutil.which("cc"), "use NumPy 2.3.5 and C11 cc"
    )
    rows = body["records"]
    saved = body.get("plans", [None] * len(rows))
    require(len(saved) == len(rows), "number of plan sets")
    menus_out = []
    n = 0
    jobs = ((row, p, refit, node) for row, p in zip(rows, saved, strict=True))
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as temp:
        lib = packed_check.build(Path(temp))
        with ProcessPoolExecutor(
            max_workers=workers, initializer=_init, initargs=(lib,)
        ) as pool:
            for i, (count, choices) in enumerate(pool.map(_job, jobs), 1):
                n += count
                if i % 16 == 0:
                    print("Raw replays", i, "of", len(rows), flush=True)
                if choices is not None:
                    menus_out.append(choices)
    if "plans" not in body:
        body["plans"] = menus_out
    print(
        n, "streaming certificates reconstructed and independently checked.", flush=True
    )


def inspect(body, mode):
    config = body["profile"]
    require(
        config["mode"] == mode
        and config["numpy"] == "2.3.5"
        and config["pin"] == (s.freeze() if mode == "study" else "engineering"),
        "incorrect profile",
    )
    s.digest_ok(config["kernel_sha256"])
    audit.natural(config["build_ns"])
    rows, plans = body["records"], body["plans"]
    require(
        len(rows) == len(plans)
        and [r["index"] for r in rows] == list(range(len(rows))),
        "different order",
    )
    s.validate(mode, rows, True)
    for row, menus_in in zip(rows, plans, strict=True):
        match_plan(row, menus_in)
    if mode != "study":
        return None
    return s.conclusion(rows)


def read(path=STORE):
    with gzip.open(path, "rb") as z:
        v = z.read(MAX + 1)
    require(len(v) <= MAX, "length limit")
    body = json.loads(v)
    require(
        wire(body) == v and set(body) == {"profile", "records", "plans"},
        "cold archive form",
    )
    return body


def seal(body, path):
    v = wire(body)
    require(len(v) <= MAX, "length limit")
    with (
        path.open("xb") as out,
        gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0) as z,
    ):
        z.write(v)
    require(wire(read(path)) == v, "archive round trip")


def acquire_summary(folder, mode):
    """Read only a closed controller directory under the same external lease."""
    import fcntl

    from scripts import cold_clock

    require((mode == "study") == (folder.resolve() == s.STUDY.resolve()), "wrong scope")
    with (folder / "lease").open("rb") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        profile = parse((folder / "profile").read_bytes())
        require(
            profile["mode"] == mode
            and profile["kernel"] in ("packed.dylib", "packed.so")
            and digest((folder / profile["kernel"]).read_bytes())
            == profile["kernel_sha256"],
            "kernel",
        )
        rows = cold_clock.read(folder, mode)
        return {"profile": profile, "records": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    op = p.add_mutually_exclusive_group()
    op.add_argument(
        "--seal", type=Path, help="only after closure, new public archive path"
    )
    op.add_argument(
        "--control", type=Path, help="engineering run with a distinct simulation seed"
    )
    op.add_argument(
        "--export", type=Path, help="reconstruct one request in a new directory"
    )
    op.add_argument(
        "--full",
        action="store_true",
        help="recreate every available raw decision without delays",
    )
    p.add_argument("--node", action="store_true")
    p.add_argument("--refit", action="store_true")
    p.add_argument("--index", type=int, choices=range(s.N), metavar="INDEX", default=0)
    p.add_argument(
        "--workers", type=int, default=2, choices=range(1, 13), metavar="WORKERS"
    )
    p.add_argument("--archive", type=Path, default=STORE)
    a = p.parse_args()
    if a.node and not shutil.which("node"):
        p.error("Node is required")
    if (a.node or a.refit) and not (a.control or a.full or a.seal or a.export):
        p.error("specify the raw checks to run")
    (ROOT / "build").mkdir(exist_ok=True)
    if a.control or a.seal:
        if a.seal and a.seal.exists():
            p.error("use an unused archive path")
        base = a.control or s.STUDY
        mode = parse((base / "profile").read_bytes())["mode"] if a.control else "study"
        require(not a.control or mode in ("short", "fast", "control"), "not a control")
        data = acquire_summary(base, mode)
        verify_all(data, a.workers, a.refit, a.node)
        stats = inspect(data, mode)
        if a.seal:
            seal(data, a.seal)
        else:
            print("Engineering control only", mode)
    else:
        data = read(a.archive)
        stats = inspect(data, "study")
        if a.full:
            verify_all(data, a.workers, a.refit, a.node)
        if a.export:
            record = data["records"][a.index]
            require(
                not record.get("interrupted"),
                "cannot use an interrupted group as an example",
            )
            a.export.mkdir()
            execute(
                record,
                data["plans"][a.index],
                a.export,
                refit=a.refit,
                export=True,
                node=a.node,
            )
    if stats:
        print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
