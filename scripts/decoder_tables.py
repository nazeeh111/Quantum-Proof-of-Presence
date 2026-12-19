"""Regenerate the unpaced, paired producer comparison from the raw run summaries."""

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import decoder_study as study
from scripts.cadence import encode, require

SOURCE = ROOT / "results/decoder.json"
OUT = ROOT / "docs/decoder-results.md"
NAMES = {"active": "Active", "zero": "All zero"}
MODES = ("numpy", "native")
NS = 1_000_000_000
MED = statistics.median


def hashes(*values):
    require(all(re.fullmatch("[0-9a-f]{64}", x) for x in values), "record digest")


def times(row, child=True):
    cpu = "children_cpu_ns" if child else "cpu_ns"
    for key in ("elapsed_ns", cpu):
        require(type(row[key]) is int and row[key] > 0, "positive integer clock")


def read(raw):
    data = json.loads(raw)
    require(encode(data) == raw, "noncanonical measurement")
    study.validate(data)
    require(not data["smoke"] and data["numpy"] == "2.3.5", "wrong deployment")
    require(type(data["build_load_ns"]) is int, "compiler duration")
    inputs = set()
    for item in data["conditions"]:
        tape = item["tape"]
        hashes(tape["input_sha256"], tape["plan_sha256"])
        inputs.add(tape["input_sha256"])
        require(
            type(tape["consumed"]) is int and tape["consumed"] <= 60_000_000,
            "duration",
        )
        for sample in item["prepared"]:
            hashes(sample["result_sha256"])
            for m in MODES:
                times(sample[m], False)
        for row in item["runs"]:
            receipt = row["result"]
            hashes(receipt["trace"], receipt["certificate"], receipt["registration"])
            require(type(receipt["consumed"]) is int, "whole slots")
            for part in (row, row["later_job_check"], *row["stages"].values()):
                times(part)
    require(len(inputs) == 2, "reused tape")
    return data


def paired(rows, metric, separate=False):
    """Pair adjacent runs by label. Preserve the sign under reversed launch order."""
    require(len(rows) == 4, "need both pairs")
    values = []
    for i in (0, 2):
        pair = {r["mode"]: r for r in rows[i : i + 2]}
        require(set(pair) == set(MODES), "unmatched pair")
        if separate:
            pair = {m: r["later_job_check"] for m, r in pair.items()}
        values.append(pair["numpy"][metric] - pair["native"][metric])
    return values


def prepared(item):
    """Ratios are paired within each second, before summarization."""
    for block in study.BLOCKS:
        samples = [s for s in item["prepared"] if s["block"] == block]
        for metric in ("cpu_ns", "elapsed_ns"):
            pairs = [[s[m][metric] for m in MODES] for s in samples]
            ratios = [a / b for a, b in pairs]
            yield {
                "block": block,
                "kind": "CPU" if metric == "cpu_ns" else "Wall",
                "ms": [MED(v) / 1e6 for v in zip(*pairs)],
                "median": MED(ratios),
                "span": (min(ratios), max(ratios)),
                "wins": sum(a > b for a, b in pairs),
            }


def sec(x):
    return f"{x / NS:.3f}"


