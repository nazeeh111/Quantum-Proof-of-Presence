"""Prospectively specified inference on conclusive and unresolved delivery records.

The clocks here describe user-space service. They never certify light cones.
"""

from fractions import Fraction

N = 144
NS = 1_000_000_000
Q = Fraction(3909, 4000)
EARLY = 190 * NS
BETWEEN = 195 * NS
LATE = 360 * NS
CANDIDATE = "range_adapt"
END = "paper_endpoint"
STOP = "paper_stop"
JOINT = (CANDIDATE, END, STOP)
ARMS = (END, STOP, "constant_ns_tuned", CANDIDATE, "range_fixed")
LOW = (Fraction(1, 50), Fraction(44, 1000))
HIGH = (Fraction(10), Fraction(6, 1000))


def bracket(row):
    """Observable receipt, with one ms and 100 ppm extra on both clocks."""
    times = row["receipt_ns"], row["utc_elapsed_ns"]
    if any(type(t) is not int or t < 0 for t in times):
        raise ValueError("invalid clock")
    pad = 1_000_000 + (max(times) + 9999) // 10000
    return max(0, min(times) - pad), max(times) + pad


def acceptance(pair, arm):
    if pair.get("interrupted"):
        return 0, None  # Unidentified. Even a partial receipt cannot improve this arm.
    row = pair["arms"][arm]
    if row["status"] == "TIMEOUT":
        return None, None
    if row["status"] != "CROSSING":
        raise ValueError("unrecognized outcome")
    return bracket(row)


def indicators(pair):
    windows = {a: acceptance(pair, a) for a in JOINT}
    lower = all(
        hi is not None and hi <= (EARLY if a == CANDIDATE else LATE)
        for a, (_, hi) in windows.items()
    )
    upper = any(
        windows[a][0] is not None and windows[a][0] <= BETWEEN for a in (END, STOP)
    )
    return int(lower), int(upper)


def reaches(n, ones, bet, q=Q):
    """Exact comparison with 1/alpha. One unit on a one and z on a zero."""
    if not 0 <= ones <= n or n <= 0:
        raise ValueError("event totals")
    z, alpha = bet
    return alpha * z ** (n - ones) >= (q + z * (1 - q)) ** n


def confidence_ppm(n, ones, bet):
    """Round outward by monotone integer inversion. Does not use log or root floats."""
    lower = bet[0] < 1
    a, b = 0, 1_000_000
    while b - a > 1:
        mid = (a + b) // 2
        if reaches(n, ones, bet, Fraction(mid, 1_000_000)) == lower:
            a = mid
        else:
            b = mid
    return a if lower else b


def rank_end(times):
    finite = sorted(t for t in times if t is not None)
    k = (Q.numerator * len(times) + Q.denominator - 1) // Q.denominator
    return finite[k - 1] if k and len(finite) >= k else None


def quantiles(pairs, arm):
    windows = [acceptance(r, arm) for r in pairs]
    return [rank_end([x[j] for x in windows]) for j in (0, 1)]


def inference(pairs):
    if len(pairs) != N or [r["index"] for r in pairs] != list(range(N)):
        raise ValueError("the fixed study requires 144 consecutive enrollments")
    lower, upper = map(sum, zip(*(indicators(p) for p in pairs), strict=True))
    return {
        "n": N,
        "unresolved": [r["index"] for r in pairs if r.get("interrupted")],
        "joint_timely": lower,
        "possibly_early_reference": upper,
        "joint_lower_ppm": confidence_ppm(N, lower, LOW),
        "either_reference_upper_ppm": confidence_ppm(N, upper, HIGH),
        "qualifies": reaches(N, lower, LOW) and reaches(N, upper, HIGH),
        "target_ns": {a: quantiles(pairs, a) for a in ARMS},
    }
