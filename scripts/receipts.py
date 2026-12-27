"""Rebuild complete measured packed receipts without sleeping or reenrolling.

Always compare to the registered hashes before asking an independent checker
to read the raw bytes. Refitting is optional because BLAS details can vary.
The default, one synthetic request and one policy, needs no compiler or Node.
"""

import argparse
import gzip
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, verify, wire
from scripts import (
    beacon_clock,
    fixed_audit,
    fixed_clock,
    fixed_stats,
    measured,
    paired_audit,
    paired_clock,
    service_study,
)

MENU = ROOT / "results/clock-plans.json.gz"
ARMS = paired_clock.ARMS
ARCHIVE = ROOT / "results"
WORK = ROOT / "build"


def identified(path, archive_pin=None):
    """Use the complete release manifest or a separately supplied digest."""
    require(path.is_file() and not path.is_symlink(), "missing archive")
    if archive_pin is None or measured.PINS.exists():
        measured.pins()
    if archive_pin is not None:
        require(digest(path.read_bytes()) == archive_pin, "wrong archive pin")


def start(archive, archive_pin=None):
    """Use only a complete registered cohort. Never read a live study directory."""
    identified(archive, archive_pin)
    x = paired_audit.read_archive(archive)
    paired_audit.analyze(x)
    return x["records"]


def observed(row):
    return row["partial"] if row.get("interrupted") else row["arms"]


def identity(row, history, tape):
    if not row.get("interrupted"):
        require(digest(history) == row["history_sha256"], "prior differs")
        require(
            paired_clock.tape_hash(tape) == row["tape_sha256"], "raw source differs"
        )


def refit(row, history):
    plans, fallback = paired_clock.fit_plans(
        history,
        paired_clock.job_name(row["seed"], row["index"]),
        "synthetic-150M-prior",
        row["blocks"],
    )
    results = {}
    for arm, mark in observed(row).items():
        require(fallback is mark["fallback"], "fallback differs")
        require(
            digest(wire(plans[arm])) == mark["plan_sha256"], "refitted plan differs"
        )
        results[arm] = plans[arm]
    return results


def registered(rows, names):
    require(len(rows) == len(names), "plan count")
    for row, plans in zip(rows, names, strict=True):
        require(set(plans) == set(observed(row)), "incomplete plan inventory")
        for arm, receipt in observed(row).items():
            p = plans[arm]
            require(digest(wire(p)) == receipt["plan_sha256"], "plan commitment")
            require(
                p["arm"] == "bounded"
                and p["attempt"] == 1
                and p["slots"] == 1
                and p["evidence"] == "packed-replay",
                "different plan",
            )
    return names


def saved(rows, path=MENU):
    with gzip.open(path, "rb") as src:
        data = src.read(5_000_001)
    require(len(data) <= 5_000_000, "plan archive too large")
    plans = json.loads(data)
    require(wire(plans) == data, "plan encoding")
    return registered(rows, plans)


def write_menus(rows, output):
    """Recover registered integers once, with every hash checked against the receipts."""
    plans = []
    for row in rows:
        if not observed(row):
            plans.append({})
            continue
        history, tape = paired_clock.sample(row["seed"], row["index"], row["blocks"])
        identity(row, history, tape)
        plans.append(refit(row, history))
        del tape
        print("matched integer plans", row["index"], flush=True)
    registered(rows, plans)
    with (
        output.open("xb") as dest,
        gzip.GzipFile(filename="", fileobj=dest, mode="wb", mtime=0) as g,
    ):
        g.write(wire(plans))
    require(wire(saved(rows, output)) == wire(plans), "plan storage")


