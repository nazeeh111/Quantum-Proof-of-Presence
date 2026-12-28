"""Static comparison of a projected service margin with closed measurements."""

import argparse
import sys
from fractions import Fraction as F
from html import escape
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import delay_stress
from scripts import march_ledger as clocks
from scripts import transport_check as check

DEST = ROOT / "output/service-delay.html"
S = 10**9
STYLE = [
    ("#00675e", "", "Recorded missing pair"),
    ("#304e77", "9 5", "One more missing"),
    ("#a04d20", "3 5", "Two more missing"),
]


def points(lines):
    """Exact changes of the maximizing line, plus the seven labeled ticks."""
    knots = {F(i, 2) for i in range(7)}
    for (a, b), (c, d) in combinations(lines, 2):
        if b != d:
            t = F(a - c, b - d)
            if 0 < t < 3 and max(x - t * y for x, y in lines) == a - t * b:
                knots.add(t)
    return [(t, max(a - t * b for a, b in lines)) for t in sorted(knots)]


def curves(plan, report):
    xs = sorted(
        check.recreate("vs_stop.completed", 1, r) for r in plan["cases"]["reference"]
    )
    check.must(len(xs) == 2048 and all(x is not None for x in xs), "reference days")
    costs = check.from_steps()[1]
    orders = list(check.levels())
    reference = {(h, s): hi for h, s, _, _, hi in delay_stress.scenarios(plan, report)}
    diagrams = []
    for h in range(3):
        d = delay_stress.least_timely(costs, h, 1)
        lines = [
            (-xs[k - 1], d[-1 - j])
            for j, (_, _, k) in enumerate(orders)
            if k <= len(xs) and d[-1 - j] is not None
        ]
        series = points(lines)
        for t, v in series:
            check.must(-50 * S <= v <= 50 * S, "outside chart")
            if t in (0, 1, 2):
                check.must(v == -reference[h, t], "different lead")
        diagrams.append(series)
    return diagrams


def label(x, y, words, color="#435e68", size=17, anchor="start", weight=400):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(words))}</text>'


def figure(series):
    def xy(t, v):
        return f"{float(72 + 288 * t):.4f},{float(232 - v * F(176, 50 * S)):.4f}"

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="service-delay-title service-delay-desc" width="1000" height="532" viewBox="0 0 1000 532">',
        '<title id="service-delay-title">Projected lead as service delay increases</title>',
        '<desc id="service-delay-desc">At recorded cost the lower limits are 25.446, 23.441 and 12.656 seconds for zero, one and two additional missing returns out of 280.</desc>',
        '<rect width="1000" height="532" fill="#fff"/>',
        '<g font-family="Helvetica,Arial,sans-serif">',
        label(24, 28, "Lower limit on paired lead (s)", "#102f3b", 18, weight=600),
        label(936, 28, "Cold start  /  reference law  /  97.725% target", anchor="end"),
    ]
    for tick in range(-50, 51, 25):
        y = 232 - 88 * (tick // 25)
        color = "#8ba1a6" if tick == 0 else "#d6e1df"
        out.extend(
            [
                f'<path d="M72 {y}H936" fill="none" stroke="{color}" stroke-width="1.5"/>',
                label(56, y + 6, str(tick).replace("-", "−"), anchor="end"),
            ]
        )
    for i in range(7):
        txt = f"{i / 2:g}×"
        out.append(
            label(
                72 + 144 * i, 436, txt, anchor="middle", weight=700 if i == 2 else 400
            )
        )
    out.append(
        '<path d="M360 56V408" fill="none" stroke="#819697" stroke-dasharray="3 5"/>'
    )
    for n in (2, 1, 0):
        color, dash, _ = STYLE[n]
        pts = " ".join(xy(*p) for p in series[n])
        pattern = f' stroke-dasharray="{dash}"' if dash else ""
        width = 3.4 if n == 0 else 2.7
        out.append(
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"{pattern}/>'
        )
        if n == 0:
            for t, v in series[n]:
                if (2 * t).denominator == 1:
                    x, y = xy(t, v).split(",")
                    out.append(f'<circle cx="{x}" cy="{y}" r="4.4" fill="{color}"/>')
    out.extend(
        [
            label(376, 128, "25.446 s", "#00675e", 19, weight=700),
            label(936, 220, "Zero lead", anchor="end", size=15),
            label(
                504,
                468,
                "Multiplier on finite delay after the last packet",
                anchor="middle",
                weight=600,
            ),
        ]
    )
    for x, (color, dash, title) in zip((104, 408, 684), STYLE, strict=True):
        pattern = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(
            f'<path d="M{x} 504h36" stroke="{color}" stroke-width="3" fill="none"{pattern}/>'
        )
        out.append(label(x + 48, 510, title, color, 17, weight=600))
    return "\n".join([*out, "</g>", "</svg>"])


def seconds(ns, up):
    if ns is None:
        return "∞"
    value = (ns + (999999 if up else 0)) // 1000000
    return f"{value // 1000}.{value % 1000:03d}"


def result_row(name, title, methods):
    panel = clocks.audit(name)
    n = panel["enrolled"]

    def time(a):
        left, right = panel["methods"][a]["rank_ns"]
        return f"{seconds(left, False)}–{seconds(right, True)}"

    passed = n - len(panel["misses"])
    cells = [
        title,
        " / ".join(time(k) for k in methods),
        time(clocks.REF),
        f"{passed}/{n}",
        "Met" if panel["qualified"] else "Missed",
    ]
    return (
        '<tr><th scope="row">'
        + cells[0]
        + "</th>"
        + "".join("<td>" + v + "</td>" for v in cells[1:])
        + "</tr>"
    )


def render():
    out = ROOT / "results"
    plan, report, _ = check.inspect(
        out / "service-transfer.json.gz", out / "service-transfer.json"
    )
    chart = figure(curves(plan, report))
    observations = [
        result_row(clocks.PAIR, "Completed · 250 kHz", [clocks.PART]),
        result_row(clocks.NATIVE, "Tuned · 100 kHz", [clocks.ADAPT]),
        result_row(
            clocks.TRIPLE, "Tuned / locked · 250 kHz", [clocks.ADAPT, clocks.LOCK]
        ),
    ]
    text = (ROOT / "study/service-delay.html").read_text(encoding="utf8")
    for token, body in [("FIGURE", chart), ("OBSERVATIONS", "\n".join(observations))]:
        check.must(text.count(token) == 1, "chart template")
        text = text.replace(token, body)
    return text.encode("utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    contents = render()
    if args.check:
        check.must(DEST.read_bytes() == contents, "delay report differs")
    else:
        DEST.write_bytes(contents)
    print(
        "Verified projected margins and measured clock intervals.", check.sha(contents)
    )
