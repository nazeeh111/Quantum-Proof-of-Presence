"""Audit the clock evidence and rebuild deterministic decisions without the pacing delay."""

import argparse
import gzip
import io
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, require, verify, wire
from scripts import paired_clock as clock
from scripts import paired_stats as stats


def natural(*times):
    require(
        all(type(t) is int and 0 <= t < (1 << 63) for t in times), "invalid timestamp"
    )


def ordered(*times):
    natural(*times)
    require(list(times) == sorted(times), "noncausal event order")


def timing(arm, row, limit, fast):
    require(arm == row["arm"] and row["status"] in ("TIMEOUT", "CROSSING"), "service")
    count = row["frames"]
    natural(count)
    require(
        1 <= count <= limit and count == len(row["pull_ns"]) == len(row["service_ns"]),
        "frame count",
    )
    if arm == "paper_endpoint" or row["status"] == "TIMEOUT":
        require(count == limit, "missing terminal block")
    startup = row["startup_ns"]
    require(len(startup) == 4 and len(row["cpu_ns"]) == 2, "stage fields")
    natural(*row["cpu_ns"], row["utc_elapsed_ns"])
    origin = row["origin_ns"]
    pub, receipt = row["published_ns"], row["receipt_ns"]
    ordered(row["spawned_ns"], *startup, origin, pub, receipt, row["exited_ns"])
    previous_read = startup[-1]
    previous_send = origin
    for j, (pull, service) in enumerate(
        zip(row["pull_ns"], row["service_ns"], strict=True), 1
    ):
        prompt, read = pull
        asked, sent, flushed = service
        ordered(previous_read, prompt, asked, sent, read, pub)
        ordered(previous_send, asked, sent, flushed, receipt)
        require(
            fast or sent >= origin + j * 1_000_000_000 + 27_000_000, "early release"
        )
        previous_read, previous_send = read, flushed
    for h in ("plan", "chain", "trace", "certificate"):
        require(re.fullmatch("[a-f0-9]{64}", row[h + "_sha256"]), "receipt digest")
    require(type(row["fallback"]) is bool, "calibration marker")


def folded(tape):
    """Independent folding table, one histogram per source packet for all arms."""
    import numpy as np

    table = np.array(
        [
            x + 2 * (u ^ v) + 4 * output
            for output in range(8)
            for v in (0, 1)
            for u in (0, 1)
            for x in (0, 1)
        ],
        dtype=np.uint8,
    )
    result = []
    for block in tape:
        require(len(block) == 250000, "source length")
        pixels = np.frombuffer(block, dtype=np.uint8)
        totals = np.bincount(pixels, minlength=64)
        require(len(totals) == 64, "unused packed bit")
        counts = [0] * 32
        for symbol, value in zip(table.tolist(), totals.tolist(), strict=True):
            counts[symbol] += value
        result.append((counts, digest(block)))
    return result


def rebuild(record, receipts, output=None):
    i, seed, blocks = record["index"], record["seed"], record["blocks"]
    if not receipts:
        return
    history, tape = clock.sample(seed, i, blocks)
    if not record.get("interrupted"):
        require(
            digest(history) == record["history_sha256"]
            and clock.tape_hash(tape) == record["tape_sha256"],
            "source changed",
        )
    plans, fallback = clock.fit_plans(
        history, clock.job_name(seed, i), "synthetic-150M-prior", blocks
    )
    source = folded(tape)
    if output is not None:
        output.mkdir(exist_ok=False, parents=True)
        (output / "history.json").write_bytes(history)
        with (output / "source.slots").open("xb") as raw:
            for packet in tape:
                raw.write(packet)
    for name, row in receipts.items():
        plan = plans[name]
        trace = io.BytesIO()
        cert = verify(plan, iter(source), trace)
        require(
            cert["max_total_standard_robustness"] == 480
            and cert["risk_denominator"] == 1 << 64
            and cert["plan"]["attempt"] == 1,
            "changed resources",
        )
        for key in ("frames", "status", "plan_sha256", "chain_sha256"):
            require(row[key] == cert[key], "decision mismatch " + key)
        require(fallback is row["fallback"], "fallback mismatch")
        require(digest(trace.getvalue()) == row["trace_sha256"], "trace mismatch")
        require(digest(wire(cert)) == row["certificate_sha256"], "certificate mismatch")
        if output is not None:
            d = output / name
            d.mkdir()
            (d / "plan").write_bytes(wire(plan))
            (d / "trace.jsonl").write_bytes(trace.getvalue())
            (d / "certificate.json").write_bytes(wire(cert))
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(ROOT / "check.py"),
                    str(d / "plan"),
                    str(d / "trace.jsonl"),
                    str(d / "certificate.json"),
                    "--pin",
                    row["plan_sha256"],
                    "--raw",
                    str(output / "source.slots"),
                ],
                check=True,
            )


