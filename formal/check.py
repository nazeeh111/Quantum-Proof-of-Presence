#!/usr/bin/env python3
"""Audit the pinned Lean development and replay every project module.

The inventory-only mode checks source identity and numerical correspondence.
Only the default or --record mode invokes Lean. External trust in the pinned
toolchain, underlying libraries, Python environment and files is required.
"""

import argparse
import hashlib
import importlib.util
import itertools
import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODULES = (
    "BellBox",
    "BellStop",
    "PrefixCost",
    "PairedHit",
    "BellSwitch",
    "DeliveryRisk",
    "PeakPayment",
    "Monitor",
    "TaskPower",
    "LogTicks",
    "Setting",
    "TickLedger",
    "Design",
    "FixedTicks",
    "Deployed",
    "Cone",
    "Clock",
    "FixedRegion",
)
PLANS = {
    "deadline-1s": 250000,
    "deadline-20ms": 5000,
    "looks-800ms": 200000,
    "looks-2415ms": 603750,
}
FOUNDATIONS = {"propext", "Classical.choice", "Quot.sound"}
REQUIRED = {
    "PeakPayment.on_win",
    "PeakPayment.interpolated",
    "PeakPayment.rate_one",
    "PeakPayment.price_one",
    "PeakPayment.step_price",
    "PeakPayment.mixture",
    "PeakPayment.bound",
    "PeakPayment.suffix",
    "PeakPayment.power_move",
    "PeakPayment.move",
    "PeakPayment.interval",
    "PeakPayment.payment",
    "PeakPayment.constants",
    "PeakPayment.instance_payment",
    "PeakPayment.overlap",
    "PeakPayment.exclusion",
    "DeliveryRisk.cap_bound",
    "DeliveryRisk.nonneg",
    "DeliveryRisk.ordered",
    "DeliveryRisk.polynomial",
    "DeliveryRisk.local_step",
    "DeliveryRisk.comparison",
    "DeliveryRisk.interval",
    "DeliveryRisk.envelope",
    "DeliveryRisk.risk",
    "DeliveryRisk.cover",
    "DeliveryRisk.substep",
    "DeliveryRisk.pair_180",
    "DeliveryRisk.pair_280",
    "DeliveryRisk.pair_348",
    "DeliveryRisk.triple_396",
    "DeliveryRisk.three_looks",
    "DeliveryRisk.native_wrong",
    "DeliveryRisk.native_upper",
    "DeliveryRisk.all_comparisons",
    "BellSwitch.advance",
    "BellSwitch.peak",
    "BellSwitch.by_deadline",
    "BellSwitch.translate",
    "BellSwitch.perturb",
    "BellSwitch.upper",
    "BellSwitch.lower",
    "BellSwitch.gaps",
    "Setting.winning_mass",
    "Setting.rounded_rank",
    "Audit.grouped",
    "Audit.final_settings",
    "Setting.total",
    "Setting.budget",
    "Setting.upper",
    "Setting.equal_price",
    "Setting.price64",
    "Setting.mean",
    "Setting.compensated",
    "Setting.carry",
    "Setting.uniform64",
    "Setting.dyadic_win",
    "Setting.dyadic_loss",
    "TaskPower.clip_low",
    "TaskPower.clip_high",
    "TaskPower.clip_le",
    "TaskPower.clip_eq",
    "TaskPower.local_clip",
    "TaskPower.affine",
    "TaskPower.two_bounds",
    "TaskPower.feasible",
    "TaskPower.exact_gate",
    "TaskPower.peak",
    "TaskPower.peak_gate",
    "TaskPower.price",
    "TaskPower.tangent",
    "TaskPower.power",
    "TaskPower.exact_root",
    "TaskPower.peak_root",
    "TaskPower.dual_ratio",
    "TaskPower.dual_zero",
    "TaskPower.before_sharp",
    "TaskPower.ratio_target",
    "TaskPower.below_at_1614",
    "TaskPower.branch_mass",
    "TaskPower.residual_price",
    "TaskPower.local_fraction",
    "TaskPower.signed_witness",
    "TaskPower.parity_split",
    "TaskPower.parity_room",
    "TaskPower.tail_room",
    "TaskPower.slope236",
    "TaskPower.obstruction236",
    "TaskPower.below_at_1615",
    "TaskPower.all_good",
    "TaskPower.recovery_chance",
    "TaskPower.recovered_mass",
    "TaskPower.compact_mass",
    "TaskPower.local_weight",
    "Monitor.certain",
    "Monitor.possible",
    "Monitor.bounded",
    "Monitor.pos",
    "Monitor.comparison",
    "Monitor.update",
    "Monitor.one_step",
    "Monitor.witness",
    "Monitor.bound",
    "Monitor.adaptive",
    "Monitor.family",
    "Monitor.grouped",
    "Audit.queue_budget",
    "Audit.grouped_counts",
    "PairedHit.order",
    "PairedHit.spread",
    "PairedHit.shifted",
    "PairedHit.sandwich",
    "PairedHit.split",
    "PairedHit.both",
    "PairedHit.credit",
    "PairedHit.gates",
    "PairedHit.same_path",
    "PairedHit.excluded",
    "PairedHit.transported",
    "Audit.paired",
    "Audit.final_cut",
    "PrefixCost.tangent",
    "PrefixCost.optimum",
    "PrefixCost.uniform",
    "PrefixCost.calibrated",
    "PrefixCost.one_attempt",
    "PrefixCost.original_covers",
    "PrefixCost.first_slot",
    "Audit.capped_optimum",
    "Audit.capped_job",
    "Design.logTwo",
    "Design.lookup",
    "Design.take_deployed",
    "Design.released",
    "Design.Example.first_look",
    "BellBox.raw_bounds",
    "Design.attained",
    "Design.take",
    "Audit.calibratedCorners",
    "BellStop.integer_job",
    "Audit.deployed",
    "Audit.bounded_job",
    "Audit.boundary",
    "Audit.joint",
    "Audit.family",
    "Audit.arithmetic",
    "BellStop.conservative_slope",
    "Audit.largest_needed",
    "Audit.attainable",
    "Cone.Gates.project",
    "Cone.Ray.axial",
    "Cone.sharp",
    "Cone.window",
    "ExampleRegion.exact_height",
    "ExampleRegion.sharp_integer",
    "ExampleRegion.isolation",
    "ExampleRegion.spacing",
    "Audit.cylinder",
}
RECEIPT = ROOT.parent / "results/formal.json"


