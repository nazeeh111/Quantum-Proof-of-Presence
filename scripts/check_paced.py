"""Audit public timing observations. Optionally regenerate the packed tape without pacing."""

import argparse
import hashlib
import json
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NS = 10**9
METHODS = ["paper_endpoint", "paper_stop", "constant_ns_tuned", "range_adapt"]


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def inspect(data):
    smoke = data["smoke"]
    period = NS // 100 if smoke else NS
    transit = 0 if smoke else 27_000_000
    require(
        (
            data["seed"],
            data["period_ns"],
            data["transit_ns"],
            data["arm"],
            data["slots_per_packet"],
        )
        == (2026121667, period, transit, "bounded", 250000),
        "conditions",
    )
    rows = data["runs"]
    design = [
        (k + 1, name)
        for k, r in enumerate([0] if smoke else [0, 2, 3, 1])
        for name in METHODS[r:] + METHODS[:r]
    ]
    require(
        design == [(v["cycle"], v["method"]) for v in rows],
        "incomplete or reordered jobs",
    )
    for r in rows:
        n = r["blocks"]
        delay = r["release_lags_ns"]
        ret = r["returned_for_next_ns"]
        last = n * period + transit
        valid_status = (r["status"] == "TIMEOUT" and n == (3 if smoke else 240)) or (
            not smoke and r["status"] == "CROSSING" and 1 <= n <= 240
        )
        require(valid_status, "status")
        require(
            len(delay) == n and len(ret) == n - 1 and min(delay) >= 0,
            "block accounting",
        )
        reads = [(i + 1) * period + transit + lag for i, lag in enumerate(delay)]
        require(
            all(reads[i] <= s <= reads[i + 1] for i, s in enumerate(ret)),
            "release ordering",
        )
        elapsed = r["ready_to_checked_ns"]
        require(
            elapsed >= reads[-1] and elapsed == last + r["due_to_checked_ns"], "tail"
        )
        require(
            0 <= r["launch_to_ready_ns"] <= r["wall_ns"] - elapsed, "process boundaries"
        )
    report = {}
    for m in METHODS:
        runs = [r for r in rows if r["method"] == m]
        for field in ["status", "plan_sha256", "blocks", "certificate_sha256"]:
            require(len({r[field] for r in runs}) == 1, "inconsistent " + field)
        wall = [r["wall_ns"] / NS for r in runs]
        require(
            abs(statistics.median(wall) - data["median_wall_seconds"][m]) < 1e-9,
            "median",
        )
        report[m] = {
            "status": runs[0]["status"],
            "blocks": runs[0]["blocks"],
            "wall_seconds": [round(x, 6) for x in wall],
            "min_median_max": [
                round(fn(wall), 6) for fn in (min, statistics.median, max)
            ],
            "max_release_lag": max(max(r["release_lags_ns"]) for r in runs) / NS,
            "median_launch": statistics.median(r["launch_to_ready_ns"] for r in runs)
            / NS,
            "median_tail": statistics.median(r["due_to_checked_ns"] for r in runs) / NS,
        }
    return report


def replay(data):
    # Every run in each method had the same plan, trace and outcome.
    # Repeat the producer from packed bytes without any wall-clock delays.
    sys.path.insert(0, str(ROOT))
    import check
    import fastpacked
    from qpv.core import verify, wire
    from qpv.policies import calibrate, policies
    from scripts.paced import prepare

    def sha(b):
        return hashlib.sha256(b).hexdigest()

    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, ignore_cleanup_errors=True) as tmp:
        path = Path(tmp)
        ident = prepare(path, data["smoke"])
        for field in ("tape_sha256", "history_sha256"):
            require(ident[field] == data[field], "input changed")
        hist = (path / "history.json").read_bytes()
        cfg = json.loads((ROOT / "data/policy.json").read_bytes())
        ps = policies(
            "bounded",
            calibrate(json.loads(hist), sha(hist)),
            cfg,
            job="synthetic-paced-control",
            source="synthetic-150M-calibration",
            evidence="packed-replay",
        )
        for r in data["runs"][:4]:
            p = ps[r["method"]]
            if data["smoke"]:
                p["expected_slots"] = 750000
            spec, raw, transcript, claim = [
                path / name for name in ("plan", "tape.slots", "trace", "certificate")
            ]
            spec.write_bytes(wire(p))
            with raw.open("rb") as src, transcript.open("wb") as f:
                c = verify(p, fastpacked.frames(src, p), f)
            claim.write_bytes(wire(c))
            v = check.check(spec, transcript, claim, raw, r["plan_sha256"])
            require(
                v["status"] == r["status"]
                and v["frames"] == r["blocks"]
                and sha(wire(v)) == r["certificate_sha256"],
                "decision changed",
            )
            print("Verified", r["method"], v["status"], v["consumed"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, nargs="?", default=ROOT / "results/clock.json")
    ap.add_argument("--replay", action="store_true")
    args = ap.parse_args()
    obs = json.loads(args.input.read_bytes())
    print(json.dumps(inspect(obs), indent=2))
    if args.replay:
        replay(obs)
