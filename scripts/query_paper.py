"""Recompute the adaptive selector, probabilities and manuscript cost comparisons."""

import sys
from fractions import Fraction as F
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import check
import query_check as reader
from qpv.core import digest, require, wire
from scripts import query_policy as app

PAPER = ROOT / "paper" / "access"


def rounded(value, commas=False):
    n = round(value * 1000)
    integer = f"{n // 1000:,}" if commas else str(n // 1000)
    frac = n % 1000
    return integer if commas and not frac else f"{integer}.{frac:03d}"


def text(part):
    return (PAPER / (part + ".tex")).read_text(encoding="ascii")


def curtailed(p):
    """Survival of the previous selector at equally spaced pilot counts."""
    answer = []
    for i in range(600, 1801, 20):
        mass = 0
        for k, weight in ((100, 1003), (101, 21)):
            # Live until k+1 errors or N-k nonerrors.
            for j in range(max(0, i - app.N + k + 1), k + 1):
                mass += weight * comb(i, j) * p**j * (416 - p) ** (i - j)
        answer.append(F(mass, 1024 * 416**i))
    return answer


def fixed(z):
    t = round(100 * z)
    return f"{t // 100}.{t % 100:02d}"


def plot(survival):
    out = [
        r"""\begin{center}
\setlength{\unitlength}{1pt}
\begin{picture}(422,103)"""
    ]
    for origin, name, p, s in zip(
        (29, 249), ("Normal", "Faint"), (19, 28), survival, strict=True
    ):
        out.append(
            rf"\put({origin},94){{\makebox(0,0)[l]{{\small\bfseries\color{{ink}}{name}}}}}"
        )
        for dy, pct in ((0, 0), (31, 50), (62, 100)):
            out.append(
                rf"\put({origin},{20 + dy}){{\color{{faint}}\rule{{157pt}}{{0.35pt}}}}"
            )
            out.append(
                rf"\put({origin - 4},{20 + dy}){{\makebox(0,0)[r]{{\scriptsize {pct}\%}}}}"
            )
        for idx in (600, 1000, 1400, 1800):
            x = fixed(origin + 157 * F(idx - 600, 1200))
            out.append(rf"\put({x},20){{\color{{faint}}\rule{{0.35pt}}{{62pt}}}}")
            out.append(rf"\put({x},10){{\makebox(0,0){{\scriptsize {idx}}}}}")
        for i, t in zip(range(600, 1801, 20), curtailed(p), strict=True):
            x = origin + 157 * F(i - 600, 1200)
            y = 20 + 62 * t
            out.append(
                rf"\put({fixed(x - 1)},{fixed(y - 1)}){{\color{{brick}}\rule{{2pt}}{{2pt}}}}"
            )
            y = 20 + 62 * F(s[i], reader.COMMON)
            out.append(
                rf"\put({fixed(x)},{fixed(y)}){{\color{{teal}}\circle*{{1.65}}}}"
            )
    out.append(r"""\end{picture}
\end{center}
\noindent\note{Probability of needing another outcome after the indicated
number of reads. Markers every 20 reads compare
\textcolor{teal}{the new policy (circles)} and
\textcolor{brick}{the curtailed original (squares)}.}""")
    return ("\n".join(out) + "\n").encode("ascii")


def verify_workload(survival, guide):
    h, l = survival
    low = app.minimax(618227)
    high = app.minimax(618228)
    require(
        low["endpoints"] == [1633, 1803] and high["endpoints"] == [1803],
        "minimax switch",
    )
    stats = reader.verify(high)[1]
    require(
        stats["cut"] == 1633 and reader.decimal(stats["switch"], 9) == "618.227842005",
        "workload boundary",
    )
    for s, k in ((h, 215674), (l, 170448)):
        require(round(F(10**6 * s[1633], s[0])) == k, "switch probability")
    fifty = app.minimax(50000)
    require(
        fifty["mix"] == 55681469886905 and digest(wire(fifty)) in guide, "grid lottery"
    )
    require(
        fifty["endpoints"] == [1175, 1423, 1594, 1717, 1803]
        and fifty["alternate"] == [1127, 1378, 1566, 1706, 1803],
        "supporting grids",
    )
    info = reader.verify(fifty)[1]
    require(
        round(10**6 * info["optimum"]) == 1583149370
        and 0 <= info["cost"] - info["optimum"] < F(1, 10**14),
        "minimax cost",
    )
    average = app.proposal(700000)
    result = reader.verify(average)[1]
    a, b = result["batch"][0]
    require(
        average["endpoints"] == [1683, 1803]
        and round(100 * result["cost"]) == 249304
        and round(100 * (a + 700 * b)) == 251891,
        "balanced cost under stress",
    )
    robust = reader.verify(app.minimax(700000))[1]
    require(robust["optimum"] == robust["cost"] == 2503, "worst workload")
    note = text("workload")
    for literal in (
        "1633",
        "618.227842005",
        "0.215674",
        "0.170448",
        "1683",
        "2493.04",
        "2518.91",
        "2503",
        "55681469886905",
        "1127,1378,1566,1706,1803",
        "1583.149370",
    ):
        require(literal in note, "minimax text " + literal)
    print("Verified both workload objectives and the independent scheduling lottery.")


def verify():
    plan, raw = check.single(reader.DEFAULT)
    require(raw == wire(app.rebuild()), "reconstructed policy")
    stats = reader.verify(plan)[1]
    require(reader.decimal(stats["lower"], 13) == "1341.8246533683598", "dual")
    require(
        reader.decimal(stats["upper"], 13, up=True) == "1341.8246533683674", "primal"
    )
    require(0 < stats["upper"] - stats["lower"] < F(748, 10**14), "query gap")
    require(
        reader.decimal(stats["general"], 6) == "1319.261961", "deadline lower bound"
    )
    for number in (
        reader.decimal(stats["lower"], 13),
        reader.decimal(stats["upper"], 13, up=True),
        reader.decimal(stats["general"], 6),
    ):
        require(number in text("main"), "theorem statement")
    for h, l in zip(reader.TIGHT, reader.GENERAL, strict=True):
        require(f"&{h}&{l}" in text("upper"), "price pair")
    for w in plan["weights"]:
        require(str(w) in text("upper"), "lottery")
    limits = reader.limits(plan["parent"])[0]
    for i, err in enumerate(stats["errors"]):
        slack = limits[i] - err
        require(
            str(int(err * 10**21)) in text("access")
            and reader.decimal(slack * 10**18, 3) in text("access")
            and reader.decimal(limits[i], 15) in text("laws"),
            "selector error",
        )
    old = [app.original(p) for p in (19, 28)]
    require(
        [round(x * 10**6) for x in old] == [1782850200, 1499369470],
        "earliest old decision",
    )
    require(round(10000 * (1 - stats["upper"] / max(old))) == 2474, "relative saving")
    survival = app.tails(plan)
    require(plot(survival) == (PAPER / "survival.tex").read_bytes(), "survival figure")
    for i, p in enumerate((19, 28)):
        flows, err = reader.distribution(plan["knots"], plan["weights"], p)
        require(flows == survival[i] and err == stats["errors"][i], "all probabilities")
        mean = F(sum(flows), reader.COMMON)
        require(F("1341.8246533683673") < mean < F("1341.8246533683674"), "mean")
    print(
        "Independently rebuilt all four policies, both risk certificates and both survival curves.",
        flush=True,
    )
    guide = (ROOT / "docs/adaptive-pilot.md").read_text(encoding="utf8")
    x = [a + b for a, b in zip(*survival, strict=True)]
    require(
        reader.decimal(stats["switch"], 6, up=True) == "786.700108"
        and stats["cut"] == 1706,
        "switch",
    )
    for fee in (0, 10, 50, 100, 200, 500, 787):
        ends = app.optimize(x, fee * 1000)
        case = {**plan, "price_milli": fee * 1000, "endpoints": ends}
        st = reader.verify(case)[1]
        h, l = st["batch"]
        means = [(h[i] + l[i]) / 2 for i in (1, 0)]
        require(st["cost"] == means[0] * fee + means[1], "cost")
        values = [*means, st["cost"]]
        cells = [str(fee), str(len(ends)), *(rounded(z) for z in values)]
        require("&".join(cells) + r"\\" in text("costs"), "paper row " + str(fee))
        long = [str(fee), f"{len(ends):,}", *(rounded(z, True) for z in values)]
        require("| " + " | ".join(long) + " |" in guide, "guide row " + str(fee))
        if fee == 50:
            require(ends == [1175, 1423, 1594, 1717, 1803], "five endpoints")
            require(digest(wire(case)) in guide, "example plan")
        if fee == 100:
            require(ends == [1270, 1553, 1717, 1803], "balanced plan")
        print("   ".join(cells), flush=True)
    for fee, given in ((786700, [1706, 1803]), (786701, [1803])):
        ends = app.optimize(x, fee)
        require(ends == given, "switch neighbor")
        cost = reader.verify({**plan, "price_milli": fee, "endpoints": ends})[1]["cost"]
        if fee == 786700:
            require(round((F(fee, 1000) + 1803 - cost) * 10**6) == 12, "small saving")
    changed = app.proposal(100000, 800000)
    reader.verify(changed)
    require(changed["endpoints"] == [1270, 1553, 1728, 1803], "workload")
    verify_workload(survival, guide)
    print(
        "Verified every grouped cost, the two adjacent prices and a changed workload."
    )


if __name__ == "__main__":
    verify()