def validate(message):
    """Every requested theorem needs a complete, allowed transitive report."""
    found = {}
    for name, axioms in re.findall(
        r"'([\w.]+)' (?:depends on axioms:\s*\[([^\]]*)\]|does not depend on any axioms)",
        message,
    ):
        if name in found:
            raise ValueError(f"duplicate axiom report for {name}")
        present = {item.strip() for item in axioms.split(",") if item.strip()}
        if not present <= FOUNDATIONS:
            raise ValueError(
                f"unexpected dependencies for {name}: {present - FOUNDATIONS}"
            )
        found[name] = sorted(present)
    if set(found) != REQUIRED:
        raise ValueError(f"unexpected proof inventory: {set(found) ^ REQUIRED}")
    return found


def match_gates(reader):
    """The two clocks apply the same raw scores to different registered gates."""
    specs = []
    for name, mode in (("coupled", "constant_ns"), ("same_score", "constant")):
        path = ROOT.parent / "math" / f"matched-{name}.plan"
        p, _ = reader.single(path)
        if (
            p["extension"] != mode
            or p["block"] != 250000
            or p["expected_slots"] != 60000000
            or p["arm"] != "bounded"
            or p["schedule"] != "anytime"
            or p["slots"] != 1
            or len(p["candidates"]) != 1
        ):
            raise ValueError("paired comparison scope")
        specs.append(p)
    if specs[0] != {**specs[1], "extension": "constant_ns", "job": specs[0]["job"]}:
        raise ValueError("unmatched plans")
    first, second = [reader.factors(p["candidates"][0], p["extension"]) for p in specs]
    if first[0] != second[0]:
        raise ValueError("different paired increments")
    source = (ROOT / "PairedHit.lean").read_text()
    log_two = reader.ln_bounds(Fraction(2))[1]
    for key, (_, slope) in zip(("lowTicks", "highTicks"), (first, second), strict=True):
        threshold = 64 * log_two + 480 * slope
        if (
            f"def {key} : ℝ := {threshold}\n" not in source
            or f"{key} = 64 * {log_two} + 480 * {slope}" not in source
        ):
            raise ValueError("paired gate formula")
    print("Matched the two thresholds and all paired raw ticks.", flush=True)


