"""Reserved-setting offline examples. The default data are manufactured controls."""

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import setting
from qpv.core import digest, parse, require, wire


def constructed(plan, kind):
    """Fill a near miss with two deliberately biased setting codes. No physical claim."""
    weights, _, gate = setting.rules(plan)
    n = plan["early_slots"] - 3
    target = gate - 690_000_000_000_000
    k = (target - n * weights[3]) // (weights[0] - weights[3])
    require(
        0 < k < n and setting.select(k * weights[0] + (n - k) * weights[3], gate) == 29,
        "control",
    )
    yield bytes(k)
    yield bytes([3]) * (n - k)
    yield bytes(3) if kind == "win" else bytes([3]) * 3
    # Counts for the four setting pairs with all replies zero. The two
    # suffixes differ by exactly one log tick after retaining the same loss.
    # Leave a full unused suffix on the early crossing as well.
    suffix = (
        (2632, 2727197, 16420883, 4989574)
        if kind == "timeout"
        else (760, 167840, 19109439, 4862247)
    )
    require(sum(suffix) == setting.SLOTS - n - 3, "control suffix")
    for symbol, count in enumerate(suffix):
        yield bytes([symbol]) * count


def prepare(a):
    if a.source:
        from scripts import recorded_replay

        data, raw = recorded_replay.derive(a.source.resolve())
        require(wire(data) == wire(recorded_replay.recorded()), "signed source drift")
        return (
            "signed-xy-offline",
            "Colorado-duplicated-B-synthetic-U",
            raw["recorded"],
        )
    if a.sample is not None:
        from scripts import fixed_clock

        require(0 <= a.sample <= 10**6, "example index")
        return (
            f"synthetic-{a.sample}",
            "model-P-PCG64-42545259",
            fixed_clock.source(0x42545259, a.sample, 240),
        )
    return ("control-" + a.control, "constructed-biased-settings", None)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--control", choices=("win", "recover", "timeout"), default="win"
    )
    group.add_argument(
        "--sample", type=int, help="simulated P stream index, requires NumPy 2.3.5"
    )
    group.add_argument(
        "--source", type=Path, help="signed CURBy inputs using the frozen transfer"
    )
    p.add_argument(
        "--export",
        type=Path,
        help="fresh directory to keep plan, consumed prefix, trace and certificate",
    )
    a = p.parse_args()
    job, source, frames = prepare(a)
    base = ROOT / "build"
    base.mkdir(exist_ok=True)
    if a.export is None:
        root = Path(tempfile.mkdtemp(dir=base, prefix="xy-"))
    else:
        root = a.export
        root.mkdir(parents=True, mode=0o700)
    plan = setting.template(job, source)
    spec = root / "registered.json"
    spec.write_bytes(wire(plan))
    pin = digest(wire(plan))
    print(source, "offline replay. Plan pin", pin, flush=True)
    out = root / "checked"
    with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as tmp:
        tape = Path(tmp) / "offered.slots"
        with tape.open("xb") as f:
            for packet in (
                frames if frames is not None else constructed(plan, a.control)
            ):
                f.write(packet)
        require(tape.stat().st_size == setting.SLOTS, "incomplete example")
        result = setting.run(spec, tape, out, root / "spent.sqlite", pin)
    with (out / "trace.jsonl").open("rb") as f:
        (draw,) = [parse(row) for row in f if b'"winning"' in row]
    if frames is None:
        require(
            draw["winning"] == 29 and draw["rank"] == (0 if a.control == "win" else 63),
            "control rank",
        )
        require(
            result["status"] == ("TIMEOUT" if a.control == "timeout" else "CROSSING")
            and result["consumed"]
            == (setting.EARLY if a.control == "win" else setting.SLOTS),
            "control decision",
        )
        if a.control != "win":
            require(
                result["early_score_ticks"]
                == 69_129_534_841_466_154 - 2_079_441_541_679_838
                and result["log_lower_ticks"]
                == 69_819_562_211_836_544 - int(a.control == "timeout"),
                "lost rank was not retained exactly",
            )
    print("Final setting rank", draw["rank"], "exclusive cutoff", draw["winning"])
    print("Certificate SHA-256", digest(wire(result)))
    print("Verified files", out)
    print("No live acquisition or evidence of location.")


if __name__ == "__main__":
    main()
