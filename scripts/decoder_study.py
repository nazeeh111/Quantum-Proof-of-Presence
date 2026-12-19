"""Prepared CPU and unpaced job measurements for the optional time-tag decoder.

Use --measure build/decoder or --measure build/dry --smoke. The measurement
is supplementary. No input from an instrument or connection to a network.
"""

import argparse
import hashlib
import json
import platform
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import native_gate
from qpv.core import digest, histogram, require, wire
from qpv.lab import fast_convert
from scripts import cadence
from scripts import power as pw

RATE = 250000
SEED = {"active": 70134001, "zero": 70134002, "smoke": 70134003}
METHODS = ["numpy", "native"]
CLOCK = time.perf_counter_ns
CPU = time.process_time_ns
BLOCKS = (RATE, 5000)
RUNTIME_BUDGET_MS = 1_800_000
INPUTS = [
    "docs/native-design.md",
    "native/tags.c",
    "native_gate.py",
    "station.py",
    "check_job.py",
    "scripts/decoder_study.py",
    "scripts/cadence.py",
    "data/freeze.sha256",
    "scripts/power.py",
    "math/power.json",
    "math/deadline.json",
    "math/deadline-20ms.plan",
]


def load():
    return {f: digest((ROOT / f).read_bytes()) for f in INPUTS}


def job(name):
    p = cadence.plan("smoke" if name == "smoke" else "clean", "20ms")
    p["job"] = "synthetic-unpaced-" + name
    p["source"] = "synthetic-generated-tags"
    return p


def tape(path, name):
    import numpy as np

    require(np.__version__ == "2.3.5", "use NumPy 2.3.5")
    j = np.array(pw.REF["estimate"], dtype="int64").copy()
    for i, k, add in pw.DATA["reference_edits"]:
        j[i, k] += add
    require(j.min() > 0 and np.all(j.sum(axis=1) == pw.UNIT), "joint law")
    cut = j.cumsum(axis=1)
    gen, times = [
        np.random.Generator(np.random.PCG64(SEED[name] + s)) for s in (0, 100)
    ]
    ticks, gate = cadence.expected("clean", "20ms")
    sha = hashlib.sha256()
    score = 0
    crossing = None
    with path.open("xb") as f:
        for sec in range(2 if name == "smoke" else 240):
            buf, symbols = cadence.make_second(sec, name != "active", gen, times, cut)
            f.write(buf)
            sha.update(buf)
            for off in range(0, RATE, 5000):
                counts = np.bincount(symbols[off : off + 5000], minlength=32).tolist()
                score += sum(a * b for a, b in zip(counts, ticks, strict=True))
                if score >= gate and crossing is None:
                    crossing = sec * RATE + off + 5000
    if name != "active":
        require(crossing is None, "control crossed")
    return {
        "seed": SEED[name],
        "input_sha256": sha.hexdigest(),
        "plan_sha256": digest(wire(job(name))),
        "consumed": crossing or job(name)["expected_slots"],
        "status": "CROSSING" if crossing else "TIMEOUT",
    }


