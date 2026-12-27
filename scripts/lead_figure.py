"""Two views of the same pair of tests from the complete certified curves."""
# ruff: noqa: UP031

import argparse
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
X = ROOT / "results/lead-curve.json"
TEX = ROOT / "paper/lead_plots.tex"
SVG = ROOT / "output/paired-lead.svg"
TARGET = 0.97725
TEAL = "#00675e"
ORANGE = "#974516"
BLACK = "#102f3b"
MUTED = "#435d66"
RULE = "#d2dedb"


def need(ok):
    if not ok:
        raise ValueError("lead chart identity")


def series(data):
    rows = data["points"]
    need([r["s"] for r in rows] == list(range(1, 241)))
    arr = {f: [0] + [v[f][0] / 1e9 for v in rows] for f in ("T", "R", "both")}
    arr["both"][0] = arr["R"][-1]
    for f, q in (("T", 173), ("R", 215)):
        need(arr[f][q - 1] < TARGET <= arr[f][q])
    need(arr["both"][25] >= TARGET > arr["both"][26])
    need(all(abs(x - 321340650) < 600 for x in rows[41]["both"]))
    return arr


def segments(values, start, end, left, base, w, h):
    def xy(i):
        return left + w * (i - start) / (end - start), base + h * values[i]

    for j in range(start, end):
        x, y = xy(j)
        u, v = xy(j + 1)
        yield x, y, u, y
        if round(y, 3) != round(v, 3):
            yield u, y, u, v


def picture(rows):
    out = [r"\setlength{\unitlength}{1pt}%", r"\begin{picture}(452,355)%"]
    a = out.append

    def paint(color, width):
        a(r"{\color{%s}\linethickness{%spt}%%" % (color, width))

    def line(x, y, x2, y2):
        need(x == x2 or y == y2)
        d = abs(x - x2) + abs(y - y2)
        if d < 0.001:
            return
        a(
            r"\put(%.3f,%.3f){\line(%s){%.3f}}%%"
            % (min(x, x2), min(y, y2), "0,1" if x == x2 else "1,0", d)
        )

    def label(x, y, s, where="c"):
        a(r"\put(%.3f,%.3f){\makebox(0,0)[%s]{\footnotesize %s}}%%" % (x, y, where, s))

    def chart(y, start, end, step, items, title, axis):
        l = 36
        w = 395
        h = 103

        def xx(t):
            return l + w * (t - start) / (end - start)

        label(l, y + h + 33, r"\textbf{" + title + "}", "l")
        label(l + w / 2, y - 26, axis)
        paint("grid", 0.36)
        for j in range(5):
            line(l, y + j * h / 4, l + w, y + j * h / 4)
        for j in range(start, end + 1, step):
            line(xx(j), y, xx(j), y + h)
        a("}%")
        for j in (0, 1, 2, 3, 4):
            label(l - 5, y + j * h / 4, str(25 * j) + r"\%", "r")
        for j in range(start, end + 1, step):
            label(xx(j), y - 11, str(j))
        paint("ink", 0.48)
        for j in range(79):
            line(l + 5 * j, y + h * TARGET, l + 5 * j + 1.7, y + h * TARGET)
        a("}%")
        for f, color in items:
            paint(color, 1.12)
            for v in segments(rows[f], start, end, l, y, w, h):
                line(*v)
            a("}%")
        for t, key, text in (
            [(173, "T", "173 s"), (215, "R", "215 s")]
            if start
            else [(25, "both", "25 s"), (42, "both", "42 s")]
        ):
            u = xx(t)
            v = y + h * rows[key][t]
            paint("base" if key == "R" else "curve", 0.6)
            line(u, v, u, y + h + 5)
            a(r"\put(%.3f,%.3f){\circle*{3.2}}%%" % (u, v))
            label(u, y + h + 11, text)
            a("}%")
        if start:
            label(l + 7, y + h * 0.76, r"\textcolor{curve}{Coupled}", "l")
            label(l + 7, y + h * 0.62, r"\textcolor{base}{Setting-wise}", "l")
        else:
            label(xx(45), y + h * 0.33, r"$32.134\%$", "l")

    chart(
        212,
        80,
        240,
        20,
        [("T", "curve"), ("R", "base")],
        "A. Cumulative acceptance",
        "Acquisition time (s)",
    )
    chart(
        31,
        0,
        80,
        10,
        [("both", "curve")],
        "B. Both accept and attain the required lead",
        "Required lead (s)",
    )
    a(r"\end{picture}%")
    return "\n".join(out) + "\n"


