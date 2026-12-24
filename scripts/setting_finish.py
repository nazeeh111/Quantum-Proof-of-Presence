"""Finite power of a one-look score with a small final bet on fresh settings.

The ordinary fixed average and all laws are those of scripts/deadline.py.
All probabilities and the numerical error bounds use rational arithmetic.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import deadline as d
from scripts import power as pw
from scripts.edgeworth import Bound, exponential

OUT = ROOT / "results/setting-finish.json"
SCALE = 10**12
P = [q / 4 for row in pw.honest()[0] for q in row]
TICKS, C, U = d.average(d.DATA["average"])
GATE = 64 * pw.log_ticks(Q(2))[1] + 480 * C
FLOOR = Q(1, 8)
req = pw.require


@lru_cache(None)
def logarithm(f):
    """Log of a positive rational, outward ticks including range reduction."""
    req(isinstance(f, Q) and f > 0, "positive rational")
    if f < 1:
        a, b = logarithm(1 / f)
        return -b, -a
    count = 0
    while f > 2:
        count += 1
        f /= 2
    return tuple(
        x + count * y for x, y in zip(pw.log_ticks(f), pw.log_ticks(Q(2)), strict=True)
    )


@lru_cache(None)
def prefix(n):
    return Bound(P, TICKS, n)


def thresholds(m, r):
    """Smallest prefix tick count supporting j winning ranks, j from 1 to m."""
    return [GATE - logarithm(r + (1 - r) * Q(m, j))[0] for j in range(1, m + 1)]


def limits(n, b, r=FLOOR, *, bits=None):
    """Used ticks give a lower bound. Unrounded terminal ratios give an upper one."""
    req(type(b) is int and 0 <= b <= 3 and 0 < r < 1, "suffix domain")
    req(bits is None or type(bits) is int and 0 <= bits <= 3 * b, "fresh bits")
    m = 4**b if bits is None else 2**bits
    body = prefix(n - b)
    gates = thresholds(m, r)
    req(gates == sorted(gates) and gates[-1] == GATE, "terminal prices")
    # The ordinary prefix has integer ticks. A value equal to the gate passes.
    lower = 1 - sum(body.cdf(Q(g - 1, pw.TICK), True) for g in gates) / m
    loosest = [GATE - logarithm(r + (1 - r) * Q(m, j))[1] for j in range(1, m + 1)]
    upper = 1 - sum(body.cdf(Q(g - 1, pw.TICK), False) for g in loosest) / m
    req(0 <= lower <= upper <= 1, "boundary ordering")
    return [math.floor(lower * SCALE), math.ceil(upper * SCALE)]


def universal(n, m=128):
    """Any final nonnegative fair bet after n ordinary slots. Use a left sum."""
    body = prefix(n)
    misses = Q(0)
    for j in range(1, m):
        x = GATE - logarithm(Q(m, j))[1]
        misses += body.cdf(Q(x - 1, pw.TICK), False)
    return math.ceil((1 - misses / m) * SCALE)


def late_bound():
    """The capital retained on losing suffices for continuation to 240 seconds."""
    loss = logarithm(FLOOR)[0]
    f = sum(
        q * exponential(-Q(t, 2 * pw.TICK))[1] for q, t in zip(P, TICKS, strict=True)
    )
    exponent = Q(GATE - loss, 2 * pw.TICK) + (60_000_000 - 3) * (f - 1)
    bits = math.floor(-exponent / d.LN2)
    req(bits >= 27, "continuation power")
    return {
        "negative_exponent_lower_ppm": math.floor(-exponent * 10**6),
        "miss_at_most_two_to_minus": bits,
    }


def proof():
    req(U == 4 * 10**10 and GATE == 69819562211836544, "fixed design")
    n = 143 * d.RATE + d.RATE // 2
    t = int(pw.ETA * SCALE)
    alternatives = [limits(n, b) for b in range(4)]
    req(max(x[1] for x in alternatives[:3]) < t <= alternatives[3][0], "three pairs")
    low_floor = limits(n, 2, Q(1, 128))
    req(low_floor[0] >= t, "small floor")
    split = {str(bits): limits(n, 2, bits=bits) for bits in (4, 5, 6)}
    req(
        split["4"] == alternatives[2]
        and split["4"][1] < t <= min(split["5"][0], split["6"][0]),
        "five-bit transition",
    )
    whole = limits(144 * d.RATE, 1)
    req(whole[0] >= t, "one final pair")
    # All half-second deadlines above the previous 139-second converse
    # through 143 seconds, prefix length exactly deadline minus 3.
    prior = [universal(half * (d.RATE // 2) - 3) for half in range(279, 287)]
    req(max(prior) < t, "arbitrary one-shot continuation at earlier deadlines")
    m = 4**3
    gates = thresholds(m, FLOOR)
    loss = logarithm(FLOOR)[0]
    for j in range(1, m + 1):
        win = FLOOR + (1 - FLOOR) * Q(m, j)
        req(
            win * j + FLOOR * (m - j) == m and gates[j - 1] == GATE - logarithm(win)[0],
            "matched price",
        )
    return {
        "model": "Independent P, B=480, 2^-64, acquisition only. No physical evidence.",
        "scale": SCALE,
        "target": t,
        "ordinary_gate_ticks": GATE,
        "slope_ticks": C,
        "success_143500ms_floor_one_eighth_by_final_pairs": alternatives,
        "success_143500ms_two_pairs_floor_one_128": low_floor,
        "success_143500ms_two_slots_floor_one_eighth_by_split_bits": split,
        "success_144000ms_one_pair_floor_one_eighth": whole,
        "one_fair_finish_power_upper_at_ms": {
            str(i * 500): v for i, v in enumerate(prior, 279)
        },
        "one_fair_finish_subdivisions": 128,
        "minimum_prefix_ticks_by_winning_count_1_to_64": gates,
        "floor_ticks": loss,
        "continued": late_bound(),
        "prefix_fourier_certificate": prefix(n - 3).record,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument(
        "--write",
        type=Path,
        help="write a fresh report instead of comparing with the release",
    )
    a = p.parse_args()
    data = proof()
    blob = (json.dumps(data, sort_keys=True, indent=2) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as f:
            f.write(blob)
    else:
        req(blob == OUT.read_bytes(), "different setting power")
    print(
        "At 143.50 seconds, lower and upper power in trillionths for 0 to 3 final setting pairs"
    )
    print(data["success_143500ms_floor_one_eighth_by_final_pairs"])
    print("Acquisition under the analytical honest law only.")


if __name__ == "__main__":
    main()
