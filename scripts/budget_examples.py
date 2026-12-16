"""Constructive controls for prefix proration and an expectation-only allowance.

The quantum probability calculation uses exact integer coefficients of 1 and
1/sqrt(2). No Monte Carlo draws, experimental measurements or optimizer.
"""

import io
import json
import math
import sys
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import UNIT, require, verify
from qpv.design import plan

BITS = (0, 1)
FOUR = list(product(BITS, repeat=4))


def probabilities():
    """Expand the Bell projections including the two local output projectors."""
    branches = 0
    for x, u, v in product(BITS, repeat=3):
        # A' starts with one half of a Bell pair. The other start qubits
        # share exactly one cross-cut Bell pair. Apply H^u, then contract
        # with (I tensor X^r Z^s)|Phi+> to get the unnormalised state.
        for r, s in product(BITS, repeat=2):

            def k(b, d, u=u, r=r, s=s):
                return sum(
                    ((-1) ** (j * d) if u else int(j == d))
                    * int(b == (j ^ r))
                    * (-1) ** (s * j)
                    for j in BITS
                )

            for a, t in product(BITS, repeat=2):
                constant = root = 0
                for d, e, b, c in FOUR:
                    # Projectors at A' and B, with the factors 1/2 outside.
                    o = int(b == c) + (-1) ** t * (
                        int(b != c) if v else int(b == c) * (-1) ** b
                    )
                    z = int(d == e) * (-1) ** d + (-1) ** x * int(d != e)
                    val = k(b, d) * k(c, e) * o
                    constant += val * int(d == e)
                    root += val * (-1) ** a * z
                # psi has normalisation 1/sqrt(8*2^u). Coefficients below
                # include one half from each local projector.
                den = 32 * 2**u
                reply = t ^ (s if v else r)
                win = (a ^ reply) == x * (u ^ v)
                require(Q(constant, den) == Q(1, 16), "normalization")
                require(Q(root, den) == Q(1 if win else -1, 16), "CHSH sign")
                branches += 1
    return branches


def factor():
    return [
        (9 if (a ^ b) == x * y else 5) * 10**10 // 8
        for y, x, b, a in product(BITS, repeat=4)
    ]


def score(n, wins):
    # A histogram with that many wins and losses suffices. Only the number
    # of wins enters the score when the two end outputs coincide.
    p = plan(
        block=n,
        expected_slots=n,
        candidates=[factor()],
        schedule="anytime",
        source="analytic-budget-control",
    )
    bins = [0] * 32
    bins[0] = wins
    bins[4] = n - wins
    return verify(p, [(bins, None)], io.BytesIO())


def report():
    count = probabilities()
    # 1/2 + sqrt(2)/4 > 17/20. The upper tail is increasing in p.
    require(2 * 25 > 49, "win probability floor")
    w, n = 461, 480
    lower = Q(math.comb(n, w) * 17**w * 3 ** (n - w), 20**n)
    require(9**w * 5 ** (n - w) > 8**n * 2**65, "more than 65 bits")
    require(lower * 2**64 > 59637, "tail lower bound")
    actual = score(n, w)
    require(actual["max_slope_ticks"] == UNIT // 4, "slope")
    require(actual["debit_upper_ticks"] == 120 * UNIT, "allowance")
    require(
        actual["reason"] == "scheduled-end"
        and score(n, n)["reason"] == "scheduled-end",
        "full charge",
    )
    # Even the larger prorated charge at one nominal second is only 1/2 nat.
    require(
        actual["log_lower_ticks"] - UNIT // 2 > actual["threshold_upper_ticks"],
        "proration",
    )
    # Every twentieth job in probability gets 9,600 fresh unit-cost pairs.
    # The Chebyshev bound uses variance <= n/4 and mean >= 8,160.
    big = score(9600, 8000)
    require(
        big["status"] == "CROSSING" and big["debit_upper_ticks"] == 120 * UNIT,
        "lottery",
    )
    failure = Q(9600, 4 * (8160 - 8000) ** 2)
    return {
        "scope": "Mathematical controls for weakened hypotheses, not device recordings.",
        "exact_projector_branches": count,
        "factor_win": "9/8",
        "factor_loss": "5/8",
        "slope": "1/4",
        "prorated": {
            "active_slots": n,
            "sufficient_wins": w,
            "full_charge_nats": 120,
            "false_accept_lower": float(lower),
            "multiple_of_2^-64_lower_integer": int(lower * 2**64),
            "correct_full_debit_first_look": actual["status"],
            "full_allowance_all_wins": score(n, n)["status"],
        },
        "mean_only": {
            "chance": "1/20",
            "active_slots_if_selected": 9600,
            "expected_resource": 480,
            "sufficient_wins": 8000,
            "false_accept_lower": str((1 - failure) / 20),
        },
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
