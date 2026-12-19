"""Instrumented replay at two decision intervals. Synthetic tags only.

One checkout can produce all timing inputs from the published seeds. The
extra JS check and input creation are deliberately outside the timed job.
"""

import argparse
import gzip
import hashlib
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RATE = 250_000
NS = 10**9
DELAY = 27_000_000
PERIOD = {"1s": NS, "20ms": 20_000_000}
PIN = {
    "1s": "d04b09f502f42735abdb71ac408a480c17c56f820a01354b15d25c71036d740a",
    "20ms": "9abc87b93fbfe514df2fc63c39ea50218a1635c131c97b597a2e0216d2a06ba0",
}
SEEDS = {
    "clean": 67291001,
    "feedback": 67291002,
    "timeout": 67291003,
    "smoke": 67291004,
}
SERIES = ("shared", "after")
now = time.perf_counter_ns


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(obj):
    return (
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def plan(name, mode):
    source = (ROOT / ("math/deadline-" + mode + ".plan")).read_bytes()
    require(digest(source) == PIN[mode], "plan changed")
    p = json.loads(source)
    require(
        p["source_sha256"] == digest((ROOT / "math/deadline.json").read_bytes()),
        "factor source changed",
    )
    p.update(
        job="synthetic-" + name + "-" + mode,
        evidence="timed-lab",
        source="synthetic-analytic-law",
    )
    if name == "smoke":
        p["expected_slots"] = 2 * RATE
    return p


def order(series, tape):
    modes = list(PERIOD)
    if (series == "after") != (tape == "feedback"):
        modes.reverse()
    if tape == "smoke":
        return modes
    return modes + modes[::-1]


def missing(name, j, remaining, previous_positive):
    if name == "clean":
        return False
    if name != "feedback":
        return True
    return remaining > 0 and (previous_positive or (j >= 180 and 240 - j <= remaining))


def make_second(j, absent, gen, times, cut):
    import numpy as np

    dtype = np.dtype([("slot", "<u8"), ("bits", "u1", 6), ("tags", "<i4", 6)])
    rows = np.empty(RATE, dtype=dtype)
    require(rows.itemsize == 38, "layout")
    rows["slot"] = np.arange(j * RATE, (j + 1) * RATE)
    x, u, v, a, z1, z2 = rows["bits"].T
    x[:], u[:], v[:] = gen.integers(0, 2, (3, RATE), dtype="u1")
    setting = x + 2 * (u ^ v)
    if absent:
        a[:] = z1[:] = z2[:] = 0
    else:
        # Draw the displayed joint law exactly on its integer grid.
        w = gen.integers(0, 10**10, size=RATE)
        pair = np.zeros(RATE, dtype="u1")
        for col in range(3):
            pair += w >= cut[setting, col]
        a[:] = pair & 1
        z1[:] = z2[:] = pair >> 1
        diff = gen.integers(0, 500_000, size=RATE) == 0
        coins = gen.integers(0, 2, (2, int(diff.sum())), dtype="u1")
        a[diff], z1[diff] = coins
        z2[diff] = 1 - z1[diff]
    result = setting + 4 * a + 8 * z1 + 16 * z2
    rows["tags"][:, :4] = (1291000, 1429100, 1738800, 1874500)
    for k, z in enumerate((z1, z2)):
        end = (2341800, 2209500)[k]
        flag = times.integers(0, 3, size=RATE, dtype="u1")
        miss = (z == 0) & (flag == 0)
        late = (z == 0) & (flag == 1)
        rows["tags"][:, 4 + k] = np.where(miss, -1, end + late.astype("i4"))
        z[late] = 1
    return rows.tobytes(), result


def expected(name, mode):
    import check

    p = plan(name, mode)
    ticks, c = check.factors(p["candidates"][0], "range")
    return ticks, 480 * c + 64 * check.ln_bounds(check.F(2))[1]


def generate(folder, name):
    import numpy as np

    from scripts import power as pw

    require(np.__version__ == "2.3.5", "use NumPy 2.3.5")
    joint = np.asarray(pw.REF["estimate"], dtype="int64").copy()
    for i, j, v in pw.DATA["reference_edits"]:
        joint[i, j] += v
    require(np.all(joint.sum(axis=1) == 10**10) and joint.min() > 0, "honest law")
    cut = joint.cumsum(axis=1)
    gen, times = [
        np.random.Generator(np.random.PCG64(k))
        for k in (SEEDS[name], SEEDS[name] + 100)
    ]
    seconds = 2 if name == "smoke" else 240
    tape = hashlib.sha256()
    previous = False
    lost = []
    oracle = {mode: None for mode in PERIOD}
    score = 0
    t, gate = expected(name, "1s")
    require((t, gate) == expected(name, "20ms"), "different scoring")
    with (folder / "input.tags").open("xb") as f:
        for j in range(seconds):
            outage = missing(name, j, 75 - len(lost), previous)
            if outage:
                lost.append(j)
            block, symbols = make_second(j, outage, gen, times, cut)
            tape.update(block)
            f.write(block)
            before = score
            for i in range(0, RATE, 5000):
                freq = np.bincount(symbols[i : i + 5000], minlength=32).tolist()
                score += sum(a * b for a, b in zip(freq, t, strict=True))
                if oracle["20ms"] is None and score >= gate:
                    oracle["20ms"] = j * RATE + i + 5000
            if oracle["1s"] is None and score >= gate:
                oracle["1s"] = (j + 1) * RATE
            previous = not outage and score > before
    if name == "feedback":
        require(0 < len(lost) <= 75, "feedback budget")
    if name in ("smoke", "timeout"):
        require(not any(oracle.values()), "all-zero crossing")
    return {
        "name": name,
        "seconds": seconds,
        "input_sha256": tape.hexdigest(),
        "seed": SEEDS[name],
        "outage_seconds_zero_based": lost,
        "decision": oracle,
    }


class Released:
    def __init__(self, src, origin, mode, paced):
        self.src, self.origin, self.mode, self.paced = src, origin, mode, paced
        self.reads = []

    def read(self, n):
        require(n == 38 * RATE * PERIOD[self.mode] // NS, "noncausal packet size")
        start = now()
        release = self.origin + (len(self.reads) + 1) * PERIOD[self.mode] + DELAY
        if self.paced:
            while (lag := release - now()) > 0:
                time.sleep(lag / NS)
        access = now()
        data = self.src.read(n)
        self.reads.append(
            [start - self.origin, access - self.origin, now() - self.origin]
        )
        require(len(data) == n, "short tape")
        return data


def child(folder, name, mode, paced):
    from qpv.__main__ import allocate
    from qpv.core import validate
    from qpv.lab import timed_frames
    from qpv.parallel import joined

    p = plan(name, mode)
    validate(p)
    plan_file = folder / "run.plan"
    plan_file.write_bytes(encode(p))
    allocate(folder / "offline.sqlite", p)
    with (folder.parent / "input.tags").open("rb") as f:
        origin = now()
        source = Released(f, origin, mode, paced)
        cert = joined(
            plan_file,
            p,
            source,
            lambda s: timed_frames(s, p, fast=True),
            folder,
            fast=True,
        )
        done = now()
        require(f.tell() == 38 * cert["consumed"], "lookahead")
    (folder / "clock.json").write_bytes(encode([origin, done, source.reads]))


def run(folder, name, mode, paced=True):
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as inner:
        out = Path(inner)
        cmd = [
            sys.executable,
            "-I",
            str(Path(__file__).resolve()),
            "--child",
            str(out),
            name,
            mode,
        ]
        if not paced:
            cmd.append("--unpaced")
        begin = now()
        subprocess.run(cmd, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        end = now()
        origin, done, events = json.loads((out / "clock.json").read_bytes())
        require(begin <= origin < done <= end, "timer ordering")
        plan_path = out / "run.plan"
        raw = folder / "input.tags"
        plan_bytes = plan_path.read_bytes()
        require(plan_bytes == encode(plan(name, mode)), "changed plan")
        cert_path = out / "certificate.json"
        data = cert_path.read_bytes()
        c = json.loads(data)
        require(
            (out / "captured.raw").stat().st_size == 38 * c["consumed"], "spool length"
        )
        # Recheck the original unspooled source, byte order and timing gates
        # with a third implementation, entirely outside the measured interval.
        third = [
            shutil.which("node"),
            "inspector/verify.cjs",
            str(plan_path),
            str(out / "trace.jsonl"),
            str(cert_path),
            "--raw",
            str(raw),
            "--pin",
            digest(plan_bytes),
            "--json",
        ]
        retrospective = now()
        check = json.loads(subprocess.check_output(third, cwd=ROOT))
        independent = now() - retrospective
        require(
            check
            == {"arithmetic": "checked", "physical": "unverified", "certificate": c},
            "third checker",
        )
        item = {
            "interval": mode,
            "status": c["status"],
            "slots": c["consumed"],
            "certificate_sha256": digest(data),
            "plan_sha256": digest(plan_bytes),
            "trace_chain": c["chain_sha256"],
        }
        if paced:
            item.update(
                start_ns=origin - begin,
                finish_ns=done - origin,
                elapsed_ns=end - begin,
                reads=events,
                retrospective_ns=independent,
            )
        return item


def performance(row, source):
    mode = row["interval"]
    p = plan(source["name"], mode)
    require(row["plan_sha256"] == digest(encode(p)), "plan pin")
    hit = source["decision"][mode]
    require(
        row["status"] == ("CROSSING" if hit else "TIMEOUT")
        and row["slots"] == (hit or p["expected_slots"]),
        "different stopping decision",
    )
    n = row["slots"] // p["block"]
    marks = row["reads"]
    require(len(marks) == n and n * p["block"] == row["slots"] and n > 0, "wrong count")
    finish = 0
    delays = []
    waiting = reading = 0
    require(
        all(
            type(t) is int and 0 <= t < 10**16 for row_event in marks for t in row_event
        ),
        "invalid clock reading",
    )
    for j, (begin, access, done) in enumerate(marks, 1):
        eligible = j * PERIOD[mode] + DELAY
        require(
            finish <= begin <= access <= done and access >= eligible,
            "read before release or out of order",
        )
        waiting += access - begin
        reading += done - access
        finish = done
        delays.append(max(0, begin - eligible))
    wall = row["elapsed_ns"]
    lead = row["start_ns"]
    require(
        0 <= lead
        and finish <= row["finish_ns"] <= wall - lead
        and row["retrospective_ns"] > 0,
        "elapsed time",
    )
    return {
        "startup_ns": lead,
        "waiting_ns": waiting,
        "reading_ns": reading,
        "other_pipeline_ns": wall - lead - waiting - reading,
        "acquisition_ns": n * PERIOD[mode],
        "transport_ns": DELAY,
        "tail_ns": wall - lead - n * PERIOD[mode] - DELAY,
        "elapsed_ns": wall,
        "late_requests": sum(t > 0 for t in delays),
        "p99_late_ns": sorted(delays)[math.ceil(99 * n / 100) - 1],
        "reads": n,
        "retrospective_ns": row["retrospective_ns"],
    }


def validate(data, mode):
    keys = ("clean", "feedback", "timeout") if mode in SERIES else ("smoke",)
    require(
        data["series"] == mode
        and [r["tape"]["name"] for r in data["conditions"]] == list(keys),
        "wrong experiments",
    )
    summaries = {}
    for condition in data["conditions"]:
        s = condition["tape"]
        name = s["name"]
        rows = condition["runs"]
        require([r["interval"] for r in rows] == order(mode, name), "launch order")
        require(s["seed"] == SEEDS[name], "wrong seed")
        lost = s["outage_seconds_zero_based"]
        seconds = 2 if name == "smoke" else 240
        require(
            s["seconds"] == seconds
            and lost == sorted(set(lost))
            and all(0 <= t < seconds for t in lost),
            "outage order",
        )
        if name in ("timeout", "smoke"):
            require(
                not any(s["decision"].values()) and len(lost) == seconds,
                "timeout control",
            )
        else:
            require(
                len(lost) == 0 if name == "clean" else 0 < len(lost) <= 75,
                "outage limit",
            )
        require(
            not s["decision"]["1s"] or s["decision"]["20ms"] is not None,
            "lost earlier crossing",
        )
        stats = [performance(r, s) for r in rows]
        bymode = {}
        for m in PERIOD:
            tests = [
                (r, v) for r, v in zip(rows, stats, strict=True) if r["interval"] == m
            ]
            require(
                len({r["certificate_sha256"] for r, v in tests}) == 1,
                "certificate disagreement",
            )
            point = tests[0][0]
            sub = {
                "status": point["status"],
                "slots": point["slots"],
                "runs": len(tests),
            }
            for k in (
                "elapsed_ns",
                "tail_ns",
                "startup_ns",
                "p99_late_ns",
                "waiting_ns",
                "reading_ns",
                "other_pipeline_ns",
                "retrospective_ns",
            ):
                sub[k] = [
                    int(statistics.median(v[k] for _, v in tests)),
                    min(v[k] for _, v in tests),
                    max(v[k] for _, v in tests),
                ]
            sub["late_requests"] = sum(v["late_requests"] for _, v in tests)
            sub["reads"] = sum(v["reads"] for _, v in tests)
            bymode[m] = sub
        require(bymode["1s"]["slots"] >= bymode["20ms"]["slots"], "nested look order")
        diff = []
        for i in range(0, len(rows), 2):
            pair = {r["interval"]: r for r in rows[i : i + 2]}
            require(len(pair) == 2, "pairing")
            diff.append(pair["1s"]["elapsed_ns"] - pair["20ms"]["elapsed_ns"])
        summaries[name] = {"metrics": bymode, "paired_elapsed_savings_ns": diff}
    return summaries


def specification():
    import numpy as np

    files = [
        "scripts/cadence.py",
        "docs/cadence-design.md",
        "math/deadline.json",
        "math/deadline-1s.plan",
        "math/deadline-20ms.plan",
        "math/power.json",
        "scripts/power.py",
        "data/freeze.sha256",
        "inspector/engine.js",
        "inspector/verify.cjs",
    ]
    return {
        "inputs": {k: digest((ROOT / k).read_bytes()) for k in files},
        "python": platform.python_version(),
        "numpy": np.__version__,
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "platform": sys.platform,
        "machine": platform.machine(),
    }


def save(path, obj):
    with path.open("xb") as f:
        f.write(encode(obj))
        f.flush()
        os.fsync(f.fileno())


def measure(mode, folder):
    keys = ("clean", "feedback", "timeout") if mode in SERIES else ("smoke",)
    spec = specification()
    conditions = []
    folder.mkdir(parents=True, exist_ok=True)
    enrollment = folder / "spec.json"
    if not enrollment.exists():
        require(not any(folder.iterdir()), "expected an empty output directory")
        save(enrollment, {"series": mode, "runtime": spec})
    require(
        enrollment.read_bytes() == encode({"series": mode, "runtime": spec}),
        "different experiment",
    )
    final = folder / "timing.json.gz"
    if final.exists():
        data = json.loads(gzip.decompress(final.read_bytes()))
        require(validate(data, mode) == data["summary"], "previous result failed")
        print("Existing completed experiment", final)
        return
    for name in keys:
        with tempfile.TemporaryDirectory(
            dir=ROOT / "build", ignore_cleanup_errors=True
        ) as td:
            path = Path(td)
            src = generate(path, name)
            print("Generated synthetic", src, flush=True)
            rows = []
            for j, m in enumerate(order(mode, name)):
                file = folder / f"{name}-{j}.json"
                marker = file.with_suffix(".started")
                if file.is_file():
                    row = json.loads(file.read_bytes())
                    require(
                        marker.is_file() and row["interval"] == m, "wrong checkpoint"
                    )
                    require(
                        marker.read_bytes() == encode({"tape": src, "interval": m}),
                        "source changed after launch",
                    )
                    performance(row, src)
                    print("Retained", name, j, m, flush=True)
                else:
                    require(
                        not marker.exists(),
                        "prior launch incomplete. Preserve the interruption record and start a separately named run",
                    )
                    save(marker, {"tape": src, "interval": m})
                    row = run(path, name, m)
                    save(file, row)
                    v = performance(row, src)
                    print(mode, name, j, m, row["status"], row["slots"], v, flush=True)
                rows.append(row)
            conditions.append({"tape": src, "runs": rows})
    data = {"series": mode, "runtime": spec, "conditions": conditions}
    data["summary"] = validate(data, mode)
    require(specification() == spec, "inputs changed")
    with final.open("xb") as f:
        f.write(gzip.compress(encode(data), mtime=0))
    print("Measured", mode, "in", final, flush=True)


def check_series(files, replay):
    sample = None
    traces = {}
    for path in files:
        body = gzip.decompress(path.read_bytes())
        data = json.loads(body)
        require(body == encode(data), "noncanonical timing data")
        require(
            data["runtime"]["inputs"] == specification()["inputs"], "source changed"
        )
        mode = data["series"]
        require(
            mode in (*SERIES, "smoke") and validate(data, mode) == data["summary"],
            "stored summary",
        )
        keys = [c["tape"] for c in data["conditions"]]
        if sample is None:
            sample = keys
        else:
            require(sample == keys, "tapes differ between sessions")
        for cond in data["conditions"]:
            for row in cond["runs"]:
                name = cond["tape"]["name"]
                k = (name, row["interval"])
                part = {
                    key: row[key]
                    for key in (
                        "interval",
                        "status",
                        "slots",
                        "certificate_sha256",
                        "plan_sha256",
                        "trace_chain",
                    )
                }
                require(
                    traces.setdefault(k, part) == part, "different timing certificates"
                )
        print("Timing identities agree for", mode, flush=True)
    if replay:
        for src in sample:
            name = src["name"]
            with tempfile.TemporaryDirectory(
                dir=ROOT / "build", ignore_cleanup_errors=True
            ) as td:
                folder = Path(td)
                require(generate(folder, name) == src, "regenerated tape differs")
                for m in PERIOD:
                    require(
                        traces[name, m] == run(folder, name, m, False),
                        "tag replay differs",
                    )
                    print(
                        "Checked generated tags and all implementations",
                        name,
                        m,
                        flush=True,
                    )


def main():
    # Private child path, created empty by run(). Never reuse an instrument log.
    if sys.argv[1:2] == ["--child"]:
        folder = Path(sys.argv[2]).resolve()
        require(
            (ROOT / "build") in folder.parents
            and folder.is_dir()
            and not any(folder.iterdir()),
            "new scratch directory required",
        )
        child(folder, sys.argv[3], sys.argv[4], "--unpaced" not in sys.argv)
        return
    from qpv.reproduce import verify_freeze

    ap = argparse.ArgumentParser(description=__doc__)
    branch = ap.add_mutually_exclusive_group(required=True)
    branch.add_argument("--measure", choices=(*SERIES, "smoke"))
    branch.add_argument("--check", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, help="audit directory under build/")
    ap.add_argument(
        "--replay",
        action="store_true",
        help="regenerate and verify the original tag bytes at disk speed",
    )
    a = ap.parse_args()
    verify_freeze()
    (ROOT / "build").mkdir(exist_ok=True)
    if not shutil.which("node"):
        ap.error("requires Node 18+")
    if a.measure or a.replay:
        size = 120_000_000 if a.measure == "smoke" else 5_000_000_000
        require(
            shutil.disk_usage(ROOT / "build").free > size, "insufficient scratch space"
        )
    if a.measure:
        if a.replay or not a.out or ROOT / "build" not in a.out.resolve().parents:
            ap.error("measure into a separate directory under build/")
        measure(a.measure, a.out)
    else:
        check_series(a.check, a.replay)


if __name__ == "__main__":
    main()
