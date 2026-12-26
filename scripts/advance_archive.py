"""Causal replays after the pointwise design freeze, with an offline order bound."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import advance_check as audit
from qpv import core
from qpv.core import digest, dot, require, wire
from scripts import advance, march2017, paired_clock, recorded_replay

MODES = ("march", "signed", "separated")
REPORT = ROOT / "results/advance-archive.json"


def load(name):
    """Return only previously published ordinary plans, aggregate counts and commitments."""
    if name == "march":
        data = json.loads(march2017.RESULT.read_bytes())
        plans = json.loads(march2017.PREFIT.read_bytes())["plans"]
        require(
            data["prefit_sha256"]
            == digest(wire(json.loads(march2017.PREFIT.read_bytes()))),
            "wrong fit file",
        )
        return plans, data["frames"], data["tape_sha256"]
    if name == "signed":
        info = recorded_replay.recorded()
        plans = {k: info["plans"][k] for k in paired_clock.ARMS}
        pairs = list(
            zip(
                recorded_replay.counts()["recorded"],
                info["packets"]["recorded"],
                strict=True,
            )
        )
        return plans, pairs, info["prefix"]["paper_endpoint"]
    require(name == "separated", "source")
    data = json.loads((ROOT / "results/reserved-curby.json").read_bytes())
    table = [c for f in data["files"][1:] for c in f["seconds"]]
    pairs = list(zip(table, data["packet_sha256"], strict=True))
    return data["plans"], pairs, data["tape_sha256"]


def partial(ticks, counts, amount, maximize):
    """Extremize a hypothetical head, using multiplicities only."""
    total = 0
    for tick, count in sorted(zip(ticks, counts, strict=True), reverse=maximize):
        used = min(amount, count)
        total += tick * used
        amount -= used
        if not amount:
            return total
    raise ValueError("too few cells")


def envelope(original, frames):
    """Sharp earliest and latest across all orders inside the supplied bins."""
    plan = dict(original, version=advance.VERSION)
    _, b, old, new = audit.parse(plan)
    require(
        b == 480 and plan["slots"] == 1 and plan["evidence"] == "packed-replay",
        "profile",
    )
    shadow = core.Stream(original)
    first = last = coarse = None
    score = rate = 0
    for counts, h in frames:
        j = shadow.next_choice()
        before = shadow.n
        row, prior = old[j]
        ticks, c = new[j]
        rate = max(rate, c)
        credit = score - shadow.score + b * (max(prior, shadow.slope) - rate)
        m = sum(counts)
        require(
            m == min(plan["block"], plan["expected_slots"] - before),
            "incomplete original",
        )
        width = audit.width(m, max(row), credit)
        gate = shadow.cut + b * rate
        # A surviving packet is completely consumed before the next choice.
        if first is None and score + partial(ticks, counts, width, True) >= gate:
            first = before + width
        if last is None and score + partial(ticks, counts, width, False) >= gate:
            last = before + width
        score += dot(counts, ticks)
        shadow.take(counts, h, j)
        if score >= gate:
            coarse = before + m
            first = first or coarse
            last = last or coarse
            break
        if shadow.accepted:
            raise ValueError("later than original")
    # A forced head may be followed by a below-threshold endpoint. Keep the
    # first forced hit while separately determining the unsplit comparator.
    return first, last, coarse


def restored(source, folder, node):
    """Authenticate in a separate preprocessing step. Never use regenerated choices to tune."""

    def run(name, *args):
        subprocess.run(
            [sys.executable, "-I", ROOT / "scripts" / (name + ".py"), *args],
            check=True,
            cwd=ROOT,
        )

    arg = ["--node"] if node else []
    run("recorded_replay", "--source", source, "--export", folder / "signed", *arg)
    run("reserved_proof", "--source", source / "reserved-curby")
    run(
        "reserved_curby",
        "--source",
        source / "reserved-curby",
        "--export",
        folder / "separated",
        *arg,
    )
    run(
        "march2017",
        "--source",
        source / "midas-2017",
        "--export",
        folder / "march",
        *arg,
    )
    paths = [
        folder / "march/march.slots",
        folder / "signed/packed/recorded.slots",
        folder / "separated/full.slots",
    ]
    if shutil.which("cc"):
        exe = folder / "split"
        subprocess.run(
            ["cc", "-O2", "-std=c11", ROOT / "native/split_audit.c", "-o", exe],
            check=True,
        )
        for which, i in (("march", 0), ("colorado", 2)):
            subprocess.run([exe, which, paths[i]], check=True)
    return paths


def check_input(raw, tag, frames):
    h = hashlib.sha256()
    with raw.open("rb", buffering=0) as source:
        for bins, pin in frames:
            block = source.read(sum(bins))
            require(
                digest(block) == pin and core.histogram(block) == bins,
                "original block mismatch",
            )
            h.update(block)
        require(not source.read(1) and h.hexdigest() == tag, "tape mismatch")


def case(name, raw, folder, saved):
    plans, frames, tag = load(name)
    require(set(plans) == set(paired_clock.ARMS), "methods")
    if raw is not None:
        check_input(raw, tag, frames)
    decisions = {}
    for method in paired_clock.ARMS:
        original = plans[method]
        old_trace, original_cert = recorded_replay.make(original, frames)
        n = original_cert["consumed"]
        require(
            original_cert["status"] == "CROSSING"
            and original_cert["risk_denominator"] == 1 << 64,
            "reference result",
        )
        # Both assessments use the unmodified calibration, risk and stopping inputs.
        p = dict(original, version=advance.VERSION)
        pin = digest(wire(p))
        if raw is not None:
            d = folder / name / method
            d.mkdir(parents=True)
            (d / "input.plan").write_bytes(wire(p))
            target = d / "checked"
            cert = advance.run(d / "input.plan", raw, target, d / "job.sqlite", pin)
            require(
                cert["status"] == "CROSSING"
                and cert["max_total_standard_robustness"] == 480
                and cert["risk_denominator"] == 1 << 64,
                "advanced result",
            )
            actual = {
                "slots": cert["consumed"],
                "frames": cert["frames"],
                "certificate_sha256": digest(wire(cert)),
                "trace_sha256": digest((target / "trace.jsonl").read_bytes()),
                "reference_not_before": cert["reference_not_before"],
            }
        else:
            actual = saved[method]["observed"]
        minimum, maximum, ordinary = envelope(original, frames)
        require(0 < minimum <= maximum <= ordinary <= n, "violated order")
        require(
            minimum <= actual["slots"] <= maximum
            and actual["slots"] <= actual["reference_not_before"] <= n,
            "inconsistent prefix",
        )
        decisions[method] = {
            "reference_slots": n,
            "reference_plan": digest(wire(original)),
            "reference_certificate": digest(wire(original_cert)),
            "reference_trace": digest(old_trace),
            "plan_sha256": pin,
            "observed": actual,
            "within_bin_range": [minimum, maximum],
            "without_splits": ordinary,
            "saved_slots": n - actual["slots"],
        }
    return {"tape_sha256": tag, "decisions": decisions}


def run(paths, folder, write):
    previous = {} if write else json.loads(REPORT.read_bytes())["tapes"]
    records = {}
    for i, name in enumerate(MODES):
        data = previous[name]["decisions"] if previous else None
        result = case(name, paths[i] if paths else None, folder, data)
        for method, r in result["decisions"].items():
            print(
                name,
                method,
                r["reference_slots"],
                r["observed"]["slots"],
                r["within_bin_range"],
                flush=True,
            )
        records[name] = result
    payload = wire(
        {
            "scope": "Post-evaluation, original two-party observations with synthetic splits and copied remote return. No device time or position inference.",
            "tapes": records,
        }
    )
    if write:
        with write.open("xb") as f:
            f.write(payload)
    else:
        require(REPORT.read_bytes() == payload, "stored result changed")


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--tapes", nargs=3, type=Path, metavar=("MARCH", "SIGNED", "SEPARATED")
    )
    mode.add_argument(
        "--source",
        type=Path,
        help="regenerate all three tapes using the local original sources",
    )
    p.add_argument(
        "--node", action="store_true", help="also require Node during source conversion"
    )
    p.add_argument("--export", type=Path, help="unused local output directory")
    p.add_argument("--write", type=Path, help="new, independently recomputed summary")
    opt = p.parse_args()
    if opt.node and not opt.source:
        p.error("--node requires --source")
    if (opt.export or opt.write) and not (opt.tapes or opt.source):
        p.error("raw recordings required")
    if not (opt.tapes or opt.source):
        print(
            "Checking the order bounds from released counts. Actual within-bin order and raw hashes are not reverified."
        )
        run(None, None, None)
        return
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as tmp:
        dest = opt.export or Path(tmp) / "decisions"
        dest.mkdir(parents=True, mode=0o700)
        if opt.source:
            parent = Path(tmp) / "originals"
            parent.mkdir()
            paths = restored(opt.source.resolve(), parent, opt.node)
        else:
            paths = opt.tapes
        run(paths, dest, opt.write)
    print(
        "Checked prior tape digests, exact raw prefixes and certificates. Two-party replay only."
    )


if __name__ == "__main__":
    main()
