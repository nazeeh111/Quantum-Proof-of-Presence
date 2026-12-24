"""Rebuild the six signed-source study decisions from the release or local inputs.

No access to study work directories. No measurement or laboratory attempt.
"""

import argparse
import gzip
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, parse, require, verify, wire
from scripts import (
    beacon_clock as beacon,
)
from scripts import (
    paired_clock as clock,
)
from scripts import (
    service_study as study,
)

LOOKS = {
    "range_adapt": 23,
    "range_fixed": 23,
    "constant_ns_tuned": 26,
    "paper_stop": 31,
    "paper_endpoint": 240,
    "timeout": 240,
}
OLD = {
    "endpoint": "paper_endpoint",
    "cold": "paper_endpoint",
    "stopped": "range_adapt",
    "timeout": "timeout",
}
SIGNED = {
    "streamed": "range_adapt",
    "staged": "range_adapt",
    "stopped": "paper_stop",
    "endpoint": "paper_endpoint",
}


REPLAY = "4078ef2b1413848f3e3ac83e8bebf029449f833e93e06979111284753179d0d2"
PACKED = "945d9074a0354a85ce2af4e435d5291cd0c2e5c95b074cba82a04f75b92ed0c4"
BEACON = "7ef86b04ffb2f29ecc8f3491220429cc8cd7c2d45c8788cc5d7a3ff7014d93ff"
SIGNED_PINS = "eed46059a15249b66613715adbd4ca0ab8c93c8b18fccb891d0b2bff9759a9c8"


def derive(source):
    """Derive only plans and commitments. The 75M source observations stay local."""
    prior, tape, _ = study.signed(source)
    require(
        digest(prior) == study.HISTORY and clock.tape_hash(tape) == study.TAPE,
        "raw sources",
    )
    plans, fallback = clock.fit_plans(prior, beacon.JOB, beacon.SOURCE, 240)
    require(fallback is False, "unplanned fallback")
    plans["timeout"] = study.policy(prior, "timeout")
    zero = [row.translate(bytes(k & 7 for k in range(256))) for row in tape]
    sources = {"recorded": tape, "zero": zero}
    evidence = {
        "plans": {a: plans[a] for a in LOOKS},
        "packets": {k: [digest(block) for block in v] for k, v in sources.items()},
        "prefix": {
            a: clock.tape_hash(sources["zero" if a == "timeout" else "recorded"][:n])
            for a, n in LOOKS.items()
        },
    }
    return evidence, sources


def read_released(path, pin, limit):
    """Hash the bytes actually parsed, before JSON parsing or inflation."""
    with path.open("rb") as f:
        raw = f.read(limit + 1)
    require(len(raw) <= limit and digest(raw) == pin, "release digest " + path.name)
    return raw


def recorded():
    raw = read_released(ROOT / "data/recorded-prefixes.json", REPLAY, 65536)
    return parse(raw)


def released_service(path=ROOT / "results/packed-study.json.gz"):
    raw = read_released(path, PACKED, 100_000)
    payload = gzip.decompress(raw)
    obj = json.loads(payload)
    require(wire(obj) == payload, "noncanonical service archive")
    return obj


def counts():
    """Use the complete seconds in the order fixed for this transfer."""
    data = beacon.original("data/curby-bins.json")
    require([v["round"] for v in data] == list(range(28293, 28298)), "round sequence")
    for f in data:
        require(len(f["seconds"]) == 60, "second count")
        for row in f["seconds"]:
            require(
                len(row) == 32
                and all(type(n) is int and n >= 0 for n in row)
                and sum(row) == 250000,
                "packet counts",
            )
    prior = wire([sum(row) for row in zip(*data[0]["seconds"], strict=True)])
    require(digest(prior) == study.HISTORY, "history")
    table = [x for f in data[1:] for x in f["seconds"]]
    blank = [[sum(x[j::4]) for j in range(4)] + [0] * 28 for x in table]
    return {"recorded": table, "zero": blank}


def make(plan, pairs):
    out = io.BytesIO()
    cert = verify(plan, iter(pairs), out)
    return out.getvalue(), cert


def independent(d, cert, trace, raw, node):
    d.mkdir()
    files = [d / "plan", d / "trace.jsonl", d / "certificate.json"]
    pin = cert["plan_sha256"]
    for p, b in zip(files, [wire(cert["plan"]), trace, wire(cert)], strict=True):
        with p.open("xb") as f:
            f.write(b)
    require(wire(check.check(*files, raw, pin)) == wire(cert), "independent Python")
    if node:
        cmd = ["node", ROOT / "inspector/verify.cjs", *files, "--pin", pin, "--json"]
        if raw:
            cmd += ["--raw", raw]
        reply = parse(subprocess.check_output(cmd))
        require(
            wire(reply)
            == wire(
                {"arithmetic": "checked", "certificate": cert, "physical": "unverified"}
            ),
            "independent JavaScript",
        )


def arithmetic(c):
    return {
        k: v for k, v in c.items() if k not in ("plan", "plan_sha256", "chain_sha256")
    }


