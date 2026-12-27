"""One-pass verifier using the prescribed six-slot switching window."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core, lab
from qpv.__main__ import allocate
from qpv.core import UNIT, digest, require, wire
from scripts import ports
from scripts.advance import receive
from scripts.ledger import persistent_path

VERSION = "bell-finish/1"
RATES = 1_528_000_000
PROOF = ROOT / "results/finish.json"


def template(mode, job, source, tag, evidence="timed-replay"):
    require(mode in ("fixed", "adaptive"), "type")
    report = json.loads(PROOF.read_bytes())
    result = report["two_witness" if mode == "fixed" else "any_witness"]
    config = core.parse((ROOT / "math/matched-reference.plan").read_bytes())
    config.update(
        version=VERSION,
        block=1,
        extension="ordered",
        schedule="anytime",
        source=source,
        source_sha256=tag,
        job=job,
        evidence=evidence,
        candidates=[ports.win(RATES)],
        prior=[0] * 32,
        expected_slots=result["slots"],
        terminal={"type": mode, "rules": result["rules"]},
    )
    prepare(config)
    return config


def prepare(p):
    require(
        p["version"] == VERSION
        and p["arm"] == "bounded"
        and p["slots"] == p["block"] == 1
        and p["prior"] == [0] * 32
        and p["schedule"] == "anytime"
        and p["candidates"] == [ports.win(RATES)],
        "unsupported plan",
    )
    q = dict(p, version=ports.VERSION)
    final = q.pop("terminal")
    _, menu = ports.validate(q)
    ticks, charge = menu[0]
    threshold = 64 * core.log_tick(2, 1, True)
    require(
        set(final) == {"type", "rules"}
        and final["type"] in ("adaptive", "fixed")
        and type(final["rules"]) is list
        and len(final["rules"]) <= 600,
        "mode and rules",
    )
    fixed = final["type"] == "fixed"
    n = p["expected_slots"]
    require(n == (5434 if fixed else 5433), "horizon")
    options = {}
    for rule in final["rules"]:
        require(core.ints(rule, 3, 0, 262144), "rule syntax")
        d, losses, winners = rule
        require(
            1 <= d <= 6
            and (not fixed or d == 2)
            and losses <= n - d
            and 0 < winners < 8**d
            and (d, losses) not in options,
            "switch constraint",
        )
        deficit = (
            threshold
            + 480 * charge
            - ((n - d - losses) * max(ticks) + losses * min(ticks))
        )
        require(0 < deficit <= core.log_tick(8**d, winners), "unpaid setting wager")
        options[d, losses] = winners
    return ticks, charge, threshold, fixed, options


def stream(p, source):
    ticks, charge, cut, fixed, options = prepare(p)
    goal = cut + 480 * charge
    n = p["expected_slots"]
    tagged = p["evidence"].startswith("timed-")
    capture = bytearray()
    events = bytearray()

    def slot():
        raw = receive(source, lab.TAG.size if tagged else 1)
        value = lab.convert(raw, len(events), p["geometry"])[0] if tagged else raw[0]
        require(value < 64, "slot bits")
        capture.extend(raw)
        return value

    score = losses = tail = 0
    winners = rank = None
    for t in range(1, n + 1):
        item = slot()
        gain = ticks[core.INDEX[item]]
        score += gain
        losses += int(gain < 0)
        events.append(int(gain > 0))
        if score >= goal:
            break
        left = n - t
        winners = options.get((left, losses))
        if winners is not None or (fixed and left == 2):
            tail = left
            winners = winners or 0
            rank = 0
            for _ in range(tail):
                digit = slot() & 7
                rank = rank * 8 + digit
                events.append(8 + digit)
            break
    raw_hash = digest(capture)
    events_hash = digest(events)
    binding = hashlib.sha256(VERSION.encode() + b"\0")
    for record in (wire(p), bytes.fromhex(raw_hash), bytes.fromhex(events_hash)):
        binding.update(record)
    success = score >= goal or (tail > 0 and rank < winners)
    receipt = {
        "plan": p,
        "plan_sha256": digest(wire(p)),
        "prefix_sha256": raw_hash,
        "trace_sha256": events_hash,
        "binding_sha256": binding.hexdigest(),
        "consumed": len(events),
        "bell_slots": t,
        "setting_slots": tail,
        "favorable_leaves": winners,
        "setting_rank": rank,
        "status": "CROSSING" if success else "TIMEOUT",
        "risk_denominator": 1 << 64,
        "max_total_standard_robustness": 480,
        "unit": UNIT,
        "threshold_upper_ticks": cut,
        "debit_upper_ticks": 480 * charge,
        "bell_log_lower_ticks": score,
        "enclosure": core.geometry(p, t),
        "observed_enclosure": core.geometry(p, len(events)),
    }
    return receipt, bytes(capture), bytes(events)


def run(plan, raw, home, ledger, pin):
    return issue(plan, raw, home, ledger, pin, prepare, stream, "finish_check.py")


def issue(plan, raw, home, ledger, pin, validate, consume, checker, extra=()):
    """Spend before acquisition, check a private candidate, then publish once."""
    with Path(plan).open("rb") as f:
        data = f.read(65537)
    p = core.parse(data)
    require(digest(data) == pin, "plan pin")
    ledger = persistent_path(ledger)
    validate(p)
    home.mkdir(parents=True, mode=0o700)
    spec = home / "plan"
    spec.write_bytes(data)
    allocate(ledger, p)
    what = os.dup(sys.stdin.fileno()) if str(raw) == "-" else raw
    with open(what, "rb", buffering=0) as f:
        cert, record, actions = consume(p, f)
    tape = home / "prefix.bin"
    trace = home / "trace.bin"
    pending = home / "candidate"
    for path, payload in ((tape, record), (trace, actions), (pending, wire(cert))):
        with path.open("xb") as dest:
            dest.write(payload)
    subprocess.run(
        [
            sys.executable,
            "-I",
            ROOT / checker,
            spec,
            trace,
            pending,
            "--pin",
            pin,
            "--raw",
            tape,
            *extra,
        ],
        check=True,
    )
    require(pending.read_bytes() == wire(cert), "publication drift")
    os.link(pending, home / "certificate.json")
    pending.unlink()
    return cert


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("plan", type=Path)
    cli.add_argument("raw", type=Path)
    cli.add_argument("directory", type=Path)
    cli.add_argument("--ledger", type=Path, required=True)
    cli.add_argument("--pin", required=True)
    a = cli.parse_args()
    run(a.plan, a.raw, a.directory, a.ledger, a.pin)
