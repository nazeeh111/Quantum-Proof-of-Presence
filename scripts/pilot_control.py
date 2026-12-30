"""Blind pilot control. Apply the hidden law only to the already frozen example."""

import sys
from fractions import Fraction as F
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import check
import port_check
from scripts import pilot_reader

PLAN = ROOT / "data" / "ordered-pilot.json"
PIN = "5be6a1bc2475194490326dc052010e37523a2f6d030ed42e5b3da98c6e70b512"


def law(sign):
    """Probability of a physical cell, conditional on which port is stronger."""
    h, l = F(63, 64), F(1, 2)
    if sign < 0:
        h, l = l, h
    out = [F()] * 32
    for x, y, z, a, b, c in product((0, 1), repeat=6):
        v = F(63 * (12 if y == 0 else 5), 64 * 13)
        ok = (a ^ z ^ (1 - x)) == x * y
        a_mass = (1 + v if ok else 1 - v) / 2
        first = h * z if b else 1 - h * z
        second = l * z if c else 1 - l * z
        out[x + 2 * y + 4 * a + 8 * b + 16 * c] += a_mass * first * second / 8
    check.ensure(sum(out) == 1 and min(out) >= 0, "law")
    return out


def moment(p, switch):
    """Every possible old orientation yields the same next lagged expectation."""
    pol = p["policy"]
    check.ensure(pol["streak"] == 1 and p["model"]["lag"] == 3, "not this control")
    cube = pilot_reader.ceiling_cube(pol["table"])
    dist = {s: law(s) for s in (-1, 1)}
    values = []
    for previous in (-1, 1):
        delta = 0
        for j, a in enumerate(dist[previous]):
            if not 8 <= j < 24:
                continue
            direction = pol["polarity"] * (1 if j < 16 else -1)
            for now in (-1, 1):
                transition = 1 - switch if now == previous else switch
                for k, b in enumerate(dist[now]):
                    cell = k if direction == 1 else pilot_reader.PERM[k]
                    delta += a * transition * b * cube[cell]
        values.append(delta / pilot_reader.GRID)
    check.ensure(values[0] == values[1], "dependence on absolute orientation")
    return values[0]


def control():
    p, b = check.single(PLAN)
    check.ensure(pilot_reader.digest(b) == PIN, "changed example")
    pilot_reader.verify(p)
    _, debit = port_check.factors(p["policy"]["table"])
    pilot = p["forecast"]
    upper = F(pilot["upper_excess"])
    known = moment(p, F(31, 32))
    shifted = moment(p, F(1, 2))
    check.ensure(known <= upper < 0 < shifted, "example no longer brackets shift")
    gate = 64 * check.ln_bounds(F(2))[1]
    # Same Holder and tick allowances as the data-only forecast.
    for n in range(12500, 60000001, 12500):
        bound = F(gate + 480 * debit + n, 3 * check.UNIT) + (n - 3) * known
        if bound <= -4 * F(4363, 1000):
            check.ensure(n <= pilot["slots"], "deadline ordering")
            return known, upper, shifted, n
    raise ValueError("no model deadline")


if __name__ == "__main__":
    actual, estimated, white, slots = control()
    for name, val in (
        ("model", actual),
        ("pilot upper", estimated),
        ("no memory", white),
    ):
        print(
            name,
            "inverse moment excess (ppm, rounded for display)",
            f"{float(10**6 * val):.5f}",
        )
    print("Model bound for the learned rule", slots, "test slots.")
    print("Changing the transition law defeats transfer. Simulation only.")