def rebuild(info, d, raw=None, node=False):
    # Match the full published packed commitments even in count-only mode.
    # In that mode a distinct binned certificate undergoes independent checking.
    require(
        set(info["plans"]) == set(info["prefix"]) == set(LOOKS), "decision inventory"
    )
    table = counts()
    receipts = {}
    for name, n in LOOKS.items():
        plan = info["plans"][name]
        source = "zero" if name == "timeout" else "recorded"
        rows = table[source]
        pins = info["packets"][source]
        require(
            len(pins) == 240
            and plan["source_sha256"] == study.HISTORY
            and plan["expected_slots"] == 60000000
            and plan["evidence"] == "packed-replay",
            "study workload",
        )
        trace, c = make(plan, zip(rows, pins, strict=True))
        require(
            c["status"] == ("TIMEOUT" if name == "timeout" else "CROSSING")
            and c["frames"] == n
            and c["consumed"] == 250000 * n
            and c["max_total_standard_robustness"] == 480
            and c["risk_denominator"] == 2**64
            and c["unit"] == 10**15,
            "stop or risk differs",
        )
        r = {k: c[k] for k in ("status", "frames", "plan_sha256", "chain_sha256")}
        r.update(
            raw_sha256=info["prefix"][name],
            trace_sha256=digest(trace),
            certificate_sha256=digest(wire(c)),
        )
        short = {**plan, "evidence": "binned-replay"}
        btrace, bin_cert = make(short, ((row, None) for row in rows))
        require(
            wire(arithmetic(c)) == wire(arithmetic(bin_cert)),
            "relabeling changed the decision",
        )
        require(
            btrace
            == b"".join(
                wire({**parse(t), "packed_sha256": None})
                for t in trace.splitlines(True)
            ),
            "projected trace",
        )
        independent(d / "bins" / name, bin_cert, btrace, None, node)
        if raw is not None:
            independent(d / "packed" / name, c, trace, raw[source], node)
        receipts[name] = (r, bin_cert)
    return receipts


def check_identities(stored, decisions):
    """Compare every surviving receipt against a separately reconstructed decision."""
    expected = {}
    for name, method in OLD.items():
        expected[name] = {
            k: v for k, v in decisions[method][0].items() if k != "chain_sha256"
        }
    require(
        wire(stored["profile"]["expected"]) == wire(expected), "wrong recorded workload"
    )
    for kind, rows in stored["data"].items():
        for row in rows:
            for rec in row["services"].values():
                require(
                    wire({k: rec[k] for k in expected[kind]}) == wire(expected[kind]),
                    "different delivery",
                )

    target = read_released(ROOT / "data/ingest-targets.json", SIGNED_PINS, 65536)
    require(
        target == wire({k: decisions[arm][0] for k, arm in SIGNED.items()}),
        "signed target",
    )
    a = read_released(ROOT / "results/beacon-clock.json.gz", BEACON, 30000)
    modes = json.loads(gzip.decompress(a))
    require([x["mode"] for x in modes] == ["seconds", "releases"], "paced workloads")
    for mode in modes:
        require(
            set(mode["arms"]) == set(clock.ARMS)
            and mode["history_sha256"] == study.HISTORY
            and mode["tape_sha256"] == study.TAPE,
            "paced identity",
        )
        for name, r in mode["arms"].items():
            expected = {
                k: v for k, v in decisions[name][0].items() if k != "raw_sha256"
            }
            require(
                wire({k: r[k] for k in expected}) == wire(expected), "paced receipt"
            )


def audit(d, source=None, node=False):
    stored = released_service()
    report = study.inspect(stored)
    info = recorded()
    d.mkdir(parents=True)
    (d / "bins").mkdir()
    raw = None
    if source:
        derived, tapes = derive(source)
        require(wire(derived) == wire(info), "signed inputs or fit differ")
        raw = {}
        (d / "packed").mkdir()
        for k, v in tapes.items():
            raw[k] = d / "packed" / (k + ".slots")
            with raw[k].open("xb") as f:
                for row in v:
                    f.write(row)
        del tapes, v
    receipts = rebuild(info, d, raw, node)
    check_identities(stored, receipts)
    return receipts, report


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--export", type=Path, help="new directory for the checked certificates"
    )
    p.add_argument(
        "--node", action="store_true", help="also run the independent JS reader"
    )
    p.add_argument(
        "--source",
        type=Path,
        help="authenticate the original signed files and recheck the raw positions",
    )
    a = p.parse_args()
    if a.export:
        d = a.export
    else:
        base = ROOT / "build"
        base.mkdir(exist_ok=True)
        d = Path(tempfile.mkdtemp(dir=base, prefix="recorded-")) / "checked"
    receipts, report = audit(d, a.source, a.node)
    if a.source:
        print(
            "Checked original signatures, calibration, conversion, raw slots and counts."
        )
    else:
        print(
            "Checked released counts and packed commitments. Raw acquisition bytes were not supplied."
        )
    for name, (r, c) in receipts.items():
        score = c["log_lower_ticks"] - c["debit_upper_ticks"]
        bits = 1000 * score // (693147180559946 if score >= 0 else 693147180559945)
        print(name, c["status"], c["consumed"], "slots, lower net millibits", bits)
        print("Binned pin", c["plan_sha256"])
        if a.source:
            print("Packed pin", r["plan_sha256"])
    print(
        "Stored endpoint timing audit",
        report["n"],
        "enrolled pairs, qualified",
        report["qualifies"],
    )
    print("Two-party recording with one copied return. No physical proof of position.")
    print("Rechecked files", d)


if __name__ == "__main__":
    main()
