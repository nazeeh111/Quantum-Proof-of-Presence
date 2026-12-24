#!/usr/bin/env python3
"""One paid vector endpoint and a single trusted draw after commitment.

This format has no early positive looks. A simulation uses a public fake
draw. A laboratory must supply an authenticated, nonrepeatable response.
"""

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from math import prod
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import vector_run as v
from qpv.__main__ import allocate
from qpv.core import ASSUMPTIONS, CLAIM, digest, geometry, parse, require, wire

N = 1615
M = 237
DRAW = 2048
EXTRA = [
    "one-trusted-uniform-11-bit-draw-after-final-commitment-independent-of-all-including-resources",
    "authenticated-sampler-and-immutable-observation-and-draw-receipts-no-retries",
]


def make_plan(job, kind, source, sampler, g):
    return {
        "version": "bell-terminal/1",
        "job": job,
        "source_sha256": source,
        "sampler_sha256": sampler,
        "evidence": kind,
        "horizon": N,
        "width": M,
        "geometry": g,
        "slots": 1,
        "attempt": 1,
        "allowance": 480,
        "rule": "two-port-237-clip-5-full-product-only-at-1615",
        "uniform_size": DRAW,
        "assumptions": ASSUMPTIONS + v.SCOPE + EXTRA,
        "claim": CLAIM,
    }


def validate(p):
    require(
        type(p) is dict
        and p["evidence"] in ("simulation", "timed-vector-lab")
        and re.fullmatch(r"[A-Za-z0-9._:-]{1,120}", p["job"])
        and all(
            re.fullmatch("[0-9a-f]{64}", p[k])
            for k in ("source_sha256", "sampler_sha256")
        ),
        "terminal registration",
    )
    require(
        wire(p)
        == wire(
            make_plan(
                p["job"],
                p["evidence"],
                p["source_sha256"],
                p["sampler_sha256"],
                p["geometry"],
            )
        ),
        "terminal policy mismatch",
    )
    geometry(p, N)


def step(k):
    return min(5, max(0, k - 174))


def cutoff(freq):
    """Compute floor(2048 * 2^-64 * prod(F_i) / (1+480/n)^n)."""
    require(
        len(freq) == 11
        and all(type(x) is int and x >= 0 for x in freq)
        and sum(freq) == N,
        "histogram",
    )
    numerator = DRAW * prod((2 * i * N) ** e for i, e in enumerate(freq))
    denominator = (1 << 64) * (15 * (N + 480)) ** N
    value = numerator // denominator
    require(0 <= value < DRAW, "terminal threshold")
    return value


def seal(p, stream, raw, trace):
    h = hashlib.sha256(b"terminal-commit-v1\x00" + wire(p))
    bins = [0] * 11
    length = v.HEADER.size + 3 * ((M + 7) // 8)
    for index in range(N):
        record = v.read_exact(stream, length)
        _, _, k, l, fill = v.parse_task(record, index, p["geometry"], M)
        j = step(k) + step(l)
        bins[j] += 1
        line = wire(
            {
                "index": index,
                "raw_sha256": digest(record),
                "counts": [k, l],
                "zero_filled": fill,
                "numerator_over_15": 2 * j,
            }
        )
        raw.write(record)
        trace.write(line)
        h.update(line)
    require(
        raw.tell() == N * length
        and (not stream.seekable() or stream.tell() == raw.tell()),
        "input extent",
    )
    for file in (raw, trace):
        file.flush()
        os.fsync(file.fileno())
    request = {
        "kind": "one-terminal-draw-v1",
        "plan_sha256": digest(wire(p)),
        "observation_sha256": h.hexdigest(),
        "job": p["job"],
        "sampler_sha256": p["sampler_sha256"],
        "uniform_size": DRAW,
    }
    return request, cutoff(bins)


def finish(p, request, limit, reply):
    response = parse(reply)
    draw = response["draw"]
    require(
        type(draw) is int
        and 0 <= draw < DRAW
        and response
        == {
            "request_sha256": digest(wire(request)),
            "draw": draw,
            "sampler_sha256": p["sampler_sha256"],
        },
        "draw response",
    )
    return {
        "plan": p,
        "request": request,
        "draw_response_sha256": digest(reply),
        "draw": draw,
        "cut_exclusive": limit,
        "status": "RANDOMIZED_ACCEPT" if draw < limit else "NO_ACCEPT",
        "consumed": N,
        "risk_denominator": 2**64,
        "charge": {"numerator": N + 480, "denominator": N, "power": N},
        "enclosure": geometry(p, N),
        "physical": "unverified",
        "sampler": "externally-trusted",
    }


def run(plan, device, destination, ledger, pin, acquire):
    with plan.open("rb") as src:
        spec = src.read(65537)
    require(digest(spec) == pin, "wrong external pin")
    p = parse(spec)
    validate(p)
    require(
        str(ledger) not in ("", ":memory:") and not ledger.is_symlink(),
        "persistent registry",
    )
    destination.mkdir(mode=0o700, exist_ok=False)
    allocate(ledger, p)
    with tempfile.TemporaryDirectory(
        dir=destination.parent, ignore_cleanup_errors=True
    ) as name:
        base = Path(name)
        (base / "plan.json").write_bytes(spec)
        with (
            device.open("rb", buffering=0) as inp,
            (base / "capture.raw").open("xb") as raw,
            (base / "trace.jsonl").open("xb") as tr,
        ):
            require(not inp.seekable() or inp.tell() == 0, "input offset")
            request, limit = seal(p, inp, raw, tr)
        msg = wire(request)
        (base / "request.json").write_bytes(msg)
        command = [sys.executable, "-I", ROOT / "terminal_check.py", base, "--pin", pin]
        require(
            subprocess.check_output(command + ["--seal"]) == msg,
            "independent commitment",
        )
        # No callback on an incomplete or unapproved record. The callback's
        # trusted log must enforce one enrollment per job across machines.
        reply = acquire(msg)
        require(type(reply) is bytes, "missing authenticated draw")
        cert = finish(p, request, limit, reply)
        approved = wire(cert)
        (base / "response.json").write_bytes(reply)
        (base / "certificate.json").write_bytes(approved)
        require(
            subprocess.check_output(
                command + ["--response-pin", digest(reply), "--json"]
            )
            == approved
            and (base / "certificate.json").read_bytes() == approved,
            "independent terminal check",
        )
        for f in (
            "plan.json",
            "capture.raw",
            "trace.jsonl",
            "request.json",
            "response.json",
            "certificate.json",
        ):
            (base / f).rename(destination / f)
    return cert


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument(
        "device",
        type=Path,
        help="fresh unbuffered file or binary device, separate from sampler stdin",
    )
    parser.add_argument("destination", type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    a = parser.parse_args()

    def acquire(message):
        sys.stdout.buffer.write(message)
        sys.stdout.buffer.flush()
        return sys.stdin.buffer.readline(65537)

    result = run(a.plan, a.device, a.destination, a.ledger, a.pin, acquire)
    print(
        result["status"],
        "physical conditions and trusted draw unverified",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
