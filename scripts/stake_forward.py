"""Audit all setting payouts and propagate survivors forward with integer masses.

No generation or optimization code is imported. The independent reader
decodes the selected actions. All discarded mass counts against power.
"""

import argparse
import math
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from check import UNIT, canonical, ensure
from stake_check import Reader

BASE = 1 << 80
PROB = BASE // 2 + math.isqrt((BASE * BASE) // 8)
WEIGHT = 1 << 112
TICKS = 10**12


def lower_log(total, k):
    """Truncate a positive log series after reducing the ratio to [1,2)."""
    shift = (total // k).bit_length() - 1
    denom = k << shift
    ensure(denom <= total < 2 * denom, "log reduction")
    grid = 1 << 96
    z = grid * (total - denom) // (total + denom)
    term = z
    total_log = 0
    for odd in range(1, 44, 2):
        total_log += term // odd
        term = (term * z * z) >> 192
    return shift * check.ln_bounds(Q(2))[0] + 2 * total_log * UNIT // grid


def audit(g, rec):
    counts = [g.rest.count(i) for i in range(g.k)] + [0]
    least = None
    for j, code in enumerate(g.first):
        counts[min(code, g.k)] += 1
        if code < g.k:
            continue
        d, r = divmod(j, g.width)
        t = g.n - 1 - d
        paid = g.credit(t, g.offset(t) + r + 1)
        gap = g.goal + g.debit - paid
        prize = lower_log(8 ** (d + 1), code - g.k)
        ensure(0 < gap <= prize, "unpaid setting state")
        least = prize - gap if least is None else min(least, prize - gap)
    ensure(least is not None and counts == rec["action_counts"], "missing action")
    ensure(
        rec["table_size"] == 418 * g.width
        and rec["mesh"] == g.mesh
        and rec["width"] == g.width
        and rec["horizon"] == g.n
        and rec["window"] == 400
        and rec["moves"] == g.moves
        and rec["debit_ticks"] == g.debit
        and rec["cut_ticks"] == g.goal
        and rec["log_ticks"] == [list(pair) for pair in g.logs]
        and all(
            pair[0] == check.ln_bounds(1 + Q(stake, 2000000))[0]
            for stake, pair in zip(rec["stakes_ppm"], g.logs, strict=True)
        ),
        "reader disagrees with compiled constants",
    )
    return least


def propagate(g):
    ensure(
        8 * (PROB - BASE // 2) ** 2 < BASE**2 < 8 * (PROB + 1 - BASE // 2) ** 2,
        "win bracket",
    )
    q = BASE - PROB
    weights = [WEIGHT] + [0] * 999
    before = 0
    for t in range(1, g.n - 399):
        for j in range(min(t, 999), -1, -1):
            won = weights[j] * PROB
            lost = weights[j - 1] * q if j else 0
            weights[j] = (won + lost) // BASE
        j = g.offset(t) // g.mesh
        if j >= 0:
            ensure(
                j < 1000 and g.credit(t, g.mesh * j) >= g.goal + g.debit,
                "prefix threshold",
            )
            before += weights[j]
            weights[j] = 0
    states = {j * g.mesh: m for j, m in enumerate(weights) if m}
    later = 0
    hits = [0] * 7
    fees = [0] * g.k
    switches = [0] * 7
    discarded = 0
    for t in range(g.n - 400, g.n):
        floor = g.offset(t)
        nextfloor = g.offset(t + 1)
        successor = {}
        for idx, m in states.items():
            if not m:
                continue
            ensure(idx > floor, "paid branch continued")
            if idx > floor + g.width:
                discarded += m
                continue
            code = g.code(g.n - t, idx - floor)
            if code >= g.k:
                j = g.n - t
                switches[j] += m
                hits[j] += m * (code - g.k) // (8**j)
                continue
            fees[code] += m
            for delta, prob in zip(g.moves[code], (PROB, q), strict=True):
                mass = m * prob // BASE
                dest = idx + delta
                if dest <= nextfloor:
                    later += mass
                elif mass:
                    successor[dest] = successor.get(dest, 0) + mass
        states = successor
    ensure(
        before + later + sum(switches) + discarded + sum(states.values()) <= WEIGHT,
        "mass grew",
    )

    def ticks(m):
        return m * TICKS // WEIGHT

    return {
        "before_window_ppt": ticks(before),
        "ordinary_inside_ppt": ticks(later),
        "switch_probability_ppt": [ticks(v) for v in switches],
        "switch_hit_ppt": [ticks(v) for v in hits],
        "actions_in_window_trillionths": [ticks(v) for v in fees],
        "discarded_inside_ppt": ticks(discarded),
        "lower_ppt": ticks(before + later + sum(hits) - g.n * (WEIGHT // BASE)),
    }


def calculate(folder, name):
    data = check.single(folder / "stake-policy.json")[0][name]
    g = Reader(name, folder / ("stake-" + name + ".bin.gz"), data["table_sha256"])
    least = audit(g, data)
    print(name, "all setting leaves funded, minimum slack", least, "ticks", flush=True)
    result = propagate(g)
    result["least_extra_ticks"] = least
    ensure(
        result["lower_ppt"] >= data["probability_lower_ppt"] >= 977250000000,
        "missed target",
    )
    print(name, result["lower_ppt"], flush=True)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--directory", type=Path, default=ROOT / "results")
    cli.add_argument("--write", type=Path)
    opt = cli.parse_args()
    ans = {name: calculate(opt.directory, name) for name in ("peak", "joint")}
    payload = canonical(ans)
    if opt.write:
        with opt.write.open("xb") as handle:
            handle.write(payload)
    else:
        ensure(
            (opt.directory / "stake-forward.json").read_bytes() == payload,
            "forward result changed",
        )
