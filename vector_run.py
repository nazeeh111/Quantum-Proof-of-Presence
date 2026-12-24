#!/usr/bin/env python3
"""Verifier for simultaneous vector challenges. Read one raw task at a time.

This protocol requires new acquisition for a physical use. The IBM and
Rigetti replays cannot be used as timed-vector laboratory observations.
"""

import argparse
import hashlib
import os
import re
import sqlite3
import struct
import subprocess
import sys
import tempfile
from fractions import Fraction as F
from functools import lru_cache
from math import ceil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from qpv.__main__ import allocate
from qpv.core import ASSUMPTIONS, CLAIM, digest, geometry, parse, require, wire
from scripts.task_clip import value
from scripts.task_factors import BIT, SCALE, tick
from scripts.task_power import BASE, LAMBDA, STAKE, debit, dual_ticks
from scripts.vector_width import RECOVERY, SCHEDULE

HEADER = struct.Struct("<QBBB6q")
SCOPE = [
    "one-fresh-challenge-and-a-common-causal-cut-per-whole-vector",
    "keep-every-coordinate-and-task-isolated-through-the-last-bit",
    "each-port-uses-its-own-predeclared-zero-fill-and-last-bit-gate",
    "no-per-coordinate-or-prefix-reduction-of-resource-allowance",
    "task-average-uses-identical-scores-and-equal-weights-before-log",
]
HORIZON = 4000
VERSION = "bell-vector/1"
TIMEOUT = "TIMEOUT"
YES = "CROSSING"
SUBJECT = "simulation"
DUAL = ("setting", "recovery", "compact")
METHODS = ("threshold", "frequency", "clip", "wide", *DUAL)


def rule(method, b, charge):
    """Expand the entire finite score specification. No fitted inputs."""
    require(
        type(b) is int and b in (0, 480) and method in METHODS,
        "unsupported method or allowance",
    )
    require(
        (method in DUAL and charge == "dual" and b == 480)
        or (method not in DUAL and charge in ("max", "product")),
        "unsupported debit",
    )
    m = 512 if method in ("wide", "setting") else 100
    if method == "compact":
        m = 259
    if method == "recovery":
        m = 231
    d = F(1, 4)
    width = 0
    if method == "clip":
        width, d = (2, F(255, 1000)) if b and charge == "max" else (3, F(333, 1000))
    if method == "wide":
        d = F(31, 120) if b and charge == "max" else F(333, 1000)
    if method in DUAL:
        d = BASE / 3
    t = {"name": method, "width": m, "d": str(d), "transition": width, "charge": charge}
    if method == "setting":
        t.update(
            price=str(LAMBDA),
            blend_milli=list(STAKE),
            rules=["X=0"] * 5 + ["X=Y=0"] * 2,
        )
    if method == "recovery":
        t.update(
            price=str(LAMBDA),
            blend_milli=list(RECOVERY),
            rules=["X=0", "X=Y=0", "X=Y=0"],
            trigger="next-task-after-first-port-below-174",
            clipping="(4k-693)/3-in-[-3,1]",
        )
    if method == "compact":
        t.update(
            price=str(LAMBDA),
            blend_ppm=list(SCHEDULE),
            rules=["X=U=V=0"] * len(SCHEDULE),
        )
    return t


def make_plan(
    job, kind, source_pin, g, method="setting", b=480, charge="dual", slots=1, attempt=1
):
    return {
        "version": VERSION,
        "job": job,
        "evidence": kind,
        "source_sha256": source_pin,
        "assumptions": ASSUMPTIONS + SCOPE,
        "claim": CLAIM,
        "geometry": g,
        "allowance": b,
        "rule": rule(method, b, charge),
        "horizon": HORIZON,
        "slots": slots,
        "attempt": attempt,
    }