def match_table():
    """Cross-check the order of x,y,a,b against each registered design."""
    matrix = json.loads((ROOT.parent / "math/deadline.json").read_bytes())["average"]
    src = (ROOT / "Design.lean").read_text()
    entries = []
    for x, y, a, b in itertools.product((0, 1), repeat=4):
        labels = ", ".join(str(bool(v)).lower() for v in (x, y, a, b))
        entries.append(f"  | {labels} => {matrix[x + 2 * y][a + 2 * b]}")
    if src.split("def table : Table\n", 1)[1].split("\n\n", 1)[0] != "\n".join(entries):
        raise ValueError("mismatch between proof table and mathematical design")
    spec = importlib.util.spec_from_file_location("reader", ROOT.parent / "check.py")
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    match_gates(reader)
    raw = list(itertools.chain.from_iterable(matrix))
    gates = [1289500, 1427300, 2341800, 2209500, 1737600, 1875400]
    for name, block in PLANS.items():
        plan, _ = reader.single(ROOT.parent / f"math/{name}.plan")
        if (
            plan["candidates"] != [raw]
            or plan["extension"] != "range"
            or plan["schedule"] != "anytime"
            or plan["assumptions"] != reader.TRUST
            or plan["slots"] != 1
            or plan["expected_slots"] != 60000000
            or plan["arm"] != "bounded"
            or plan["block"] != block
            or plan["geometry"]
            != {
                "gates_ps": gates,
                "aprime_min_mm": 191300,
                "d_mm": [194200, 196000],
                "drift_ppb": 1,
                "epoch": "example-divider",
                "offset_ps": 1000,
                "period_ps": 4000000,
                "t0_ps": 0,
                "target_mm": [76000, 159000, 100000],
                "window_ps": [0, 240000000000000],
            }
        ):
            raise ValueError(f"different score or geometry in {name}")
    record = json.loads((ROOT.parent / "results/deadline.json").read_bytes())[
        "new_score"
    ]
    ticks, charge = reader.factors(raw, "range")
    if charge != 53037797200000 or reader.ln_bounds(Fraction(2))[1] != 693147180559946:
        raise ValueError("debit or log two")
    wanted = []
    for i in range(32):
        x, y, a, b, c = ((i >> k) & 1 for k in range(5))
        bits = ", ".join(str(bool(k)).lower() for k in (x, y, a, b, c))
        j = 6 * (x + 2 * y) + 3 * a + (b if b == c else 2)
        if record["log_ticks"][j] != ticks[i]:
            raise ValueError("different independent log tick")
        wanted.append(f"  | {bits} => {ticks[i]}")
    fixed = (
        (ROOT / "FixedTicks.lean").read_text().split("→ ℤ\n", 1)[1].split("\n\n", 1)[0]
    )
    if fixed != "\n".join(wanted):
        raise ValueError("different tick lookup")
    finish = json.loads((ROOT.parent / "results/setting-finish.json").read_bytes())
    lo, hi = reader.ln_bounds(Fraction(2))
    prices = []
    for j in range(1, 65):
        ratio = Fraction(1, 8) + Fraction(56, j)
        if j * ratio + (64 - j) * Fraction(1, 8) != 64:
            raise ValueError("terminal expectation")
        shift = 0
        while ratio > 2:
            ratio /= 2
            shift += 1
        prices.append(64 * hi + 480 * charge - reader.ln_bounds(ratio)[0] - shift * lo)
    if (
        prices != finish["minimum_prefix_ticks_by_winning_count_1_to_64"]
        or finish["floor_ticks"] != -3 * hi
    ):
        raise ValueError("setting rank thresholds")
    print(
        "Matched 16 entries, four templates, geometry, 32 ticks, debit and 64 setting prices",
        flush=True,
    )


