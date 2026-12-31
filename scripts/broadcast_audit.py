"""One offline audit for the broadcast tests. Never launch a new timed job."""

import argparse
import os
import subprocess
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bits_check
import channel_check
import check
import portfolio_check
import visibility_check
from scripts import pilot_control, visibility_study
from scripts.memory_records import need

PAIR_HASH = "8766dfdfc0227b6373fa9d15107ea3c61c7b79ccffcb29fe81c58c8531c5e865"


def paired():
    """Validate the sealed archive and recount by deriving both choices separately."""
    import gzip
    import hashlib
    import json

    path = visibility_study.RESULT
    with gzip.open(path, "rb") as f:
        blob = f.read(1500001)
    need(
        len(blob) <= 1500000 and hashlib.sha256(blob).hexdigest() == PAIR_HASH,
        "paired archive pin",
    )
    result = visibility_study.archive(blob)
    rows = json.loads(blob)["roster"]
    joint = set(range(70000, 70064))
    for c, (law, cut) in enumerate((("finite", 600000), ("fog", 16700000))):
        days = [r["pair"][c] for r in rows]
        stats = result[law]
        chosen = 0
        for mode in ("original", "contrast", "D", "P", "F"):
            slots = []
            for i, r in enumerate(days, 70000):
                _, n, k = r["selection"]
                h = r["hits"]
                if mode == "original":
                    point = h[int(r["disagreements"] * 400 >= 12500 * 93)]
                elif mode == "contrast":
                    use = n == 5900 and k <= 340
                    chosen += int(use)
                    point = h[0 if use else 2]
                    if not 0 < point <= cut:
                        joint.discard(i)
                else:
                    point = h["DPF".index(mode)]
                slots.append(point)
            times = sorted(z or 60000001 for z in slots)
            rank = times[62]
            mean = F(sum(min(x, 60000000) for x in times), 16000000)
            need(
                stats["arms"][mode]
                == {
                    "in_time": sum(x <= cut for x in times),
                    "timeouts": sum(x > 60000000 for x in times),
                    "rank63": rank if rank <= 60000000 else None,
                    "restricted_mean_seconds": str(mean),
                },
                "paired statistics",
            )
        need(
            chosen == stats["choices_D"] and stats["deadline"] == cut,
            "pilot frequencies",
        )
    need(
        len(joint) == result["joint"] == 64
        and result["paired_interval_ppm"] == [943990, 1000000],
        "joint frequency",
    )
    need(40 * 943990**64 < 1000000**64 < 40 * 943991**64, "exact two-sided interval")
    return result, rows


def audit(full=False):
    os.chdir(ROOT)
    for name, program in (
        ("broadcast-design", channel_check),
        ("ordered-pilot", channel_check),
        ("portfolio", portfolio_check),
        ("visibility", visibility_check),
        ("pilot-bits", bits_check),
    ):
        p, _ = check.single(ROOT / "data" / (name + ".json"))
        program.verify(p)
    print("Verified channel, pilot, portfolio, visibility and individual-query bounds.")
    pilot_control.control()
    result, _ = paired()
    print("Recounted 64 paired controls with a 95% interval of [0.943990, 1].")
    for name in ("finite", "fog"):
        v = result[name]["arms"]
        print(
            name,
            "in time out of 64   contrast",
            v["contrast"]["in_time"],
            "original",
            v["original"]["in_time"],
        )

    sys.stdout.flush()

    def run(*args, science=False):
        subprocess.run(
            [sys.executable, "-IB" if science else "-IBS", *args], check=True
        )

    run("scripts/memory_math.py")
    run("scripts/broadcast_report.py", "--replay", "10000")
    run("scripts/channel.py", "learn", "--demo")
    run("scripts/pilot_bits.py", "--simulate", "normal")
    run(
        "scripts/pilot_bits.py",
        "adaptive",
        "--minimax",
        "--price",
        "50",
        "--simulate",
        "normal",
    )
    if full:
        run("scripts/broadcast_report.py", "--all-prefixes", "--full", science=True)
        run(
            "scripts/visibility_study.py",
            "--verify",
            str(visibility_study.RESULT),
            science=True,
        )
    print(
        "Broadcast audit passed. No hardware acquisition or repeat of the host calendar."
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument(
        "--full",
        action="store_true",
        help="also regenerate all 42.24 billion synthetic slots and the 320 prefixes, requires NumPy 2.3.5, a C compiler and hours",
    )
    args = ap.parse_args()
    try:
        audit(args.full)
    except (
        ValueError,
        TypeError,
        OSError,
        KeyError,
        ArithmeticError,
        IndexError,
        subprocess.CalledProcessError,
    ) as error:
        sys.exit("REJECTED " + str(error))
