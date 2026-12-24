"""A seeded vector task fixture, one attempt, and independent negative controls."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import vector_run as run
from qpv.core import digest, require, wire
from qpv.design import GATES

EXPECTED = ROOT / "results/vector-example.json"
SEED = b"simultaneous vector example 2026-12-24 v1"
SPEC = b"shake256-le16-XUV-low;A-bits-little;CHSH-error-u16;identical-remote;" + SEED


def demo_plan(method="setting"):
    config = {
        **GATES,
        "epoch": "synthetic-vector",
        "window_ps": [0, run.HORIZON * GATES["period_ps"]],
    }
    label = "" if method == "setting" else "-" + method
    return run.make_plan(
        "vector-example-v1" + label, "simulation", digest(SPEC), config, method
    )


def synthetic(p):
    m = p["rule"]["width"]
    # The example uses a discrete approximation. It is no numerical
    # evidence for the probabilities in the independent ideal-law proof.
    length = (m + 7) // 8
    cut = (2 * (1 << 16) + math.isqrt(2 << 32)) // 4
    mask = (1 << m) - 1
    a, b, k, l, s, t = p["geometry"]["gates_ps"]
    for i in range(p["horizon"]):
        data = hashlib.shake_256(SEED + i.to_bytes(8, "little")).digest(
            1 + length + 2 * m
        )
        x, u, v = (data[0] >> j & 1 for j in range(3))
        z = int.from_bytes(data[1 : 1 + length], "little") & mask
        raw = data[1 + length :]
        noise = sum(
            1 << j for j in range(m) if raw[2 * j] + 256 * raw[2 * j + 1] >= cut
        )
        remote = z ^ noise ^ (mask if x and u != v else 0)
        header = run.HEADER.pack(i, x, u, v, a, b, s, t, k, l)
        yield (
            header
            + z.to_bytes(length, "little")
            + remote.to_bytes(length, "little") * 2
        )


def replay(folder, pin, method="setting"):
    p = demo_plan(method)
    plan = folder / "registered.json"
    require(digest(wire(p)) == pin, "fixture registration changed")
    plan.write_bytes(wire(p))
    src = folder / "simulated.raw"
    with src.open("xb") as out:
        for data in synthetic(p):
            out.write(data)
    out = folder / "verified"
    result = run.run(plan, src, out, folder / "spent.sqlite", pin)
    verification = [
        sys.executable,
        "-I",
        ROOT / "vector_check.py",
        out,
        "--pin",
        pin,
        "--require-crossing",
    ]
    subprocess.run(verification, check=True)
    trace = out / "trace.jsonl"
    capture = out / "capture.raw"
    require(
        capture.stat().st_size == result["consumed"] * result["bytes_per_task"],
        "overread",
    )
    with src.open("rb") as f:
        require(f.read(capture.stat().st_size) == capture.read_bytes(), "prefix")
    summary = {
        "scope": "Simulator only. The registration binds a public example.",
        "plan_sha256": pin,
        "certificate_sha256": digest(wire(result)),
        "capture_sha256": digest(capture.read_bytes()),
        "trace_sha256": digest(trace.read_bytes()),
        "consumed": result["consumed"],
        "enclosure": result["enclosure"],
        "debit_ticks": result["debit_ticks"],
        "gross_ticks": result["gross_ticks"],
    }
    # Corrupt a separate private copy. Preserve the issued bundle.
    other = folder / "tampered"
    other.mkdir()
    for file in ("trace.jsonl", "capture.raw", "plan.json"):
        (other / file).write_bytes((out / file).read_bytes())
    (other / "certificate.json").write_bytes(wire({**result, "debit_ticks": 0}))
    rejected = subprocess.run(
        [*verification[:3], other, *verification[4:]], capture_output=True, check=False
    )
    require(
        rejected.returncode != 0 and b"certificate mismatch" in rejected.stderr,
        "tamper control",
    )
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--method",
        choices=run.DUAL,
        default="setting",
        help="predeclared setting bets or a response to the first low score",
    )
    p.add_argument(
        "--record", type=Path, help="write a new registration control to a new path"
    )
    a = p.parse_args()
    path = (
        EXPECTED
        if a.method == "setting"
        else ROOT / "results" / ("vector-" + a.method + ".json")
    )
    expected = json.loads(path.read_bytes()) if not a.record else None
    pin = expected["plan_sha256"] if expected else digest(wire(demo_plan(a.method)))
    (ROOT / "build").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="vector-", dir=ROOT / "build"))
    result = replay(folder, pin, a.method)
    if expected:
        require(wire(result) == wire(expected), "different stopped transcript")
    else:
        with a.record.open("x") as f:
            print(json.dumps(result, sort_keys=True, indent=2), file=f)
    print("Simulation. A zero-charge edit was rejected. Bundle", folder / "verified")
    print("Registration", pin)


if __name__ == "__main__":
    main()
