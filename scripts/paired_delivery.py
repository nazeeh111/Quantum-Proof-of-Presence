"""Independent chronology and decision audit of the prospective paired calendar."""

import math
from fractions import Fraction as Q
from pathlib import Path

from qpv.core import parse, require, wire
from scripts import march_arrival as prior

ROOT = Path(__file__).resolve().parents[1]
NEW, OLD = "completed", "paper_stop"
ARMS = (NEW, OLD)
LOOKS = (180, 280, 348)
RISK = 10**12
EARLY = 160_000_000_000
FLOOR = 167_980_000_000
LATE = 300_000_000_000
RAW_PREFIX = "d43f81c37fa7a25ca9725cd74b50600d31865dbe9e534fced6bd700e19bbd6cc"


def references():
    data = prior.record()
    ref = data["decisions"][OLD]
    completed = parse((ROOT / "results/advance-archive.json").read_bytes())["tapes"][
        "march"
    ]["decisions"][OLD]
    obs = completed["observed"]
    require(
        completed["reference_certificate"] == ref["certificate_sha256"]
        and completed["reference_plan"] == ref["plan_sha256"]
        and completed["reference_trace"] == ref["trace_sha256"]
        and completed["reference_slots"] == ref["consumed"] == 37_000_000
        and obs["frames"] == 235
        and obs["slots"] == 29_499_402
        and prior.low_floor("cold", ref) == 167_982_200_000 >= FLOOR,
        "pinned comparison",
    )
    alt = {
        "plan_sha256": completed["plan_sha256"],
        "trace_sha256": obs["trace_sha256"],
        "certificate_sha256": obs["certificate_sha256"],
        "consumed": obs["slots"],
        "status": "CROSSING",
        "packets": 118,
    }
    return {OLD: prior.identity(ref), NEW: alt}, data["frames"]


def risk():
    """Outward exact bounds using a finite positive series for exp(q)."""
    part = []
    for k, n in enumerate(LOOKS):
        q = Q(91 * n, 4000)
        terms = [q**j / math.factorial(j) for j in range(65)]
        part.append(
            math.ceil(
                RISK * sum((k + 1 - j) * terms[j] for j in range(k + 1)) / sum(terms)
            )
        )
    require(sum(part) * 20 < RISK, "confidence allocation")
    return part


def order(i):
    return list(ARMS[::-1] if i % 2 else ARMS)


def qualified(row):
    if row["interrupted"]:
        return False
    _, a = prior.interval(row, NEW)
    b, c = prior.interval(row, OLD)
    return (
        a is not None
        and b is not None
        and c is not None
        and a <= EARLY
        and b >= FLOOR
        and c <= LATE
    )


def decision(rows):
    """The first decisive look only. Reject any enrollment beyond it."""
    n = len(rows)
    require(n <= LOOKS[-1], "too many pairs")
    checks = []
    final = None
    for k, size in enumerate(LOOKS):
        if size > n:
            break
        misses = sum(not qualified(row) for row in rows[:size])
        checks.append([size, misses])
        if misses <= k or misses >= len(LOOKS):
            require(n == size, "continued past closure")
            final = misses <= k
            break
    return final, checks


def check_arm(name, row, ref, mode):
    if name == OLD:
        prior.check_arm(row, mode, ref)
        return
    require(name == NEW and "build" not in row, "unexpected candidate compiler")
    # The completed service has no compiler. Reuse the clock audit with an
    # empty interval at release and independently check full packet gates.
    prior.check_arm(dict(row, build=[row["release"]] * 2), mode, ref)
    prior.check_frames(mode, False, row["test"], 29_500_000, row["registered"])


def check_one(row, i, refs, prev=None, control=None):
    names = order(i)
    mode = control or "cold"
    require(
        set(row)
        == {"index", "mode", "order", "enrolled", "interrupted", "settled", "arms"}
        and wire([row["index"], row["mode"], row["order"]]) == wire([i, mode, names])
        and type(row["interrupted"]) is bool
        and type(row["arms"]) is dict,
        "enrollment",
    )
    prior.ordered(
        [prev["settled"] if prev else 1, row["enrolled"], row["settled"]], "pair order"
    )
    arms = row["arms"]
    require(
        set(arms) <= set(names) and (row["interrupted"] or set(arms) == set(names)),
        "missing arm",
    )
    for a, v in arms.items():
        check_arm(a, v, refs[a], mode)
        require(
            v["utc_elapsed_ns"] <= row["settled"] - row["enrolled"],
            "receipt outside group",
        )
    prior.ordered(
        [
            arms[a][key]
            for key in ("spawn", "arrival", "release")
            for a in names
            if a in arms
        ],
        "barrier",
    )


def quantile(rows, arm):
    rank = (3909 * len(rows) + 3999) // 4000
    intervals = [prior.interval(row, arm) for row in rows]
    return [
        sorted(col, key=lambda t: (t is None, t))[rank - 1]
        for col in zip(*intervals, strict=True)
    ]


def report(rows):
    refs, _ = references()
    final, checks = decision(rows)
    require(final is not None, "calendar open")
    for i, row in enumerate(rows):
        check_one(row, i, refs, rows[i - 1] if i else None)
    arms = {}
    for arm in ARMS:
        good = [row["arms"][arm] for row in rows if not row["interrupted"]]
        parts = [prior.series(v) for v in good]
        arms[arm] = {
            "crossings": sum(v["identity"]["status"] == "CROSSING" for v in good),
            "timeouts": sum(v["identity"]["status"] == "TIMEOUT" for v in good),
            "unknown": len(rows) - len(good),
            "total_parts_ns": {k: sum(r[k] for r in parts) for k in prior.PARTS},
            "compiler_ns": sum(v["build"][1] - v["build"][0] for v in good)
            if arm == OLD
            else 0,
            "compile_overlaps_calibration_ns": sum(
                max(
                    0,
                    min(v["build"][1], v["calibrated"])
                    - max(v["build"][0], v["calibration"][0][0]),
                )
                for v in good
            )
            if arm == OLD
            else 0,
            "empirical_cdf": list(prior.steps(rows, arm)),
            "target_ns": quantile(rows, arm),
        }
    margins = []
    for row in rows:
        x, y = prior.interval(row, NEW), prior.interval(row, OLD)
        margins.append(
            None
            if None in x + y
            else [y[0] - x[1], y[1] - x[0], prior.low_floor("cold", refs[OLD]) - x[1]]
        )
    return {
        "scope": "Two services on one known March recording, with an imposed clock. No physical success estimate.",
        "enrolled": len(rows),
        "qualified": final,
        "looks_and_misses": checks,
        "risk_upper_per_trillion": risk(),
        "unknown": [r["index"] for r in rows if r["interrupted"]],
        "misses": [r["index"] for r in rows if not qualified(r)],
        "successes_by_first_launch": {
            a: sum(qualified(r) for r in rows if r["order"][0] == a) for a in ARMS
        },
        "pairs_with_faster_candidate": sum(v is not None and v[0] > 0 for v in margins),
        "worst_observed_lead_ns": min(
            (v[0] for v in margins if v is not None), default=None
        ),
        "worst_observed_floor_ns": min(
            (v[2] for v in margins if v is not None), default=None
        ),
        "lead_low_high_and_floor_margin_ns": margins,
        "arms": arms,
    }
