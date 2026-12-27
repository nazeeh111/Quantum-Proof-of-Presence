"""Replay registered delivery audits without starting trials or driving instruments."""

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent import futures
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require
from scripts import group_check, measured, receipts, study_report


def command(script, *args):
    return [
        sys.executable,
        "-I",
        str(ROOT / "scripts" / (script + ".py")),
        *map(str, args),
    ]


def cover(n, workers):
    require(type(n) is int and n > 0 and 1 <= workers <= 16, "invalid batch dimensions")
    m = min(n, workers)
    return [(i * n // m, (i + 1) * n // m) for i in range(m)]


def check_shard(name, first, last, full, folder, refit):
    args = ["--range", f"{first}:{last}", "--packed"]
    if name == "fixed":
        args.append("--fixed")
    elif refit:
        args.append("--refit")
    if full:
        args.append("--node")
    where = folder / f"{name}-{first}-{last}.log"
    print("Checking", name, "requests", first, "through", last - 1, flush=True)
    with where.open("xb") as out:
        try:
            subprocess.run(command("receipts", *args), check=True, cwd=ROOT, stdout=out)
        except subprocess.CalledProcessError:
            print("Incomplete batch, see", where, file=sys.stderr, flush=True)
            raise
    return where


def check_all(body, workers, all_node, refit):
    """Run every index once in contiguous nonoverlapping ranges for each study."""
    output = Path(tempfile.mkdtemp(prefix="checked-streams-", dir=ROOT / "build"))
    with futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for name in ("paired", "fixed"):
            panel = body["panels"][name]
            jobs = [
                pool.submit(check_shard, name, a, b, all_node, output, refit)
                for a, b in cover(panel["n"], workers)
            ]
            for job in futures.as_completed(jobs):
                log = job.result()
                print("Checked batch", log.name, flush=True)
    print("Raw audit logs", output)


def inputs(source, extra, fetch=False):
    if not extra and source and (fetch or (source / "extra").is_dir()):
        extra = source / "extra"
    require(not fetch or extra is not None, "fetch requires a source directory")
    if extra:
        require(
            fetch or extra.is_dir(), "supply the original 2015 files or omit --extra"
        )
        args = ["--source", extra]
        if fetch:
            args.append("--fetch")
        if not importlib.util.find_spec("h5py"):
            print("No h5py. Only the Delft archives will be replayed.", flush=True)
            args.append("--delft-only")
        subprocess.run(command("recorded", *args), check=True, cwd=ROOT)
    else:
        subprocess.run(command("recorded"), check=True, cwd=ROOT)
    if not source:
        return None
    raw = (source / "curby").is_dir()
    if (
        (source / "beacon").is_dir()
        and raw
        and importlib.util.find_spec("cryptography")
    ):
        return source
    if raw:
        subprocess.run(
            command("beacon_clock", "--source", source), check=True, cwd=ROOT
        )
    print(
        "Signed workload recheck requires curby/ and beacon/ plus cryptography.",
        flush=True,
    )
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--source",
        type=Path,
        help="recheck the original Colorado archive under this directory",
    )
    p.add_argument(
        "--extra", type=Path, help="directory of optional 2015 archival inputs"
    )
    p.add_argument(
        "--fetch-extra",
        action="store_true",
        help="retrieve missing 2015 archives under --extra or --source DIR/extra",
    )
    p.add_argument("--workers", type=int, default=2, choices=range(1, 17))
    p.add_argument(
        "--full",
        action="store_true",
        help="independently check all raw streams with a native counter and Python",
    )
    p.add_argument(
        "--node-all",
        action="store_true",
        help="also run the separate JS checker on every synthetic clock receipt",
    )
    p.add_argument(
        "--refit",
        action="store_true",
        help="require numeric refits to reproduce every integer plan",
    )
    p.add_argument(
        "--csv",
        type=Path,
        help="write all measured panels, including closed March studies, to a fresh file",
    )
    a = p.parse_args()
    if (a.refit or a.node_all) and not a.full:
        p.error("add --full to use --refit or --node-all")
    if a.full:
        import numpy as np

        require(
            np.__version__ == "2.3.5" and shutil.which("cc") and shutil.which("node"),
            "full checks require NumPy 2.3.5, a trusted cc compiler and Node",
        )
    source = inputs(
        a.source.resolve() if a.source else None,
        a.extra.resolve() if a.extra else None,
        a.fetch_extra,
    )
    (ROOT / "build").mkdir(exist_ok=True)
    queue_path = a.source.resolve() / "grouped" if a.source else None
    if queue_path and queue_path.is_dir():
        if a.full:
            group_check.checks(queue_path, True, a.workers, clock=False)
        else:
            # Light source mode checks hashes and all three decisions per batch.
            data = group_check.g.load(queue_path)
            require(
                group_check.g.inventory(data)
                == group_check.joint.registered()["input"],
                "source table",
            )
            group_check.examples(data, None)
            group_check.checks(clock=False)
    else:
        group_check.checks(clock=False)
    body, curves = measured.replay(source)
    measured.match(body)
    subprocess.run(command("receipt_clocks", "--sensitivity"), check=True, cwd=ROOT)
    records = measured.paired_audit.read_archive(ROOT / "results" / measured.REQUESTS)[
        "records"
    ]
    receipts.saved(records)
    page = study_report.payload(
        body, curves, json.loads(study_report.lead_curve.OUT.read_bytes())
    )
    archive = study_report.build(page)
    require(archive == study_report.OUT.read_bytes(), "offline report differs")
    if node := shutil.which("node"):
        subprocess.run(
            [node, ROOT / "scripts/check_study.cjs", study_report.OUT],
            check=True,
            cwd=ROOT,
        )
    if a.csv:
        measured.export_table(page, page["curves"], a.csv)
    print(
        "Measured panels including closed March comparisons",
        len(page["panels"]),
        "empirical steps",
        sum(
            len(steps) for panel in page["curves"].values() for steps in panel.values()
        ),
        "SHA-256 prefix",
        page["stamp"],
        flush=True,
    )
    print(body["interpretation"], flush=True)
    for name in ("paired", "fixed", "service", "cold"):
        report = body[name + "_inference"]
        fields = (
            ["average_vs_reference", "coupled_vs_same_score"]
            if name == "fixed"
            else ["qualifies"]
        )
        print(
            name, report["n"], "enrollments", {k: report[k] for k in fields}, flush=True
        )
    signed = body["signed_inference"]
    print(
        "Signed input",
        signed["n"],
        "groups. Qualified marginal comparisons",
        [k for k, r in signed["comparisons"].items() if r["qualifies"]],
        flush=True,
    )
    print(
        "Seven-study family verified separately with",
        len(body["panels"]),
        "panels and",
        sum(v["tests"] for v in body["seven_inference"].values()),
        "joint timing tests. Curve hash",
        body["cdf_sha256"],
        flush=True,
    )
    if a.full:
        (ROOT / "build").mkdir(exist_ok=True)
        for study in ("paired", "fixed"):
            # Two additional three-reader replays, one complete request per study.
            missing = set(body[study + "_inference"]["unresolved"])
            chosen = next(
                (i for i in range(body[study + "_inference"]["n"]) if i not in missing),
                None,
            )
            if chosen is None:
                print(study, "has no complete request to export", flush=True)
                continue
            args = ["--index", chosen, "--both", "--node"]
            if study == "fixed":
                args.append("--fixed")
            elif source:
                args.extend(["--source", source])
            subprocess.run(command("receipts", *args), check=True, cwd=ROOT)
        check_all(body, a.workers, a.node_all, a.refit)
        info = body["cold_inference"]
        available = next(
            (j for j in range(info["n"]) if j not in info["unresolved"]), None
        )
        if available is not None:
            with tempfile.TemporaryDirectory(
                dir=ROOT / "build", ignore_cleanup_errors=True
            ) as folder:
                subprocess.run(
                    command(
                        "cold_audit",
                        "--index",
                        available,
                        "--export",
                        Path(folder) / "cold",
                        "--node",
                    ),
                    check=True,
                    cwd=ROOT,
                )
        opts = ["--full", "--workers", min(a.workers, 12)]
        if a.node_all:
            opts.append("--node")
        if a.refit:
            opts.append("--refit")
        subprocess.run(command("cold_audit", *opts), check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