def prepared(path, plan, decoder):
    def decode(data, n, block, mode):
        # The 38-byte blocks have contiguous global slot indices.
        values = []
        for off, raw in enumerate(data):
            first = n * RATE + off * block
            if mode == "numpy":
                freq = histogram(fast_convert(raw, first, plan["geometry"]))
            else:
                freq = decoder.histogram(raw, first, plan["geometry"]["gates_ps"])
            values.append((freq, digest(raw)))
        return values

    samples = []
    with path.open("rb") as f:
        for j in range(min(12, plan["expected_slots"] // RATE)):
            second = f.read(RATE * 38)
            require(len(second) == RATE * 38, "short second")
            for i, block in enumerate(BLOCKS):
                data = [
                    second[k : k + block * 38]
                    for k in range(0, len(second), block * 38)
                ]
                if not j:
                    for m in METHODS:
                        decode(data, j, block, m)
                ordered = METHODS if (i + j) % 2 == 0 else METHODS[::-1]
                sample = {"second": j, "block": block, "order": ordered}
                counts = []
                for mode in ordered:
                    begin, cpu = CLOCK(), CPU()
                    got = decode(data, j, block, mode)
                    cost, end = CPU() - cpu, CLOCK() - begin
                    sample[mode] = {"cpu_ns": cost, "elapsed_ns": end}
                    counts.append(got)
                require(counts[0] == counts[1], "gate mismatch")
                sample["result_sha256"] = digest(wire(counts[0]))
                samples.append(sample)
    return samples


def child_cpu():
    t = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round(1e9 * (t.ru_utime + t.ru_stime))


def launch(script, *args, stream=None):
    cmd = [sys.executable, "-I", str(ROOT / script), *map(str, args)]
    cpu, t0 = child_cpu(), CLOCK()
    p = subprocess.run(
        cmd,
        cwd=ROOT,
        stdin=stream if stream is not None else subprocess.DEVNULL,
        capture_output=True,
        check=False,
    )
    stamp = {"elapsed_ns": CLOCK() - t0, "children_cpu_ns": child_cpu() - cpu}
    if p.returncode:
        raise RuntimeError("command failed: " + p.stdout.decode() + p.stderr.decode())
    return json.loads(p.stdout), stamp


def cold(name, mode, d, source):
    original = source.parent
    template, reg, events = [d / k for k in ("plan", "registration", "log")]
    template.write_bytes(wire(job(name)))
    stages = {}
    cpu, start = child_cpu(), CLOCK()
    entry, stages["registration"] = launch(
        "station.py",
        "register",
        template,
        reg,
        "--starts-ps",
        0,
        "--duration-ms",
        RUNTIME_BUDGET_MS,
    )
    pin = entry["registration_sha256"]
    call = [reg, events, "--pin", pin, "--attempt", 1]
    res, stages["reservation"] = launch("station.py", "reserve", *call, "--head", pin)
    flags = ["--native"] if mode == "native" else []
    with source.open("rb") as f:
        row, stages["collection"] = launch(
            "station.py",
            "collect",
            *call,
            "--reservation",
            res["reserved_sha256"],
            "--arrays",
            *flags,
            stream=f,
        )
        elapsed = CLOCK() - start
        cost = child_cpu() - cpu
        used = f.tell()
    full, third = launch(
        "check_job.py",
        reg,
        events,
        "--pin",
        pin,
        "--head",
        row["head_sha256"],
        "--raw",
        original,
        "--arrays",
    )
    (item,) = full["attempts"]
    require(used == 38 * item["consumed"] and row["status"] == item["status"], "prefix")
    return {
        "mode": mode,
        "stages": stages,
        "elapsed_ns": elapsed,
        "children_cpu_ns": cost,
        "later_job_check": third,
        "result": {
            "status": row["status"],
            "consumed": item["consumed"],
            "trace": item["chain_sha256"],
            "certificate": row["certificate_sha256"],
            "registration": pin,
        },
    }


def order(name):
    if name == "smoke":
        return METHODS
    m = METHODS if name == "active" else METHODS[::-1]
    return m + m[::-1]


def validate(data):
    require(data["inputs"] == load(), "changed decoder inputs")
    require(type(data["smoke"]) is bool and data["build_load_ns"] > 0, "scope")
    names = ["smoke"] if data["smoke"] else ["active", "zero"]
    require([x["name"] for x in data["conditions"]] == names, "missing conditions")
    for case in data["conditions"]:
        name = case["name"]
        target = case["tape"]
        require(
            target["seed"] == SEED[name]
            and target["plan_sha256"] == digest(wire(job(name))),
            "changed source",
        )
        require(
            target["status"] in ("TIMEOUT", "CROSSING")
            and target["consumed"] > 0
            and target["consumed"] % 5000 == 0
            and target["consumed"] <= job(name)["expected_slots"],
            "stopping point",
        )
        if name != "active":
            require(target["status"] == "TIMEOUT", "control decision")
        if target["status"] == "TIMEOUT":
            require(target["consumed"] == job(name)["expected_slots"], "short timeout")
        require([row["mode"] for row in case["runs"]] == order(name), "unpaired study")
        n = 2 if data["smoke"] else 12
        require(len(case["prepared"]) == n * 2, "prepared count")
        for k, sample in enumerate(case["prepared"]):
            j, i = divmod(k, 2)
            require(
                sample["block"] == BLOCKS[i]
                and sample["second"] == j
                and sample["order"] == (METHODS if (i + j) % 2 == 0 else METHODS[::-1]),
                "prepared order",
            )
            require(
                all(
                    sample[m][k] > 0 for m in METHODS for k in ("cpu_ns", "elapsed_ns")
                ),
                "duration",
            )
        for row in case["runs"]:
            r = row["result"]
            require(r == case["runs"][0]["result"], "different matched receipts")
            require(
                all(r[k] == target[k] for k in ("status", "consumed")), "wrong decision"
            )
            require(
                set(row["stages"]) == {"registration", "reservation", "collection"}
                and all(
                    row[metric] >= sum(d[metric] for d in row["stages"].values()) > 0
                    and row["later_job_check"][metric] > 0
                    for metric in ("elapsed_ns", "children_cpu_ns")
                ),
                "clock accounting",
            )


def measure(base, smoke):
    import numpy as np

    require(
        shutil.disk_usage(ROOT / "build").free
        > (100_000_000 if smoke else 5_000_000_000),
        "scratch capacity",
    )
    base.mkdir(exist_ok=False)
    data = {
        "scope": "Synthetic, unpaced local throughput. No acquisition, transport or honest power inference.",
        "inputs": load(),
        "smoke": smoke,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "compiler": subprocess.check_output(
            ["cc", "--version"], text=True
        ).splitlines()[0],
        "system": sys.platform,
        "machine": platform.machine(),
        "conditions": [],
    }
    cadence.save(base / "inputs.json", data)
    started = CLOCK()
    with native_gate.compiled() as decoder:
        data["build_load_ns"] = CLOCK() - started
        for name in ["smoke"] if smoke else ["active", "zero"]:
            with tempfile.TemporaryDirectory(
                dir=ROOT / "build", ignore_cleanup_errors=True
            ) as tmp:
                folder = Path(tmp)
                path = folder / "attempt-01.raw"
                condition = {"name": name, "tape": tape(path, name)}
                print(name, condition["tape"], flush=True)
                condition["prepared"] = prepared(path, job(name), decoder)
                cadence.save(base / (name + "-prepared.json"), condition)
                rows = []
                for i, method in enumerate(order(name)):
                    cadence.save(base / f"{name}-{i}.started", {"method": method})
                    with tempfile.TemporaryDirectory(
                        dir=ROOT / "build", ignore_cleanup_errors=True
                    ) as t:
                        row = cold(name, method, Path(t), path)
                    cadence.save(base / f"{name}-{i}.json", row)
                    print(
                        name,
                        method,
                        row["elapsed_ns"],
                        row["result"]["status"],
                        flush=True,
                    )
                    rows.append(row)
                condition["runs"] = rows
                data["conditions"].append(condition)
    validate(data)
    cadence.save(base / "performance.json", data)
    return data


def replay(data):
    """Recreate both gates and the admitted bytes. Historical wall clocks cannot be regenerated."""
    with native_gate.compiled() as decoder:
        for condition in data["conditions"]:
            name = condition["name"]
            with tempfile.TemporaryDirectory(
                dir=ROOT / "build", ignore_cleanup_errors=True
            ) as td:
                path = Path(td) / "attempt-01.raw"
                require(
                    tape(path, name) == condition["tape"], "input or decision mismatch"
                )
                again = prepared(path, job(name), decoder)
                require(
                    [r["result_sha256"] for r in again]
                    == [r["result_sha256"] for r in condition["prepared"]],
                    "prepared blocks changed",
                )
                for method in METHODS:
                    with tempfile.TemporaryDirectory(
                        dir=ROOT / "build", ignore_cleanup_errors=True
                    ) as log:
                        row = cold(name, method, Path(log), path)
                        require(
                            row["result"] == condition["runs"][0]["result"],
                            "certificate differs on replay",
                        )
                print("Replayed one checked job per decoder on", name, flush=True)


def summarize(data):
    for item in data["conditions"]:
        print(item["name"], "launches", len(item["runs"]))
        for block in BLOCKS:
            rows = [r for r in item["prepared"] if r["block"] == block]
            for metric in ("cpu_ns", "elapsed_ns"):
                ratio = statistics.median(
                    r["numpy"][metric] / r["native"][metric] for r in rows
                )
                print(block, metric, "median NumPy / native", round(ratio, 3))
        for k in range(0, len(item["runs"]), 2):
            pair = {r["mode"]: r for r in item["runs"][k : k + 2]}
            print(
                "paired elapsed savings (s)",
                round(
                    (pair["numpy"]["elapsed_ns"] - pair["native"]["elapsed_ns"]) / 1e9,
                    6,
                ),
            )


def main():
    from qpv.reproduce import verify_freeze

    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--measure", type=Path)
    group.add_argument("--check", type=Path)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument(
        "--replay",
        action="store_true",
        help="with --check, regenerate tapes and recompute both decoder results",
    )
    a = ap.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    verify_freeze()
    if a.measure:
        require(not a.replay, "use --replay only with --check")
        path = a.measure.resolve()
        require(ROOT / "build" in path.parents, "use a fresh path in build/")
        obj = measure(path, a.smoke)
    else:
        require(not a.smoke, "check uses the stored scope")
        obj = json.loads(a.check.read_bytes())
        validate(obj)
        if a.replay:
            require(
                shutil.disk_usage(ROOT / "build").free
                > (100_000_000 if obj["smoke"] else 5_000_000_000),
                "scratch capacity",
            )
            replay(obj)
    summarize(obj)


if __name__ == "__main__":
    main()
