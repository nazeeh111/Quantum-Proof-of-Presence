"""Constructed controls and optional known-input transfer tests. No physical claims."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import stake_check
from qpv import lab
from qpv.core import digest, require, wire
from scripts import port_demo, stake_issue

ART = ROOT / "results"
PAIRS = {"peak": (817, 27, 6, 261805), "joint": (755, 123, 6, 50)}


def control(kind, case, folder=ART):
    """The two neighbors share every prior slot and select different setting leaves."""
    require(case in ("last", "next", "early", "timeout"), "unknown fixture")
    j, w, d, k = PAIRS[kind]
    if case in ("early", "timeout"):
        j, w, d, k = (0 if case == "early" else 6000), 0, 0, 0
    rank = k - int(case == "last")
    plan = stake_issue.template(
        kind,
        "stake-" + kind + "-" + case,
        "constructed-routing",
        digest(wire([kind, case, j, w, d, k, rank])),
        folder=folder,
    )
    n = plan["expected_slots"]
    left, right, ga, gb, low, high = plan["geometry"]["gates_ps"]
    tape = bytearray()
    for i in range(n):
        r = i - (n - 400)
        miss = (
            i < j if r < 0 else (r + 1) * w // 400 > r * w // 400 or case == "timeout"
        )
        digit = (rank >> (3 * (n - i - 1))) % 8 if i >= n - d else i % 8
        x, u, v = digit & 1, digit >> 1 & 1, digit >> 2
        y = u ^ v
        a = (i // 8) & 1
        val = a ^ (x * y) ^ int(miss)
        ta, tb = (-1, gb) if y else (ga, gb + 1)
        tape += lab.TAG.pack(i, x, u, v, a, val, val, left, right, low, high, ta, tb)
    return plan, bytes(tape)


def replay(job, p, data, table):
    job.mkdir(mode=0o700)
    spec = job / "input.plan"
    spec.write_bytes(wire(p))
    stream = job / "input.bin"
    stream.write_bytes(data)
    pin = digest(wire(p))
    dest = job / "issued"
    cert = stake_issue.run(spec, stream, dest, job / "registry.sqlite", pin, table)
    checked = stake_check.verify(
        dest / "plan",
        dest / "trace.bin",
        dest / "certificate.json",
        table,
        dest / "prefix.bin",
        pin,
    )
    width = 38 if p["evidence"].startswith("timed-") else 1
    require(
        wire(cert) == wire(checked)
        and (dest / "prefix.bin").read_bytes() == data[: width * cert["consumed"]],
        "different raw prefix",
    )
    actions = (dest / "trace.bin").read_bytes()[: cert["bell_slots"]]
    result = {
        key: cert[key]
        for key in (
            "plan_sha256",
            "consumed",
            "bell_slots",
            "setting_slots",
            "favorable_leaves",
            "setting_rank",
            "status",
            "prefix_sha256",
            "binding_sha256",
            "loss_index",
            "grid_log_lower_ticks",
            "bell_log_lower_ticks",
            "debit_upper_ticks",
        )
    }
    result["certificate_sha256"] = digest(wire(cert))
    result["menu_uses"] = [
        actions.count(2 * j) + actions.count(2 * j + 1)
        for j in range(len(p["candidates"]))
    ]
    print(p["job"], cert["status"], cert["consumed"], pin, flush=True)
    return result


def exercise(home, kind, folder=ART):
    table = folder / ("stake-" + kind + ".bin.gz")
    results = {}
    for case in ("last", "next", "early", "timeout"):
        p, data = control(kind, case, folder)
        outcome = replay(home / (kind + "-" + case), p, data, table)
        results[case] = outcome
        require(
            (outcome["status"] == "CROSSING") == (case in ("last", "early")), "case"
        )
        require(
            (outcome["consumed"] < p["expected_slots"]) == (case == "early"), "length"
        )
        if case in ("last", "next"):
            _, _, d, k = PAIRS[kind]
            require(
                (
                    outcome["setting_slots"],
                    outcome["favorable_leaves"],
                    outcome["setting_rank"],
                )
                == (d, k, k - int(case == "last"))
                and sum(a > 0 for a in outcome["menu_uses"]) > 1,
                "adaptive neighbors",
            )
    return results


def transfer(home, tape):
    # A fully disclosed software test on a known tape. Count no new holdout.
    port_demo.packed_identity(tape)
    meta = json.loads((ART / "march2017.json").read_bytes())
    with tape.open("rb") as inp:
        first = inp.read(250000)
    require(digest(first) == meta["frames"][0][1], "first frame changed")
    results = {}
    for kind in PAIRS:
        p = stake_issue.template(
            kind,
            "stake-march-" + kind,
            "March-known-split-copy",
            meta["tape_sha256"],
            evidence="packed-replay",
        )
        results[kind] = replay(
            home / p["job"],
            p,
            first[: p["expected_slots"]],
            ART / ("stake-" + kind + ".bin.gz"),
        )
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--export", type=Path)
    cli.add_argument("--march", type=Path)
    cli.add_argument("--write", type=Path)
    opt = cli.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as tmp:
        home = opt.export or Path(tmp) / "controls"
        home.mkdir(mode=0o700, parents=True)
        report = {k: exercise(home, k) for k in PAIRS}
        if opt.march:
            report["march"] = transfer(home, opt.march)
        if opt.write:
            require(opt.march, "include both transfer cases")
            with opt.write.open("xb") as f:
                f.write(wire(report))
        else:
            saved = json.loads((ART / "stake-controls.json").read_bytes())
            require(
                set(saved) == {"peak", "joint", "march"}
                and all(wire(saved[k]) == wire(v) for k, v in report.items()),
                "control drift",
            )
            if not opt.march:
                print(
                    "No March input provided. Only constructed cases were regenerated."
                )
    print("Software controls only. No location claim.")


if __name__ == "__main__":
    main()
