"""Verify the paired-device task paper, its synthetic example and available source."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import task_study


def run(name, *args):
    subprocess.run(
        [sys.executable, "-I", ROOT / "scripts" / (name + ".py"), *args],
        cwd=ROOT,
        check=True,
    )


def audit(source=None, fetch=False, full=False, scipy=False):
    print("Task design", task_study.frozen(), flush=True)
    path = source.resolve() if source else ROOT / "raw/ibm"
    selected = ["--source", path] if source or fetch else []
    acquire = ["--fetch"] if fetch else []
    if selected:
        run("task_study", *selected, *acquire)
    run("task_check", *selected)
    run("task_coding", *selected, *acquire, *(["--scipy"] if scipy else []))
    run("task_power")
    run("task_clip")
    run("task_verify", *(["--native"] if full else []))
    run("shared_robustness", *(["--independent"] if full else []))
    run("vector_width")
    run("task_frontier")
    subprocess.run(
        [sys.executable, "-I", ROOT / "width_check.py"], cwd=ROOT, check=True
    )
    for method in ("setting", "compact", "recovery"):
        run("vector_demo", "--method", method)
    run("terminal_power")
    run("terminal_demo")
    print("The task model and simulation do not authenticate live position.")


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument(
        "--source",
        type=Path,
        help="directory with the public IBM archive and coding example",
    )
    a.add_argument(
        "--fetch", action="store_true", help="retrieve the two pinned public objects"
    )
    a.add_argument(
        "--full",
        action="store_true",
        help="include the independent dense C calculation (compiler with 128-bit integers)",
    )
    a.add_argument("--scipy", action="store_true", help="third decoder when available")
    p = a.parse_args()
    if p.scipy and not (p.source or p.fetch):
        a.error("--scipy requires an archive")
    audit(p.source, p.fetch, p.full, p.scipy)


if __name__ == "__main__":
    main()