def match_switch():
    """Match the seven outer bounds and their exact integer scale, before replay."""
    report = json.loads((ROOT.parent / "results/finish.json").read_bytes())
    lemma = (ROOT / "BellSwitch.lean").read_text().split("theorem gaps {", 1)[1]
    labels = (
        "any_upper",
        "any_witness",
        "short_prefix_upper",
        "one_upper",
        "two_upper",
        "ordinary_upper",
        "two_witness",
    )
    specifications = [
        (5432, True, None),
        (5433, False, None),
        (5430, True, None),
        (5433, True, 1),
        (5433, True, 2),
        (5433, True, 0),
        (5434, False, 2),
    ]
    if report["target_picounits"] != 977250000000 or report["stake"] != [191, 1250]:
        raise ValueError("different switching target")
    for i, (key, spec) in enumerate(zip(labels, specifications, strict=True)):
        row = report[key]
        num = str(row["picounits"])
        letter = chr(ord("a") + i)
        expected = (
            f"(h{letter} : "
            + (f"{letter} ≤ {num}" if spec[1] else f"{num} ≤ {letter}")
            + ")"
        )
        if (
            expected not in lemma
            or (row["slots"], row["upper"], row["fixed_suffix"]) != spec
        ):
            raise ValueError("switching endpoints differ")
    print(
        "Matched seven switching claims to the conditional Lean gap calculation",
        flush=True,
    )


def manifest():
    names = [*MODULES, "Audit"]
    files = [
        *("formal/" + name + ".lean" for name in names),
        "formal/lean-toolchain",
        "formal/lakefile.toml",
        "formal/lake-manifest.json",
        "formal/check.py",
        "check.py",
        "math/deadline.json",
        "math/matched-same_score.plan",
        "math/matched-coupled.plan",
        "results/deadline.json",
        "results/setting-finish.json",
        "results/finish.json",
        "results/peak-tail.json",
        "data/peak-transitions.txt.gz",
        "scripts/peak_tail.py",
        "native/peak_tail.c",
        "scripts/finish_math.py",
        *("math/" + name + ".plan" for name in PLANS),
    ]
    versions = json.loads((ROOT / "lake-manifest.json").read_bytes())["packages"]
    return {
        "format": "finite-bell-proof-v1",
        "toolchain": (ROOT / "lean-toolchain").read_text().strip(),
        "packages": {item["name"]: item["rev"] for item in versions},
        "replay": names,
        "sha256": {
            name: hashlib.sha256((ROOT.parent / name).read_bytes()).hexdigest()
            for name in files
        },
    }


def execute(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def check_packages(versions):
    for package, revision in versions.items():
        wd = ROOT / ".lake/packages" / package
        current = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=wd, text=True
        )
        if current.strip() != revision:
            raise ValueError(f"wrong {package} revision")
        subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], cwd=wd, check=True)


def replay(module):
    """Call LeanChecker on exactly one local object, without scanning the whole path."""
    if module not in (*MODULES, "Audit"):
        raise ValueError("unknown proof module")
    source = f"""import LeanChecker
open Lean
#eval do
  let path ← IO.FS.realPath (← findOLean `{module})
  let expected ← IO.FS.realPath ".lake/build/lib/lean/{module}.olean"
  unless path == expected do
    throw (IO.userError "different module")
  replayFromImports `{module}
  IO.println "replayed {module}"
"""
    print("Replaying", module, flush=True)
    proc = subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", "--stdin"],
        cwd=ROOT,
        input=source.encode("utf-8"),
        stdout=subprocess.PIPE,
        check=False,
    )
    if proc.returncode or proc.stdout.strip() != f"replayed {module}".encode():
        raise ValueError(f"kernel replay failed for {module}: {proc.stdout!r}")
    print("Replayed", module, flush=True)


