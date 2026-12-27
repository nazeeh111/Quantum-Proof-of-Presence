"""Forward, independent lower probability check for the published switch rules."""

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from check import ensure


def propagate(witness, fixed):
    n = witness["slots"]
    ensure(n == (5434 if fixed else 5433), "horizon")
    bets = {}
    for d, j, k in witness["rules"]:
        ensure(
            type(d) is int
            and type(j) is int
            and type(k) is int
            and 1 <= d <= 6
            and (not fixed or d == 2)
            and 0 <= j <= n - d
            and 0 < k < 8**d
            and (d, j) not in bets,
            "rule",
        )
        bets[d, j] = k
    unit = 1 << 80
    p = (unit + math.isqrt(unit * unit // 2)) // 2
    ensure(
        8 * (p - unit // 2) ** 2 < unit * unit < 8 * (p + 1 - unit // 2) ** 2,
        "honest win rational",
    )
    # The forward computation discards paths with at least 1000 losses,
    # even if in doubt. Their probabilities are needed only for an upper bound.
    masses = [1 << 112] + [0] * 999
    win = check.ln_bounds(Fraction(2691, 2500))[0]
    lost = check.ln_bounds(Fraction(1927, 2500))[0]
    target = 64 * check.ln_bounds(Fraction(2))[1] + 480 * 152800000000000
    ordinary = 0
    branches = [0] * 7
    selected = [0] * 7
    for t in range(1, n + 1):
        for j in range(min(t, 999), -1, -1):
            plus = masses[j] * p
            minus = (masses[j - 1] * (unit - p)) if j else 0
            masses[j] = (plus + minus) // unit
        certain = (win * t - target) // (win - lost)
        if certain >= 0:
            # The ordinary hit count increases by at most one in a step.
            ordinary += masses[certain]
            masses[certain] = 0
        d = n - t
        if d <= 6:
            for (r, j), k in bets.items():
                if r != d:
                    continue
                total = win * (t - j) + lost * j
                exponent = (8**r // k).bit_length() - 1
                bonus = (
                    check.ln_bounds(Fraction(8**r, k << exponent))[0]
                    + exponent * check.ln_bounds(Fraction(2))[0]
                )
                ensure(total < target <= total + bonus, "terminal debit")
                branches[r] += masses[j] * k // (8**r)
                selected[r] += masses[j]
                masses[j] = 0
            if fixed and d == 2:
                break
    scale = 10**12
    # A coupling covers the small change from p/2^80 even for an
    # adaptive policy that is not monotone in the win sequence.
    lower = ((ordinary + sum(branches) - n * (1 << 32)) * scale) // (1 << 112)
    ensure(lower >= witness["picounits"] >= 977250000000, "forward deadline")
    return {
        "ordinary_lower_ppt": ordinary * scale // (1 << 112),
        "switched_mass_ppt": [x * scale // (1 << 112) for x in selected],
        "switched_hit_ppt": [x * scale // (1 << 112) for x in branches],
        "honest_lower_ppt": lower,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--write", type=Path)
    a = ap.parse_args()
    decisions = json.loads((ROOT / "results/finish.json").read_bytes())
    result = {}
    for key in ("any_witness", "two_witness"):
        result[key] = propagate(decisions[key], key == "two_witness")
        print(key, result[key], flush=True)
    data = check.canonical(result)
    if a.write:
        with a.write.open("xb") as f:
            f.write(data)
    else:
        ensure(
            (ROOT / "results/finish-forward.json").read_bytes() == data,
            "forward result",
        )


if __name__ == "__main__":
    main()
