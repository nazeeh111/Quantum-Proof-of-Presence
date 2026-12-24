"""Terminal randomization for the 237-coordinate sharp deadline.

The exact product and finite uniform grid use no logarithms. Compute
unconditional power under the specified law by a positive multinomial
sum, bounding every omitted path even when its terminal payoff is zero.
"""

import argparse
import json
import sys
from fractions import Fraction as F
from math import ceil, comb, prod
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.shared_robustness import solve
from scripts.task_power import U, masses

OUT = ROOT / "results/terminal-power.json"
N = 1615
RISK = 1 << 64
L = 11
UNITS = 10**12
GOAL = F(3909, 4000)
TOP = (F(4 * N, 3 * (N + 480)) ** N) / RISK


def check(w, message):
    if not w:
        raise ValueError(message)


def band(a, b):
    check(0 <= a <= b <= 1, "probability bounds")
    return [(a * UNITS) // 1, ceil(b * UNITS)]


def price(s, n):
    return max(F(1), F(1 + s) / (1 + F(480, n))) ** n / RISK


def endpoints(m, n):
    s, _, _ = solve(m)
    scale = 10**25
    return price(F(s.floor(scale), scale), n), price(F(s.upper(scale), scale), n)


def groups():
    p = list(reversed(masses(237)))
    w = (
        [sum(x for x, y in p[:59])]
        + [p[j][0] for j in range(59, 63)]
        + [sum(x for x, y in p[63:])]
    )
    check(0 < U - sum(w) <= 2048, "single-task error")
    return w


def power(w, cut=8):
    # Bucket 0 is the top plateau. Buckets i=1..4 multiply its factor
    # by (5-i)/5. Any member of bucket 5 kills the whole product.
    check(
        len(w) == 6 and sum(w) <= U and min(w) >= 0 and 0 <= cut <= 12, "power alphabet"
    )
    acc = [0] * (L + 1)
    count = 0
    for j in range(cut + 1):
        terms = [0] * (L + 1)
        for a in range(j + 1):
            for b in range(j - a + 1):
                for c in range(j - a - b + 1):
                    d = j - a - b - c
                    mult = comb(j, a) * comb(j - a, b) * comb(j - a - b, c)
                    joint = mult * prod(
                        x**k for x, k in zip(w[1:5], [a, b, c, d], strict=True)
                    )
                    right = (TOP.numerator * (1 << L) * 4**a * 3**b * 2**c) // (
                        TOP.denominator * 5**j
                    )
                    for bit in range(1, L + 1):
                        terms[bit] += joint * (right >> (L - bit))
                    count += 1
        lead = comb(N, j) * w[0] ** (N - j)
        for bit in range(1, L + 1):
            acc[bit] += terms[bit] * lead
    check(count == comb(cut + 4, 4), "cell count")
    common = U**N
    error = F(N * (U - sum(w)), U) + comb(N, cut + 1) * F(U - w[0], U) ** (cut + 1)
    out = []
    for bit in range(1, L + 1):
        lo = F(acc[bit], common << bit)
        out.append(band(lo, lo + error))
    return out, ceil(error * 10**18), count


def audit():
    _left, limit = endpoints(236, N)
    x, y = endpoints(237, N)
    w = groups()
    raw_mean = F(sum(z * (5 - j) for j, z in enumerate(w)), 5 * U)
    check(abs(raw_mean - 1) < F(1, 100), "plateau mean")
    # 5-level contribution relative to the perfect plateau.
    check(
        TOP * raw_mean**N <= y and TOP * (raw_mean + F(U - sum(w), U)) ** N >= x,
        "clipped mean disagreement",
    )
    check(
        price(F(1, 3), N - 1) < GOAL and limit < GOAL < x - F(1, 2**L) and y < TOP < 1,
        "width or horizon margin",
    )
    digits, err, terms = power(w)
    check(digits[9][1] < UNITS * GOAL <= digits[10][0], "digit boundary")
    p = F(w[0], U)
    loss = TOP - F((TOP * (1 << 10)) // 1, 1 << 10)
    coarse = y - p**N * loss
    check(coarse < GOAL, "ten-bit plateau control")
    return {
        "scope": "Ideal shared CHSH law. A single independent draw after sealing all observed tasks. No live experiment.",
        "width": 237,
        "tasks": N,
        "budget": 480,
        "risk": RISK,
        "target": str(GOAL),
        "uniform_bits": L,
        "probability_scale": UNITS,
        "bound_through_1614_all_widths": ceil(UNITS * price(F(1, 3), N - 1)),
        "bound_at_236": ceil(UNITS * limit),
        "continuous": band(x, y),
        "max_raw_acceptance": band(TOP, TOP),
        "simple_lower_11": ((x - F(1, 1 << L)) * UNITS) // 1,
        "simple_upper_10": ceil(coarse * UNITS),
        "top_draw_cut": (TOP * (1 << L)) // 1,
        "power_by_bits": digits,
        "multinomial_terms": terms,
        "tail_plus_discretization_at_most_in_1e18": err,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    q = audit()
    raw = (json.dumps(q, sort_keys=True, indent=2) + "\n").encode("ascii")
    if args.write:
        with args.write.open("xb") as f:
            f.write(raw)
    else:
        check(OUT.read_bytes() == raw, "power report mismatch")
    print(
        "Terminal power at width 237, from ten to eleven bits",
        q["power_by_bits"][-2:],
        "/",
        UNITS,
    )
    print(q["scope"])


if __name__ == "__main__":
    main()
