"""Drive a checked Colorado transfer over a pipe that remains open at the stop."""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, wire
from scripts import recorded_replay as archive
from scripts import setting

PIN = "1a1dc7fc5d5519d00f86b7c10961227a9af19851b30f5971a4a39420bb16818b"
CERTIFICATE = "5289c6d17a80bd363dcf86108fffe7e26f907ffb16f374bd58a1a5d311b6c84a"
N = 34_249_990


def feed(cmd, prefix, limit=600):
    """Wait for exit before sending EOF. Kill only this client on a failed control."""
    with subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        cwd=ROOT,
        env={**os.environ, "PYTHON": sys.executable},
    ) as child:
        sent = []

        def send():
            try:
                sent.append(child.stdin.write(prefix))
                child.stdin.flush()
            except OSError:
                sent.append(None)

        writer = Thread(target=send, daemon=True)
        writer.start()
        try:
            code = child.wait(timeout=limit)
        except subprocess.TimeoutExpired as exc:
            child.kill()
            child.wait()
            raise RuntimeError("stop not returned with input still open") from exc
        writer.join(timeout=5)
        require(
            not writer.is_alive() and code == 0 and sent == [len(prefix)],
            "pipe delivery",
        )


def proof(home, prefix):
    plan = setting.template(
        "signed-xy-offline",
        "Colorado-duplicated-B-synthetic-U",
        pairs=10,
        reserve_bits=22,
        late_ms=50,
    )
    require(
        digest(wire(plan)) == PIN and plan["first_grid_slot"] == len(prefix) == N,
        "pinned transfer",
    )
    home.mkdir(mode=0o700, parents=True)
    source = home / "plan"
    source.write_bytes(wire(plan))
    out = home / "checked"
    feed(
        [
            ROOT / "stream",
            source,
            "-",
            out,
            "--ledger",
            home / "registry.sqlite",
            "--pin",
            PIN,
        ],
        prefix,
    )
    capture = out / "prefix.slots"
    require(capture.read_bytes() == prefix, "capture changed")
    require((out / "plan").read_bytes() == wire(plan), "emitted plan")
    final = out / "certificate.json"
    subprocess.run(
        [
            sys.executable,
            "-I",
            ROOT / "setting_check.py",
            source,
            out / "trace.jsonl",
            final,
            "--raw",
            capture,
            "--exact-size",
            "--pin",
            PIN,
            "--require-crossing",
        ],
        check=True,
    )
    raw = final.read_bytes()
    require(digest(raw) == CERTIFICATE, "changed transfer receipt")
    cert = parse(raw)
    require(
        cert["consumed"] == N
        and cert["max_total_standard_robustness"] == 480
        and cert["risk_denominator"] == 2**64
        and cert["status"] == "CROSSING",
        "different decision",
    )
    print("Checked before input closure.", N, "slots. Plan", PIN)
    print("Certificate", digest(raw))
    print("Replayed duplicate reply and synthetic share. No position or timing claim.")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--source",
        type=Path,
        help="parent of curby/ and beacon/ for original-data checks",
    )
    choice.add_argument(
        "--packed", type=Path, help="complete 60-million-slot transfer file"
    )
    cli.add_argument(
        "--export",
        type=Path,
        help="new private output directory for the consumed prefix",
    )
    a = cli.parse_args()
    expected = archive.recorded()
    if a.source:
        derived, tapes = archive.derive(a.source.resolve())
        require(wire(derived) == wire(expected), "signed transfer mismatch")
        data = b"".join(tapes["recorded"])
    else:
        with a.packed.open("rb") as f:
            data = f.read(60_000_001)
    require(
        len(data) == 60_000_000
        and digest(data) == expected["prefix"]["paper_endpoint"],
        "complete transfer required",
    )
    if a.export:
        proof(a.export, data[:N])
    else:
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(
            dir=ROOT / "build", ignore_cleanup_errors=True
        ) as base:
            proof(Path(base) / "checked-transfer", data[:N])


if __name__ == "__main__":
    main()
