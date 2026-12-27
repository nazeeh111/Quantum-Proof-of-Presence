"""Paired simulations of a calibrated Bell test with bounded entanglement.

Only an explicit --example export retains a synthetic prefix. The simulation
supplies neither a physical observation nor a measurement of service speed.
"""

import argparse
import gzip
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import advance_check
import check
from qpv import core, models, policies
from qpv.core import digest, dot, require, wire
from qpv.design import GATES, RATE
from scripts import advance

POLICY = json.loads((ROOT / "data/policy.json").read_bytes())
PINS = ROOT / "data/service-transfer.sha256"
ARCHIVE = ROOT / "results/service-transfer.json.gz"
SEED = 2026122717
N = 2048
CASES = ("reference", "drift", "stress")
ARMS = (
    "paper_endpoint",
    "paper_stop",
    "completed",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
)
CONTROLS = (0, 1, 1023, 2047)


def frozen():
    require(np.__version__ == "2.3.5", "use NumPy 2.3.5")
    raw = PINS.read_bytes()
    for line in raw.decode("ascii").splitlines():
        want, file = line.split("  ")
        p = Path(file)
        require(
            not p.is_absolute()
            and ".." not in p.parts
            and digest((ROOT / p).read_bytes()) == want,
            "changed input " + file,
        )
    return digest(raw)


def packets(plan, bins, rng):
    """Choose a length from past data before obtaining even the packet total."""
    base = core.Stream(plan)
    require(
        len(base.menu) == 1
        and plan["schedule"] == "anytime"
        and plan["extension"] == "constant",
        "need stopped reference",
    )
    old, c = base.menu[0]
    new, k, _ = advance.complete(plan["candidates"][0], "constant")
    prev = total = seen = 0
    boundary = base.cut + base.budget * k
    source = iter(bins)
    while seen < base.expected:
        d = advance.shift(RATE, total - prev, base.budget, c, k, max(old))
        row = next(source)
        # A uniform tail conditional on the simulated multinomial total.
        if d:
            tail = rng.multivariate_hypergeometric(row, d)
            parts = (row - tail, tail)
        else:
            parts = (row,)
        for part in parts:
            values = part.tolist()
            seen += sum(values)
            prev += dot(values, old)
            total += dot(values, new)
            hit = total >= boundary
            yield values, seen, hit, total, prev
            if hit:
                return
        require(prev < base.cut + base.budget * c, "lost reference hit")


class Packed:
    """Materialize only the requested fragment, including a fresh parity share."""

    def __init__(self, parts, seed, case):
        self.parts = iter(parts)
        self.rng = np.random.Generator(np.random.PCG64([seed, case, 32768]))
        self.used = 0

    def read(self, size):
        counts = next(self.parts)
        require(sum(counts) == size, "fragment length")
        j = np.repeat(np.arange(32, dtype=np.uint8), counts)
        self.rng.shuffle(j)
        u = self.rng.integers(0, 2, len(j), dtype=np.uint8)
        v = ((j >> 1) & 1) ^ u
        raw = ((j & 1) | (u << 1) | (v << 2) | ((j & 28) << 1)).tobytes()
        require(core.histogram(raw) == counts, "mapping")
        self.used += size
        return raw


def ordered_control(folder, p, parts, decision, seed, case):
    folder.mkdir(parents=True, exist_ok=False)
    plan, trace, cert, raw = (
        folder / name
        for name in ("plan", "trace.jsonl", "certificate.json", "prefix.slots")
    )
    record = dict(p, version=advance.VERSION, evidence="packed-replay")
    require(record["source"].startswith("SIMULATED."), "source label")
    pin = digest(wire(record))
    plan.write_bytes(wire(record))
    src = Packed(parts, seed, case)
    with trace.open("xb") as tx, raw.open("xb") as out:
        issued = advance.consume(record, src, tx, out)
    require(
        next(src.parts, None) is None and issued["consumed"] == src.used,
        "incomplete ordered control",
    )
    cert.write_bytes(wire(issued))
    got = advance_check.verify(plan, trace, cert, raw, pin, exact=True)
    seen, hit, t, s = decision
    require(
        (
            got["consumed"],
            got["status"] == "CROSSING",
            got["log_lower_ticks"],
            got["reference_log_ticks"],
        )
        == (seen, hit, t, s),
        "ordered decision",
    )
    return [pin, digest(cert.read_bytes())]


def binned_control(folder, plan, bins, outcome):
    folder.mkdir(parents=True, exist_ok=False)
    p, t, c = (folder / name for name in ("plan", "trace.jsonl", "certificate.json"))
    pin = digest(wire(plan))
    p.write_bytes(wire(plan))
    with t.open("xb") as f:
        issued = core.verify(plan, ((v.tolist(), None) for v in bins), f)
    c.write_bytes(wire(issued))
    result = check.check(p, t, c, pin=pin)
    stop = result["consumed"] if result["status"] == "CROSSING" else 0
    require(
        stop == outcome[0] * RATE
        and result["log_lower_ticks"] - result["debit_upper_ticks"] == outcome[2],
        "binned decision differs",
    )
    return [pin, digest(c.read_bytes())]


