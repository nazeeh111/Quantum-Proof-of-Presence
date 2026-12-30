"""Reproduce the integer tables and vector clock plot in the manuscript."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import check
import portfolio_check
from scripts import broadcast_report as report
from scripts.memory_records import need

PAPER = ROOT / "paper" / "memory"


def witnesses():
    p = check.single(ROOT / "data" / "portfolio.json")[0]
    prices = portfolio_check.verify(p)
    need(
        p["extra_packets"] == 7 and portfolio_check.continuous_floor(p) == 17527459,
        "portfolio boundary",
    )
    need(
        p["weights"] == [185776, 2691562, 13535822, 230555, 133501],
        "portfolio allocation",
    )
    need(
        p["slots"] == [725000, 3137500, 24625000, 412500, 1212500],
        "portfolio deadlines",
    )
    need(
        p["obstruction"] == [3464, 3476648, 13943548, 1, 103803],
        "portfolio obstruction",
    )
    rows = [model["policy"] for model in p["designs"]]
    need(
        [w["polarity"] for w in rows] == [1, 1, 1, -1, 1]
        and all(w["order"] == w["streak"] == 1 for w in rows),
        "policy class",
    )
    out = [
        r"""\pagetopic{Integer witnesses for the shared test}\label{sec:witness}
Column $k$ gives $10^{10}(G_k-1)$ at cell
$j=x+2y+4a+8b+16c$, using binary outcomes. Label the previous
lone click first, except in column 4 where it is second. Use one
after agreements and on the first post-pilot slot. The table below
specifies every active factor.
\begin{center}
\footnotesize
\setlength{\tabcolsep}{7.5pt}
\renewcommand{\arraystretch}{1.025}
\begin{tabular}{@{}rrrrrr@{}}
\toprule
$j$ & 1 & 2 & 3 & 4 & 5\\
\midrule"""
    ]
    for j in range(32):
        if j in (8, 16, 24):
            out.append(r"\addlinespace[2pt]")
        out.append(
            str(j)
            + " & "
            + " & ".join("$" + str(r["table"][j] - 10**10) + "$" for r in rows)
            + r"\\"
        )
    out.append(r"""\bottomrule
\end{tabular}

\smallskip
\setlength{\tabcolsep}{4.5pt}
\begin{tabular}{@{}rrrrrr@{}}
\toprule
$k$ & $m$& $10^{10}c$ & $10^{18}r$ & $u_{-}$ & $u_{+}$\\
\midrule""")
    for k, (row, (_, price)) in enumerate(zip(rows, prices, strict=True), 1):
        minus, zero, plus = row["vector"]
        need(zero == 10**17 and price % 10**5 == 0, "witness units")
        out.append(
            " & ".join(
                map(str, (k, row["degree"], price // 10**5, row["rate"], minus, plus))
            )
            + r"\\"
        )
    out.append(r"""\bottomrule
\end{tabular}
\end{center}
\noindent\note{In every column $u_0=10^{17}$. The sign refers to the
actual stronger link at the preceding slot. To verify calibration
subtract $1+c((-1)^{xy}AD-1/2)$ and check that the residual is
in the span of $f(D,E,DE)$ from Section~\ref{sec:KL}. Calculate
$L$ from the first eight cells. For the row inequalities use the
coupled law of Section~\ref{sec:box}, including both possible
orientation transitions.}""")
    return "\n".join(out) + "\n"


def plot():
    s = report.summary(report.inputs())
    h = s["host"]
    need(
        s["primary_hits"] == s["cover_hits"] == 320 and not h["joint_misses"],
        "joint result",
    )
    curves = h["curves_ns"]
    need(
        curves["hi"]["target"] == 20650348729
        and curves["oracle_lo"]["target"] == 191429855000,
        "clock ranks",
    )
    need(curves["gap_lower"]["steps"][0][0] == 71342400505, "minimum lead")
    parts = [
        r"""\begin{center}
