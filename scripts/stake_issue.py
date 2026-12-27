"""Causal stake-table service with an independent decision check before release."""

import argparse
import gzip
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core, lab
from qpv.core import UNIT, digest, require, wire
from scripts import ports
from scripts.advance import receive
from scripts.finish import issue

VERSION = "bell-stake/1"
# The independent reader separately checks the canonical tables.
PPM = {
    "peak": [152800, 117153, 86445, 34837],
    "joint": [
        153840,
        143956,
        122926,
        113183,
        106251,
        92455,
        73293,
        61067,
        57008,
        40851,
        19505,
    ],
}


def template(kind, job, source, tag, evidence="timed-replay", folder=ROOT / "results"):
    record = core.parse((folder / "stake-policy.json").read_bytes())[kind]
    plan = core.parse((ROOT / "math/matched-reference.plan").read_bytes())
    plan.update(
        version=VERSION,
        extension="ordered",
        block=1,
        schedule="adaptive",
        source=source,
        source_sha256=tag,
        job=job,
        evidence=evidence,
        prior=[0] * 32,
        expected_slots=record["horizon"],
        tariff=kind,
        action_sha256=record["table_sha256"],
        candidates=[ports.win(s * 10**4) for s in record["stakes_ppm"]],
    )
    return plan


def prepare(p, path):
    require(
        p["version"] == VERSION
        and p["arm"] == "bounded"
        and p["block"] == p["slots"] == 1
        and p["schedule"] == "adaptive"
        and p["prior"] == [0] * 32
        and p["evidence"] in {"timed-replay", "packed-replay", "timed-lab"},
        "unsupported schedule",
    )
    raw = dict(p, version=ports.VERSION)
    tariff = raw.pop("tariff")
    pin = raw.pop("action_sha256")
    _, entries = ports.validate(raw)
    require(tariff in ("peak", "joint"), "tariff")
    n = p["expected_slots"]
    joint = tariff == "joint"
    require(
        n == (5409 if joint else 5431)
        and p["candidates"] == [ports.win(s * 10**4) for s in PPM[tariff]],
        "horizon and menu",
    )
    mesh = 512 if joint else 160
    win, loss = max(entries[0][0]), min(entries[0][0])
    price = entries[0][1]
    moves = []
    for data, (scores, rate) in zip(p["candidates"], entries, strict=True):
        require(
            0 < rate <= price
            and rate % 100000 == 0
            and data == ports.win(rate // 100000),
            "win factor and maximum",
        )
        moves.append([core.ceiling(mesh * (win - x), win - loss) for x in scores])
    cost = 480 * price
    if joint:
        cost = n * core.log_tick(n * UNIT + cost, n * UNIT, True)
    threshold = 64 * core.log_tick(2, 1, True)
    width = mesh * 80
    size = (6 * 4 + 394) * width
    with gzip.open(path, "rb") as f:
        buf = f.read(size + 1)
    require(len(buf) == size and digest(buf) == pin, "action table identity")
    boundary = 24 * width
    require(max(buf[boundary:]) < len(entries), "ordinary stake index")
    for i, (code,) in enumerate(struct.iter_unpack("<I", buf[:boundary])):
        require(
            code != len(entries) and code < len(entries) + 8 ** (1 + i // width),
            "terminal range",
        )
    return entries, moves, mesh, threshold, cost, buf


def stream(p, source, policy):
    menu, moves, mesh, cut, debit, encoded = policy
    win, loss = max(menu[0][0]), min(menu[0][0])
    gap = win - loss
    n = p["expected_slots"]
    tagged = p["evidence"].startswith("timed-")
    width = 80 * mesh
    rows = bytearray()
    actions = bytearray()

    def read():
        item = receive(source, lab.TAG.size if tagged else 1)
        val = lab.convert(item, len(actions), p["geometry"])[0] if tagged else item[0]
        require(val < 64, "slot encoding")
        rows.extend(item)
        return val

    value = index = t = earned = tail = 0
    leaves = rank = None
    while t < n and value < cut + debit:
        # Decide before even requesting the next setting.
        d = n - t
        shift = index - ((t * win - cut - debit) * mesh // gap)
        require(shift > 0, "paid state")
        pick = 0
        if d <= 400 and shift <= width:
            if d <= 6:
                pick = struct.unpack_from(
                    "<I", encoded, 4 * ((d - 1) * width + shift - 1)
                )[0]
            else:
                pick = encoded[(d + 17) * width + shift - 1]
        if pick >= len(menu):
            leaves = pick - len(menu)
            require(
                0 < d <= 6
                and 0 < leaves < 8**d
                and value + core.log_tick(8**d, leaves) >= cut + debit,
                "terminal cost",
            )
            rank = 0
            tail = d
            for _ in range(d):
                digit = read() & 7
                rank = 8 * rank + digit
                actions.append(128 + digit)
            break
        sym = core.INDEX[read()]
        reward = menu[pick][0][sym]
        actions.append(2 * pick + int(reward > 0))
        earned += reward
        index += moves[pick][sym]
        t += 1
        value = t * win - core.ceiling(gap * index, mesh)
        require(value <= earned, "conservative value")
    crossed = value >= cut + debit or (tail > 0 and rank < leaves)
    prefix = digest(rows)
    trace = digest(actions)
    binding = hashlib.sha256(VERSION.encode() + b"\0")
    for v in (wire(p), bytes.fromhex(prefix), bytes.fromhex(trace)):
        binding.update(v)
    statement = {
        "plan": p,
        "plan_sha256": digest(wire(p)),
        "prefix_sha256": prefix,
        "trace_sha256": trace,
        "binding_sha256": binding.hexdigest(),
        "consumed": len(actions),
        "bell_slots": t,
        "setting_slots": tail,
        "favorable_leaves": leaves,
        "setting_rank": rank,
        "status": "CROSSING" if crossed else "TIMEOUT",
        "risk_denominator": 1 << 64,
        "max_total_standard_robustness": 480,
        "unit": UNIT,
        "threshold_upper_ticks": cut,
        "debit_upper_ticks": debit,
        "bell_log_lower_ticks": earned,
        "grid_log_lower_ticks": value,
        "loss_index": index,
        "enclosure": core.geometry(p, t),
        "observed_enclosure": core.geometry(p, len(actions)),
    }
    return statement, bytes(rows), bytes(actions)


def run(plan, raw, home, ledger, pin, table):
    policy = None

    def validate(p):
        nonlocal policy
        policy = prepare(p, table)

    return issue(
        plan,
        raw,
        home,
        ledger,
        pin,
        validate,
        lambda p, f: stream(p, f, policy),
        "stake_check.py",
        ("--table", table),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("plan", "raw", "directory"):
        cli.add_argument(key, type=Path)
    for key in ("table", "ledger"):
        cli.add_argument("--" + key, type=Path, required=True)
    cli.add_argument("--pin", required=True)
    a = cli.parse_args()
    run(a.plan, a.raw, a.directory, a.ledger, a.pin, a.table)
