"""Scientific reproduction. The core replay is independent of this module."""

import argparse
import hashlib
import json
from pathlib import Path

from .ablate import sensitivity
from .archive import collect_pulses, endpoints, surrogate
from .calibration import reference
from .core import require
from .design import ROOT
from .geometry import compare
from .study import empirical, generate, summarize
from .tune import train


def save(folder, name, value):
    folder.mkdir(exist_ok=True, parents=True)
    (folder / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def verify_freeze():
    entries = (ROOT / "data/freeze.sha256").read_text().splitlines()
    names = set()
    for line in entries:
        sha, rel = line.split("  ")
        require(len(sha) == 64 and rel not in names, "bad freeze")
        require(
            hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == sha,
            "frozen input changed: " + rel,
        )
        names.add(rel)
    expected = {str(p.relative_to(ROOT)) for p in (ROOT / "qpv").glob("*.py")}
    require(
        expected.union(
            {
                "check.py",
                "data/policy.json",
                "data/reference.json",
                "data/curby.json",
                "results/host.json",
            }
        ).issubset(names),
        "incomplete freeze",
    )
    print("verified", len(names), "frozen inputs", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "build/reproduction")
    ap.add_argument(
        "--source", type=Path, help="Directory containing fig4.xlsx and curby/*.bin"
    )
    ap.add_argument(
        "--fetch", action="store_true", help="Retrieve missing pinned public files"
    )
    ap.add_argument(
        "--simulate", action="store_true", help="Regenerate all held-out model days"
    )
    ap.add_argument(
        "--retune", action="store_true", help="Repeat development search and compare"
    )
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument(
        "--inputs-only", action="store_true", help="Skip simulation and trace summaries"
    )
    ap.add_argument("--bench", type=Path, default=ROOT / "results/host.json")
    a = ap.parse_args()
    verify_freeze()
    folder = a.out.resolve()
    require(
        folder != ROOT and folder != ROOT / "results" and folder != ROOT / "data",
        "use scratch output",
    )
    folder.mkdir(exist_ok=True, parents=True)
    design = json.loads((ROOT / "data/policy.json").read_text())
    if a.retune:
        new, trace = train(a.workers)
        save(folder, "tuning.json", trace)
        require(new == design, "development decision differs")
    save(folder, "calibration.json", reference())
    save(folder, "geometry.json", compare())
    save(folder, "sensitivities.json", sensitivity())
    if a.source or a.fetch:
        source = a.source or ROOT / "raw"
        audit = endpoints(source / "fig4.xlsx", a.fetch)
        save(folder, "endpoints.json", audit)
        print(
            "threshold audit",
            {k: audit[k]["accepted"] for k in ("basic", "bounded")},
            flush=True,
        )
        pulses = collect_pulses(source / "curby", a.fetch)
        save(folder, "curby-bins.json", pulses)
    else:
        audit = json.loads((ROOT / "results/endpoints.json").read_text())
        pulses = json.loads((ROOT / "data/curby-bins.json").read_text())
        require(
            [x["round"] for x in pulses] == list(range(28293, 28298))
            and all(
                len(d["seconds"]) == 60
                and all(sum(row) == 250000 for row in d["seconds"])
                for d in pulses
            ),
            "bad derived pulse data",
        )
    save(folder, "endpoint_uncertainty.json", empirical(audit))
    replay = surrogate(pulses, design, folder / "curby")
    save(folder, "surrogate.json", replay)
    print(
        "replayed",
        len(replay["groups"]),
        "two-party groups with independent checks",
        flush=True,
    )
    if not a.inputs_only:
        source_trace = ROOT / "results/simulation.csv.gz"
        if a.simulate:
            generate(folder, a.workers)
            source_trace = folder / "simulation.csv.gz"
        summarize(source_trace, a.bench, folder)
        print("summarized 64 paired days per arm and scenario", flush=True)
    print(folder)


if __name__ == "__main__":
    main()