\setlength{\unitlength}{1pt}
\begin{picture}(430,143)
\put(134,23){\color{faint!45}\rule{24pt}{97pt}}"""
    ]
    for t in range(0, 241, 30):
        x = 38 + 1.5 * t
        parts.append(rf"\put({x:g},23){{\color{{faint}}\rule{{0.25pt}}{{97pt}}}}")
        parts.append(rf"\put({x:g},13){{\makebox(0,0){{\scriptsize {t}}}}}")
    for pct in (0, 25, 50, 75, 100):
        y = 23 + 97 * pct / 100
        parts.append(rf"\put(38,{y:g}){{\color{{faint}}\rule{{360pt}}{{0.25pt}}}}")
        parts.append(rf"\put(32,{y:g}){{\makebox(0,0)[r]{{\scriptsize {pct}\%}}}}")
    for k, colour in (("oracle_lo", "brick"), ("hi", "teal")):
        a, b = 38.0, 23.0
        parts.append(r"{\color{" + colour + "}")
        for t, n in [*curves[k]["steps"], [240 * 10**9, 320]]:
            x = 38 + 1.5 * t / 10**9
            y = 23 + 97 * n / 320
            need(x >= a and y >= b, "order")
            # Filled rectangles preserve even the sub-point jumps.
            if x > a:
                parts.append(
                    rf"\put({a - 0.46:.3f},{b - 0.46:.3f}){{\rule{{{x - a + 0.92:.3f}pt}}{{0.92pt}}}}"
                )
            if y > b:
                parts.append(
                    rf"\put({x - 0.46:.3f},{b - 0.46:.3f}){{\rule{{0.92pt}}{{{y - b + 0.92:.3f}pt}}}}"
                )
            a, b = x, y
        parts.append("}")
    parts.append(r"""\put(38,133){\makebox(0,0)[l]{\small\bfseries\color{ink}Fraction of requests reaching the threshold}}
\put(170,107){\makebox(0,0)[l]{\colorbox{white}{\small\bfseries\color{teal}Checked delivery}}}
\put(292,59){\makebox(0,0)[l]{\colorbox{white}{\small\bfseries\color{brick}Ideal release}}}
\put(410,13){\makebox(0,0)[l]{\scriptsize s}}
\end{picture}
\end{center}""")
    return "\n".join(parts) + "\n"


def followup():
    """Check printed bounds, integer witnesses and paired observations at source."""
    from fractions import Fraction

    import bits_check
    import visibility_check
    from scripts import broadcast_audit, memory_math

    p, _ = check.single(ROOT / "data/visibility.json")
    visibility_check.verify(p, bits_check.PARENT)
    tilts = (PAPER / "tilts.tex").read_text(encoding="ascii")
    for i, w in enumerate(p["witnesses"], 1):
        line = "&".join(map(str, [i, *w["v"]])) + r"\\"
        prob = f"0.{w['bound_ticks']:015d}"
        need(
            line in tilts and f"& {w['r']} & {prob}" in tilts,
            "visibility table " + str(i),
        )
    beta = [628, -2645, 520, -590, 2636, -619, -514, -619, -514, -619, -514]
    need(
        ",".join(map(str, beta))
        in (PAPER / "visibility.tex").read_text(encoding="ascii"),
        "faint coefficients",
    )
    for i, ticket in enumerate(p["tables"]["F"]):
        z, f, _, _ = memory_math.features(i)
        need(
            ticket == 10**10 + 62700000 * (z + memory_math.dot(beta, f) / 10000),
            "faint score",
        )
    choice = check.single(bits_check.DEFAULT)[0]
    bits_check.verify(choice)
    need(
        choice["necessary"] == 1803
        and choice["query"] == [1803, 101, 21]
        and choice["probability_ticks"] == [6155767714, 3785202, 333481646418, 85]
        and choice["deadlines"] == [800000, 30000000]
        and choice["target_ppm"] == 977250,
        "individual query claim",
    )
    paired, _ = broadcast_audit.paired()
    doc = (PAPER / "pairs.tex").read_text(encoding="ascii")
    for law, name in (("H", "finite"), ("L", "fog")):
        for code, x in paired[name]["arms"].items():
            label = {
                "contrast": "Isolated-bit pilot",
                "original": "Original pilot",
            }.get(code, "Fixed $\\mathsf " + code + "$")
            n = x["rank63"]
            rank = "--" if n is None else f"{n / 250000:.2f}"
            avg = float(Fraction(x["restricted_mean_seconds"]))
            row = (
                f"{law} & {label} &{x['in_time']}&{x['timeouts']}&{rank}&{avg:.4f}"
                + r"\\"
            )
            need(row in doc, "paired row " + name + " " + code)


def files():
    return {
        "witness.tex": witnesses().encode("ascii"),
        "clockplot.tex": plot().encode("ascii"),
    }


def verify(materialize=False):
    followup()
    for name, expected in files().items():
        src = PAPER / name
        if materialize:
            with src.open("xb") as f:
                f.write(expected)
        need(src.read_bytes() == expected, "different generated source " + name)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--materialize", action="store_true")
    verify(ap.parse_args().materialize)
    print(
        "Checked all five portfolio tables, analytic parameters and every plotted clock step."
    )
