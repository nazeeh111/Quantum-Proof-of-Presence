#!/usr/bin/env python3
"""Verify a supervised exact-prefix job without importing the issuer."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_job as base
from check_job import canonical, directory, load, opening, require, sequence, sha

SETTINGS = ("bell-xy/1", "bell-xy/2", "bell-xy/3")
BINARY = ("bell-finish/1", "bell-stake/1")
TRACES = {
    "bell-advance/1": "trace.jsonl",
    "bell-ports/1": "choices.bin",
    **dict.fromkeys(SETTINGS, "trace.jsonl"),
    **dict.fromkeys(BINARY, "trace.bin"),
}


def table(p):
    """Resolve only a bundled action table. Both readers verify its bound digest."""
    kind = p["tariff"]
    require(kind in ("joint", "peak"), "unknown tariff")
    return Path(__file__).resolve().parent / "results" / f"stake-{kind}.bin.gz"


def plans(job):
    """Validate each policy separately before checking the common job envelope."""
    require(type(job) is dict and type(job.get("template")) is dict, "template")
    p = job["template"]
    v = p.get("version")
    require(v in TRACES, "unsupported job format")
    neutral = p.copy()
    if v in (*SETTINGS, *BINARY):
        require(
            p["evidence"] == "timed-lab" and p["attempt"] == p["slots"] == 1,
            "one tagged attempt only",
        )
    if v == "bell-ports/1":
        import port_check

        port_check.policy(p)
    elif v == "bell-advance/1":
        import advance_check

        advance_check.parse(p)
    elif v in SETTINGS:
        import setting_check

        setting_check.parse(p)
        for k in (
            "early_slots",
            "pairs",
            "reserve_bits",
            "first_grid_slot",
            "grid_slots",
        ):
            neutral.pop(k, None)
        neutral["schedule"] = "endpoint"
    elif v == "bell-finish/1":
        import finish_check

        finish_check.schedule(p)
        del neutral["terminal"]
    else:
        import stake_check

        stake_check.read_plan(p, table(p))
        del neutral["tariff"], neutral["action_sha256"]
    # Only checked common fields go to the envelope validator. These
    # placeholders are never used to compute the score or the registration.
    neutral.update(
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
    """A short read aborts these exact-prefix protocols."""
    require(
        cert["plan"]["version"] in TRACES and cert["status"] in ("CROSSING", "TIMEOUT"),
        "unknown certificate",
    )
    return "threshold" if cert["status"] == "CROSSING" else "scheduled-end"


def verify_prefix(p, plan, trace, certificate, source, arrays, local):
    pin = sha(canonical(p))
    require(not arrays, "arrays mode unsupported on this format")
    if p["version"] == "bell-ports/1":
        import port_check

        return port_check.verify(plan, trace, certificate, source, pin, exact=local)
    if p["version"] in SETTINGS:
        import setting_check

        return setting_check.verify(plan, trace, certificate, source, pin, exact=local)
    if p["version"] == "bell-finish/1":
        import finish_check

        return finish_check.verify(plan, trace, certificate, source, pin)
    if p["version"] == "bell-stake/1":
        import stake_check

        return stake_check.verify(plan, trace, certificate, table(p), source, pin)
    require(p["version"] == "bell-advance/1", "unrecognized prefix")
    import advance_check

    return advance_check.verify(plan, trace, certificate, source, pin, exact=local)


def scored_spans(p, cert):
    """Describe the support of a verified decision in zero-based half-open ranges."""
    n = cert["consumed"]
    if p["version"] in BINARY:
        left = cert["bell_slots"]
        right = n
        require(left + cert["setting_slots"] == n, "terminal extent")
        observed = cert["observed_enclosure"]
    else:
        stop = p["early_slots"]
        start = stop - p.get("pairs", 3)
        require(n <= start or n >= stop, "torn reserved settings")
        # In v3 a grid crossing can stop at or before the first setting
        # digit. Recovery after a draw resumes ordinary scoring at stop.
        left, right = (n, n) if n <= start else (start, stop)
        observed = cert["enclosure"]
    require(0 < left <= right <= n, "scored extent")
    ranges = []
    for lo, hi in ((0, left), (right, n)):
        if lo == hi:
            continue
        region = base.check.enclosure(p["geometry"], hi)
        # Keep all drift accumulated since the original epoch even in a
        # second scoring period. Shift only the first possible send.
        region["window_ps"][0] += lo * region["slot_stride_ps"]
        region["slot_count"] = hi - lo
        ranges.append({"first": lo, "past_last": hi, "enclosure": region})
    return {
        "bell_slots": n - (right - left),
        "setting_slots": right - left,
        "setting_range": [left, right] if left != right else None,
        "scored_spans": ranges,
        "observed_enclosure": observed,
    }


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
            trace = folder / TRACES[p["version"]]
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
            binding = (
                "binding_sha256"
                if p["version"] in (*BINARY, "bell-ports/1")
                else "chain_sha256"
            )
            detail.update(consumed=c["consumed"], enclosure=c["enclosure"])
            detail[binding] = c[binding]
            if p["version"] in (*BINARY, *SETTINGS):
                spans = scored_spans(p, c)
                detail.update(spans)
                if len(spans["scored_spans"]) == 1:
                    detail["enclosure"] = spans["scored_spans"][0]["enclosure"]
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
