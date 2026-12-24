"""Frozen conditional deadline test for the complete-history simulation."""

import re
from fractions import Fraction as F
from pathlib import Path

from qpv.core import digest, require, wire
from scripts import paired_audit as checks
from scripts import paired_stats as ps

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data/cold.sha256"
STUDY = ROOT / "build/full-history"
SEED = 2026122401
CONTROL = 2026122400
LANES = 8
COUNT = 68
N = LANES * COUNT
ARMS = ps.JOINT
CANDIDATE, END, STOP = ps.CANDIDATE, ps.END, ps.STOP
LOW = (F(1, 3), F(4, 100))
HIGH = (F(9, 4), F(1, 100))
S = 10**9
CAL = 600
TEST = 240
LINK = 27_000_000
LOWER_DEADLINE = 773 * S
BOTH_LATE = 901 * S
UPPER_STOP = 805 * S
UPPER_END = 835 * S
SOURCE = "simulated-paced-150M-then-60M"

# No study seed is available to the low-latency paths.
# seed, lanes, requests/lane, calibration, test, prelaunch offset, immediate
MODES = {
    "study": (SEED, LANES, COUNT, CAL, TEST, 10, False),
    "short": (CONTROL, 2, 1, 4, 3, 2, False),
    "fast": (CONTROL, 1, 1, CAL, TEST, 10, True),
    "control": (CONTROL, 1, 1, CAL, TEST, 10, False),
}


def freeze():
    root = MANIFEST.read_bytes()
    seen = set()
    for line in root.decode("ascii").splitlines():
        expected, name = line.split("  ")
        require(
            name not in seen and digest((ROOT / name).read_bytes()) == expected,
            "source drift: " + name,
        )
        seen.add(name)
    require(
        {
            "scripts/cold_clock.py",
            "scripts/cold_stats.py",
            "scripts/cold_audit.py",
            "docs/cold-design.md",
        }
        <= seen,
        "manifest scope",
    )
    for collection in ("paired", "service", "fixed"):
        path = f"data/{collection}.sha256"
        require(path in seen, "dependency manifest")
        for line in (ROOT / path).read_text().splitlines():
            sha, name = line.split("  ")
            require(
                digest((ROOT / name).read_bytes()) == sha, "dependency drift " + name
            )
    return digest(root)


def name(i, seed):
    return f"full-history-{seed}-{i}"


def order(i, seed):
    return sorted(ARMS, key=lambda x: digest(wire([seed, i, x])))


def design(mode, i):
    seed, lanes, n, cal, test, _, _ = MODES[mode]
    require(type(i) is int and 0 <= i < lanes * n, "index")
    return {
        "mode": mode,
        "seed": seed,
        "index": i,
        "lane": i % lanes,
        "ordinal": i // lanes,
        "order": order(i, seed),
        "calibration": cal,
        "blocks": test,
    }


def windows(row):
    if row.get("interrupted"):
        return {k: (0, None) for k in ARMS}
    return {k: ps.acceptance(row, k) for k in ARMS}


def flags(row):
    t = windows(row)
    certain = all(
        t[k][1] is not None
        and t[k][1] <= (LOWER_DEADLINE if k == CANDIDATE else BOTH_LATE)
        for k in ARMS
    )
    early = any(
        t[k][0] is not None and t[k][0] <= u
        for k, u in ((STOP, UPPER_STOP), (END, UPPER_END))
    )
    return int(certain), int(early)


def conclusion(rows):
    require(
        len(rows) == N
        and [r["index"] for r in rows] == list(range(N))
        and all(r["mode"] == "study" for r in rows),
        "only the full calendar permits inference",
    )
    l, h = map(sum, zip(*(flags(r) for r in rows), strict=True))
    return {
        "n": N,
        "rank": (3909 * N + 3999) // 4000,
        "unresolved": [r["index"] for r in rows if r.get("interrupted")],
        "joint_timely": l,
        "possible_early": h,
        "lower_ppm": ps.confidence_ppm(N, l, LOW),
        "upper_ppm": ps.confidence_ppm(N, h, HIGH),
        "qualifies": ps.reaches(N, l, LOW) and ps.reaches(N, h, HIGH),
        "target_ns": {k: ps.quantiles(rows, k) for k in ARMS},
    }


def digest_ok(s):
    require(type(s) is str and re.fullmatch("[0-9a-f]{64}", s), "invalid digest")


def valid_start(mode, i, metadata):
    d = design(mode, i)
    require(
        {
            **d,
            **{
                k: metadata[k]
                for k in ("session_utc_ns", "enroll_utc_ns", "session_ns", "enroll_ns")
            },
        }
        == metadata,
        "enrollment drift",
    )
    checks.ordered(1, metadata["session_utc_ns"], metadata["enroll_utc_ns"])
    delayed = 90 * S * d["lane"] if mode == "study" else 0
    checks.ordered(
        1,
        metadata["session_ns"],
        metadata["session_ns"] + delayed,
        metadata["enroll_ns"],
    )