def audit_row(r, seed, i, blocks, fast, regenerate, output=None):
    expected = clock.metadata(seed, i, blocks, fast)
    require(
        all(r[k] == v for k, v in expected.items() if k != "host"), "different design"
    )
    if r.get("interrupted"):
        require(
            r["interrupted"] is True
            and set(r) == set(expected) | {"interrupted", "partial"},
            "partial fields",
        )
        receipts = r["partial"]
        require(set(receipts) <= set(stats.ARMS), "unknown service")
    else:
        require(
            set(r)
            == set(expected)
            | {"arms", "history_sha256", "tape_sha256", "generation_ns"},
            "record fields",
        )
        natural(r["generation_ns"])
        receipts = r["arms"]
        require(set(receipts) == set(stats.ARMS), "incomplete request")
        for key in ("history_sha256", "tape_sha256"):
            require(re.fullmatch("[a-f0-9]{64}", r[key]), "source marker")
    starts = []
    for a in r["order"]:
        if a in receipts:
            timing(a, receipts[a], blocks, fast)
            starts.append(receipts[a]["spawned_ns"])
    ordered(*starts)
    if regenerate or output is not None:
        rebuild(r, receipts, output)


def read_archive(path):
    with gzip.open(path, "rb") as f:
        data = f.read(20_000_001)
    require(len(data) <= 20_000_000, "oversized archive")
    obj = json.loads(data)
    require(wire(obj) == data, "noncanonical archive")
    require(
        obj["protocol"]["mode"] == "study"
        and obj["protocol"]["freeze"] == clock.freeze(),
        "study revision drift",
    )
    return obj


def analyze(obj, regenerate=False, export=None, index=0):
    require(set(obj) == {"protocol", "records"}, "archive fields")
    p = obj["protocol"]
    control = p["mode"] != "study"
    require(p["mode"] in ("study", "timeout", "full-control", "paced-control"), "mode")
    data = obj["records"]
    require(len(data) == (1 if control else stats.N), "incomplete study")
    if export is not None:
        require(
            0 <= index < len(data) and not data[index].get("interrupted"),
            "choose a complete request",
        )
    if not control:
        require(p["freeze"] == clock.freeze(), "changed manifest")
    for i, r in enumerate(data):
        if not control:
            require(
                r["host"] == p["runtime"]
                or (r["host"] is None and r.get("interrupted")),
                "changed host",
            )
        audit_row(
            r,
            clock.SMOKE if control else clock.SEED,
            i,
            3 if p["mode"] == "timeout" else 240,
            p["mode"] == "full-control",
            regenerate,
            export if i == index else None,
        )
        if regenerate:
            print("regenerated", i, flush=True)
    if not control:
        return stats.inference(data)
    return {"control": p["mode"], "interrupted": data[0].get("interrupted", False)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path, help="campaign directory or public .json.gz")
    cli.add_argument(
        "--regenerate",
        action="store_true",
        help="recreate all sources, traces and certificates",
    )
    cli.add_argument(
        "--export",
        type=Path,
        help="fresh directory for an isolated raw check of one request",
    )
    cli.add_argument("--index", type=int, default=0)
    cli.add_argument(
        "--seal", type=Path, help="write a full study archive, forces regeneration"
    )
    args = cli.parse_args()
    if args.input.is_dir():
        header = json.loads((args.input / "mode.json").read_bytes())
        m = header["mode"]
        records = clock.records(
            args.input,
            stats.N if m == "study" else 1,
            clock.SEED if m == "study" else clock.SMOKE,
            3 if m == "timeout" else 240,
            m == "full-control",
        )
        obj = {"protocol": header, "records": records}
    else:
        obj = read_archive(args.input)
    report = analyze(
        obj, args.regenerate or args.seal is not None, args.export, args.index
    )
    if args.seal:
        require(
            obj["protocol"]["mode"] == "study" and args.input.is_dir(),
            "only seal full study",
        )
        with args.seal.open("xb") as f, gzip.GzipFile(
            filename="", fileobj=f, mode="wb", compresslevel=9, mtime=0
        ) as packed:
            packed.write(wire(obj))
        require(read_archive(args.seal) == obj, "round trip")
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
