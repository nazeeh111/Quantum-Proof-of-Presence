"""Necessary task counts from exact finite-width slopes. Every displayed
transition is decided with rational log bounds independent of the initial guess.
"""

import argparse
import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import shared_robustness as decomposition
from scripts import task_power as t
from scripts.vector_link import GATES, link

OUT = ROOT / "results/task-frontier.json"
FIG = ROOT / "paper/tasks/limits.tex"
WIDTHS = (
    1,
    8,
    12,
    24,
    32,
    60,
    64,
    80,
    100,
    112,
    128,
    160,
    200,
    220,
    *range(231, 241),
    259,
    512,
)
TARGET = t.Q
RISK = 64
UNIT = 10**12


def check(p, reason):
    if not p:
        raise ValueError(reason)


def bound(n, b, s, peak):
    """Log of the honest probability bound before truncation at one."""
    stake = min(F(1), max(F(0), F(n, b) - 1 / s)) if b and peak else F(1)
    num = 1 + stake * s
    x, y = t.logs(num if peak else num / (1 + F(b, n)))
    a, z = t.logs(F(2))
    if peak:
        return n * x - b * stake - RISK * z, n * y - b * stake - RISK * a
    return max(0, n * x) - RISK * z, max(0, n * y) - RISK * a


def first(s, b, peak):
    lo, hi = 1, 5000
    low, high = t.logs(TARGET)
    while hi - lo > 1:
        n = (hi + lo) // 2
        if bound(n, b, s[1], peak)[1] < low:
            lo = n
        else:
            hi = n
    # Monotone in the slope and in n. If either log interval straddles
    # the gate the program must refuse, including under finite precision.
    a = bound(lo, b, s[1], peak)[1]
    c = bound(hi, b, s[0], peak)[0]
    check(a < low <= high <= c, "uncertain necessary horizon")
    return {
        "first_not_excluded": hi,
        "previous_probability_up": t.upper_exp(a),
        "log_margin_before_up_1e15": math.ceil((a - low) * 10**15),
        "log_margin_after_down_1e15": math.floor((c - high) * 10**15),
    }


def item(m):
    exact, _, _ = decomposition.solve(m)
    scale = 10**22
    s = F(exact.floor(scale), scale), F(exact.upper(scale), scale)
    out = {
        "basic": first(s, 0, True),
        "maximum_charge": first(s, 480, True),
        "product_charge": first(s, 480, False),
    }
    if 231 <= m <= 240:
        n = 1615
        v = [((1 + z) / (1 + F(480, n))) ** n / F(2**64) for z in s]
        out["continuous_terminal_1615"] = t.picoband(*v)
    return out


def calculate():
    rows = {str(m): item(m) for m in WIDTHS}
    for name in ("basic", "maximum_charge", "product_charge"):
        series = [a[name]["first_not_excluded"] for a in rows.values()]
        check(
            series == sorted(series, reverse=True),
            "discarding a suffix should be allowed",
        )
    rates = [
        link(GATES, m, speed, 25000, 2000, 10**6, 118000, 150, 250)
        for m, speed in [
            (231, 1000),
            (232, 1000),
            (233, 1000),
            (237, 1000),
            (237, 1020),
            (259, 1000),
        ]
    ]
    return {
        "scope": "Necessary horizons, not a guarantee of attainability. The ten continuous-draw entries allow an independent trusted final uniform variate. Link margins are geometric projections.",
        "target": str(TARGET),
        "probability_unit": UNIT,
        "bounds": rows,
        "projections": rates,
    }


def draw(data):
    # Display positions are descriptive. Gate checks use the integer enclosures.
    def ordinate(x):
        return 27 + (x / 10**9 - 973) * 23

    points = []
    for y in range(974, 980):
        q = int(ordinate(y * 10**9))
        points.append(
            rf"\put(46,{q}){{\color{{grid}}\line(1,0){{346}}}}\put(0,{q}){{\makebox(40,0)[r]{{{y / 10:.1f}\%}}}}"
        )
    q = ordinate(977250000000)
    points.append(
        rf"\put(46,{q:.2f}){{\color{{rust}}\linethickness{{.85pt}}\line(1,0){{346}}}}"
    )
    points.append(
        rf"\put(50,{q + 7:.2f}){{\color{{rust}}\makebox(0,0)[l]{{target 97.725\%}}}}"
    )
    for j in range(231, 241):
        x = 61 + 35 * (j - 231)
        a, b = data["bounds"][str(j)]["continuous_terminal_1615"]
        check(
            a <= b <= a + 1 and (b < 977250000000 if j <= 236 else a > 977250000000),
            "chart crossing",
        )
        y = ordinate((a + b) / 2)
        points.append(
            rf"\put({x},{y:.2f}){{\color{{sea}}\circle*{{5}}}}\put({x},14){{\makebox(0,0){{{j}}}}}"
        )
    points.append(r"\put(219,0){\makebox(0,0){Aligned coordinates per task}}")
    return "\n".join(points) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--write", action="store_true", help="generate new result and LaTeX picture"
    )
    a = p.parse_args()
    data = calculate()
    results = [
        (OUT, json.dumps(data, indent=2, sort_keys=True) + "\n"),
        (FIG, draw(data)),
    ]
    if a.write:
        check(not any(f.exists() for f, _ in results), "outputs already exist")
    for f, s in results:
        if a.write:
            with f.open("x", encoding="ascii") as h:
                h.write(s)
        else:
            check(f.read_text("ascii") == s, "different frontiers")
    print(
        "Matched necessary horizons at",
        len(WIDTHS),
        "widths and six hypothetical link cases.",
    )


if __name__ == "__main__":
    main()
