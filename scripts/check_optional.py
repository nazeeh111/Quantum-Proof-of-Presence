"""Recheck public figure inputs when available and keep missing evidence explicit."""

import argparse
import json
from pathlib import Path

from figure_audit import HASH, ROOT, audit


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--source", type=Path, default=ROOT / "raw")
    ap.add_argument("--fetch", action="store_true")
    opts, _ = ap.parse_known_args()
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
