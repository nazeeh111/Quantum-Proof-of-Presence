"""Synthetic component timing, separate from the frozen cost model."""

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.bench import packed_fixture
from qpv.core import require, wire
from qpv.design import GATES, RATE, plan
from qpv.lab import TAG, convert, fast_convert


def sample(fn, *args):
    wall = time.perf_counter_ns()
    cpu = time.process_time_ns()
    value = fn(*args)
    return dict(
        wall=(time.perf_counter_ns() - wall) * 1e-9,
        process=(time.process_time_ns() - cpu) * 1e-9,
    ), value


def test(work, rounds):
    times = {"tag_numpy": [], "checker_numpy": [], "serial": [], "concurrent": []}
    tags = b"".join(
        TAG.pack(
            i,
            i % 2,
            (i // 2) % 2,
            (i // 4) % 2,
            0,
            int(i % 91 == 0),
            int(i % 91 == 0),
            1291000,
            1429100,
            1738800,
            1874500,
            -1 if i % 11 == 0 else 2340123,
            2209500 + i % 2,
        )
        for i in range(RATE)
    )
    expected = convert(tags, 0, GATES)
    records = packed_fixture(np.random.default_rng(160919))
    raw = work / "synthetic.bin"
    raw.write_bytes(records * 21)
    source = work / "plan.json"
    source.write_bytes(
        wire(
            plan(
                expected_slots=21 * RATE,
                evidence="packed-replay",
                source="synthetic-io-control",
            )
        )
    )
    for i in range(rounds):
        elapsed, out = sample(fast_convert, tags, 0, GATES)
        require(expected == out, "array gate divergence")
        times["tag_numpy"].append(elapsed)
        elapsed, syms = sample(check.array_symbols, tags, 0, GATES["gates_ps"])
        require(
            len(syms) == RATE
            and all(
                s == (b & 1) + 2 * (((b >> 1) ^ (b >> 2)) & 1) + 4 * (b >> 3)
                for b, s in zip(expected, syms, strict=True)
            ),
            "array checker divergence",
        )
        times["checker_numpy"].append(elapsed)
        outputs = []
        for label in (
            ["serial", "concurrent"] if i % 2 == 0 else ["concurrent", "serial"]
        ):
            dest = work / f"{i}-{label}"
            cmd = [sys.executable, "-m", "qpv", str(source), str(raw), str(dest)]
            if label == "concurrent":
                cmd.append("--parallel")
            start = time.perf_counter_ns()
            subprocess.run(cmd, check=True, cwd=ROOT, stdout=subprocess.DEVNULL)
            if label == "serial":
                subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "check.py",
                        str(source),
                        str(dest / "trace.jsonl"),
                        str(dest / "certificate.json"),
                        "--raw",
                        str(raw),
                    ],
                    check=True,
                    cwd=ROOT,
                    stdout=subprocess.DEVNULL,
                )
            times[label].append((time.perf_counter_ns() - start) * 1e-9)
            outputs.append((dest / "certificate.json").read_bytes())
        require(outputs[0] == outputs[1], "independent implementations disagree")
        print("completed pair", i + 1, flush=True)
    return dict(
        units="seconds",
        scope="21 unpaced synthetic packed blocks per process pair. Array gate costs per 250000 slots. Concurrent includes raw copying.",
        samples=times,
        medians={
            k: statistics.median(s["wall"] if isinstance(s, dict) else s for s in v)
            for k, v in times.items()
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as tmp:
        report = test(Path(tmp), args.rounds)
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        print(report["medians"])