def validate(p):
    require(type(p) is dict, "plan")
    for k in ("allowance", "horizon", "attempt", "slots"):
        require(type(p[k]) is int, "integer plan fields")
    require(
        p["slots"] in (1, 2, 4, 8, 16, 32, 64) and 1 <= p["attempt"] <= p["slots"],
        "bad risk allocation",
    )
    require(
        p["evidence"] in ("simulation", "timed-vector-lab")
        and re.fullmatch("[a-zA-Z0-9._:-]{1,120}", p["job"])
        and re.fullmatch("[0-9a-f]{64}", p["source_sha256"]),
        "evidence or name",
    )
    q = make_plan(
        p["job"],
        p["evidence"],
        p["source_sha256"],
        p["geometry"],
        p["rule"]["name"],
        p["allowance"],
        p["rule"]["charge"],
        p["slots"],
        p["attempt"],
    )
    require(wire(q) == wire(p), "plan semantics")
    geometry(p, HORIZON)


def choose(policy, t, positive_seen, first_low=None):
    """A predeclared function of the *next* setting, before requesting bytes."""
    if positive_seen:
        return 0, "none"
    if policy == "setting" and t <= 7:
        return STAKE[t - 1], ("X=0" if t <= 5 else "X=Y=0")
    if policy == "compact" and t <= len(SCHEDULE):
        return SCHEDULE[t - 1], "X=U=V=0"
    if policy == "recovery" and first_low is not None and 1 <= t - first_low <= 3:
        j = t - first_low - 1
        return RECOVERY[j], "X=0" if j == 0 else "X=Y=0"
    return 0, "none"


def parse_task(raw, index, g, m):
    i, x, u, v, left, right, low, high, arrival1, arrival2 = HEADER.unpack_from(raw)
    a, b, p, q, start, end = g["gates_ps"]
    require(i == index and max(x, u, v) <= 1, "sequence or challenge")
    require(
        a <= left <= p
        and b <= right <= q
        and start <= low <= high <= end
        and min(arrival1, arrival2) >= -1,
        "time tags",
    )
    n = (m + 7) // 8
    require(len(raw) == HEADER.size + 3 * n, "packet length")

    def decode(i):
        pos = HEADER.size + n * i
        return int.from_bytes(raw[pos : pos + n], "little")

    root, z, w = (decode(i) for i in range(3))
    require(max(root, z, w) < 1 << m, "nonzero padding")
    early = 0 <= arrival1 <= p
    late = 0 <= arrival2 <= q
    y = u ^ v
    target = root ^ (((1 << m) - 1) if x and y else 0)
    k = m - (target ^ (z if early else 0)).bit_count()
    l = m - (target ^ (w if late else 0)).bit_count()
    return x, y, k, l, [not early, not late]


@lru_cache(2048)
def base_factor(method, m, d, h, k):
    if method == "recovery":
        return 1 + d * max(-3, min(1, F(4 * k - 3 * m, 3)))
    if method == "clip":
        return value(k, h, d)
    rate = F(k, m) if method == "frequency" else F(int(4 * k > 3 * m))
    return 1 + d * (4 * rate - 3)


@lru_cache(128)
def extra(c):
    return dual_ticks(c)


def read_exact(buf, n):
    frame = bytearray()
    while len(frame) < n:
        part = buf.read(n - len(frame))
        require(
            type(part) is bytes and 0 < len(part) <= n - len(frame),
            "truncated vector input",
        )
        frame.extend(part)
    return bytes(frame)


