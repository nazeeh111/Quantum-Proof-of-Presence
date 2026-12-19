"""Replay one archived two-party diagnostic and the synthetic reference control."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

args = argparse.ArgumentParser(description=__doc__)
args.add_argument(
    "--node",
    action="store_true",
    help="require the independent Node implementation as well",
)
opts = args.parse_args()
node = shutil.which("node") if opts.node else None
if opts.node and not node:
    args.error("--node requires Node 18 or newer")
HERE = Path(__file__).resolve().parents[1]
os.chdir(HERE)
Path("build").mkdir(exist_ok=True)
dest = Path(tempfile.mkdtemp(prefix="verify-", dir="build"))
raw = Path("data/curby-bins.json").read_bytes()
if (
    hashlib.sha256(raw).hexdigest()
    != "f816977e52334223365a899c73417e7e4324d98c150d59120bd69ae0592c8eee"
):
    raise SystemExit("derived records do not match the archived snapshot")
days = json.loads(raw)
if [x["round"] for x in days] != list(range(28293, 28298)):
    raise SystemExit("pulse order")
path = dest / "source.jsonl"
with path.open("w") as f:
    # Round 28293 was only used to fit the precomputed menu.
    for pulse in days[1:]:
        for second in pulse["seconds"]:
            f.write(json.dumps(second, separators=(",", ":")) + "\n")
jobs = [
    (
        "CURBy software transport only",
        "data/curby.plan",
        path,
        dest / "transfer",
        "28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01",
    ),
    (
        "Simulated calibration model",
        "data/demo.plan",
        "data/demo.jsonl",
        dest / "model",
        "546fbca9e7fa3ba88aa972883158710ff1ad900ea6eaba1e129b0312e7cc8e66",
    ),
]
for label, plan, stream, folder, pin in jobs:
    print(label, flush=True)
    subprocess.run([sys.executable, "-m", "qpv", plan, stream, folder], check=True)
    trace = folder / "trace.jsonl"
    cert = folder / "certificate.json"
    subprocess.run(
        [
            sys.executable,
            "-I",
            "check.py",
            plan,
            trace,
            cert,
            "--pin",
            pin,
            "--require-crossing",
        ],
        check=True,
    )
    if label.startswith("CURBy"):
        expected = json.loads(Path("results/surrogate.json").read_text())["groups"][-1][
            "methods"
        ]["range_adapt"]
        given = json.loads(cert.read_bytes())
        if (given["consumed"], given["chain_sha256"]) != (
            expected["prefix"],
            expected["trace"],
        ):
            raise SystemExit("different stop from the archived transfer")
    # A plausible alteration must be rejected independently.
    obj = json.loads(cert.read_text())
    obj["max_total_standard_robustness"] = 0
    bad = folder / "bad-budget.json"
    bad.write_text(json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n")
    result = subprocess.run(
        [sys.executable, "-I", "check.py", plan, trace, bad],
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode == 0 or "REJECTED certificate mismatch" not in result.stderr:
        raise SystemExit("unexpected negative control result: " + result.stderr)
    if node:
        print("Cross-checking with the JavaScript implementation", flush=True)
        cmd = [node, "inspector/verify.cjs", plan, str(trace)]
        tail = ["--pin", pin, "--require-crossing"]
        subprocess.run([*cmd, str(cert), *tail], check=True)
        reject = subprocess.run(
            [*cmd, str(bad), *tail], capture_output=True, check=False, text=True
        )
        if (
            reject.returncode == 0
            or "mismatch in max_total_standard_robustness" not in reject.stderr
        ):
            raise SystemExit("unexpected JavaScript control result: " + reject.stderr)
    print("Rejected a changed allowance", flush=True)
print("Artifacts", dest)
