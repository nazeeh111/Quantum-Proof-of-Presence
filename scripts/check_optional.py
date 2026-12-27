"""Recheck public figure inputs when available and keep missing evidence explicit."""

import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

import beacon_proof
import publisher_audit
from figure_audit import HASH, ROOT, audit


def additional_recordings(folder, node):
    """Check all released projections. Never silently turn a broken source into counts."""

    def call(name, *args):
        subprocess.run(
            [sys.executable, "-I", ROOT / "scripts" / (name + ".py"), *args],
            check=True,
            cwd=ROOT,
        )

    verify = ["--node"] if node else []
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as work:
        exe = Path(work) / "split"
        for name, subdir, profile, tape in (
            ("reserved_curby", "reserved-curby", "colorado", "full.slots"),
            ("march2017", "midas-2017", "march", "march.slots"),
        ):
            directory = folder / subdir
            if not directory.exists() and not directory.is_symlink():
                call(name, *verify)
                continue
            if not directory.is_dir():
                raise SystemExit(f"invalid recording folder {directory}")
            if name == "reserved_curby":
                call("reserved_proof", "--source", directory)
            export = Path(work) / profile
            call(name, "--source", directory, "--export", export, *verify)
            if shutil.which("cc") is None:
                print(
                    "Additional independent simulation seed check requires a C compiler."
                )
                continue
            if not exe.exists():
                subprocess.run(
                    ["cc", "-std=c11", "-O2", ROOT / "native/split_audit.c", "-o", exe],
                    check=True,
                )
            subprocess.run([exe, profile, export / tape], check=True)

        march = Path(work) / "march" / "march.slots"
        raw = ["--march", march] if march.is_file() else []
        call("port_demo", "--export", Path(work) / "ports", *raw)
        call("stake_demo", "--export", Path(work) / "stakes", *raw)
        call("native_rate", *(["--raw", march, *verify] if raw else []))
        archived = folder / "eth-2026"
        if archived.exists() or archived.is_symlink():
            export = Path(work) / "eth"
            call("eth26", "--source", archived, "--export", export)
            if node:
                subprocess.run(
                    [node, ROOT / "scripts/eth_split.cjs", export], check=True
                )
        else:
            call("eth26")

    for script in ("eth_calendar", "eth_ledger", "eth_figure"):
        call(script)
    if all(
        (folder / name).is_dir() for name in ("curby", "beacon")
    ) and importlib.util.find_spec("cryptography"):
        call("stream_replay", "--source", folder)

    needed = ("midas-2017", "curby", "beacon", "reserved-curby")
    if all((folder / name).is_dir() for name in needed) and importlib.util.find_spec(
        "cryptography"
    ):
        call("advance_archive", "--source", folder, *verify)
    else:
        print(
            "A full fifteen-prefix replay needs midas-2017/, curby/, beacon/, reserved-curby/ and cryptography."
        )

    blind = folder / "optical-2015"
    if blind.exists() or blind.is_symlink():
        if importlib.util.find_spec("h5py") is not None:
            call("nist_columns", "--blind", "--source", blind)
        else:
            print(
                "Use h5py to verify the two additional 2015 files from their raw columns."
            )
            call("nist_columns", "--blind")
    else:
        call("nist_columns", "--blind")

    optical = folder / "extra"
    full = (optical / "measure.hdf5").exists()
    if full and importlib.util.find_spec("h5py") is not None:
        call("nist_columns", "--source", optical)
    else:
        if full:
            print("The independent optical pass requires h5py.")
        call("nist_columns")


