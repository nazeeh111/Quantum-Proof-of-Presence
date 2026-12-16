"""Build or compare a minimal portable checked example without any producer imports."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = "28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01"
NOTE = f"""Offline two-party diagnostic

From the extracted directory, run this command using standard-library Python 3.10+.

python3 -I check.py plan.json trace.jsonl certificate.json --require-crossing --pin {PIN}

Expected result is CHECKED two-party-surrogate CROSSING 5750000 slots.
The 23 frames are aggregates derived from the Colorado beacon. The plan uses round
28293 for calibration and the test begins in 28294. One remote outcome was copied
to both returns. No position, timing, XOR challenges, or real second response is
established by this example. The full 480-unit budget is charged at the first hit.

This archive only lets you repeat the arithmetic. Its bundled pin and checker are
conveniences. Establish trust in the code and the plan hash through another channel
before relying on them. See the repository for the derivation and data provenance.
"""


def checked(path):
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as td:
        folder = Path(td)
        with zipfile.ZipFile(path) as z:
            if sorted(z.namelist()) != sorted(
                [
                    "check.py",
                    "plan.json",
                    "trace.jsonl",
                    "certificate.json",
                    "README.txt",
                ]
            ):
                raise ValueError("unexpected archive")
            for key in z.namelist():
                (folder / key).write_bytes(z.read(key))
        if (folder / "check.py").read_bytes() != (ROOT / "check.py").read_bytes():
            raise ValueError("checker differs")
        cmd = [
            sys.executable,
            "-I",
            "check.py",
            "plan.json",
            "trace.jsonl",
            "certificate.json",
            "--require-crossing",
            "--pin",
            PIN,
        ]
        subprocess.run(cmd, cwd=folder, check=True)
        trace = folder / "trace.jsonl"
        lines = trace.read_bytes().splitlines(keepends=True)
        if len(lines) != 23:
            raise ValueError("archived hit changed")
        row = json.loads(lines[-1])
        row["counts"][0] -= 1
        row["counts"][1] += 1
        lines[-1] = (
            json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode()
        trace.write_bytes(b"".join(lines))
        bad = subprocess.run(cmd, cwd=folder, capture_output=True, check=False)
        if bad.returncode == 0 or b"REJECTED certificate mismatch" not in bad.stderr:
            raise ValueError("altered transcript control failed")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--compare",
        action="store_true",
        help="compare archive members with a fresh replay",
    )
    args = ap.parse_args()
    os.chdir(ROOT)
    cmd = [sys.executable, "scripts/replay.py"]
    out = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True)
    print(out.stdout, end="")
    base = (
        Path(out.stdout.strip().splitlines()[-1].removeprefix("Artifacts "))
        / "transfer"
    )
    p = Path("data/curby.plan").read_bytes()
    if hashlib.sha256(p).hexdigest() != PIN:
        raise ValueError("pin")
    files = {
        "plan.json": p,
        "trace.jsonl": (base / "trace.jsonl").read_bytes(),
        "certificate.json": (base / "certificate.json").read_bytes(),
        "check.py": Path("check.py").read_bytes(),
        "README.txt": NOTE.encode(),
    }
    archive = Path("output/checked-example.zip")
    if args.compare:
        with zipfile.ZipFile(archive) as z:
            if files != {k: z.read(k) for k in z.namelist()}:
                raise ValueError("fresh replay differs from portable example")
    else:
        archive.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(archive, "w") as z:
            for k, content in files.items():
                item = zipfile.ZipInfo(k, (2026, 12, 16, 0, 0, 0))
                item.external_attr = 0o100644 << 16
                z.writestr(item, content, compress_type=zipfile.ZIP_DEFLATED)
    checked(archive)
    print(
        "Archived certificate checked independently and a changed histogram rejected."
    )


if __name__ == "__main__":
    main()
