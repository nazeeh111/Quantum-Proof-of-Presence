"""Complete simulated 237-bit terminal endpoint with a public fake draw."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import terminal
from qpv.core import digest, parse, require, wire
from scripts import vector_demo

DRAW_ID = b"terminal replay fixture only: SHA-256 first 11 bits v1"
EXPECTED = ROOT / "results/terminal-example.json"


def plan():
    return terminal.make_plan(
        "terminal-example-v1",
        "simulation",
        digest(vector_demo.SPEC + b"terminal-237"),
        digest(DRAW_ID),
        vector_demo.demo_plan()["geometry"],
    )


def observation(file):
    policy = plan()
    with file.open("xb") as f:
        for block in vector_demo.synthetic({**policy, "rule": {"width": 237}}):
            f.write(block)


def response(message):
    """Public value, predictable by design. Ineligible for a physical experiment."""
    ticket = parse(message)
    require(ticket["sampler_sha256"] == digest(DRAW_ID), "wrong demo request")
    coin = int.from_bytes(hashlib.sha256(DRAW_ID).digest()[:2], "big") >> 5
    return wire(
        {
            "draw": coin,
            "request_sha256": digest(message),
            "sampler_sha256": digest(DRAW_ID),
        }
    )


def demo(folder, pin):
    source = folder / "simulation.raw"
    observation(source)
    cfg = folder / "plan.json"
    cfg.write_bytes(wire(plan()))
    dest = folder / "verified"
    ledger = folder / "attempt.sqlite"
    log = folder / "sampler.json"

    def provider(message):
        data = response(message)
        with log.open("xb") as f:
            f.write(data)
        return data

    cert = terminal.run(cfg, source, dest, ledger, pin, provider)
    draw_pin = digest(log.read_bytes())
    args = [
        sys.executable,
        "-I",
        ROOT / "terminal_check.py",
        dest,
        "--pin",
        pin,
        "--response-pin",
        draw_pin,
    ]
    subprocess.run(args, check=True)
    try:
        terminal.run(cfg, source, folder / "retry", ledger, pin, provider)
    except ValueError as error:
        require("attempt reuse" in str(error), "unexpected replay fault")
    else:
        raise ValueError("duplicate attempt")
    rejected = subprocess.run(args[:-1] + ["0" * 64], capture_output=True, check=False)
    require(
        rejected.returncode and b"different external draw record" in rejected.stderr,
        "unbound draw",
    )
    return {
        "scope": "Simulation with predictable sampler. No real random draw or position evidence.",
        "plan_sha256": pin,
        "response_sha256": draw_pin,
        "observation_sha256": cert["request"]["observation_sha256"],
        "certificate_sha256": digest(wire(cert)),
        "cut_exclusive": cert["cut_exclusive"],
        "draw": cert["draw"],
        "status": cert["status"],
        "enclosure": cert["enclosure"],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", type=Path, help="save a new control")
    args = p.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=ROOT / "build", prefix="terminal-"))
    pin = (
        digest(wire(plan()))
        if args.write
        else json.loads(EXPECTED.read_bytes())["plan_sha256"]
    )
    d = demo(folder, pin)
    blob = (json.dumps(d, sort_keys=True, indent=2) + "\n").encode("ascii")
    if args.write:
        with args.write.open("xb") as out:
            out.write(blob)
    else:
        require(EXPECTED.read_bytes() == blob, "different terminal replay")
    print("Plan digest", pin)
    print("Response digest", d["response_sha256"])
    print("Draw", d["draw"], "exclusive cutoff", d["cut_exclusive"])
    print("Rejected duplicate job and unpinned response. Bundle", folder / "verified")
    print(d["scope"])


if __name__ == "__main__":
    main()
