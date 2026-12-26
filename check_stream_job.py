#!/usr/bin/env python3
"""Check a supervised bell-ports/1 or bell-advance/1 job without issuer code."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_job as base
from check_job import canonical, directory, load, opening, require, sequence, sha


def plans(job):
    """Validate each policy independently plus the original job time envelopes."""
    require(type(job) is dict and type(job.get("template")) is dict, "template")
    p = job["template"]
    if p.get("version") == "bell-ports/1":
        import port_check

        port_check.policy(p)
    else:
        import advance_check

        advance_check.parse(p)
    # Only the schedule, gates and common job fields pass through the
    # original verifier. It never sees an ordered table as a diagonal one.
    neutral = dict(
        p,
        version="bell-xor/2",
        extension="range",
        candidates=[[10**10] * 16 for _ in p["candidates"]],
    )
    slots = base.plans(dict(job, template=neutral))
    return [dict(p, attempt=q["attempt"], geometry=q["geometry"]) for q in slots]


def registration(path, pin):
    job, actual = load(path)
    require(pin == actual, "registration pin differs")
    return job, plans(job)


def reason(cert):
    """The two exact-prefix formats reject EOF rather than score a short packet."""
    require(
        cert["plan"]["version"] in ("bell-ports/1", "bell-advance/1")
        and cert["status"] in ("CROSSING", "TIMEOUT"),
        "unknown certificate",
    )
    return "threshold" if cert["status"] == "CROSSING" else "scheduled-end"


def verify_prefix(p, plan, trace, certificate, source, arrays, local):
    pin = sha(canonical(p))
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
    ap.add_argument("--require-crossing", action="store_true")
    a = ap.parse_args()
    try:
        result = verify(a.registration, a.directory, a.pin, a.head, a.raw, arrays=False)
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
