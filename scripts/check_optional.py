"""Recheck public figure inputs when available and keep missing evidence explicit."""

import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.request import urlopen

import beacon_proof
import publisher_audit
from figure_audit import HASH, ROOT, audit


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--source", type=Path, default=ROOT / "raw")
    ap.add_argument("--fetch", action="store_true")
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
