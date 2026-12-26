"""Native-rate March replay plans, pipeline and elapsed-time reconstruction."""

import argparse
import csv
import math
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import packed_check
import packed_service
from qpv.__main__ import allocate
from qpv.core import digest, parse, require, validate, wire
from scripts import (
    march2017 as m,
)
from scripts import (
    march_arrival as prior,
)
from scripts import (
    march_packets,
)
from scripts import (
    march_service as service,
)

NS = 10**9
RATE = 100_000
LINK = 27_000_000
N = 140
TARGET = Fraction(3909, 4000)
NEW, OLD = prior.TARGET, prior.REF
ARMS = (NEW, OLD)
PINS = ROOT / "data/native-plans.json"
now = time.perf_counter_ns


def plan(base):
    g = dict(base["geometry"], period_ps=10_000_000, window_ps=[0, 600 * 10**12])
    p = dict(base, geometry=g, job="March-native-" + base["job"], expected_slots=m.TEST)
    validate(p)
    require(
        p["evidence"] == "packed-replay"
        and p["arm"] == "bounded"
        and p["block"] == 250000
        and p["slots"] == 1
        and p["schedule"] != "endpoint",
        "plan",
    )
    return p


def derive(raw=None, node=False, export=None):
    frozen = parse(m.PREFIT.read_bytes())["plans"]
    data = prior.record()
    result = {}
    if raw is not None:
        require(
            raw.stat().st_size == m.TEST
            and digest(raw.read_bytes()) == data["tape_sha256"],
            "staged tape",
        )
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as d:
        for arm in ARMS:
            p = plan(frozen[arm])
            trace, cert = m.checker.make(p, data["frames"])
            require(
                cert["consumed"] == data["decisions"][arm]["consumed"]
                and cert["status"] == "CROSSING"
                and cert["risk_denominator"] == 1 << 64
                and cert["max_total_standard_robustness"] == 480,
                "changed stop",
            )
            info = {
                "consumed": cert["consumed"],
                "status": "CROSSING",
                "packets": cert["frames"],
                "certificate_sha256": digest(wire(cert)),
                "trace_sha256": digest(trace),
                "plan_sha256": digest(wire(p)),
            }
            result[arm] = {"plan": p, "identity": info, "enclosure": cert["enclosure"]}
            if raw is not None:
                m.checker.independent((export or Path(d)) / arm, cert, trace, raw, node)
            print(arm, info["consumed"], info["plan_sha256"], flush=True)
    require(
        result[OLD]["plan"]["geometry"] == result[NEW]["plan"]["geometry"],
        "matching geometry",
    )
    return result


def identities():
    stored = parse(PINS.read_bytes())
    data = prior.record()
    for arm in ARMS:
        require(
            stored[arm]["identity"]["consumed"] == data["decisions"][arm]["consumed"],
            "registered length",
        )
    return {a: stored[a]["identity"] for a in ARMS}, data["frames"]


def release(cal, end):
    require(0 < end <= (m.CAL if cal else m.TEST), "release extent")
    return (end + (0 if cal else m.CAL)) * 10_000 + LINK


class Paced:
    """Hold the application read, including across original file boundaries."""

    def raw_packet(self, size):
        requested = now() - self.start
        if self.profile != "disk":
            target = self.start + release(self.cal, self.count + size)
            while (left := target - now()) > 0:
                time.sleep(left / NS)
        # The inherited (shorter) clock is already due. Preserve the
        # start of this wait in the timeline used for stage accounting.
        raw, marks = super().raw_packet(size)
        marks[0] = requested
        return raw, marks


class Calibration(Paced, service.Gated):
    pass


class TestSource(Paced, service.Requested):
    pass


def worker(mode, arm, folder, origin, start):
    def stamp():
        return now() - start

    def build():
        begin = stamp()
        file = packed_check.build(folder)
        return file, [begin, stamp()]

    require(os.write(1, b"+") == 1 and os.read(0, 1) == b"!", "launch signal")
    folder.mkdir(mode=0o700)
    with ThreadPoolExecutor(1) as pool:
        compiler = pool.submit(build)
        import numpy as np

        require(np.__version__ == "2.3.5", "NumPy")
        info = m.inventory()[0]
        rows = info["files"][4:]
        pins = march_packets.committed()
        hist = Calibration(origin, rows, pins["calibration"], start, mode, True)
        counts = hist.history(info)
        calibrated = stamp()
        fits, fallback = m.clock.fit_plans(counts, m.JOB, m.SOURCE, 240)
        fresh = plan(fits[arm])
        require(
            fallback is False
            and wire(fresh) == wire(parse(PINS.read_bytes())[arm]["plan"]),
            "refitted plan mismatch",
        )
        fitted = stamp()
        kernel, times = compiler.result()
    path = folder / "plan"
    path.write_bytes(wire(fresh))
    allocate(folder / "registry.sqlite", fresh)
    out = folder / "checked"
    out.mkdir(mode=0o700)
    reader = TestSource(origin, rows, pins["test"], start, mode)
    registered = stamp()
    answer = packed_service.projected(path, fresh, reader, out, kernel)
    published = stamp()
    require(
        answer["frames"] == len(reader.timeline) and answer["consumed"] == reader.count,
        "spool extent",
    )
    marks = {
        "build": times,
        "calibration": hist.timeline,
        "calibrated": calibrated,
        "fitted": fitted,
        "registered": registered,
        "test": reader.timeline,
        "published": published,
        "response": answer,
    }
    sys.stdout.buffer.write(wire(marks))


