#!/usr/bin/env python3
"""Verify a precommitted multi-model decision, including a minimal delay witness."""

import argparse
import hashlib
import math
import sys
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import channel_check as basic
import check
from advance_check import DECODE, gated
from check import UNIT, canonical, ensure
from scripts.memory_independent import log_bounds

POOL = 2**24


@lru_cache(256)
def fee(tokens):
    basic.whole(tokens, 1, POOL)
    if tokens == POOL:
        return 0
    lo, hi = log_bounds(F(POOL, tokens))
    x = math.ceil(hi * UNIT)
    ensure(math.ceil(lo * UNIT) == x, "unresolved log tick")
    return x


def arithmetic(p, table, out, bursts):
    """Available extra threshold at one look. Work directly with log moments."""
    w = p["policy"]
    m = w["degree"]
    v = w["vector"]
    price = table[1]
    k = w["streak"]
    # On the first erased slot all possible readings have b=c=0. Further
    # erasures in this block see a zero streak and have factor one.
    debit = F(max(0, -min(table[0][:8])), UNIT)
    reset = F(v[k], min(v)) - 1
    delta = F(basic.GRID - w["rate"], basic.GRID)
    per = F(1, 10**6)

    def available(look):
        n = look - p["model"]["packet"]
        fixed = F(basic.GATE + 480 * price + n, UNIT * m)
        log_bound = (
            fixed
            + reset
            - n * (1 - out * per) * delta
            + n * bursts * per * (reset + debit / m)
        )
        return math.floor((-F(37833, 10000) - log_bound) * m * UNIT)

    return available


def behavior(w):
    """Compare complete actions, even when the same rule has different labels.

    Histories shorter than four are represented by padding the past with
    agreements. The actual score table determines the full price as well.
    """
    from itertools import product

    direct = tuple(w["table"])
    reverse = tuple(direct[basic.flip(j)] for j in range(32))
    neutral = (basic.SCALE,) * 32
    actions = []
    for past in product((-1, 0, 1), repeat=4):
        last = past[-1]
        use = last and all(
            past[-1 - j] == last * w["polarity"] ** j for j in range(w["streak"])
        )
        order = w["order"] * last * w["polarity"]
        actions.append((direct if order > 0 else reverse) if use else neutral)
    return tuple(actions)


