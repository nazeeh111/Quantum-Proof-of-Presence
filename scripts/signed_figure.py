"""Render the two signed delivery comparisons from their frozen clock records."""

import argparse
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require
from scripts import family, ingest_release

OUT = ROOT / "output/signed-delivery.svg"
INK, DIM, GRID = "#112f3b", "#435e68", "#d2dfdf"
GREEN, RED, PAPER = "#00685e", "#a54117", "#fafbf8"
LABELS = {
    "streamed": ("On demand", GREEN),
    "staged": ("Full staging", RED),
    "stopped": ("Stopped reference", INK),
    "endpoint": ("Fixed endpoint", INK),
}


def render(r):
    n, arms = r["n"], r["arms"]
    bounds = family.signed_report(r, 7)["open_left_s"]
    require(
        n == 512
        and bounds
        == {
            "streamed": [5, 8],
            "staged": [12, 18],
            "stopped": [5, 8],
            "endpoint": [12, 18],
        },
        "target ranges",
    )
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 502" width="1160" height="502" role="img" aria-labelledby="title desc">',
        '<title id="title">Two ways to deliver an identical checked certificate</title>',
        '<desc id="desc">One signed two-party Bell recording replayed on a shared host. At eight seconds the on-demand service had delivered in all 512 groups and full staging in six. The stopped reference and on-demand target intervals coincide.</desc>',
        f'<rect width="1160" height="502" fill="{PAPER}"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]
    add = out.append

    def label(x, y, msg, size=16, color=INK, weight=400, anchor="start"):
        add(
            f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(msg)}</text>'
        )

    def line(x1, y1, x2, y2, color=GRID, width=1, dash=""):
        style = f' stroke-dasharray="{dash}"' if dash else ""
        add(
            f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="{color}" stroke-width="{width}"{style}/>'
        )

    def dot(x, y, c, closed=True):
        add(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="{c if closed else PAPER}" stroke="{c}" stroke-width="2.2"/>'
        )

    label(36, 36, "SIGNED RECORDING     /     SOFTWARE DELIVERY", 14, GREEN, 700)
    label(36, 80, "Two ways to deliver the same certificate", 33, INK, 700)
    label(
        1124,
        78,
        "5,750,000 checked slots    ·    512 paired starts",
        17,
        DIM,
        400,
        "end",
    )
    line(36, 104, 1124, 104)
    line(579, 125, 579, 428)
    label(36, 142, "Checked deliveries of the tuned result", 21, INK, 700)
    label(36, 170, "At 8 seconds, 512 on demand and 6 after full staging.", 16, DIM)
    label(610, 142, "Time to reach 97.725% acceptance", 21, INK, 700)
    label(610, 170, "Joint 95% limits for both services and two controls.", 16, DIM)

    def x(t):
        return 91 + 449 * t / 18

    def y(s):
        return 380 - 169 * s / n

    for j in range(5):
        h = y(j * n / 4)
        line(x(0), h, x(18), h)
        label(80, h + 5, f"{j * 25}%", 14, DIM, 400, "end")
    for t in (0, 4, 8, 12, 16, 18):
        label(x(t), 404, str(t), 14, DIM, 400, "middle")
    label(307, 428, "Seconds from request", 15, DIM, 400, "middle")
    line(x(8), 195, x(8), 380, DIM, 1.4, "4 4")
    for key, mark in (("staged", 6), ("streamed", 512)):
        name, c = LABELS[key]
        path = [f"M{x(0):.2f} {y(0):.2f}"]
        count = prev = at_eight = 0
        for ns, certain, possible in arms[key]["steps"]:
            require(
                prev <= ns <= 18 * 10**9 and count <= certain <= possible <= n, "curve"
            )
            if count != certain:
                path.append(f"H{x(ns / 10**9):.2f}V{y(certain):.2f}")
            if ns <= 8 * 10**9:
                at_eight = certain
            count, prev = certain, ns
        require(count == n and mark == at_eight, "delivery count")
        add(
            f'<path d="{"".join(path)}H{x(18):.2f}" fill="none" stroke="{c}" stroke-width="2.8" stroke-linejoin="round"/>'
        )
        dot(x(8), y(mark), c)
        if key == "streamed":
            label(x(8) + 13, y(mark) + 26, name, 17, c, 700)
        else:
            label(x(8) - 12, y(mark) - 14, name, 17, c, 700, "end")

    def right(t):
        return 806 + 212 * t / 18

    for t in (0, 5, 8, 12, 18):
        line(right(t), 195, right(t), 380)
        label(right(t), 404, str(t), 14, DIM, 400, "middle")
    line(610, 289, 1124, 289)
    for j, key in enumerate(LABELS):
        name, c = LABELS[key]
        a, b = bounds[key]
        v = 217 + 48 * j
        label(610, v + 6, name, 17, c, 700 if j < 2 else 400)
        line(right(a), v, right(b), v, c, 4)
        dot(right(a), v, c, False)
        dot(right(b), v, c)
        label(1124, v + 6, f"({a}, {b}] s", 17, c, 700 if j < 2 else 400, "end")
    label(912, 428, "Seconds from request", 15, DIM, 400, "middle")
    line(36, 448, 1124, 448)
    label(
        36,
        480,
        "One two-party recording with a copied reply. The clock includes independent checking and excludes optical acquisition.",
        16,
        DIM,
    )
    return ("\n".join([*out, "</g></svg>"]) + "\n").encode("utf8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    report = ingest_release.inspect()[0]
    data = render(report)
    if args.check:
        require(OUT.read_bytes() == data, "signed delivery figure differs")
    else:
        OUT.write_bytes(data)
    print("Verified timing ranges and inclusive delivery steps in", OUT.name)


if __name__ == "__main__":
    main()