def raw_check(d, pin, raw, cert, kernel, node, basic):
    args = [
        d / "plan",
        d / "trace.jsonl",
        d / "certificate.json",
        "--raw",
        raw,
        "--pin",
        pin,
    ]
    if cert["status"] == "CROSSING":
        args.append("--require-crossing")
    require(kernel is not None or basic, "missing checker")
    if basic:
        subprocess.run(
            [sys.executable, "-I", ROOT / "check.py", *args],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    if kernel is not None:
        import packed_check

        with tempfile.TemporaryDirectory(dir=d, ignore_cleanup_errors=True) as tmp:
            result = packed_check.validate(*args[:3], raw, pin, kernel, Path(tmp))
            require(wire(result) == wire(cert), "different packed decision")
    if node:
        result = subprocess.check_output(
            [node, ROOT / "inspector/verify.cjs", *args, "--json"],
        )
        require(
            parse(result)
            == {"certificate": cert, "physical": "unverified", "arithmetic": "checked"},
            "different JavaScript decision",
        )


def materialize(
    directory,
    history,
    tape,
    plans,
    labels,
    *,
    selected,
    kernel,
    node,
    basic,
):
    """Use the original complete tape including all suffixes after a stop."""
    directory.mkdir()
    if history is not None:
        (directory / "history.json").write_bytes(history)
    capture = directory / "source.slots"
    with capture.open("xb") as raw:
        for b in tape:
            raw.write(b)
    frames = paired_audit.folded(tape)
    counters = {"CROSSING": 0, "TIMEOUT": 0, "checked_slots": 0}
    for arm in selected:
        p, mark = plans[arm], labels[arm]
        pin = mark["plan_sha256"]
        require(digest(wire(p)) == pin, "wrong registered plan")
        trace = io.BytesIO()
        cert = verify(p, iter(frames), trace)
        fields = ["status", "frames", "plan_sha256"]
        if "chain_sha256" in mark:
            fields.append("chain_sha256")
        require(
            wire([mark[k] for k in fields]) == wire([cert[k] for k in fields]),
            "different receipt fields",
        )
        require(
            cert["risk_denominator"] == 1 << 64
            and cert["max_total_standard_robustness"] == 480
            and cert["plan"]["slots"] == cert["plan"]["attempt"] == 1
            and cert["consumed"] == cert["frames"] * paired_clock.SIZE,
            "different resources or prefix",
        )
        require(
            digest(trace.getvalue()) == mark["trace_sha256"]
            and digest(wire(cert)) == mark["certificate_sha256"],
            "different trace or certificate",
        )
        d = directory / arm
        d.mkdir()
        (d / "plan").write_bytes(wire(p))
        (d / "trace.jsonl").write_bytes(trace.getvalue())
        (d / "certificate.json").write_bytes(wire(cert))
        raw_check(d, pin, capture, cert, kernel, node, basic)
        counters[cert["status"]] += 1
        counters["checked_slots"] += cert["consumed"]
    return counters


def signed_material(directory, source, options):
    """Check distinct recorded decisions once even when services repeated them."""
    records = json.loads(gzip.decompress((ARCHIVE / measured.BEACON).read_bytes()))
    control = measured.recorded_replay.released_service(ARCHIVE / measured.PACKED)
    service_study.inspect(control)
    history, tape, tails = service_study.signed(source)
    expected, zero = service_study.source_summary(history, tape)
    require(wire(expected) == wire(control["profile"]["expected"]), "stored workloads")
    for row in records:
        beacon_clock.inspect(row, row["mode"], (history, tape, tails))
    a, b = (row["arms"] for row in records)
    for arm in ARMS:
        for h in ("trace_sha256", "plan_sha256", "certificate_sha256"):
            require(a[arm][h] == b[arm][h], "distinct archival timings")
    plans, _ = paired_clock.fit_plans(
        history, beacon_clock.JOB, beacon_clock.SOURCE, 240
    )
    d = directory / "beacon"
    print(
        "Signed source, duplicated return",
        materialize(d, history, tape, plans, a, selected=ARMS, **options),
        flush=True,
    )
    timeout = service_study.policy(history, "timeout")
    print(
        "Settings with all-zero outputs",
        materialize(
            directory / "loss",
            history,
            zero,
            {"timeout": timeout},
            expected,
            selected=["timeout"],
            **options,
        ),
        flush=True,
    )


def subset(x):
    low, high = (int(n) for n in x.split(":"))
    if not 0 <= low < high <= fixed_stats.CHECKS[-1]:
        raise argparse.ArgumentTypeError(
            "use a nonempty half-open range within the selected cohort"
        )
    return range(low, high)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--fixed",
        action="store_true",
        help="use the fixed analytical study instead of the calibrated one",
    )
    p.add_argument(
        "--archive-pin",
        help="verify a cohort against an external SHA-256 when the combined release is unavailable",
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--index", type=int, default=None, help="single index to retain, default zero"
    )
    group.add_argument(
        "--all",
        action="store_true",
        help="check all enrolled requests in the selected study using temporary storage",
    )
    group.add_argument(
        "--range",
        type=subset,
        help="check START:END (excluding END) in temporary storage",
    )
    group.add_argument(
        "--write-plans", type=Path, help="reconstruct all integer menus in a fresh file"
    )
    p.add_argument(
        "--arm",
        choices=ARMS + fixed_stats.ARMS,
        help="one arm for a single index, defaults to range_adapt or coupled",
    )
    p.add_argument(
        "--refit",
        action="store_true",
        help="repeat the numeric fits and require identical plans",
    )
    p.add_argument(
        "--node", action="store_true", help="also require independent JS raw checks"
    )
    p.add_argument(
        "--packed",
        action="store_true",
        help="use C11 raw checks and the Python mathematical checker",
    )
    p.add_argument(
        "--both",
        action="store_true",
        help="use both original and accelerated raw checks",
    )
    p.add_argument(
        "--source",
        type=Path,
        help="also check the signed Colorado tape and loss control",
    )
    a = p.parse_args()
    if a.write_plans and any((a.node, a.packed, a.both, a.source, a.arm, a.refit)):
        p.error("use --write-plans alone")
    if a.packed and a.both:
        p.error("--both already includes the packed checker")
    multiple = a.all or a.range is not None
    if multiple and a.arm:
        p.error("multi-request modes cover all arms")
    node = shutil.which("node") if a.node else None
    if a.node and not node:
        p.error("Node 18 or later required")
    if a.fixed:
        if a.refit or a.write_plans:
            p.error("fixed plans have no fitted calibration")
        identified(ARCHIVE / measured.FIXED, a.archive_pin)
        archive = fixed_audit.read(ARCHIVE / measured.FIXED)
        fixed_audit.inspect(archive)
        rows = archive["rows"]
    else:
        rows = start(ARCHIVE / measured.REQUESTS, a.archive_pin)
    if a.arm is not None and a.arm not in (fixed_stats.ARMS if a.fixed else ARMS):
        p.error("arm belongs to the other cohort")
    if a.write_plans:
        write_menus(rows, a.write_plans)
        return
    menus = None if a.fixed else saved(rows)
    if not multiple:
        index = a.index or 0
        if not 0 <= index < len(rows) or rows[index].get("interrupted"):
            p.error("choose a complete request to export")
        indices = [index]
    else:
        indices = range(len(rows)) if a.all else a.range
    if indices[-1] >= len(rows):
        p.error("range exceeds the selected study")
    WORK.mkdir(exist_ok=True)
    count, expired, slots = 0, 0, 0
    unresolved = []
    with tempfile.TemporaryDirectory(dir=WORK, ignore_cleanup_errors=True) as temp:
        root = Path(temp)
        kernel = None
        if a.packed or a.both:
            import packed_check

            kernel = packed_check.Kernel(packed_check.build(root))
        opts = {"kernel": kernel, "node": node, "basic": not a.packed}
        for j in indices:
            row = rows[j]
            if row.get("interrupted"):
                unresolved.append(j)
            marks = observed(row)
            if not marks:
                continue
            if a.fixed:
                history = None
                tape = fixed_clock.source(row["seed"], j, row["blocks"])
                if not row.get("interrupted"):
                    require(
                        paired_clock.tape_hash(tape) == row["tape_sha256"],
                        "fixed source differs",
                    )
                plans = fixed_clock.templates(row["seed"], j, row["blocks"])
            else:
                history, tape = paired_clock.sample(row["seed"], j, row["blocks"])
                identity(row, history, tape)
                plans = menus[j]
                if a.refit:
                    require(wire(refit(row, history)) == wire(plans), "refitted menus")
            selected = (
                sorted(marks)
                if multiple
                else [a.arm or ("coupled" if a.fixed else "range_adapt")]
            )
            with tempfile.TemporaryDirectory(
                dir=root, ignore_cleanup_errors=True
            ) as td:
                parent = (
                    Path(td)
                    if multiple
                    else Path(tempfile.mkdtemp(prefix="measured-", dir=WORK))
                )
                directory = parent / f"{j:03}"
                result = materialize(
                    directory, history, tape, plans, marks, selected=selected, **opts
                )
                if a.fixed and {"same_score", "coupled"} <= set(selected):
                    lo = (directory / "coupled/trace.jsonl").read_bytes()
                    hi = (directory / "same_score/trace.jsonl").read_bytes()
                    require(hi.startswith(lo), "common prefix differs")
                print("checked synthetic request", j, result, flush=True)
                if not multiple:
                    print("Files:", directory)
                    print("Plan pin:", marks[selected[0]]["plan_sha256"])
                count += result["CROSSING"]
                expired += result["TIMEOUT"]
                slots += result["checked_slots"]
                del tape
        print(
            "Checked synthetic crossings",
            count,
            "timeouts",
            expired,
            "consumed slots over arms",
            slots,
            "incomplete pairs",
            unresolved,
        )
        if a.source:
            signed_material(root, a.source, opts)
    print("Offline consistency only. Physical facts remain unverified.")


if __name__ == "__main__":
    main()
