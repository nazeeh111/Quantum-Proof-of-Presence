#!/usr/bin/env python3
"""Independent check of an exact paid prefix and a registered stake table.

Reads the verification modules only. The table is data, never imported code.
Validation of the honest-law probability belongs to a separate calculation.
"""

import argparse
import gzip
import hashlib
import math
import struct
import sys
import zlib
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check
import port_check
from advance_check import DECODE, gated
from check import UNIT, canonical, ensure, ln_bounds
from finish_check import multiplier_floor

SHAPES = {
    "peak": (5431, 160, [152800, 117153, 86445, 34837]),
    "joint": (
        5409,
        512,
        [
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
    ),
}


class Reader:
    """Integer bound in a moving frame. One advance for each recorded Bell slot."""

    def __init__(self, name, table, table_digest):
        ensure(name in SHAPES, "unknown tariff")
        n, mesh, stakes = SHAPES[name]
        self.n, self.mesh, self.k = n, mesh, len(stakes)
        self.width = 80 * mesh
        self.goal = 64 * ln_bounds(Q(2))[1]
        c = Q(stakes[0], 10**6)
        self.debit = (
            480 * int(c * UNIT) if name == "peak" else n * ln_bounds(1 + 480 * c / n)[1]
        )
        self.logs = [
            (ln_bounds(1 + Q(v, 2000000))[0], ln_bounds(1 - Q(3 * v, 2000000))[0])
            for v in stakes
        ]
        self.base, loss = self.logs[0]
        self.gap = self.base - loss
        self.moves = [
            [math.ceil(Q((self.base - g) * mesh, self.gap)) for g in row]
            for row in self.logs
        ]
        limit = 418 * self.width
        with gzip.open(table, "rb") as f:
            values = f.read(limit + 1)
        ensure(
            len(values) == limit and hashlib.sha256(values).hexdigest() == table_digest,
            "unbound table",
        )
        self.first = struct.unpack_from(f"<{6 * self.width}I", values)
        self.rest = values[24 * self.width :]
        ensure(max(self.rest) < self.k, "ordinary action range")
        for j, code in enumerate(self.first):
            ensure(
                code != self.k and code < self.k + 8 ** (1 + j // self.width),
                "switch range",
            )

    def offset(self, t):
        return (self.base * t - self.goal - self.debit) * self.mesh // self.gap

    def credit(self, t, i):
        return (self.mesh * self.base * t - self.gap * i) // self.mesh

    def code(self, d, index):
        ensure(1 <= d <= 400 and 1 <= index <= self.width, "state")
        if d <= 6:
            return self.first[(d - 1) * self.width + index - 1]
        return self.rest[(d - 7) * self.width + index - 1]


def read_plan(p, table):
    ensure(p["version"] == "bell-stake/1" and p["schedule"] == "adaptive", "format")
    ensure(
        p["evidence"] in ("timed-lab", "packed-replay", "timed-replay"),
        "tagged laboratory data required",
    )
    base = dict(p, version="bell-ports/1")
    kind = base.pop("tariff")
    value = base.pop("action_sha256")
    _, budget, rows = port_check.policy(base)
    ensure(
        budget == 480 and p["block"] == p["slots"] == 1 and not any(p["prior"]),
        "schedule",
    )
    grid = Reader(kind, table, value)
    ensure(
        p["expected_slots"] == grid.n and len(rows) == grid.k, "horizon or stake count"
    )
    for j, (ticks, cost) in enumerate(rows):
        s = SHAPES[kind][2][j]
        ensure(cost == s * 10**9, "declared price")
        for sym, v in enumerate(ticks):
            x, y, a, left, right = (sym >> b & 1 for b in range(5))
            won = (a ^ (left, right)[y]) == x * y
            expected = 10**10 + s * (5000 if won else -15000)
            ensure(
                p["candidates"][j][sym] == expected
                and grid.logs[j][0 if won else 1] == v,
                "score differs from the registered game",
            )
    return grid


def verify(plan, trace, certificate, table, raw, pin):
    p, blob = check.single(plan)
    ensure(hashlib.sha256(blob).hexdigest() == pin, "unregistered plan")
    grid = read_plan(p, table)
    size = grid.n
    timed = p["evidence"].startswith("timed-")
    width = 38 if timed else 1
    with Path(raw).open("rb") as f:
        tape = f.read(size * width + 1)
    ensure(0 < len(tape) <= size * width and len(tape) % width == 0, "extent")
    if timed:
        symbols = bytes(gated(tape, 0, p["geometry"]["gates_ps"]))
        digits = [
            tape[i + 8] + 2 * tape[i + 9] + 4 * tape[i + 10]
            for i in range(0, len(tape), 38)
        ]
    else:
        symbols = tape.translate(DECODE)
        ensure(255 not in symbols, "packed bits")
        digits = [i % 8 for i in tape]
    events = bytearray()
    t = index = earned = tail = 0
    rank = leaves = None
    target = grid.goal + grid.debit
    for sym in symbols:
        d = size - t
        h = index - grid.offset(t)
        ensure(h > 0, "continued beyond hit")
        code = grid.code(d, h) if d <= 400 and h <= grid.width else 0
        if code >= grid.k:
            tail = d
            leaves = code - grid.k
            ensure(t > 0 and len(symbols) == size and 1 <= d <= 6, "short settings")
            ensure(
                grid.credit(t, index) + multiplier_floor(leaves, d) >= target,
                "unfunded terminal event",
            )
            rank = sum(z * 8**j for j, z in enumerate(reversed(digits[t:])))
            events.extend(128 + x for x in digits[t:])
            break
        x, y, a, left, right = (sym >> i & 1 for i in range(5))
        win = (a ^ (right if y else left)) == x * y
        events.append(2 * code + int(win))
        earned += grid.logs[code][0 if win else 1]
        index += grid.moves[code][0 if win else 1]
        t += 1
        if grid.credit(t, index) >= target:
            break
    paid = grid.credit(t, index)
    ensure(
        earned >= paid
        and t > 0
        and len(symbols) == t + tail
        and (paid >= target or len(symbols) == size),
        "not first complete stop",
    )
    with Path(trace).open("rb") as f:
        ensure(f.read(size + 1) == events, "decision trace")
    ok = paid >= target or bool(tail and rank < leaves)
    rh = hashlib.sha256(tape)
    th = hashlib.sha256(events)
    seal = hashlib.sha256(
        b"bell-stake/1\0" + blob + rh.digest() + th.digest()
    ).hexdigest()
    result = {
        "plan": p,
        "plan_sha256": pin,
        "prefix_sha256": rh.hexdigest(),
        "trace_sha256": th.hexdigest(),
        "binding_sha256": seal,
        "consumed": len(symbols),
        "bell_slots": t,
        "setting_slots": tail,
        "favorable_leaves": leaves,
        "setting_rank": rank,
        "status": "CROSSING" if ok else "TIMEOUT",
        "risk_denominator": 2**64,
        "max_total_standard_robustness": 480,
        "unit": UNIT,
        "threshold_upper_ticks": grid.goal,
        "debit_upper_ticks": grid.debit,
        "bell_log_lower_ticks": earned,
        "grid_log_lower_ticks": paid,
        "loss_index": index,
        "enclosure": check.enclosure(p["geometry"], t),
        "observed_enclosure": check.enclosure(p["geometry"], len(symbols)),
    }
    ensure(check.single(certificate)[1] == canonical(result), "certificate differs")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("plan", "trace", "certificate"):
        cli.add_argument(name, type=Path)
    for name in ("raw", "table"):
        cli.add_argument("--" + name, required=True, type=Path)
    cli.add_argument("--pin", required=True)
    cli.add_argument("--require-crossing", action="store_true")
    a = cli.parse_args()
    r = verify(a.plan, a.trace, a.certificate, a.table, a.raw, a.pin)
    ensure(not a.require_crossing or r["status"] == "CROSSING", "not a crossing")
    print(
        "Checked",
        r["status"],
        r["bell_slots"],
        "scored slots and",
        r["setting_slots"],
        "settings. Physical premises remain external.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        KeyError,
        TypeError,
        ValueError,
        RecursionError,
        OSError,
        OverflowError,
        EOFError,
        zlib.error,
    ) as exc:
        raise SystemExit("Refused. " + str(exc)) from exc