def stream(p, src, spool, trace):
    validate(p)
    v = p["rule"]
    name = v["name"]
    b = p["allowance"]
    policy = v["charge"]
    m = v["width"]
    coeff = 2 if name == "frequency" else 3
    d = F(v["d"])
    cost = ceil(b * LAMBDA * SCALE) if policy == "dual" else 0
    risk = (63 + p["slots"].bit_length()) * BIT
    chain = hashlib.sha256(b"vector-trace-v1\x00" + wire(p))
    size = HEADER.size + 3 * ((m + 7) // 8)
    positive_seen = False
    first_low = None
    gross = 0
    biggest = F(0)
    for t in range(1, HORIZON + 1):
        stake, test = choose(name, t, positive_seen, first_low)
        s = F(stake, 10**6 if name == "compact" else 1000)
        c = coeff * d * (1 - s)
        biggest = max(biggest, c)
        if policy == "dual":
            cost += extra(c)
        else:
            cost = debit(t, b, c, "max" if policy == "max" else "exact")
        raw = read_exact(src, size)
        x, y, k, l, zeros = parse_task(raw, t - 1, p["geometry"], m)
        if name == "recovery" and first_low is None and min(k, l) < 174:
            first_low = t
        w = (
            8
            if test == "X=U=V=0" and raw[8:11] == bytes(3)
            else 2
            if test == "X=0" and not x
            else 4
            if test == "X=Y=0" and x == y == 0
            else 0
        )
        positive_seen = positive_seen or bool(w)
        factor = (1 - s) * sum(
            base_factor(name, m, d, v["transition"], i) for i in (k, l)
        ) / 2 + s * w
        gross += tick(factor)
        row = wire(
            {
                "task": t - 1,
                "preselected": [stake, test],
                "counts": [k, l],
                "settings_score": w,
                "zero_filled": zeros,
                "gross_ticks": gross,
                "debit_ticks": cost,
                "raw_sha256": digest(raw),
            }
        )
        spool.write(raw)
        trace.write(row)
        chain.update(row)
        if gross >= risk + cost:
            break
    return {
        "plan": p,
        "plan_sha256": digest(wire(p)),
        "chain_sha256": chain.hexdigest(),
        "status": YES if gross >= risk + cost else TIMEOUT,
        "consumed": t,
        "bytes_per_task": size,
        "gross_ticks": gross,
        "maximum_coefficient": str(biggest),
        "debit_ticks": cost,
        "risk_ticks": risk,
        "unit": SCALE,
        "risk_denominator": 2**64 * p["slots"],
        "enclosure": geometry(p, t),
        "physical": "unverified",
    }


def run(plan, device, destination, ledger, pin):
    raw = plan.read_bytes()
    require(digest(raw) == pin and len(raw) <= 65536, "registration mismatch")
    p = parse(raw)
    validate(p)
    require(
        str(ledger) not in ("", ":memory:") and not ledger.is_symlink(),
        "persistent registry",
    )
    destination.mkdir(mode=0o700, exist_ok=False)
    allocate(ledger, p)
    with tempfile.TemporaryDirectory(
        dir=destination.parent, ignore_cleanup_errors=True
    ) as tmp:
        out = Path(tmp)
        (out / "plan.json").write_bytes(raw)
        with (
            (
                os.fdopen(sys.stdin.fileno(), "rb", buffering=0, closefd=False)
                if str(device) == "-"
                else device.open("rb", buffering=0)
            ) as src,
            (out / "capture.raw").open("xb") as spool,
            (out / "trace.jsonl").open("xb") as lines,
        ):
            require(not src.seekable() or src.tell() == 0, "input offset")
            cert = stream(p, src, spool, lines)
            n = cert["consumed"] * cert["bytes_per_task"]
            require(
                spool.tell() == n and (not src.seekable() or src.tell() == n),
                "input read count",
            )
        approved = wire(cert)
        (out / "certificate.json").write_bytes(approved)
        reply = subprocess.check_output(
            [
                sys.executable,
                "-I",
                ROOT / "vector_check.py",
                out,
                "--pin",
                pin,
                "--json",
            ]
        )
        require(
            reply == approved and (out / "certificate.json").read_bytes() == approved,
            "independent vector verification",
        )
        for file in ("plan.json", "capture.raw", "trace.jsonl", "certificate.json"):
            (out / file).rename(destination / file)
    return cert


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("device", type=Path, help="binary stream or - for stdin")
    p.add_argument("destination", type=Path)
    p.add_argument("--ledger", required=True, type=Path)
    p.add_argument("--pin", required=True)
    a = p.parse_args()
    c = run(a.plan, a.device, a.destination, a.ledger, a.pin)
    sys.stdout.buffer.write(wire(c))


if __name__ == "__main__":
    try:
        main()
    except (
        KeyError,
        ValueError,
        TypeError,
        OverflowError,
        RecursionError,
        sqlite3.Error,
        subprocess.SubprocessError,
        OSError,
    ) as exc:
        sys.exit("No approval. Continue to account for any spent attempt. " + str(exc))