def objects(names):
    """Digest all local olean parts, including the most private part when present."""
    result = {}
    for name in names:
        main = ROOT / ".lake/build/lib/lean" / (name + ".olean")
        for suffix in ("", ".server", ".private"):
            file = main.with_name(main.name + suffix)
            if suffix and not file.exists():
                continue
            if not file.is_file() or file.is_symlink():
                raise ValueError(f"expected regular object for {name}")
            result[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
    return result


def replay_all(identity, tool, checkpoint=None):
    """Optional trusted local progress. Default runs always replay every module."""
    names = identity["replay"]
    initial = objects(names)
    state = {"source": identity, "lean": tool.strip(), "object_sha256": initial}
    stamp = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
    folder = None
    if checkpoint is not None:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", checkpoint):
            raise ValueError("expected a short checkpoint name")
        folder = ROOT / ".lake" / ("replay-" + checkpoint)
        folder.mkdir(exist_ok=True)
        if folder.is_symlink():
            raise ValueError("invalid replay directory")
    reused = 0
    for name in names:
        path = folder / (name + ".ok") if folder else None
        expected = f"{name} {stamp}\n".encode()
        if path and path.exists():
            if not path.is_file() or path.is_symlink() or path.read_bytes() != expected:
                raise ValueError("different local proof inputs, use a new run name")
            print("Using trusted local completion for", name, flush=True)
            reused += 1
            continue
        replay(name)
        if path:
            # A partial or malformed marker is never evidence of a completed step.
            with path.open("xb") as f:
                f.write(expected)
    if objects(names) != initial:
        raise ValueError("proof objects changed during replay")
    return reused


def prove(identity, checkpoint=None):
    version = identity["toolchain"].rsplit(":v", 1)[1]
    current = subprocess.check_output(["lean", "--version"], cwd=ROOT, text=True)
    if f"version {version}," not in current:
        raise SystemExit(f"expected Lean {version}, got {current.strip()}")
    print(current.strip(), flush=True)
    execute("lake", "build", *("+" + m + ":olean" for m in MODULES))
    check_packages(identity["packages"])
    common = ["lake", "env", "lean", "-DwarningAsError=true"]
    for module in MODULES:
        print("Elaborating", module, flush=True)
        execute(*common, module + ".lean")
    path = ROOT / ".lake/build/lib/lean/Audit.olean"
    result = subprocess.run(
        [*common, "-o", str(path), "Audit.lean"],
        check=False,
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    print(result.stdout, result.stderr, sep="", end="", flush=True)
    result.check_returncode()
    reports = validate(result.stdout)
    reused = replay_all(identity, current, checkpoint)
    check_packages(identity["packages"])
    if manifest() != identity:
        raise ValueError("source changed during verification")
    print(
        f"Verified {len(REQUIRED)} theorem reports. Replayed {len(MODULES) + 1 - reused} local modules, reused {reused}."
    )
    return reports


def inventory(identity, receipt):
    if receipt.keys() != identity.keys() | {"axioms"} or any(
        receipt[k] != value for k, value in identity.items()
    ):
        raise ValueError("different proof inputs")
    reports = receipt["axioms"]
    if set(reports) != REQUIRED or any(
        row != sorted(set(row)) or not set(row) <= FOUNDATIONS
        for row in reports.values()
    ):
        raise ValueError("different theorem or axiom inventory")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--inventory", action="store_true", help="offline identity check only"
    )
    mode.add_argument(
        "--record", type=Path, help="write a new receipt after verifying the proofs"
    )
    parser.add_argument(
        "--resume",
        metavar="NAME",
        help="trust and retain completed kernel replays under formal/.lake",
    )
    args = parser.parse_args()
    if args.resume is not None and args.inventory:
        parser.error("offline inventory cannot use replay progress")
    match_table()
    match_switch()
    witness = json.loads((ROOT.parent / "results/peak-tail.json").read_bytes())
    point = next(x for x in witness["bounds"] if x["slots"] == 5406)
    source = (ROOT / "PeakPayment.lean").read_text()
    if (
        witness["p"] != [7872640474760583457, 9223372036854775808]
        or witness["factor"] != [31, 5000]
        or (witness["marks"], witness["tail"], witness["charge"]) != (605, 2316, "peak")
        or f"(mass : {point['overlap_ppt_down']}/10^12 ≤ v)" not in source
        or point["upper_ppt"] >= 977250000000
    ):
        raise ValueError("different power claim")
    print("Matched peak-tail assumptions and the conditional mass bound.", flush=True)
    identity = manifest()
    if args.inventory:
        inventory(identity, json.loads(RECEIPT.read_bytes()))
        print("Proof inputs match the recorded inventory. Lean was not run.")
        return
    reports = prove(identity, args.resume)
    data = dict(identity, axioms=reports)
    inventory(identity, data)
    encoded = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("ascii")
    if args.record:
        with args.record.open("xb") as f:
            f.write(encoded)
    elif encoded != RECEIPT.read_bytes():
        raise ValueError("different formal receipt")
    else:
        print("Verification reproduced the recorded inventory.")


if __name__ == "__main__":
    main()
