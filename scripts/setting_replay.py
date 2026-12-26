"""Reserved-setting offline examples. The default data are manufactured controls."""

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require, wire
from scripts import setting

# Each tuple contains the exclusive cutoff, score after losing, four counts
# for recovery at the exact gate, and four for a timeout one tick below it.
CONTROLS = {
    (3, 3): (
        29,
        67_050_093_299_786_316,
        (760, 167840, 19109439, 4862247),
        (2632, 2727197, 16420883, 4989574),
    ),
    (10, 3): (
        490974,
        67_050_107_595_587_178,
        (125, 7698590, 11216435, 5238953),
        (747, 1247183, 17987491, 4918682),
    ),
    (10, 22): (
        525925,
        53_880_296_383_439_740,
        (1424, 4093506, 15537009, 4549080),
        (2671, 2147481, 17578259, 4452608),
    ),
    (11, 22): (
        2103746,
        53_880_316_637_744_858,
        (1346, 3631108, 16022455, 4526110),
        (2593, 1685083, 18063705, 4429638),
    ),
}


def example_rank(pairs, winners, kind):
    if pairs == 3:
        return 0 if kind == "win" else 63
    return winners - int(kind == "win")


def grid_control(plan, kind):
    """Force an ordinary hit or carry a missed rank through the last slot."""
    w, _, gate = setting.rules(plan)
    first = plan["first_grid_slot"]
    if kind == "grid":
        # The first ordinary look falls short. The next one clears the gate.
        k = (gate - 1 - first * w[3]) // (w[0] - w[3])
        yield bytes([3]) * (first - k)
        yield bytes(setting.SLOTS - first + k)
        return
    n = plan["early_slots"] - 10
    # Move 68981 zero bytes from the old ordinary prefix to the post-loss
    # suffix. Reversing the original two runs prevents an ordinary hit.
    k = 27_560_034
    yield bytes([3]) * (n - k)
    yield bytes(k)
    winners = setting.select(k * w[0] + (n - k) * w[3], gate, 10, 22)
    require(winners == 292484, "late control price")
    digit = example_rank(10, winners, kind)
    yield bytes((digit >> (2 * j)) & 3 for j in reversed(range(10)))
    yield bytes(68_981)
    for symbol, count in enumerate(CONTROLS[10, 22][3 if kind == "timeout" else 2]):
        yield bytes([symbol]) * count