def paired_calendars(folder):
    """Replay the closed calendars only. Never dispatch service workers."""
    march = folder / "midas-2017"
    raw = ["--source", march] if march.is_dir() else []
    for script, args in (
        ("march_calendar", raw),
        ("march_figure", []),
        ("lost_pipe", ["paired"]),
        ("delivery_calendar", raw),
        ("march_ledger", ["--study", "paired-delivery"]),
        ("native_calendar", raw),
        ("retired", ["native"]),
        ("undelivered", ["native"]),
        ("march_ledger", ["--study", "native-rate"]),
        ("lost_pipe", ["serial"]),
        ("retired", ["serial"]),
        ("undelivered", ["serial"]),
    ):
        subprocess.run(
            [sys.executable, "-I", ROOT / "scripts" / (script + ".py"), *args],
            check=True,
            cwd=ROOT,
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--source", type=Path, default=ROOT / "raw")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument(
        "--clock-raw",
        action="store_true",
        help="also regenerate every timed source and independently check its consumed raw data",
    )
    ap.add_argument("--workers", type=int, default=2)
    opts, _ = ap.parse_known_args()
    source_dir = opts.source.resolve()
    book_path = source_dir / "fig4.xlsx"
    if book_path.is_file():
        subprocess.run(
            [
                sys.executable,
                "-I",
                "scripts/workbook_precision.py",
                str(book_path),
                "--check",
            ],
            cwd=ROOT,
            check=True,
        )
        if importlib.util.find_spec("openpyxl") is not None:
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "scripts/audit_inputs.py",
                    str(source_dir),
                    "--workbook",
                ],
                cwd=ROOT,
                check=True,
            )
        else:
            print("Optional second Excel reader requires openpyxl.")
    else:
        print("No external Fig. 4 workbook. Skipped exact decimal source check.")
    if (source_dir / "curby").is_dir():
        subprocess.run(
            [sys.executable, "-I", "scripts/audit_inputs.py", str(source_dir)],
            cwd=ROOT,
            check=True,
        )
    if (opts.source / "beacon").is_dir() or opts.fetch:
        if importlib.util.find_spec("cryptography") is None:
            print(
                "Beacon metadata verification skipped. Install cryptography to check signatures."
            )
        else:
            receipt = beacon_proof.audit(opts.source, opts.fetch)
            if receipt != json.loads((ROOT / "results/beacon.json").read_bytes()):
                raise SystemExit("different beacon receipt")
            print(
                "Verified two beacon chain records, 25 signed pulses and five data commitments."
            )
    else:
        print("No signed beacon inputs supplied. Skipped their signature checks.")
    node = shutil.which("node")
    if node and (opts.source / "curby").is_dir():
        subprocess.run(
            [node, "scripts/check_beacon.cjs", str(opts.source / "curby")], check=True
        )
    else:
        print("Optional JavaScript pulse decode needs Node and original CURBy files.")
    replay = [sys.executable, "-I", str(ROOT / "scripts/look_replay.py")]
    if (opts.source / "curby").is_dir():
        replay.extend(["--source", str(opts.source)])
    if node:
        replay.append("--node")
    subprocess.run(replay, check=True)
    additional_recordings(source_dir, node)
    paired_calendars(source_dir)
    tasks = [sys.executable, "-I", "scripts/task_audit.py"]
    if opts.fetch or (source_dir / "ibm").is_dir():
        tasks.extend(["--source", str(source_dir / "ibm")])
    if opts.fetch:
        tasks.append("--fetch")
        subprocess.run(
            [
                sys.executable,
                "-I",
                "scripts/group_check.py",
                "--source",
                str(source_dir / "grouped"),
                "--fetch",
                "--examples-only",
            ],
            cwd=ROOT,
            check=True,
        )
    if opts.clock_raw:
        tasks.append("--full")
    subprocess.run(tasks, check=True, cwd=ROOT)
    clocks = [
        sys.executable,
        "-I",
        "scripts/clock_audit.py",
        "--source",
        str(source_dir),
    ]
    if opts.clock_raw:
        clocks.extend(["--full", "--refit", "--workers", str(min(opts.workers, 16))])
    if opts.fetch:
        clocks.append("--fetch-extra")
    subprocess.run(clocks, cwd=ROOT, check=True)
    pdf = opts.source / "nature-supp.pdf"
    if opts.fetch and not pdf.exists():
        with urlopen(publisher_audit.SUPPLEMENT, timeout=120) as res:
            payload = res.read(10_000_001)
        if hashlib.sha256(payload).hexdigest() != publisher_audit.HASH:
            raise SystemExit("journal supplement hash")
        pdf.parent.mkdir(exist_ok=True, parents=True)
        with pdf.open("xb") as dest:
            dest.write(payload)
    if pdf.is_file():
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != publisher_audit.HASH:
            raise SystemExit("journal supplement hash")
        if importlib.util.find_spec("pypdf") is None:
            print("Supplement hash checked. Digit extraction requires pypdf.")
        else:
            source = publisher_audit.journal(pdf)
            if source != json.loads((ROOT / "results/publisher.json").read_bytes()):
                raise SystemExit("publisher values differ")
            print("Matched the journal tables including all 53 calibration entries.")
    present = [file for file in HASH if (opts.source / file).is_file()]
    if not present and not opts.fetch:
        print("No arXiv SVG inputs. Using the stored figure summaries only.")
        return
    if len(present) != 4 and not opts.fetch:
        raise SystemExit("incomplete figure inputs in --source directory")
    book = opts.source / "fig4.xlsx"
    report = audit(opts.source, opts.fetch, book if book.is_file() else None)
    expected = json.loads((ROOT / "results/figure_audit.json").read_bytes())
    if report != expected:
        raise SystemExit("different report for Figures 14 through 17")
    print("Matched the six planning curves and both pairs of histograms.")
    if book.is_file():
        print("All 80 primary basic bins match the publisher workbook.")


if __name__ == "__main__":
    main()