def sample(seed, case, i, folder=None):
    regime = CASES[case]
    prior, bins, errors, span = next(models.day(seed, i, "bounded", regime, 1))
    require(bins.shape == (240, 32) and prior.weight == 600 * RATE, "chronology")
    # The policy builder accepts only the prior calibration.
    tag = f"SIMULATED.transfer.{seed}.{regime}.{i}"
    plans = policies.policies("bounded", prior, POLICY, source=tag, job=tag)
    answers = {}
    proof = {}
    stamp = hashlib.sha256(b"transfer-1\0" + wire([tag, prior.sha, errors, span]))
    stamp.update(bins.astype("<i8", copy=False).tobytes())
    for name in ARMS:
        if name == "completed":
            continue
        p = plans[name]
        require(
            p["geometry"] == GATES
            and p["arm"] == "bounded"
            and p["attempt"] == p["slots"] == 1
            and p["source_sha256"] == prior.sha,
            "unmatched plans",
        )
        a = policies.simulate_score(p, bins)
        answers[name] = a
        stamp.update(wire([p, list(a)]))
        if folder is not None:
            proof[name] = binned_control(folder / name, p, bins, a)
    ref = plans["paper_stop"]
    require(
        plans["paper_endpoint"] == dict(ref, schedule="endpoint"), "reference mismatch"
    )
    split = np.random.Generator(np.random.PCG64([seed, i, case, 16384]))
    parts = []
    for values, seen, hit, new, old in packets(ref, bins, split):
        stamp.update(wire(values))
        if folder is not None and i == 0:
            parts.append(values)
    stops = {key: value[0] * RATE for key, value in answers.items()}
    stops["completed"] = seen if hit else 0
    require(
        not stops["paper_stop"] or 0 < stops["completed"] <= stops["paper_stop"],
        "completion regressed",
    )
    if parts:
        proof["completed"] = ordered_control(
            folder / "completed", ref, parts, (seen, hit, new, old), seed, case
        )
    row = [
        span,
        errors,
        int(prior.fallback),
        [stops[a] for a in ARMS],
        answers["constant_ns_tuned"][1],
        answers["range_adapt"][1],
        stamp.hexdigest(),
    ]
    return row, proof


def one(seed, case, i):
    if i not in CONTROLS:
        return sample(seed, case, i)
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as d:
        return sample(seed, case, i, Path(d))


def generate(pin):
    rows = {}
    tests = {}
    for j, case in enumerate(CASES):
        rows[case] = []
        for i in range(N):
            row, proof = one(SEED, j, i)
            rows[case].append(row)
            if proof:
                tests[f"{case}.{i}"] = proof
            if (i + 1) % 256 == 0:
                print(case, "finished", i + 1, "of", N, flush=True)
    require(frozen() == pin, "study changed during evaluation")
    return wire(
        {
            "format": "simulation-transfer-1",
            "pin": pin,
            "arms": list(ARMS),
            "seed": SEED,
            "cases": rows,
            "controls": tests,
        }
    )


def saved():
    with gzip.open(ARCHIVE, "rb") as f:
        raw = f.read(2000001)
    require(
        len(raw) <= 2000000 and wire(json.loads(raw)) == raw,
        "invalid simulation archive",
    )
    return raw


def run():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--control", action="store_true", help="engineering seed only")
    modes.add_argument(
        "--write", type=Path, help="first frozen evaluation, fresh gzip file"
    )
    modes.add_argument("--verify", action="store_true", help="rerun all frozen draws")
    modes.add_argument(
        "--example", type=Path, help="export the registered reference-model day zero"
    )
    opts = parser.parse_args()
    if opts.control:
        for j, label in enumerate(CASES):
            row, checks = one(160919, j, 0)
            print(
                "Development",
                label,
                row[:6],
                len(checks),
                "independent checks",
                flush=True,
            )
        return
    pin = frozen()
    if opts.example:
        old = json.loads(saved())
        require(
            old["pin"] == pin and not opts.example.exists(),
            "unrecognized or occupied example",
        )
        opts.example.mkdir(parents=True, exist_ok=False)
        row, controls = sample(SEED, 0, 0, opts.example)
        require(
            row == old["cases"]["reference"][0]
            and controls == old["controls"]["reference.0"],
            "changed example",
        )
        print(
            "Synthetic history only. Checked ordered prefix and five binned alternatives."
        )
        print("Completed plan SHA-256", controls["completed"][0])
        return
    if opts.write:
        require(
            not opts.write.exists() and opts.write.parent.is_dir(),
            "fresh output required",
        )
    data = generate(pin)
    if opts.write:
        with opts.write.open("xb") as f:
            f.write(gzip.compress(data, mtime=0))
    else:
        require(saved() == data, "different simulated histories")
    print("Simulated days", N * len(CASES), "uncompressed SHA-256", digest(data))


if __name__ == "__main__":
    run()
