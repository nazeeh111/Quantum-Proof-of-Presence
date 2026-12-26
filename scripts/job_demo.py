"""Run a synthetic abandoned attempt, a timeout and a checked stopping decision.

Manufactured input exercises record formats only. Never deploy this template.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require, wire
from qpv.design import GATES, plan
from qpv.lab import TAG

STARTS = [i * 300 * 10**12 for i in range(4)]


def example():
    g = {**GATES, "window_ps": [0, 1200 * 10**12], "epoch": "synthetic-week"}
    return plan(
        slots=4,
        block=2000,
        expected_slots=4000,
        geometry=g,
        evidence="timed-lab",
        schedule="anytime",
        source="synthetic-control-only",
        job="simulated-job-0001",
    )


def tape(success):
    def tag(j):
        # Deliberate wiring test vectors, neither fresh settings nor a Bell source.
        bits = (
            (1, 1, 1, 1, 1, 1) if success else (j % 2, j // 2 % 2, j // 4 % 2, 0, 0, 0)
        )
        return TAG.pack(j, *bits, 1291000, 1429100, 1738800, 1874500, 2341800, 2209500)

    return b"".join(tag(i) for i in range(4000))


def invoke(script, *args, source=None, code=0):
    run = subprocess.run(
        [sys.executable, "-I", str(ROOT / script), *map(str, args)],
        input=source,
        capture_output=True,
        check=False,
    )
    if run.returncode != code:
        raise ValueError(run.stderr.decode() or "unexpected exit")
    return json.loads(run.stdout)


def variant_plan(variant):
    p = example()
    required = 2000
    if variant == "ordered":
        from scripts import ports

        p.update(
            version=ports.VERSION,
            extension=ports.EXTENSION,
            candidates=[ports.win(1_550_000_000)],
            job="synthetic-ordered",
        )
    elif variant == "advance":
        from scripts import advance

        ref = json.loads((ROOT / "math/matched-reference.plan").read_bytes())
        p.update(
            version=advance.VERSION,
            extension="constant",
            candidates=ref["candidates"],
            job="synthetic-advance",
        )
        required = 1386
    else:
        require(variant == "original", "unsupported protocol")
    return p, required


def demonstrate(observer=None, variant="original"):
    (ROOT / "build").mkdir(exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="synthetic-job-", dir=ROOT / "build"))
    first, reg, events, raw = [
        base / k for k in ("first.plan", "registration.json", "events", "originals")
    ]
    controller = "station.py" if variant == "original" else "stream_station.py"
    audit = "check_job.py" if variant == "original" else "check_stream_job.py"
    p, required = variant_plan(variant)
    first.write_bytes(wire(p))
    raw.mkdir()
    pin = invoke(
        controller,
        "register",
        first,
        reg,
        "--starts-ps",
        *STARTS,
        "--duration-ms",
        300000,
    )["registration_sha256"]
    head = pin
    if observer is not None:
        observer("register", 0, pin)
    print("Synthetic control only. No physical evidence.", flush=True)
    for i, status in enumerate(("ABORT", "TIMEOUT", "CROSSING"), 1):
        args = [reg, events, "--pin", pin, "--attempt", i]
        stamp = invoke(controller, "reserve", *args, "--head", head)["reserved_sha256"]
        if observer is not None:
            observer("reserve", i, stamp)
        if i == 1:
            result = invoke(
                controller, "abandon", *args, "--reservation", stamp, code=2
            )
        else:
            data = tape(i == 3)
            (raw / f"attempt-{i:02}.raw").write_bytes(data)
            result = invoke(
                controller, "collect", *args, "--reservation", stamp, source=data
            )
        require(result["status"] == status, "job control failed")
        head = result["head_sha256"]
        if observer is not None:
            observer("close", i, head)
        print("Attempt", i, status, flush=True)
    receipt = invoke(
        audit,
        reg,
        events,
        "--pin",
        pin,
        "--head",
        head,
        "--raw",
        raw,
        "--require-crossing",
    )
    require(
        receipt["spent"] == 3
        and receipt["attempt_risk_denominator"] == 1 << 66
        and receipt["attempts"][-1]["consumed"] == required,
        "allocation differs",
    )
    (base / "checked.json").write_bytes(wire(receipt))
    print("Checked three spent attempts against separate synthetic originals.")
    print("Example pin", pin)
    print("Example head", head)
    print("Artifacts", base)
    return base


def main():
    demonstrate()


if __name__ == "__main__":
    main()