def order(i):
    return list(ARMS if i % 2 == 0 else ARMS[::-1])


def review(row, i, refs, before=0, control=None):
    mode = control or "cold"
    names = order(i)
    require(
        set(row)
        == {"index", "enrolled", "mode", "order", "arms", "interrupted", "settled"}
        and wire([row["index"], row["order"], row["mode"]]) == wire([i, names, mode])
        and type(row["interrupted"]) is bool,
        "pair metadata",
    )
    prior.ordered([before, row["enrolled"], row["settled"]], "calendar")
    arms = row["arms"]
    require(
        type(arms) is dict
        and set(arms) <= set(names)
        and (row["interrupted"] or set(arms) == set(names)),
        "missing or extra service",
    )
    prior.ordered(
        [
            arms[a][k]
            for k in ("spawn", "arrival", "release")
            for a in names
            if a in arms
        ],
        "launch and barrier",
    )
    for arm, v in arms.items():
        prior.check_arm(v, mode, refs[arm])
        require(
            v["utc_elapsed_ns"] <= row["settled"] - row["enrolled"], "late reporting"
        )
        if mode == "disk":
            continue
        for key, head, n in (
            ("calibration", 0, 5_000_000),
            ("test", 5_000_000, refs[arm]["consumed"]),
        ):
            for j, marks in enumerate(v[key], 1):
                end = head + min(n, 250000 * j)
                require(
                    (marks[1] - 27_000_000) * RATE >= end * NS, "early native packet"
                )


def qualifies(row):
    if row["interrupted"]:
        return False
    early = prior.interval(row, NEW)[1]
    lo, hi = prior.interval(row, OLD)
    return (
        early is not None
        and hi is not None
        and early <= 390 * NS
        and lo >= 419_950_000_000
        and hi <= 600 * NS
    )


def report(rows):
    require(len(rows) == N, "complete cohort required")
    refs, _ = identities()
    for i, row in enumerate(rows):
        review(row, i, refs, rows[i - 1]["settled"] if i else 0)
    error = math.ceil(10**12 * TARGET**N)
    require(error < 50_000_000_000, "joint error")
    rank = math.ceil(N * TARGET)
    panels = {}
    for a in ARMS:
        panel = prior.summarize(rows, a)
        bounds = [prior.interval(row, a) for row in rows]
        panel["target_ns"] = [
            sorted(col, key=lambda x: (x is None, x))[rank - 1]
            for col in zip(*bounds, strict=True)
        ]
        panel["steps"] = list(prior.steps(rows, a))
        panels[a] = panel
    margins = []
    for row in rows:
        new, ref = prior.interval(row, NEW), prior.interval(row, OLD)
        margins.append(
            None
            if new[1] is None or ref[1] is None
            else [ref[0] - new[1], ref[1] - new[0], 419_957_000_000 - new[1]]
        )
    passes = sum(map(qualifies, rows))
    return {
        "n": N,
        "successful_pairs": passes,
        "qualified": passes == N,
        "standalone_error_ppt": error,
        "rank": rank,
        "panels": panels,
        "margins_ns": margins,
        "interrupted": [r["index"] for r in rows if r["interrupted"]],
        "scope": "Checked local delivery on one 2017 two-party recording with imposed 100 kHz releases. No optical or position claim.",
    }


def export_csv(result, path):
    with path.open("x", encoding="ascii", newline="") as f:
        text = csv.writer(f)
        text.writerow(["arm", "elapsed_ns", "certain", "possible", "enrolled"])
        for arm in ARMS:
            text.writerows((arm, *line) for line in result["panels"][arm]["steps"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--worker", choices=("disk", "cold"))
    parser.add_argument("--start", type=int)
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--node", action="store_true")
    parser.add_argument("--write", type=Path)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.arm, args.folder, args.source, args.start)
    else:
        require(
            args.raw is not None or not (args.write or args.node or args.export),
            "raw tape required",
        )
        (ROOT / "build").mkdir(exist_ok=True)
        if args.export:
            args.export.mkdir()
        blob = wire(derive(args.raw, args.node, args.export))
        if args.write:
            with args.write.open("xb") as f:
                f.write(blob)
        else:
            require(blob == PINS.read_bytes(), "native plan or certificate drift")