def check_receipt(mode, i, name, row):
    require(name in ARMS, "unknown method")
    *_, test, _, fast = MODES[mode]
    checks.timing(name, row, test, fast)
    require(row["spawned_ns"] > 0 and row["utc_elapsed_ns"] > 0, "clock zero")
    for f in ("plan_sha256", "trace_sha256", "certificate_sha256", "chain_sha256"):
        digest_ok(row[f])
    return row


def validate_row(mode, i, row):
    start = row["start"]
    valid_start(mode, i, start)
    require(row["index"] == i and row["mode"] == mode, "index or mode drift")
    *_, cal, _test, prior, fast = MODES[mode]
    if row.get("interrupted"):
        require(
            set(row)
            == {"start", "index", "mode", "partial", "interrupted", "retired_utc_ns"}
            and row["interrupted"] is True
            and set(row["partial"]) <= set(ARMS),
            "bad retirement",
        )
        checks.ordered(start["enroll_utc_ns"], row["retired_utc_ns"])
        for k, v in row["partial"].items():
            check_receipt(mode, i, k, v)
        return
    require(
        set(row)
        == {
            "start",
            "mode",
            "index",
            "generated_ns",
            "preparation_ns",
            "calibration_sha256",
            "history_sha256",
            "tape_sha256",
            "history",
            "ticks_ns",
            "calibration_cpu_ns",
            "origin_ns",
            "origin_utc_ns",
            "handoff_ns",
            "arms",
            "end_ns",
            "end_utc_ns",
        },
        "record layout",
    )
    for digest_key in ("calibration_sha256", "history_sha256", "tape_sha256"):
        digest_ok(row[digest_key])
    history = row["history"]
    require(
        len(history) == 32
        and all(type(m) is int and m >= 0 for m in history)
        and sum(history) == 250000 * cal
        and digest(wire(history)) == row["history_sha256"],
        "calibration",
    )
    stamp = row["ticks_ns"]
    require(len(stamp) == cal, "calibration length")
    checks.natural(row["generated_ns"], row["calibration_cpu_ns"])
    checks.ordered(
        start["enroll_ns"],
        row["preparation_ns"],
        row["preparation_ns"] + row["generated_ns"],
        row["origin_ns"],
        row["end_ns"],
    )
    elapsed = row["end_ns"] - row["origin_ns"]
    checks.ordered(start["enroll_utc_ns"], row["origin_utc_ns"], row["end_utc_ns"])
    prev = 0
    for k, (prompt, read, close) in enumerate(stamp, 1):
        checks.ordered(prev, prompt, read, close)
        require(fast or read >= k * S + LINK, "calibration lookahead")
        prev = close
    checks.ordered(prev, row["handoff_ns"], elapsed)
    require(set(row["arms"]) == set(ARMS), "all three arms")
    launch = stamp[cal - prior - 1][2]
    for arm in start["order"]:
        r = check_receipt(mode, i, arm, row["arms"][arm])
        checks.ordered(launch, r["spawned_ns"], stamp[cal - prior][0])
        launch = r["spawned_ns"]
        checks.ordered(
            row["handoff_ns"],
            r["startup_ns"][1],
            r["origin_ns"],
            r["receipt_ns"],
            r["exited_ns"],
            elapsed,
        )
        checks.ordered(row["origin_utc_ns"] + r["utc_elapsed_ns"], row["end_utc_ns"])
    a, b = row["arms"][END], row["arms"][STOP]
    if a["status"] == "CROSSING":
        require(b["status"] == "CROSSING", "mandatory hit without available stop")
    require(
        a["fallback"] == b["fallback"] == row["arms"][CANDIDATE]["fallback"],
        "fit mismatch",
    )


def validate(mode, rows, complete):
    _, lanes, n, *_ = MODES[mode]
    seen = {}
    sessions = {}
    session_starts = {}
    previous = {}
    for row in rows:
        i = row["index"]
        validate_row(mode, i, row)
        start = row["start"]
        k = i % lanes
        session = start["session_utc_ns"]
        require(
            session_starts.setdefault(session, start["session_ns"])
            == start["session_ns"],
            "different origin within session",
        )
        require(start["ordinal"] == seen.get(k, 0), "gap in lane")
        seen[k] = seen.get(k, 0) + 1
        if k in previous:
            s, t, mono = previous[k]
            require(s <= session and t <= start["enroll_utc_ns"], "lane clock rollback")
            if s == session:
                require(mono is not None, "interrupted position did not end session")
                checks.ordered(mono, start["enroll_ns"])
        if row.get("interrupted"):
            previous[k] = (session, row["retired_utc_ns"], None)
            continue
        previous[k] = (session, row["end_utc_ns"], row["end_ns"])
        s = sessions.setdefault(session, [start["enroll_utc_ns"], row["end_utc_ns"]])
        s[0] = min(s[0], start["enroll_utc_ns"])
        s[1] = max(s[1], row["end_utc_ns"])
    prev = 0
    for session, (first, end) in sorted(sessions.items()):
        checks.ordered(prev, session, first, end)
        prev = end
    if complete:
        require(
            len(rows) == n * lanes and all(seen[k] == n for k in range(lanes)),
            "missing enrollment",
        )
    return sessions