def constructed(plan, kind):
    """Fill a near miss with two deliberately biased setting codes. No physical claim."""
    if plan["version"] == "bell-xy/3":
        yield from grid_control(plan, kind)
        return
    weights, _, gate = setting.rules(plan)
    pairs, bits = plan.get("pairs", 3), plan.get("reserve_bits", 3)
    winners, _, hit, miss = CONTROLS[pairs, bits]
    n = plan["early_slots"] - pairs
    target = gate - 690_000_000_000_000
    k = (target - n * weights[3]) // (weights[0] - weights[3])
    require(
        0 < k < n
        and setting.select(k * weights[0] + (n - k) * weights[3], gate, pairs, bits)
        == winners,
        "control",
    )
    yield bytes(k)
    yield bytes([3]) * (n - k)
    rank = example_rank(pairs, winners, kind)
    yield bytes(rank // 4**j % 4 for j in reversed(range(pairs)))
    # Counts for the four setting pairs with all replies zero. The two
    # suffixes differ by exactly one log tick after retaining the same loss.
    # Leave a full unused suffix on the early crossing as well.
    suffix = miss if kind == "timeout" else hit
    require(sum(suffix) == setting.SLOTS - n - pairs, "control suffix")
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


def tagged(packets, gates):
    """Inject deterministic replay times and exercise both absent and late gates."""
    import numpy as np

    start = 0
    a, b, c, d, e, f = gates
    records = np.empty(
        setting.BATCH, dtype=[("idx", "<u8"), ("bits", "u1", 6), ("times", "<i4", 6)]
    )
    require(records.itemsize == 38, "tag layout")
    for packet in packets:
        for pos in range(0, len(packet), len(records)):
            values = np.frombuffer(packet[pos : pos + len(records)], dtype="u1")
            require(np.all(values < 64), "invalid symbol")
            rows = records[: len(values)]
            rows["idx"] = np.arange(start, start + len(rows), dtype="<u8")
            rows["times"][:] = (a, b, e, f, c, d)
            for k in range(6):
                rows["bits"][:, k] = (values >> k) & 1
            # Force a high payload on every zero reply. The fixed gate must
            # suppress the first port as missing and the second as late.
            for port, tag in ((4, -1), (5, d + 1)):
                zero = rows["bits"][:, port] == 0
                rows["bits"][:, port] = 1
                rows["times"][zero, port] = tag
            start += len(rows)
            yield rows.tobytes()


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--late-ms",
        type=int,
        choices=(50, 100),
        help="add ordinary looks in the last six seconds before the 143 s ten-pair test",
    )
    p.add_argument(
        "--early-slots",
        type=int,
        help="set a different registered look for --sample or --source before replay",
    )
    p.add_argument(
        "--synthetic-tags",
        action="store_true",
        help="Use manufactured missing and late response times for v2 or v3. Requires NumPy and up to 4.6 GB",
    )
    p.add_argument(
        "--pairs",
        type=int,
        choices=(3, 10, 11),
        default=None,
        help="number of preassigned setting pairs",
    )
    p.add_argument(
        "--reserve-bits",
        type=int,
        choices=(3, 22),
        help="retain 2^(-bits) on loss. Default 3 for three or ten pairs and 22 for eleven",
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--control", choices=("win", "recover", "timeout", "grid"), default="win"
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
    if a.late_ms:
        if (
            a.early_slots is not None
            or a.pairs not in (None, 10)
            or a.reserve_bits not in (None, 22)
        ):
            p.error(
                "the late grid requires its fixed calendar with 10 pairs and 22 reserve bits"
            )
        a.pairs, a.reserve_bits = 10, 22
    elif a.control == "grid":
        p.error("the ordinary grid control needs --late-ms")
    elif a.pairs is None:
        a.pairs = 3
    bits = (
        a.reserve_bits if a.reserve_bits is not None else (22 if a.pairs == 11 else 3)
    )
    if (a.pairs, bits) not in CONTROLS:
        p.error("use 3 reserve bits with three pairs or 22 with eleven")
    if a.synthetic_tags and a.pairs == 3:
        p.error("synthetic times require ten or eleven pairs")
    if a.early_slots is not None:
        if a.source is None and a.sample is None:
            p.error("--early-slots needs an unmodified --sample or --source tape")
        if not a.pairs < a.early_slots < setting.SLOTS:
            p.error(
                "the look needs at least one ordinary slot and must precede the horizon"
            )
    job, source, frames = prepare(a)
    base = ROOT / "build"
    base.mkdir(exist_ok=True)
    if a.export is None:
        root = Path(tempfile.mkdtemp(dir=base, prefix="xy-"))
    else:
        root = a.export
        root.mkdir(parents=True, mode=0o700)
    plan = setting.template(
        job, source, a.early_slots, pairs=a.pairs, reserve_bits=bits, late_ms=a.late_ms
    )
    if a.synthetic_tags:
        plan.update(evidence="timed-replay", source=source + "-synthetic-clock")
        print("Manufactured clock and gate tags. No measured send or reply times.")
    spec = root / "registered.json"
    spec.write_bytes(wire(plan))
    pin = digest(wire(plan))
    print(source, "offline replay. Plan pin", pin, flush=True)
    out = root / "checked"
    with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as tmp:
        tape = Path(tmp) / "offered.slots"
        with tape.open("xb") as f:
            packets = frames if frames is not None else constructed(plan, a.control)
            if a.synthetic_tags:
                packets = tagged(packets, plan["geometry"]["gates_ps"])
            for packet in packets:
                f.write(packet)
        require(
            tape.stat().st_size == setting.SLOTS * (38 if a.synthetic_tags else 1),
            "incomplete example",
        )
        result = setting.run(spec, tape, out, root / "spent.sqlite", pin)
    with (out / "trace.jsonl").open("rb") as f:
        draws = [parse(row) for row in f if b'"winning"' in row]
    if not draws:
        require(
            a.late_ms
            and result["consumed"] < plan["early_slots"]
            and result["status"] == "CROSSING",
            "missing rank",
        )
        if frames is None:
            require(
                a.control == "grid"
                and result["consumed"] == plan["first_grid_slot"] + plan["grid_slots"],
                "unexpected ordinary hit",
            )
        print("Ordinary grid crossing before the reserved settings.")
    else:
        (draw,) = draws
        print("Final setting rank", draw["rank"], "exclusive cutoff", draw["winning"])
    if frames is None and draws:
        count, after = (
            (292_484, 53_293_546_492_896_396)
            if a.late_ms
            else CONTROLS[a.pairs, bits][:2]
        )
        require(a.control != "grid", "missed ordinary crossing")
        require(
            draw["winning"] == count
            and draw["rank"] == example_rank(a.pairs, count, a.control),
            "control rank",
        )
        require(
            result["status"] == ("TIMEOUT" if a.control == "timeout" else "CROSSING")
            and result["consumed"]
            == (plan["early_slots"] if a.control == "win" else setting.SLOTS),
            "control decision",
        )
        if a.control != "win":
            require(
                result["early_score_ticks"] == after
                and result["log_lower_ticks"]
                == 69_819_562_211_836_544 - int(a.control == "timeout"),
                "lost rank was not retained exactly",
            )
    print(
        result["status"],
        result["consumed"],
        "slots, early and final ticks",
        result["early_score_ticks"],
        result["log_lower_ticks"],
    )
    print("Certificate SHA-256", digest(wire(result)))
    print("Verified files", out)
    print("No live acquisition or evidence of location.")


if __name__ == "__main__":
    main()
