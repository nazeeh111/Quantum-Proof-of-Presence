"""Recheck the released evidence without downloads, fitting or raw-slot files."""

import argparse
import gzip
import json
import os
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import march_ledger as ledger
from scripts import receipt_clocks as clocks
from scripts import study_report
from scripts.check_release import paper, require
from scripts.region import demonstration

# These post-study pins identify the exact public release, including partial
# receipts. They do not authenticate a clock or serve as an experimental freeze.
MARCH = {
    "paired-delivery": "d53ac73449be40631bd73ca7af944c6ea7b5c9a724712bee879bdb5ef171e819",
    "native-rate": "b24c8e133b5cb7b6a6763d7eb923bf8bab1615146a3de688f7a7552ff3a6d1ed",
    "triples": "23db763c2619c57cae16df5e4f4d75fcbbca84a16ed57a8928668020ad19e5a5",
}
MEASURED = "be03173a1f59e630f9f60263f99857c7a30d272bc468cf1466cbb34354a1ebf6"


def same(actual, expected, label):
    # Distinguish true, 1 and 1.0. A numerical comparison would conflate them.
    require(ledger.encode(actual) == ledger.encode(expected), label)


def compare_explorer(page, archived):
    # Include inference scopes, stage totals, UI code and styling. Comparing
    # just the plotted coordinates could miss a reversed decision label.
    require(study_report.build(page) == archived, "different delivery explorer")


def sweep(rows, arm):
    """Accumulate increments at both endpoints instead of searching sorted ranks."""
    certain, possible = Counter(), Counter()
    for row in rows:
        if row["interrupted"]:
            # Even a surviving receipt is uncredited after a group interruption.
            possible[0] += 1
            continue
        lo, hi, _ = clocks.interval(row["arms"][arm])
        if lo is not None:  # A checked timeout never accepts.
            possible[lo] += 1
            certain[hi] += 1
    a = b = 0
    points = []
    for t in sorted({0, *certain, *possible}):
        a += certain[t]
        b += possible[t]
        points.append([t, a, b])
    return points


def march_steps(name):
    source = (ROOT / "results" / (name + ".json.gz")).read_bytes()
    require(sha256(source).hexdigest() == MARCH[name], "changed receipts " + name)
    key = "rows" if name == ledger.NATIVE else "records"
    rows = json.loads(gzip.decompress(source))[key]
    return {arm: sweep(rows, arm) for arm in ledger.FAMILIES[name]}


def timing():
    saved = ledger.inputs("results/measured.json", MEASURED)
    original = clocks.run()
    extra = {name: march_steps(name) for name in MARCH}
    # The report builder calls the independent March ledger for every
    # calendar and regenerates the projection from all 6,144 stopping records.
    law = json.loads(study_report.lead_curve.OUT.read_bytes())
    page = study_report.payload(saved, original, law)
    curves = {**original, **extra}
    same(page["curves"], curves, "receipt steps")
    require(page["stamp"] == ledger.sha(ledger.encode(curves))[:16], "timing stamp")
    compare_explorer(page, study_report.OUT.read_bytes())
    for name in extra:
        panel = page["panels"][name]
        n = panel["n"]
        delivered = n - panel["march"]["misses"]
        status = "passed" if panel["march"]["qualified"] else "failed"
        print(name, delivered, "of", n, "met joint deadlines. Registered test", status)
    steps = sum(len(v) for panel in curves.values() for v in panel.values())
    print(
        "Rebuilt the explorer and checked",
        steps,
        "steps in",
        len(curves),
        "measured panels.",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument(
        "--node", action="store_true", help="require both certificate readers"
    )
    cli.add_argument(
        "--workbook", type=Path, help="check the original Figure 4 workbook"
    )
    opt = cli.parse_args()
    os.chdir(ROOT)
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

    def run(*args):
        subprocess.run([sys.executable, "-IBS", *args], check=True)

    if opt.workbook is not None:
        run("scripts/workbook_precision.py", "--check", "--", opt.workbook)
    else:
        print("Original workbook omitted. Endpoint labels were not rechecked.")
    node = ["--node"] if opt.node else []
    run("scripts/replay.py", *node)
    same(
        demonstration(), json.loads(Path("results/region.json").read_bytes()), "region"
    )
    print("Checked the example region and time window against the certificate.")
    run("scripts/march2017.py", *node)
    timing()
    if opt.node:
        subprocess.run(
            ["node", "scripts/check_study.cjs", study_report.OUT], check=True
        )
    print("Checking projected times for 6,144 simulated days. No live measurements.")
    run("scripts/transport_check.py")
    run("formal/check.py", "--inventory")
    run("scripts/broadcast_audit.py")
    run("scripts/broadcast_paper.py")
    run("scripts/broadcast_explorer.py", "--check", *node)
    paper()
    for folder, name in (
        ("tasks", "shared-settings"),
        ("ports", "ordered-ports"),
        ("calendar", "finite-delivery"),
        ("memory", "broadcast-memory"),
        ("access", "pilot-access"),
    ):
        paper(Path("paper") / folder, name)
    print("Compact audit passed. Physical premises and clock truth remain external.")


if __name__ == "__main__":
    main()
