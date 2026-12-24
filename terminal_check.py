#!/usr/bin/env python3
"""Independent terminal checker. Needs only check.py and vector_check.py.

Neither a local receipt nor an externally supplied digest proves the
sampler was uniform, fresh, unique or independent.
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import TRUST, canonical, enclosure, ensure, single
from vector_check import ADDITIONAL, extract, sha

TASKS = 1615


def inputs(folder, pin):
    p, raw = single(folder / "plan.json")
    ensure(sha(raw) == pin, "plan hash")
    ensure(
        re.fullmatch("[0-9a-f]{64}", p["source_sha256"])
        and re.fullmatch("[0-9a-f]{64}", p["sampler_sha256"])
        and re.fullmatch("[a-zA-Z._:0-9-]{1,120}", p["job"])
        and p["evidence"] in ["timed-vector-lab", "simulation"],
        "plan labels",
    )
    fixed = {
        k: p[k]
        for k in ["source_sha256", "sampler_sha256", "job", "evidence", "geometry"]
    }
    fixed.update(
        allowance=480,
        version="bell-terminal/1",
        attempt=1,
        slots=1,
        width=237,
        uniform_size=2048,
        horizon=TASKS,
        rule="two-port-237-clip-5-full-product-only-at-1615",
        claim="reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions",
        assumptions=TRUST
        + ADDITIONAL
        + [
            "one-trusted-uniform-11-bit-draw-after-final-commitment-independent-of-all-including-resources",
            "authenticated-sampler-and-immutable-observation-and-draw-receipts-no-retries",
        ],
    )
    ensure(raw == canonical(fixed), "terminal plan")
    region = enclosure(p["geometry"], TASKS)
    bind = hashlib.sha256()
    bind.update(b"terminal-commit-v1")
    bind.update(bytes([0]))
    bind.update(raw)
    # Single-pass running numerator. Multiply 646 * (sum of two clipped levels)
    # and divide only once by (15 * 419)^n * 2^(64-11).
    joint = 1
    with (
        (folder / "capture.raw").open("rb") as inputs_,
        (folder / "trace.jsonl").open("rb") as lines,
    ):
        for i in range(TASKS):
            source = inputs_.read(149)
            _, flags, wins = extract(source, i, 237, p["geometry"])
            # A port with j errors has level 5 down to 0 as j crosses 58,...,63.
            levels = sum(sum(237 - v < j for j in (59, 60, 61, 62, 63)) for v in wins)
            joint *= 646 * levels
            line = lines.readline(2049)
            ensure(
                line
                == canonical(
                    {
                        "index": i,
                        "counts": wins,
                        "numerator_over_15": levels * 2,
                        "raw_sha256": sha(source),
                        "zero_filled": flags,
                    }
                ),
                "terminal observation",
            )
            bind.update(line)
        ensure(not inputs_.read(1) and not lines.read(1), "wrong transcript length")
    cut = joint // (6285**TASKS << 53)
    ensure(0 <= cut <= 2031, "cut exceeds pointwise maximum")
    request, data = single(folder / "request.json")
    ensure(
        data
        == canonical(
            {
                "plan_sha256": pin,
                "observation_sha256": bind.hexdigest(),
                "kind": "one-terminal-draw-v1",
                "job": p["job"],
                "sampler_sha256": p["sampler_sha256"],
                "uniform_size": 2048,
            }
        ),
        "request commitment",
    )
    return p, request, region, cut


def verify(folder, pin, response_pin, accept=False):
    plan, req, volume, d = inputs(folder, pin)
    response, blob = single(folder / "response.json")
    ensure(sha(blob) == response_pin, "different external draw record")
    t = response["draw"]
    ensure(
        type(t) is int
        and 0 <= t < 2**11
        and blob
        == canonical(
            {
                "draw": t,
                "request_sha256": sha(canonical(req)),
                "sampler_sha256": req["sampler_sha256"],
            }
        ),
        "unbound sampler response",
    )
    expect = {
        "plan": plan,
        "risk_denominator": 1 << 64,
        "consumed": 1615,
        "cut_exclusive": d,
        "request": req,
        "draw_response_sha256": response_pin,
        "enclosure": volume,
        "charge": {"numerator": 2095, "denominator": 1615, "power": 1615},
        "draw": t,
        "sampler": "externally-trusted",
        "physical": "unverified",
        "status": "NO_ACCEPT" if t >= d else "RANDOMIZED_ACCEPT",
    }
    _, actual = single(folder / "certificate.json")
    ensure(canonical(expect) == actual, "terminal certificate mismatch")
    ensure(not accept or t < d, "did not accept")
    return expect


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--pin", required=True)
    p.add_argument(
        "--seal", action="store_true", help="only verify the inputs before sampling"
    )
    p.add_argument("--response-pin", help="digest from the separate sampler log")
    p.add_argument("--json", action="store_true")
    p.add_argument("--require-accept", action="store_true")
    a = p.parse_args()
    if a.seal:
        if a.response_pin or a.require_accept or a.json:
            p.error("seal is an observation check only")
        sys.stdout.buffer.write(canonical(inputs(a.folder, a.pin)[1]))
    else:
        if not a.response_pin:
            p.error("supply --response-pin from the external log")
        cert = verify(a.folder, a.pin, a.response_pin, a.require_accept)
        if a.json:
            sys.stdout.buffer.write(canonical(cert))
        else:
            print(
                "Verified terminal arithmetic", cert["plan"]["evidence"], cert["status"]
            )
            print(
                "External registration, draw and physical assumptions remain unverified."
            )


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, IndexError, TypeError, OverflowError) as ex:
        sys.exit("Refused. " + str(ex))
