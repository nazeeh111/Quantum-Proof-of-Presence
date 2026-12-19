"""Create a static timeline directly from the checked transfer digests."""

import argparse
import json
import sys
from decimal import Decimal, localcontext
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from scripts import look_replay as lr

TARGET = ROOT / "output/look-transfer.svg"
INK = "#14343d"
MUTED = "#445e68"
SEA = "#00675b"
LINE = "#c9d7d6"


def bit_count(value):
    with localcontext() as ctx:
        ctx.prec = 35
        return f"{Decimal(value) / Decimal(10**15) / Decimal(2).ln():.2f}"


def stops():
    summary = json.loads(lr.REPORT.read_bytes())
    rows, sha = lr.read()
    lr.require(sha == summary["counts_sha256"], "wrong bins for plot")
    plans = lr.plans(sha)
    for info in summary["calendars"]:
        ms = info["interval_ms"]
        p = plans[ms]
        scores, c = check.factors(p["candidates"][0], p["extension"])
        threshold = 64 * check.ln_bounds(check.F(2))[1]
        net = -480 * c
        for j, (edge, hist) in enumerate(lr.blocks(lr.boundaries(), rows, ms * 250), 1):
            previous = net
            net += sum(a * b for a, b in zip(scores, hist, strict=True))
            if net >= threshold:
                break
        lr.require(
            info["status"] == "CROSSING"
            and j == info["frames"]
            and edge == info["slots"]
            and net == info["gross_ticks"] - info["debit_ticks"]
            and previous < threshold <= net,
            "mismatched stop",
        )
        yield ms, j, bit_count(previous), bit_count(net)


def chart():
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="450" viewBox="0 0 1080 450" role="img" aria-labelledby="title desc">',
        '<title id="title">One recording, four stopping times</title>',
        '<desc id="desc">Four schedules on one two-party transfer. The first net score of at least 64 bits occurs at 24.400, 24.800, 25.000 and 26.565 virtual seconds. The remote bit is duplicated. These are not physical delivery times.</desc>',
        '<rect width="1080" height="450" fill="#f7faf9"/>',
        '<g font-family="Helvetica, Arial, sans-serif">',
    ]

    def text(x, y, v, size=17, ink=INK, w=400, side="start"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{w}" fill="{ink}" text-anchor="{side}">{v}</text>'
        )

    def line(x, y, X, Y, color=LINE, width=1):
        parts.append(
            f'<path d="M{x} {y}L{X} {Y}" fill="none" stroke="{color}" stroke-width="{width}"/>'
        )

    def axis(t):
        return round(198 + (t - 23500) * 0.126, 2)

    text(32, 44, "One recording, four stopping times", 29, INK, 700)
    text(
        32,
        76,
        "The same score and full allowance on a two-party transfer with one reply copied to both ports.",
        18,
        MUTED,
    )
    text(32, 121, "Check interval", 16, MUTED, 700)
    text(198, 121, "Virtual time in seconds", 16, MUTED, 700)
    text(765, 121, "First pass", 16, MUTED, 700, "end")
    text(1048, 121, "Net bits before and at pass", 16, MUTED, 700, "end")
    line(32, 136, 1048, 136)
    for t in range(23500, 27001, 500):
        x = axis(t)
        line(x, 137, x, 355)
        text(x, 381, f"{t / 1000:g}", 15, MUTED, 400, "middle")
    for n, (ms, frames, old, new) in enumerate(stops()):
        y = 165 + 54 * n
        end = ms * frames
        x = axis(end)
        text(32, y + 6, "1 s" if ms == 1000 else f"{ms:,} ms", 19, INK, 700)
        line(198, y, 639, y, "#d9e4e2", 2)
        line(198, y, x, y, SEA, 2)
        for tick in range(ms, end, ms):
            if tick >= 23500:
                line(axis(tick), y - 7, axis(tick), y + 7, MUTED, 1 if ms == 20 else 2)
        parts.append(
            f'<circle cx="{x}" cy="{y}" r="8" fill="{SEA}" stroke="#f7faf9" stroke-width="2"/>'
        )
        text(765, y + 6, f"{end / 1000:.3f} s", 20, SEA, 700, "end")
        text(923, y + 6, old, 19, MUTED, 400, "end")
        line(942, y, 967, y, MUTED, 1.7)
        line(960, y - 5, 967, y, MUTED, 1.7)
        line(960, y + 5, 967, y, MUTED, 1.7)
        text(1048, y + 6, new, 19, INK, 700, "end")
    line(32, 399, 1048, 399)
    text(
        32,
        430,
        "Ticks show earlier checks. Dots mark the first pass at 64 bits or more. The 250 kHz clock is virtual.",
        17,
        MUTED,
    )
    parts += ["</g>", "</svg>", ""]
    source = "\n".join(parts)
    ElementTree.fromstring(source)
    return source.encode()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    graphic = chart()
    if args.check:
        lr.require(graphic == TARGET.read_bytes(), "stale schedule plot")
    else:
        TARGET.write_bytes(graphic)


if __name__ == "__main__":
    main()
