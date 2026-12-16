"""Exercise both time-tag decoders and the independent raw checker on a synthetic tape.

Use a fresh temporary directory. The largest mode needs about 3.5 GB.
Only the demo histogram is fixed. This creates artificial input bits, order
and timestamps and cannot deliver any evidence about an actual location.
"""

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RATE = 250000
TAG = np.dtype([("i", "<u8"), ("bits", "u1", 6), ("events", "<i4", 6)])
DEMO = "546fbca9e7fa3ba88aa972883158710ff1ad900ea6eaba1e129b0312e7cc8e66"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(bins, index, gen, limits):
    symbols = np.repeat(np.arange(32, dtype="u1"), bins)
    require(len(symbols) == RATE and TAG.itemsize == 38, "fixture layout")
    gen.shuffle(symbols)
    out = np.empty(RATE, dtype=TAG)
    out["i"] = np.arange(index * RATE, (index + 1) * RATE, dtype="<u8")
    x, u, v, a, za, zb = out["bits"].T
    x[:] = symbols & 1
    u[:] = gen.integers(0, 2, size=RATE, dtype="u1")
    v[:] = ((symbols >> 1) & 1) ^ u
    a[:] = (symbols >> 2) & 1
    out["events"][:, :4] = (1291000, 1429100, 1738800, 1874500)
    for j, raw in enumerate((za, zb)):
        gate = limits[2 + j]
        response = (symbols >> (3 + j)) & 1
        # Misses are absent, late pulses or genuine zeroes in the gate.
        missing = (response == 0) & ((out["i"] + j) % 3 == 0)
        late = (response == 0) & ((out["i"] + j) % 3 == 1)
        raw[:] = response | late
        out["events"][:, 4 + j] = np.where(missing, -1, gate + late.astype("i4"))
    return out.tobytes()


def execute(d, short):
    fixture = Path("data/demo.plan").read_bytes()
    require(hashlib.sha256(fixture).hexdigest() == DEMO, "source plan")
    p = json.loads(fixture)
    p.update(
        job="synthetic-tagged-control",
        source="synthetic-demo-tags",
        evidence="timed-lab",
    )
    if short:
        p["expected_slots"] = 2 * RATE
    plan = d / "control.plan"
    plan.write_text(json.dumps(p, sort_keys=True, separators=(",", ":")) + "\n")
    pin = hashlib.sha256(plan.read_bytes()).hexdigest()
    folder = d / "attempt"
    recording = d / "source.tags"
    ledger = d / "allocation.sqlite"
    seed = np.random.Generator(np.random.PCG64(301204))
    frames = [
        json.loads(line) for line in Path("data/demo.jsonl").read_text().splitlines()
    ]
    limit = p["expected_slots"] // RATE
    require(len(frames) == 240, "fixture size")
    tape = hashlib.sha256()
    with recording.open("xb") as f:
        for i, counts in enumerate(frames[:limit]):
            block = encode(counts, i, seed, p["geometry"]["gates_ps"])
            tape.update(block)
            f.write(block)
            if (i + 1) % 40 == 0:
                print("encoded", i + 1, "blocks", file=sys.stderr, flush=True)
    require(recording.stat().st_size == 38 * p["expected_slots"], "length")
    producer = [
        sys.executable,
        "-m",
        "qpv",
        str(plan),
        str(recording),
        str(folder),
        "--ledger",
        str(ledger),
        "--arrays",
        "--parallel",
    ]
    subprocess.run(producer, check=True, stdout=subprocess.DEVNULL)
    trace = folder / "trace.jsonl"
    proof = folder / "certificate.json"
    cert = json.loads(proof.read_bytes())
    n = cert["frames"]
    require(
        n == (2 if short else 122) and cert["consumed"] == n * RATE, "wrong first hit"
    )
    require(cert["status"] == ("TIMEOUT" if short else "CROSSING"), "wrong status")
    require(
        (folder / "captured.raw").stat().st_size == n * RATE * 38, "spool past decision"
    )
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    require([r["counts"] for r in rows] == frames[:n], "gated histograms")
    checker = [
        sys.executable,
        "-I",
        "check.py",
        str(plan),
        str(trace),
        str(proof),
        "--pin",
        pin,
        "--arrays",
    ]
    if not short:
        checker.append("--require-crossing")
    subprocess.run(
        [*checker, "--raw", str(recording)], check=True, stdout=subprocess.DEVNULL
    )
    # The synthetic data have been read successfully. Change the first send by 1 ps
    # without changing the gate classification in a separate copy of the first block.
    with recording.open("rb") as f:
        changed = bytearray(f.read(38 * RATE))
    require(struct.unpack_from("<i", changed, 14)[0] == 1291000, "test offset")
    struct.pack_into("<i", changed, 14, 1291001)
    altered = d / "changed.tags"
    altered.write_bytes(changed)
    bad = subprocess.run(
        [*checker, "--raw", str(altered)], check=False, capture_output=True
    )
    require(
        bad.returncode and b"REJECTED raw bytes" in bad.stderr,
        "changed timestamp accepted",
    )
    producer[5] = str(d / "duplicate")
    repeat = subprocess.run(producer, check=False, capture_output=True)
    require(repeat.returncode and b"attempt reuse" in repeat.stderr, "attempt reused")
    return {
        "scope": "Synthetic time tags generated from the demo histogram. No instrument evidence.",
        "input_slots": limit * RATE,
        "record_bytes": 38,
        "input_sha256": tape.hexdigest(),
        "plan_sha256": pin,
        "independently_checked_slots": n * RATE,
        "certificate_sha256": hashlib.sha256(proof.read_bytes()).hexdigest(),
        "outcome": cert["status"],
        "one_ps_change_rejected": True,
        "duplicate_attempt_rejected": True,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--short", action="store_true", help="two-block scheduled timeout control"
    )
    args = ap.parse_args()
    os.chdir(ROOT)
    Path("build").mkdir(exist_ok=True)
    require(
        shutil.disk_usage("build").free
        > (100_000_000 if args.short else 4_800_000_000),
        "scratch space",
    )
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as td:
        print(json.dumps(execute(Path(td), args.short), indent=2))