def verify(plan, pin=None):
    if pin is not None:
        ensure(basic.sha(canonical(plan)) == pin, "different portfolio")
    basic.fields(
        plan,
        "schema scope pool outage_ppm bursts_per_million designs weights baseline slots extra_packets obstruction",
    )
    ensure(
        plan["schema"] == "broadcast-portfolio/1"
        and plan["scope"]
        == "one model for the entire test, pilot neutral, simulated or replayed only",
        "scope",
    )
    ensure(type(plan["pool"]) is int and plan["pool"] == POOL, "risk resolution")
    f = basic.whole(plan["outage_ppm"], 0, 10**6)
    b = basic.whole(plan["bursts_per_million"], 0, 10**6)
    ensure(bool(f) == bool(b), "specify both outage limits")
    designs = plan["designs"]
    ensure(type(designs) is list and 1 <= len(designs) <= 8, "model count")
    m = len(designs)
    tables = []
    groups = []
    for p in designs:
        ensure(
            type(p) is dict and p.get("schema") == "broadcast-design/1",
            "expected model design",
        )
        table = basic.verify(p)
        ensure(
            table is not None and p["model"]["lag"] == 1 and p["policy"]["streak"] > 0,
            "requires a positive, predictive lag-one design",
        )
        tables.append(table)
        groups.append(behavior(p["policy"]))
    step = designs[0]["model"]["packet"]
    limit = designs[0]["model"]["horizon"]
    ensure(
        limit > step and -F(37833, 10000) <= basic.MISSES, "bound constant or horizon"
    )
    for p in designs:
        ensure(
            p["model"]["packet"] == step
            and p["model"]["horizon"] == limit
            and canonical(p["geometry"]) == canonical(designs[0]["geometry"]),
            "different acquisition or geometry",
        )
    ceil = basic.whole(plan["extra_packets"], 0, limit // step)
    for key in ("slots", "baseline"):
        check.vector(plan[key], m, 2 * step, limit)
    check.vector(plan["weights"], m, 1, POOL)
    check.vector(plan["obstruction"], m, 0, POOL + 1)
    used = {}
    previous = {}
    for i, table in enumerate(tables):
        key = groups[i]
        tokens = plan["weights"][i]
        ensure(used.setdefault(key, tokens) == tokens, "same rule with different risks")
        n0, n = plan["baseline"][i], plan["slots"][i]
        capacity = arithmetic(designs[i], table, f, b)
        ensure(
            n0 % step == 0 and n % step == 0 and n0 <= n <= n0 + ceil * step, "deadline"
        )
        ensure(capacity(n0 - step) < 0 <= capacity(n0), "incorrect baseline")
        ensure(
            capacity(n - step) < fee(tokens) <= capacity(n),
            "incorrect deadline or weight",
        )
        t = plan["obstruction"][i]
        if ceil:
            basic.whole(t, 1, POOL + 1)
            room = capacity(min(n0 + (ceil - 1) * step, limit))
            ensure(
                (t == POOL + 1 or fee(t) <= room) and (t == 1 or fee(t - 1) > room),
                "invalid lower weight",
            )
            previous[key] = max(t, previous.get(key, 0))
        else:
            ensure(t == 0, "no smaller delay")
    ensure(sum(used.values()) == POOL, "risk allocation")
    ensure(ceil == 0 or sum(previous.values()) > POOL, "smaller certified delay exists")
    ensure(len(canonical(plan)) <= 50000, "oversized portfolio")
    return tables


def continuous_floor(plan):
    """After verify(), strict lower bound on the sum of real risk shares.

    The previous packet allowance failed at each (t-1)/POOL, including
    outward log rounding. A real allocation must be strictly larger there.
    Repeated descriptions of one rule impose a maximum, never a sum.
    """
    required = {}
    for p, t in zip(plan["designs"], plan["obstruction"], strict=True):
        key = behavior(p["policy"])
        required[key] = max(required.get(key, 0), t - 1)
    return sum(required.values())


def optimality(plan):
    k = plan["extra_packets"]
    if k == 0 or continuous_floor(plan) >= POOL:
        return f"Minimum worst extra packets over all fixed real risk shares with these bounds   {k}"
    return (
        f"Minimum worst extra packets for these bounds on the {POOL:,}-unit grid   {k}"
    )


def evidence(plan, pin, source, timed=False):
    """One physical prefix and one decision, independently recomputed from history."""
    tables = verify(plan, pin)
    members = plan["designs"]
    geometry = members[0]["geometry"]
    packet = members[0]["model"]["packet"]
    horizon = members[0]["model"]["horizon"]
    nbytes = packet * (38 if timed else 1)
    score = [0] * len(members)
    active = [0] * len(members)
    due = [basic.GATE + fee(t) for t in plan["weights"]]
    debit = [480 * price for _, price in tables]
    history = []
    raw = hashlib.sha256()
    path = hashlib.sha256()
    seen = 0
    winner = None
    # A word is the last four signs, stored in chronological order. Cases
    # are compiled on demand using explicit suffixes, without run lengths.
    memo = {}
    while seen < horizon and winner is None:
        data = bytearray()
        while len(data) < nbytes:
            part = source.read(nbytes - len(data))
            ensure(part and len(part) <= nbytes - len(data), "short packet")
            data.extend(part)
        packet_bytes = bytes(data)
        raw.update(packet_bytes)
        cells = (
            bytes(gated(packet_bytes, seen, geometry["gates_ps"]))
            if timed
            else packet_bytes.translate(DECODE)
        )
        ensure(len(cells) == packet and max(cells) < 32, "observations")
        if seen:
            for j in cells:
                key = (tuple(history), j)
                if key not in memo:
                    steps = []
                    for p, (ticks, _) in zip(members, tables, strict=True):
                        w = p["policy"]
                        length = w["streak"]
                        sign = 0
                        if (
                            len(history) >= length
                            and history[-1]
                            and all(
                                history[-1 - i] == history[-1] * w["polarity"] ** i
                                for i in range(length)
                            )
                        ):
                            sign = w["polarity"] * w["order"] * history[-1]
                        steps.append(
                            (
                                int(sign != 0),
                                ticks[j if sign > 0 else basic.flip(j)] if sign else 0,
                            )
                        )
                    memo[key] = steps
                for i, (add, value) in enumerate(memo[key]):
                    active[i] += add
                    score[i] += value
                history.append((0, 1, -1, 0)[j // 8])
                if len(history) > 4:
                    history.pop(0)
        seen += packet
        path.update(canonical([seen, active, score]))
        for i, total in enumerate(score):
            if total - debit[i] >= due[i]:
                winner = i
                break
    ensure(source.read(1) == b"", "additional records beyond decision")
    return {
        "schema": "portfolio-prefix/1",
        "plan": plan,
        "pin": pin,
        "timed": timed,
        "status": "TIMEOUT" if winner is None else "CROSSING",
        "winner": winner,
        "consumed": seen,
        "active": active,
        "lower_log_ticks": score,
        "threshold_upper_ticks": due,
        "debit_upper_ticks": debit,
        "unit": UNIT,
        "budget": 480,
        "risk_denominator": 2**64,
        "raw_sha256": raw.hexdigest(),
        "trace_sha256": path.hexdigest(),
        "enclosure": check.enclosure(geometry, seen),
        "physical_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--prefix", type=Path)
    parser.add_argument("--certificate", type=Path)
    parser.add_argument("--require-crossing", action="store_true")
    opt = parser.parse_args()
    p, raw = check.single(opt.plan)
    if opt.prefix or opt.certificate or opt.require_crossing:
        ensure(
            opt.pin and opt.prefix and opt.certificate,
            "supply pin, prefix and certificate",
        )
        proof, blob = check.single(opt.certificate)
        ensure(type(proof) is dict and type(proof["timed"]) is bool, "record format")
        with opt.prefix.open("rb") as f:
            result = evidence(p, opt.pin, f, proof["timed"])
        ensure(canonical(result) == blob, "different decision")
        ensure(
            not opt.require_crossing or result["status"] == "CROSSING", "no crossing"
        )
        print("CHECKED replay", result["status"], result["consumed"], "slots")
    else:
        verify(p, opt.pin)
        print("CHECKED", optimality(p))
        print("Conditional deadlines in slots", *p["slots"])
        print("Plan SHA-256", basic.sha(raw))
    print("The honest law, outage envelope and physical premises remain unverified.")


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        ArithmeticError,
        IndexError,
        RecursionError,
    ) as e:
        sys.exit("REJECTED " + str(e))
