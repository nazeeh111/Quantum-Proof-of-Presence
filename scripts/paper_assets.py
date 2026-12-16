"""Produce tables and vector step plots directly from the released study."""

# Keep literal TeX braces readable in the picture primitives.
# ruff: noqa: UP031
import csv
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
PAPER = ROOT / "paper"
DATA = json.loads((RESULTS / "simulation.json").read_text())
MODELS = ("basic", "bounded")
LABELS = {
    "paper_endpoint": "Reconstructed endpoint",
    "paper_stop": "Same, early looks",
    "constant_adapt": "Constant, tuned",
    "constant_ns": "Coupling, same menu",
    "constant_ns_tuned": "Coupling, retuned",
    "mean_floor": "Average, old penalty",
    "range_same_menu": "Range, old menu",
    "range_adapt": "Range, retuned",
    "range_fixed": "Range, locked",
    "range_endpoint": "Range, endpoint",
    "no_recent_cal": "Range, design day",
    "minute_looks": "Range, minute blocks",
}


def value(x):
    return r"$\infty$" if x is None else f"{x:.1f}"


def interval(q):
    return "$[" + ", ".join(r"\infty" if x is None else f"{x:.1f}" for x in q) + "]$"


def table():
    lines = [
        r"\begin{tabular}{@{}lrrrrrrr@{}}",
        r"\toprule",
        r"Policy & Miss & Acq. (s) & Ready & Ready interval & Cold & Share & Pipe\\",
        r"\midrule",
    ]
    for a, heading in zip(MODELS, ("Basic", "Bounded"), strict=True):
        if a == "bounded":
            lines.append(r"\midrule")
        lines.append(r"\multicolumn{8}{@{}l}{\textit{" + heading + r"}}\\[2pt]")
        for label, name in LABELS.items():
            d = DATA[a + "_reference"]["methods"][label]
            t = d["time"]
            cols = [
                name,
                str(d["timeout"]),
                str(d["target_s"]) if d["target_s"] else r"$\infty$",
                value(t["warm"]["q"]),
                interval(t["warm"]["ci"]),
            ]
            cols.extend(value(t[c]["q"]) for c in ("cold", "shared32", "pipeline"))
            lines.append(" & ".join(cols) + r"\\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular}"])


def difficult():
    lines = [
        r"\begin{tabular}{@{}llrrrrrr@{}}",
        r"\toprule",
        r"Arm & Policy & \multicolumn{3}{c}{Drift} & \multicolumn{3}{c}{Stress}\\",
        r"\cmidrule(lr){3-5}\cmidrule(l){6-8}",
        r"& & Miss & Ready & Spent & Miss & Ready & Spent\\",
        r"\midrule",
    ]
    for arm in MODELS:
        if arm == "bounded":
            lines.append(r"\midrule")
        for j, m in enumerate(
            [
                "paper_endpoint",
                "paper_stop",
                "constant_ns_tuned",
                "range_adapt",
                "range_fixed",
                "no_recent_cal",
            ]
        ):
            row = [arm.capitalize() if j == 0 else "", LABELS[m]]
            for scenario in ("drift", "stress"):
                prof = DATA[arm + "_" + scenario]["methods"][m]
                row.extend(
                    [
                        str(prof["timeout"]),
                        value(prof["time"]["warm"]["q"]),
                        value(prof["time"]["warm"]["mean_spent"]),
                    ]
                )
            lines.append(" & ".join(row) + r"\\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular}"])


def figure():
    curves = {
        (a, m): []
        for a in MODELS
        for m in ("paper_stop", "constant_ns_tuned", "range_adapt")
    }
    with gzip.open(RESULTS / "elapsed.csv.gz", "rt") as src:
        for row in csv.DictReader(src):
            key = (row["arm"], row["method"])
            if key in curves and row["case"] == "warm" and row["regime"] == "reference":
                curves[key].append(
                    tuple(
                        float(row[k])
                        for k in ("elapsed_s", "fraction", "cluster_lo", "cluster_hi")
                    )
                )
    draw = [r"\setlength{\unitlength}{1pt}", r"\begin{picture}(452,163)"]

    def line(x, y, size, axis=0):
        if size > 0.001:
            draw.append(
                r"\put(%.3f,%.3f){\line(%d,%d){%.3f}}" % (x, y, 1 - axis, axis, size)
            )

    def label(x, y, text, anchor="c"):
        draw.append(r"\put(%.3f,%.3f){\makebox(0,0)[%s]{%s}}" % (x, y, anchor, text))

    for index, arm in enumerate(MODELS):
        limit = 200 if not index else 360
        x0 = 27 + index * 226
        width, height, base = 188, 112, 28

        def project(s, origin=x0, span=width, end=limit):
            return origin + span * s / end

        def yy(f, origin=base, span=height):
            return origin + span * f

        draw.append(r"{\color{grid}\linethickness{0.35pt}")
        for i in range(5):
            line(x0, yy(i / 4), width)
            line(x0 + width * i / 4, base, height, 1)
        draw.append("}")
        draw.append(r"{\sffamily\scriptsize\color{ink}")
        label(x0, 154, r"\textbf{" + arm.capitalize() + "}", "l")
        for i in range(5):
            label(x0 - 5, yy(i / 4), str(25 * i) + r"\%", "r")
            label(x0 + width * i / 4, base - 10, str(limit * i // 4))
        label(x0 + width / 2, 4, "Projected seconds")
        draw.append("}")
        draw.append(r"{\color{curve!19}")
        points = curves[arm, "range_adapt"]
        if not points or points[-1][0] > limit:
            raise ValueError("range of figure")
        for i, (s, v, lo, hi) in enumerate(points):
            end = points[i + 1][0] if i + 1 < len(points) else limit
            if hi > lo:
                draw.append(
                    r"\put(%.3f,%.3f){\rule{%.3fpt}{%.3fpt}}"
                    % (
                        project(s),
                        yy(lo),
                        project(end) - project(s) + 0.1,
                        yy(hi) - yy(lo),
                    )
                )
        draw.append("}")
        draw.append(r"{\color{ink!65}\linethickness{.45pt}")
        for k in range(47):
            line(x0 + k * 4, yy(0.97725), 2)
        draw.append("}")
        for m, color, pen in [
            ("paper_stop", "base", 1),
            ("constant_ns_tuned", "ink", 1),
            ("range_adapt", "curve", 1.45),
        ]:
            draw.append(r"{\color{%s}\linethickness{%.2fpt}" % (color, pen))
            x, y = x0, base
            for s, v, lo, hi in curves[arm, m]:
                if s > limit:
                    break
                xp, yp = project(s), yy(v)
                line(x, y, xp - x)
                line(xp, y, yp - y, 1)
                x, y = xp, yp
            line(x, y, x0 + width - x)
            draw.append("}")
    draw.append(r"\end{picture}")
    return "%\n".join(draw)


for file, fn in [("reference", table), ("drift", difficult), ("curves", figure)]:
    (PAPER / (file + ".tex")).write_text(fn() + "\n")
