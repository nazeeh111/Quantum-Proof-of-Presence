"""Reconcile and draw the observed ETH request-by-request contrasts."""

import argparse
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import eth_ledger as independent

OUT = ROOT / "output/eth-contrast.svg"
INK = "#0f3041"
MUTED = "#4c6470"
GRID = "#d3dfe0"
EARLY = "#006e68"
LATE = "#ad4825"
ACCENT = "#213954"


def draw():
    inputs = independent.load()
    stats = independent.check(*inputs)
    _, timing, body, names = inputs
    rows = body["evaluation"]
    panels = timing["panels"]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1170" height="790" viewBox="0 0 1170 790" role="img" aria-labelledby="title desc">',
        '<title id="title">The forecast used fewer trials on twenty ETH suffixes but delivered earlier on twelve warm requests</title>',
        '<desc id="desc">The left chart shows 20 paired differences in checked receipt. Positive means faster than fixed. The right chart shows the rank-20 difference for four schedules. Warm and cold were faster. Reading the history and unrestricted disk were slower.</desc>',
        '<rect width="1170" height="790" fill="#fbfcfa"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]
    add = svg.append

    def text(x, y, s, size=17, color=INK, w=400, anchor="start", spacing=0):
        add(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-size="{size}" font-weight="{w}" letter-spacing="{spacing}">{html.escape(str(s))}</text>'
        )

    def line(x, y, z, h, col=GRID, width=1):
        add(
            f'<path d="M{x:.1f} {y:.1f}L{z:.1f} {h:.1f}" fill="none" stroke="{col}" stroke-width="{width}"/>'
        )

    def dot(x, y, r, col):
        add(f'<circle cx="{x:.2f}" cy="{y}" r="{r}" fill="{col}"/>')

    def word(x, y, label):
        text(x, y, label, 14, MUTED, 700, spacing=1.6)

    word(45, 42, "RECORDED BELL DATA    /    LOCAL SOFTWARE REPLAY")
    text(45, 93, "A shorter prefix did not always arrive first", 39, INK, 700)
    text(
        45,
        128,
        "Forecast stake versus fixed stake, both with valid early stopping and the same 480-unit allowance.",
        20,
        MUTED,
    )
    line(45, 151, 1125, 151)
    left = 203
    axis = left + 108
    text(45, 190, "Twenty warm requests", 24, INK, 700)
    text(45, 218, "Time saved by the forecast on each block", 17, MUTED)
    text(45, 258, "Block", 14, MUTED, 700)
    text(178, 258, "Slots saved", 14, MUTED, 700, "end")
    for i in (-300, 0, 300, 600, 900):
        x = axis + 0.36 * i
        text(
            x,
            258,
            "0 ms" if not i else f"{i:+d}".replace("-", "−"),
            14,
            MUTED,
            400,
            "middle",
        )
        line(x, 271, x, 676, ACCENT if i == 0 else GRID, 1.6 if i == 0 else 1)
    pairs = panels["warm"]["forecast_vs"]["reference"]["paired_margin_and_release_ns"]
    for j, (row, bounds) in enumerate(zip(rows, pairs, strict=True)):
        arm = row["services"]
        slots = arm["reference"]["consumed"] - arm["forecast"]["consumed"]
        y = 281 + 20.3 * j
        text(45, y + 5, names[j], 14, MUTED)
        text(174, y + 5, f"{slots:,}", 15, INK, 400, "end")
        a, b = axis + bounds[0] * 0.00000036, axis + bounds[1] * 0.00000036
        color = EARLY if bounds[0] > 0 else LATE
        line(axis, y, (a + b) / 2, y, color, 2)
        line(a, y, b, y, color, 6)
        dot((a + b) / 2, y, 3.5, color)
    line(673, 177, 673, 698)
    text(710, 190, "The slowest requests", 24, INK, 700)
    text(710, 218, "Difference at the 97.725% empirical rank", 17, MUTED)
    zero = 904
    for i in (-400, -200, 0, 200, 400):
        x = zero + i * 0.392
        line(x, 271, x, 564, ACCENT if not i else GRID, 1.6 if not i else 1)
        text(
            x,
            258,
            "0 ms" if not i else f"{i:+d}".replace("-", "−"),
            14,
            MUTED,
            400,
            "middle",
        )
    modes = {
        "warm": "Warm, prior ready",
        "ready": "Read history on demand",
        "cold": "Cold, fresh history",
        "disk": "Unpaced disk",
    }
    for j, (key, name) in enumerate(modes.items()):
        v = panels[key]["arms"]
        low = stats[key]["margin_ns"] / 1e6
        high = (v["reference"]["target_ns"][1] - v["forecast"]["target_ns"][0]) / 1e6
        y = 311 + 76 * j
        color = EARLY if low > 0 else LATE
        x = zero + 0.392 * (low + high) / 2
        mid = round((low + high) / 2)
        text(711, y - 12, name, 16, INK, 700)
        text(1123, y - 12, f"{mid:+} ms".replace("-", "−"), 16, color, 700, "end")
        line(zero, y + 6, x, y + 6, color, 10)
        line(zero + 0.392 * low, y - 1, zero + 0.392 * low, y + 13, INK, 1)
        line(zero + 0.392 * high, y - 1, zero + 0.392 * high, y + 13, INK, 1)
    text(710, 609, "12 of 20", 33, EARLY, 700)
    text(710, 637, "warm receipts arrived earlier, although", 17, INK)
    text(710, 661, "all 20 consumed 4,000–9,000 fewer slots.", 17, INK)
    text(710, 687, "Each rank uses all 20 verified crossings.", 15, MUTED)
    dot(49, 702, 5, LATE)
    text(63, 708, "Later", 16, LATE, 700)
    dot(146, 702, 5, EARLY)
    text(160, 708, "Earlier", 16, EARLY, 700)
    text(242, 708, "Points and labels show interval midpoints.", 15, MUTED)
    line(45, 729, 1125, 729)
    text(
        45,
        760,
        "ETH Zurich two-party recordings  ·  50 kHz imposed release except disk  ·  No physical position or population guarantee",
        17,
        MUTED,
    )
    add("</g></svg>")
    return ("\n".join(svg) + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path)
    opts = parser.parse_args()
    raw = draw()
    if opts.write:
        with opts.write.open("xb") as f:
            f.write(raw)
    else:
        independent.need(OUT.read_bytes() == raw, "ETH figure differs")
    print("Reconciled all service receipts and the ETH figure.")