def illustration(rows):
    items = [
        '<svg viewBox="0 0 1160 484" width="1160" height="484" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="headline explanation">',
        '<title id="headline">A 42-second quantile difference, a 25-second paired guarantee</title>',
        '<desc id="explanation">Under a modeled honest distribution, the two time quantiles are 173 and 215 seconds. Both accept with at least 42 seconds between them on about 32.134 percent of streams. This is an acquisition calculation.</desc>',
        '<rect width="1160" height="484" fill="#f8faf8"/>',
    ]
    a = items.append

    def label(x, y, text, size=16, color=BLACK, weight="400", anchor="start"):
        a(
            '<text x="%.2f" y="%.2f" text-anchor="%s" fill="%s" font-size="%s" font-weight="%s" font-family="Arial, Helvetica, sans-serif">%s</text>'
            % (x, y, anchor, color, size, weight, escape(text))
        )

    def line(x1, y1, x2, y2, col=RULE, r=1, dash=""):
        a(
            '<path fill="none" d="M%.2f,%.2fL%.2f,%.2f" stroke="%s" stroke-width="%s" %s/>'
            % (
                x1,
                y1,
                x2,
                y2,
                col,
                r,
                ('stroke-dasharray="' + dash + '"') if dash else "",
            )
        )

    def point(x, y, col):
        a(
            '<circle cx="%.2f" cy="%.2f" r="5.3" stroke="white" stroke-width="1.7" fill="%s"/>'
            % (x, y, col)
        )

    label(37, 37, "BOUNDED BELL TEST     /     ANALYTICAL MODEL", 14, TEAL, "700")
    label(37, 80, "Two ways to measure the time saved", 34, BLACK, "600")
    label(1120, 77, "250,000 slots/s    ·    240 s horizon", 17, MUTED, "400", "end")
    line(38, 101, 1120, 101)
    line(580, 122, 580, 449)

    def chart(l, t0, t1, title, subtitle, curves):
        w = 445
        h = 184
        v = 387

        def xx(t):
            return l + (t - t0) * w / (t1 - t0)

        def yy(p):
            return v - h * p

        label(l - 55, 136, title, 22, BLACK, "600")
        label(l - 55, 163, subtitle, 16, MUTED)
        for value in (0, 0.25, 0.5, 0.75, 1):
            y = yy(value)
            label(l - 10, y + 5, "%d%%" % int(100 * value), 14, MUTED, "400", "end")
            line(l, y, l + w, y)
        for i in range(5):
            t = t0 + i * (t1 - t0) // 4
            label(xx(t), 411, str(t), 15, MUTED, "400", "middle")
        line(l, yy(TARGET), l + w, yy(TARGET), MUTED, 1.4, "2 4")
        for key, color in curves:
            seg = list(segments(rows[key], t0, t1, l, v, w, -h))
            path = "M%.2f %.2f" % seg[0][:2] + "".join(
                "L%.2f %.2f" % s[2:] for s in seg
            )
            a(
                '<path d="%s" fill="none" stroke="%s" stroke-width="3.3" stroke-linejoin="round"/>'
                % (path, color)
            )
        marks = [(173, "T"), (215, "R")] if t0 else [(25, "both"), (42, "both")]
        for t, key in marks:
            col = ORANGE if key == "R" else TEAL
            x, y = xx(t), yy(rows[key][t])
            line(x, y, x, 197, col, 1.2, "3 4")
            point(x, y, col)
            label(x, 192, str(t) + " s", 15, col, "700", "middle")
        if t0:
            label(l + 16, 252, "Coupled", 16, TEAL, "700")
            label(l + 16, 277, "Setting-wise", 16, ORANGE, "700")
        else:
            label(xx(45), yy(0.31), "32.134%", 17, TEAL, "700")
        label(
            l + w / 2,
            442,
            "Acquisition time (s)" if t0 else "Required lead (s)",
            16,
            BLACK,
            "400",
            "middle",
        )

    chart(
        92,
        80,
        240,
        "When do 97.725% accept?",
        "The two acceptance quantiles are 42 seconds apart.",
        [("T", TEAL), ("R", ORANGE)],
    )
    chart(
        672,
        0,
        80,
        "How often does one test lead?",
        "Both tests must accept. The largest qualifying lead is 25 s.",
        [("both", TEAL)],
    )
    a("</svg>")
    return "\n".join(items) + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    rows = series(json.loads(X.read_bytes()))
    for p, s in ((SVG, illustration(rows)), (TEX, picture(rows))):
        if args.check:
            need(p.read_bytes() == s.encode("utf8"))
        else:
            p.write_bytes(s.encode("utf8"))


if __name__ == "__main__":
    main()
