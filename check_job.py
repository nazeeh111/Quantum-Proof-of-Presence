#!/usr/bin/env python3
"""Read-only check of an externally pinned Bell job history.

The extended formats also use independent checkers. No issuer code is imported.
The transcript is meaningful only with authentic external pins, a complete
nonrollback register and justified physical assumptions.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check

require = check.ensure
canonical = check.canonical
VERSION = "bell-job/1"
CLAIM = "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions"


def sha(body):
    return hashlib.sha256(body).hexdigest()


def load(path):
    require(
        path.is_file() and not path.is_symlink(), "missing or linked file " + path.name
    )
    with path.open("rb") as f:
        data = f.read(65537)
    require(0 < len(data) <= 65536, "record too long or empty")
    return check.decode(data), sha(data)


def plans(job):
    """Check the common attempt template and the common space and time statement."""
    require(
        type(job) is dict
        and set(job) == {"version", "template", "starts_ps", "duration_ms"}
        and job["version"] == VERSION,
        "job schema",
    )
    p = job["template"]
    require(
        type(p) is dict
        and set(p)
        == {
            "version",
            "job",
            "source",
            "source_sha256",
            "evidence",
            "arm",
            "schedule",
            "extension",
            "candidates",
            "prior",
            "block",
            "expected_slots",
            "attempt",
            "slots",
            "geometry",
            "assumptions",
            "claim",
        },
        "template fields",
    )
    require(
        p["version"] in ("bell-xor/2", "bell-advance/1", "bell-ports/1")
        and p["claim"] == CLAIM
        and p["assumptions"] == check.TRUST,
        "physical assumptions",
    )
    require(
        p["evidence"] in ("timed-lab", "laboratory")
        and p["arm"] in ("basic", "bounded"),
        "need raw station input",
    )
    for k in ("source", "job"):
        require(type(p[k]) is str and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", p[k]), k)
    require(
        type(p["source_sha256"]) is str
        and re.fullmatch("[0-9a-f]{64}", p["source_sha256"]),
        "source digest",
    )
    require(
        p["schedule"] in ("endpoint", "adaptive", "anytime")
        and p["extension"]
        in (
            ("ordered",)
            if p["version"] == "bell-ports/1"
            else ("range", "constant", "floor", "constant_ns")
        ),
        "policy",
    )
    require(
        type(p["candidates"]) is list
        and 1 <= len(p["candidates"]) <= (12 if p["schedule"] == "adaptive" else 1),
        "candidate menu",
    )
    check.vector(p["prior"], 32, 0, 10**11)
    check.vector([job["duration_ms"]], 1, 1, 10**12)
    slots, first = check.vector([p["slots"], p["attempt"]], 2, 1, 64)
    require(first == 1 and slots.bit_count() == 1, "bad initial attempt")
    n = 60_000_000 if p["arm"] == "bounded" else 30_000_000
    check.vector([p["expected_slots"]], 1, 1, n)
    check.vector([p["block"]], 1, 1, 15_000_000)
    starts = check.vector(job["starts_ps"], slots, 1 - 10**30, 10**30 - 1)
    if p["version"] == "bell-ports/1":
        import port_check

        port_check.policy(p)
    elif p["version"] == "bell-advance/1":
        import advance_check

        advance_check.parse(p)
    else:
        for table in p["candidates"]:
            check.factors(table, p["extension"])
    check.enclosure(p["geometry"], n)
    require(starts[0] == p["geometry"]["t0_ps"], "different initial epoch")
    result = []
    previous = None
    for index, t0 in enumerate(starts, 1):
        g = {**p["geometry"], "t0_ps": t0}
        check.enclosure(g, n)
        # A valid return tag can be zero. Even before the first send, a
        # registered slot may already have a gated outcome. Protect the
        # entire possible acquisition interval from the sync through closure.
        last_gate = max(g["gates_ps"])
        if p["evidence"] == "timed-lab":
            require(
                max(g["gates_ps"][i] for i in (0, 1, 4)) <= 2**31 - 1,
                "unrepresentable time-tag minimum",
            )
        require(
            g["period_ps"] * (10**9 - g["drift_ppb"]) > last_gate * 10**9,
            "overlapping sync-to-gate intervals",
        )
        elapsed = (p["expected_slots"] - 1) * g["period_ps"]
        slack = g["offset_ps"] + (elapsed * g["drift_ppb"] + 999_999_999) // 10**9
        earliest = t0 - g["offset_ps"]
        require(
            previous is None or earliest > previous, "overlapping attempt envelopes"
        )
        previous = t0 + elapsed + slack + last_gate
        result.append({**p, "attempt": index, "geometry": g})
    return result


def registration(path, pin):
    job, actual = load(path)
    require(pin == actual, "registration pin differs")
    return job, plans(job)


def start_row(index, pin, head, p):
    return {
        "version": "bell-start/1",
        "attempt": index,
        "job_sha256": pin,
        "previous_sha256": head,
        "plan_sha256": sha(canonical(p)),
    }


def directory(root, index):
    return root / f"attempt-{index:02}"


def sequence(root, count):
    require(root.is_dir() and not root.is_symlink(), "register directory")
    entries = list(root.iterdir())
    require(
        len(entries) <= count
        and set(entries) == {directory(root, i + 1) for i in range(len(entries))},
        "missing or unexpected attempt",
    )
    require(
        all(q.is_dir() and not q.is_symlink() for q in entries), "attempt directory"
    )
    return len(entries)


def opening(root, index, pin, head, p):
    path = directory(root, index)
    given, actual = load(path / "plan.json")
    require(canonical(given) == canonical(p), "different attempt plan")
    row, stamp = load(path / "reserved.json")
    expected = start_row(index, pin, head, p)
    require(
        canonical(row) == canonical(expected) and actual == expected["plan_sha256"],
        "reservation chain",
    )
    return stamp


def reason(cert):
    """The two exact-prefix formats reject EOF rather than score a short packet."""
    if cert["plan"]["version"] == "bell-xor/2":
        return cert["reason"]
    require(
        cert["plan"]["version"] in ("bell-ports/1", "bell-advance/1")
        and cert["status"] in ("CROSSING", "TIMEOUT"),
        "unknown certificate",
    )
    return "threshold" if cert["status"] == "CROSSING" else "scheduled-end"


def verify_prefix(p, plan, trace, certificate, source, arrays, local):
    pin = sha(canonical(p))
    if p["version"] == "bell-xor/2":
        return check.check(plan, trace, certificate, source, pin=pin, arrays=arrays)
    require(not arrays, "arrays mode unsupported on this format")
    if p["version"] == "bell-ports/1":
        import port_check

        return port_check.verify(plan, trace, certificate, source, pin, exact=local)
    import advance_check

    return advance_check.verify(plan, trace, certificate, source, pin, exact=local)


def closure(path, stamp, limit):
    row, head = load(path / "closed.json")
    require(
        type(row) is dict
        and set(row)
        == {
            "version",
            "reserved_sha256",
            "certificate_sha256",
            "status",
            "reason",
            "elapsed_ns",
        }
        and row["version"] == "bell-close/1"
        and row["reserved_sha256"] == stamp,
        "closure binding",
    )
    elapsed = row["elapsed_ns"]
    if row["status"] == "ABORT" and row["reason"] == "abandoned":
        require(elapsed is None and row["certificate_sha256"] is None, "manual loss")
    else:
        require(type(elapsed) is int and elapsed >= 0, "elapsed clock")
        marker, _ = load(path / "started.json")
        require(marker == {"reserved_sha256": stamp}, "start binding")
        if row["status"] == "ABORT":
            require(
                row["certificate_sha256"] is None
                and row["reason"] in ("invalid", "deadline"),
                "aborted event",
            )
        else:
            require(
                row["status"] in ("CROSSING", "TIMEOUT") and elapsed < limit,
                "status or software deadline",
            )
            cert, actual = load(path / "stream" / "certificate.json")
            require(
                actual == row["certificate_sha256"]
                and row["reason"] == reason(cert)
                and row["status"] == cert["status"],
                "outcome differs",
            )
    return row, head


def examine(job, series, pin, root, count, raw=None, *, replay=False, arrays=False):
    """Reconstruct each receipt. The controller only uses the structural pass."""
    previous = pin
    outcomes = []
    hit = False
    for index in range(1, count + 1):
        require(not hit, "attempt after crossing")
        p = series[index - 1]
        stamp = opening(root, index, pin, previous, p)
        path = directory(root, index)
        row, previous = closure(path, stamp, job["duration_ms"] * 10**6)
        status = row["status"]
        hit = status == "CROSSING"
        detail = {
            "attempt": index,
            "status": status,
            "reason": row["reason"],
            "elapsed_ns": row["elapsed_ns"],
            "closed_sha256": previous,
        }
        if replay and status != "ABORT":
            folder = path / "stream"
            require(folder.is_dir() and not folder.is_symlink(), "attempt stream")
            trace = folder / (
                "choices.bin" if p["version"] == "bell-ports/1" else "trace.jsonl"
            )
            require(
                trace.is_file() and not trace.is_symlink(), "missing or linked trace"
            )
            source = (
                folder / "captured.raw"
                if raw is None
                else raw / f"attempt-{index:02}.raw"
            )
            require(
                source.is_file() and not source.is_symlink(),
                "supply original records for every completed attempt",
            )
            c = verify_prefix(
                p,
                path / "plan.json",
                trace,
                folder / "certificate.json",
                source,
                arrays,
                raw is None,
            )
            require(
                sha(canonical(c)) == row["certificate_sha256"]
                and c["risk_denominator"] == len(series) * (1 << 64),
                "attempt certificate",
            )
            detail.update(
                consumed=c["consumed"],
                **(
                    {"binding_sha256": c["binding_sha256"]}
                    if p["version"] == "bell-ports/1"
                    else {"chain_sha256": c["chain_sha256"]}
                ),
                enclosure=c["enclosure"],
            )
        outcomes.append(detail)
    return previous, outcomes, hit


def verify(reg, root, pin, head, raw=None, *, arrays=False):
    job, series = registration(reg, pin)
    count = sequence(root, len(series))
    require(count > 0, "no spent attempt")
    actual, outcomes, hit = examine(
        job, series, pin, root, count, raw, replay=True, arrays=arrays
    )
    require(
        sequence(root, len(series)) == count and actual == head,
        "external head differs or log changed",
    )
    p = series[0]
    return {
        "job": p["job"],
        "registration_sha256": pin,
        "head_sha256": actual,
        "status": "CROSSING" if hit else "NO-CROSSING",
        "attempts": outcomes,
        "allocated": len(series),
        "spent": count,
        "job_risk_denominator": 1 << 64,
        "attempt_risk_denominator": len(series) * (1 << 64),
        "max_total_standard_robustness_per_attempt": 480
        if p["arm"] == "bounded"
        else 0,
        "source": "supplied recordings" if raw is not None else "local spool only",
        "physical_premises_and_external_registration": "unverified",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("registration", type=Path)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--pin", required=True)
    ap.add_argument("--head", required=True)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--raw", type=Path, help="directory of separately retained attempt-NN.raw files"
    )
    group.add_argument(
        "--local-spool", action="store_true", help="diagnostic, no independent custody"
    )
    ap.add_argument("--arrays", action="store_true")
    ap.add_argument("--require-crossing", action="store_true")
    a = ap.parse_args()
    try:
        result = verify(
            a.registration, a.directory, a.pin, a.head, a.raw, arrays=a.arrays
        )
        require(not a.require_crossing or result["status"] == "CROSSING", "no crossing")
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        ArithmeticError,
        IndexError,
        RecursionError,
        ImportError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
