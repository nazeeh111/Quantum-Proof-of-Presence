"""Reconcile a retained, unfinished software launch without inferring its stop.

No verifier call, certificate or replacement timing is produced. The raw
generator comparison verifies only the identified prefix of synthetic data.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import readiness as study

SOURCE = ROOT / "results/startup-interruption.json"
ARCHIVE = ROOT / "results/readiness.json.gz"
BLOCK = 5000
BYTES = BLOCK * 38
c, need = study.c, study.need
MARKER = {"index": 2, "mode": "early", "tape": "timeout"}


def recovered(src):
    """Use the operator's original spool and compare with the full source."""
    need(
        (src / "run.plan").read_bytes() == c.encode(c.plan("timeout", "20ms")),
        "plan identity",
    )
    for name in ("clock.json", "certificate.json", "unchecked.json"):
        need(not (src / name).exists(), "not the interrupted launch")
    stamp = src.parent.parent / "timeout-2.started"
    need(stamp.read_bytes() == c.encode(MARKER), "original marker")
    raw = src / "captured.raw"
    count, rem = divmod(raw.stat().st_size, BYTES)
    need(rem == 0 and 0 < count < 12000, "incomplete frame or complete input")
    with (
        raw.open("rb") as stream,
        (src / "trace.jsonl").open("rb") as trace,
        (src.parent / "input.tags").open("rb") as tape,
    ):
        full = hashlib.sha256()
        for i in range(count):
            chunk = stream.read(BYTES)
            need(chunk == tape.read(BYTES), "source and spool differ")
            full.update(chunk)
            row = trace.readline(65537)
            data = json.loads(row)
            need(row == c.encode(data) and data["first"] == i * BLOCK, "frame order")
            yield chunk, data["counts"], row
        need(trace.read(1) == b"" and stream.read(1) == b"", "extra data")
        for chunk in iter(lambda: tape.read(1024 * 1024), b""):
            full.update(chunk)
        need(
            full.hexdigest() == study.references()["timeout"]["tape"]["input_sha256"],
            "wrong full tape",
        )


def generated(n):
    import numpy as np

    need(np.__version__ == "2.3.5", "generator version")
    seed = c.SEEDS["timeout"]
    gen, times = [np.random.Generator(np.random.PCG64(x)) for x in (seed, seed + 100)]
    need(0 < n < 12000, "full or empty launch")
    for second in range((n + 49) // 50):
        # The all-zero branch has no active-distribution input.
        data, bits = c.make_second(second, True, gen, times, None)
        for j in range(min(50, n - 50 * second)):
            sl = bits[j * BLOCK : (j + 1) * BLOCK]
            yield (
                data[j * BYTES : (j + 1) * BYTES],
                np.bincount(sl, minlength=32).tolist(),
                None,
            )


def summary(chunks):
    plan = c.encode(c.plan("timeout", "20ms"))
    raw = hashlib.sha256()
    transcript = hashlib.sha256()
    count = 0
    for chunk, hist, given in chunks:
        need(
            len(chunk) == BYTES
            and len(hist) == 32
            and all(type(x) is int and 0 <= x <= BLOCK for x in hist)
            and sum(hist[:4]) == BLOCK
            and sum(hist[4:]) == 0,
            "all-zero frame",
        )
        frame = c.encode(
            {
                "first": count * BLOCK,
                "counts": hist,
                "choice": 0,
                "packed_sha256": c.digest(chunk),
            }
        )
        need(given is None or given == frame, "different recorded trace")
        raw.update(chunk)
        transcript.update(frame)
        count += 1
    need(0 < count < 12000, "prefix only")
    return {
        "meaning": "Incomplete synthetic launch. No observed decision or publication time. Never a replacement attempt.",
        "marker": MARKER,
        "full_source_sha256": study.references()["timeout"]["tape"]["input_sha256"],
        "plan_sha256": c.digest(plan),
        "frames": count,
        "slots": count * BLOCK,
        "raw_bytes": count * BYTES,
        "raw_sha256": raw.hexdigest(),
        "trace_sha256": transcript.hexdigest(),
    }


def validate(record, archive):
    # The incomplete launch and absent pair are explicit negative evidence.
    group = archive["conditions"][2]
    need(
        group["name"] == "timeout"
        and group["rows"][2] == {"mode": "early", "incomplete": True}
        and group["summary"]["pairs"][1] is None,
        "changed unresolved launch",
    )
    need(
        record["marker"] == MARKER
        and record["frames"] == 10543
        and record["slots"] == 10543 * BLOCK
        and record["raw_bytes"] == 10543 * BYTES
        and record["plan_sha256"] == c.digest(c.encode(c.plan("timeout", "20ms")))
        and record["full_source_sha256"] == group["tape"]["input_sha256"],
        "prefix identity",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--replay", action="store_true")
    modes.add_argument(
        "--original", type=Path, help="original unfinished spool directory"
    )
    args = parser.parse_args()
    if args.original:
        print(json.dumps(summary(recovered(args.original)), indent=2))
        return
    record = json.loads(SOURCE.read_bytes())
    validate(record, study.unpack(ARCHIVE))
    if args.replay:
        need(
            summary(generated(record["frames"])) == record,
            "different interrupted prefix",
        )
        print(
            "Recreated the retained 10543-frame partial trace without completing the launch."
        )
    else:
        print(
            "Checked the identity of the interrupted launch and the unavailable pair."
        )


if __name__ == "__main__":
    main()
