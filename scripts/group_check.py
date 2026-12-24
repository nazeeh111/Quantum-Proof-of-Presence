"""One command to verify conditional scheduling calculations and measured clocks.

The released records are sufficient to audit numerical deductions. With
the four input files the original queue distributions, two independent
recurrences and raw example certificates are regenerated as well.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qpv.core import digest, parse, require, wire
from scripts import grouped as g
from scripts import grouped_audit as timing
from scripts import grouped_bounds as scheduled
from scripts import grouped_independent as independent
from scripts import grouped_pair as joint

PINS = ROOT / "data/grouped-results.sha256"


def pins():
    accepted = {
        p.relative_to(ROOT).as_posix()
        for p in (
            scheduled.PATH,
            independent.TARGET,
            joint.OUTPUT,
            timing.RAW,
            timing.SUMMARY,
        )
    }
    known = {}
    for line in PINS.read_text(encoding="ascii").splitlines():
        value, path = line.split("  ")
        require(path in accepted and path not in known, "unexpected grouped evidence")
        known[path] = value
    require(set(known) == accepted, "incomplete list of grouped evidence")
    for path, value in known.items():
        require(digest((ROOT / path).read_bytes()) == value, "changed evidence " + path)
    timing.fingerprint()
    return known


def cli(script, *args):
    subprocess.run(
        [sys.executable, "-I", ROOT / "scripts" / (script + ".py"), *args],
        cwd=ROOT,
        check=True,
    )


def example_tape(data, j):
    """Independent reconstruction for the *common* scheduler on group j.

    The registered timing calendar varies the schedule index and derives a
    batch from it. The twelve static examples instead all use schedule 0.
    Select the appropriate queue slice before decoding that fixed schedule.
    """
    require(type(j) is int and 0 <= j < 4, "example batch")
    first = 10_000 + 22_500 * j
    # full_tape reads the first 22,500 study positions after development.
    # It stops on exhaustion, before any attempt to address a further row.
    sliced = [x[:10_000] + x[first : first + 22_500] for x in data[1]]
    return timing.full_tape((data[0], sliced), "common", 0)


def examples(data, directory, required=False):
    node = shutil.which("node")
    require(node or not required, "Node required for this check")
    recorded = joint.registered()["batches"]
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as tmp:
        parent = Path(tmp)
        for j in range(g.BATCHES):
            dest = directory if j == 0 and directory else parent / str(j)
            observations = g.example(data, j, dest)
            require(
                wire(observations) == wire(recorded[j]["examples"]),
                "different original commitments",
            )
            tape = example_tape(data, j)
            for name, r in recorded[j]["examples"].items():
                arm = dest / name
                cert = parse((arm / "certificate.json").read_bytes())
                raw = arm / "source.slots"
                require(
                    raw.read_bytes() == tape[: r["consumed"]]
                    and digest(wire(cert)) == r["certificate_sha256"],
                    "source reconstruction",
                )
                if node:
                    result = subprocess.check_output(
                        [
                            node,
                            ROOT / "inspector/verify.cjs",
                            arm / "plan",
                            arm / "trace.jsonl",
                            arm / "certificate.json",
                            "--raw",
                            raw,
                            "--pin",
                            r["plan_sha256"],
                            "--json",
                            "--require-crossing",
                        ]
                    )
                    require(
                        parse(result)
                        == {
                            "certificate": cert,
                            "physical": "unverified",
                            "arithmetic": "checked",
                        },
                        "separate raw checker",
                    )
                if j == 0 and directory:
                    print(
                        directory / name,
                        r["status"],
                        r["consumed"],
                        "registered pin",
                        r["plan_sha256"],
                        flush=True,
                    )
    print(
        "Twelve archived examples matched two source readers and Python"
        + (" and JavaScript." if node else ". Node unavailable."),
        flush=True,
    )


def checks(source=None, full=False, workers=2, folder=None, clock=True):
    """With clock=False, the calling audit is already checking all elapsed-time data."""
    (ROOT / "build").mkdir(exist_ok=True)
    pins()
    if source is None:
        require(
            not full and not folder,
            "full source verification and export require the input files",
        )
        cli("grouped_bounds")
        cli("grouped_pair")
        cli("grouped_independent")
    else:
        source = source.resolve()
        data = g.load(source)
        require(
            g.inventory(data) == joint.registered()["input"], "grouped input digests"
        )
        examples(data, folder, full)
        cli("grouped_bounds", "--source", source)
        cli("grouped_independent", "--source", source)
        if shutil.which("cc"):
            cli("grouped_pair", "--source", source)
        elif full:
            raise ValueError("full joint verification needs cc")
        else:
            print("No cc. Using the saved two-look probability masses.", flush=True)
            cli("grouped_pair")
    if full:
        cli("grouped_audit", "--source", source, "--workers", str(workers))
    elif clock:
        cli("grouped_audit")
    print(
        "The grouped archive represents counterfactual schedules and copied returns. No position or new physical success is inferred."
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--source", type=Path, help="directory containing the four ordered files"
    )
    p.add_argument(
        "--fetch",
        action="store_true",
        help="download any missing files from the public archive",
    )
    p.add_argument(
        "--full",
        action="store_true",
        help="also verify every timed receipt against the original source",
    )
    p.add_argument("--workers", type=int, default=2, choices=range(1, 17))
    p.add_argument(
        "--export",
        type=Path,
        help="preserve the three example certificates and traces for batch 1 under a new directory",
    )
    p.add_argument(
        "--examples-only",
        action="store_true",
        help="quick replay of all twelve recorded examples without the probability integrations or host audit",
    )
    args = p.parse_args()
    if args.examples_only and args.full:
        p.error("--full includes the examples")
    if args.export and args.export.exists():
        p.error("use an unused export directory")
    if args.fetch:
        if not args.source:
            args.source = ROOT / "raw/grouped"
        timing.fingerprint()
        joint.registered()
        g.load(args.source, True)
    if (args.export or args.full or args.examples_only) and not args.source:
        p.error("add --source DIR or --fetch")
    if args.examples_only:
        timing.fingerprint()
        (ROOT / "build").mkdir(exist_ok=True)
        data = g.load(args.source)
        require(g.inventory(data) == joint.registered()["input"], "input digests")
        examples(data, args.export)
        print(
            "Grouped lists and hypothetical settings. No live position or clock claim."
        )
        return
    checks(args.source, args.full, args.workers, args.export)


if __name__ == "__main__":
    main()