def markdown(data):
    lines = [
        "# Does faster decoding shorten a checked job?",
        "",
        (
            "This [paired study](native-design.md) used synthetic time tags on one loaded host. "
            "The [measurement plan](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/4ce5dd7c06b2191245b24b2ff2daa433bc47cbfb) "
            "preceded the full runs. The choice of 20 ms blocks followed the first series of "
            "[clocked measurements](host-measurements.md). Both decoders processed the same bytes "
            "in order, with the same fixed score, 480-unit allowance, risk and independent checker. "
            "This experiment reads a file as quickly as possible. It measures neither a physical "
            "acquisition nor a change in honest success."
        ),
        "",
        "## Paired deployment costs",
        "",
        (
            "Each row reports NumPy minus native in seconds. Positive values favor the native "
            "producer. Both launches in a pair use a new registration and fresh processes. "
            "Wall time ends after the independent checker has finished and the collector has exited. "
            "Child CPU time includes both paths of the pipeline. An additional check against "
            "the original tape is outside the deployment interval."
        ),
        "",
        "| Tape | Decision | Slots | Clock | Pair 1 | Pair 2 | Median | Range |",
        "|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for case in data["conditions"]:
        tape = case["tape"]
        for key, label in (("elapsed_ns", "Wall"), ("children_cpu_ns", "CPU")):
            a, b = values = paired(case["runs"], key)
            lines.append(
                f"| {NAMES[case['name']]} | {tape['status']} | {tape['consumed']:,} | {label} | "
                f"{sec(a)} | {sec(b)} | {sec(MED(values))} | {sec(min(values))} to {sec(max(values))} |"
            )
    lines += [
        "",
        (
            "A timeout has infinite acceptance time. Its measured duration counts only the cost "
            "of reaching the end of the recording. These are two pairs for each of two fixed "
            "recordings. They describe run-to-run variation on this host and do not support "
            "a significance test or a population estimate."
        ),
        "",
        "## Fresh processes in launch order",
        "",
        (
            "All entries are seconds. Collection includes compiling and loading the C library "
            "on each native launch, the producer, the unmodified concurrent NumPy checker, "
            "closure and exit. Total includes the gaps between commands as well. The last column "
            "times a subsequent fresh job audit against the original recording."
        ),
        "",
        "| Tape | Launch | Producer | Register | Reserve | Collect | Total wall | Child CPU | Later audit |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for case in data["conditions"]:
        for i, row in enumerate(case["runs"], 1):
            fields = [
                NAMES[case["name"]],
                str(i),
                "NumPy" if row["mode"] == "numpy" else "Native",
                *[
                    sec(row["stages"][k]["elapsed_ns"])
                    for k in ("registration", "reservation", "collection")
                ],
                sec(row["elapsed_ns"]),
                sec(row["children_cpu_ns"]),
                sec(row["later_job_check"]["elapsed_ns"]),
            ]
            lines.append("| " + " | ".join(fields) + " |")
    lines += [
        "",
        "## Prepared decoding and hashing",
        "",
        (
            "The first twelve seconds of each recording give twelve within-second pairs per block size. "
            "For each input second both producers validate 250,000 slots, apply the gates, count "
            "outcomes and hash the bytes in memory. They process either one large block or 50 short blocks. "
            "The first block size and the second reverse the order of the two implementations. "
            "All matched block counts and hashes must agree."
        ),
        "",
        (
            "Durations are medians in milliseconds per second of input. The ratio column takes "
            "the median of twelve NumPy/native ratios. A value above one favors native. "
            "The last column counts the pairs with strictly lower native cost."
        ),
        "",
        "| Tape | Slots per block | Clock | NumPy ms | Native ms | Ratio | Ratio range | Lower in 12 |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for case in data["conditions"]:
        for info in prepared(case):
            a, b = info["ms"]
            lo, hi = info["span"]
            lines.append(
                f"| {NAMES[case['name']]} | {info['block']:,} | {info['kind']} | {a:.3f} | {b:.3f} | "
                f"{info['median']:.2f} | {lo:.2f} to {hi:.2f} | {info['wins']} |"
            )
    lines += [
        "",
        (
            f"The initial prepared build and load took {sec(data['build_load_ns'])} s. "
            "It is excluded from the per-second measurements. Preloading the library for a "
            "persistent collector would require a separate deployment measurement."
        ),
        "",
        (
            f"The host ran {data['system']} on {data['machine']}, Python {data['python']}, NumPy "
            f"{data['numpy']} and {data['compiler']}. The four-worker numerical reproduction was "
            "running. Process competition, operating system scheduling and filesystem caches were uncontrolled."
        ),
        "",
        "## Reproduction",
        "",
        (
            "The [run summaries](../results/decoder.json) contain the ordered samples, tape digests, "
            "prefix decisions, trace commitments and certificate hashes. Rebuild this table with "
            "the first command. The second regenerates all input bytes, compares the prepared digests "
            "and replays a checked job per decoder on each tape. It uses NumPy 2.3.5, a POSIX host, "
            "a C11 compiler and at least 5 GB of free scratch space. The original clocks are observations."
        ),
        "",
        "~~~sh",
        "python3 -I scripts/decoder_tables.py --check",
        "python3 -I scripts/decoder_study.py --check results/decoder.json --replay",
        "~~~",
        "",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    report = markdown(read(SOURCE.read_bytes()))
    if args.check:
        require(report.encode() == OUT.read_bytes(), "stale decoder analysis")
        print("Verified 48 prepared pairs and 8 checked deployments")
    else:
        OUT.write_text(report)


if __name__ == "__main__":
    main()
