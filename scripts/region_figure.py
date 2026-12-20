"""Draw the registered spatial constraints directly from a checked example."""

import argparse
import hashlib
import json
import sys
from decimal import Decimal as D
from fractions import Fraction as Q
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import region

OUT = ROOT / "output/region.svg"
INK, MUTED, GREEN = "#14343d", "#445e68", "#00675b"
TEAL, GRID, AMBER, BLUE = "#bce7de", "#cedddc", "#99481e", "#405aa0"


def decimal(x):
    t = Q(x)
    return D(t.numerator) / D(t.denominator)


def plot():
    data = json.loads((ROOT / "results/region.json").read_bytes())
    raw = (ROOT / "data/curby.plan").read_bytes()
    region.require(hashlib.sha256(raw).hexdigest() == data["plan_sha256"], "source")
    g = json.loads(raw)["geometry"]
    w = region.refine(g, data["slot_count"])
    region.require(w == data["joint"], "different geometry")
    witness = w["witnesses"]["radial"]
    region.require(witness["binding"] == "intersection", "layout needs intersection")
    d = decimal(witness["distance_mm"]) / 1000
    a, b, r, s = map(D, g["gates_ps"][:4])
    speed = decimal(region.C) / 1000
    ca = (r - a) * speed / 2
    cb = (s - b) * speed / 2
    long = min(r - b, s - a) * speed
    minor = (long * long - d * d).sqrt() / 2
    peak_x = decimal(witness["axial_mm"]) / 1000
    peak_y = decimal(witness["radius_squared_mm2"]).sqrt() / 1000
    assert d == D("194.2") and 120 < peak_x < 130 and 94 < peak_y < 95

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="766" viewBox="0 0 1200 766" role="img" aria-labelledby="title desc">',
        '<title id="title">The four-cone projection at the closest permitted separation</title>',
        '<desc id="desc">Upper half of an axial section. Both spheres and the shorter ellipsoid must contain the point. The ellipsoid alone reaches 96.761 m. The joint radius rounds up to 94.721 m. The inset expands the vertical scale.</desc>',
        '<rect width="1200" height="766" fill="#fff"/>',
        '<g font-family="Helvetica Neue,Arial,sans-serif">',
    ]

    def text(x, y, label, size=16, color=INK, weight=400, anchor="start"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{label}</text>'
        )

    def line(x, y, X, Y, color=GRID, width=1, dash=""):
        pattern = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<line x1="{x:.3f}" y1="{y:.3f}" x2="{X:.3f}" y2="{Y:.3f}" stroke="{color}" stroke-width="{width}"{pattern}/>'
        )

    def chart(name, left, top, width, height, xmin, xmax, ymin, ymax, xticks, yticks):
        sx = D(width) / (xmax - xmin)
        sy = D(height) / (ymax - ymin)

        def X(value):
            return left + (value - xmin) * sx

        def Y(value):
            return top + height - (value - ymin) * sy

        def oval(cx, rx, ry, style=""):
            return f'<ellipse cx="{X(cx):.4f}" cy="{Y(0):.4f}" rx="{rx * sx:.4f}" ry="{ry * sy:.4f}" {style}/>'

        arcs = [(0, ca, ca, AMBER), (d, cb, cb, BLUE), (d / 2, long / 2, minor, INK)]
        parts.append(
            f'<clipPath id="{name}"><rect x="{left}" y="{top}" width="{width}" height="{height}"/></clipPath>'
        )
        for i, arc in enumerate(arcs[:2]):
            parts.append(f'<clipPath id="{name}{i}">{oval(*arc[:3])}</clipPath>')
        parts.append(f'<g clip-path="url(#{name})">')
        parts.append(f'<g clip-path="url(#{name}0)"><g clip-path="url(#{name}1)">')
        parts.append(oval(*arcs[2][:3], f'fill="{TEAL}"'))
        parts.append("</g></g>")
        for x in xticks:
            line(X(x), top, X(x), top + height)
        for y in yticks:
            line(left, Y(y), left + width, Y(y))
        for i, (center, radii, radius, col) in enumerate(arcs):
            pattern = 'stroke-dasharray="4 4"' if i == 2 else ""
            parts.append(
                oval(
                    center,
                    radii,
                    radius,
                    f'fill="none" stroke="{col}" stroke-width="2.6" {pattern}',
                )
            )
        line(X(peak_x), Y(peak_y), X(peak_x), top + height, GREEN, 1.6, "6 4")
        if name == "zoom":
            line(left, Y(minor), left + width, Y(minor), MUTED, 1.5, "6 4")
            line(left, Y(peak_y), X(peak_x), Y(peak_y), GREEN, 1.6, "6 4")
        else:
            line(
                X(d / 2),
                Y(minor),
                X(d / 2),
                Y((cb**2 - (d / 2) ** 2).sqrt()),
                INK,
                1.5,
                "3 4",
            )
            parts.append(
                f'<circle cx="{X(d / 2):.3f}" cy="{Y(minor):.3f}" r="5" fill="#fff" stroke="{INK}" stroke-width="2.2"/>'
            )
        parts.append(
            f'<circle cx="{X(peak_x):.3f}" cy="{Y(peak_y):.3f}" r="6.5" fill="{GREEN}" stroke="#fff" stroke-width="2"/>'
        )
        parts.append("</g>")
        line(left, top, left, top + height, MUTED, 1.4)
        line(left, top + height, left + width, top + height, MUTED, 1.4)
        for x in xticks:
            text(X(x), top + height + 22, x, 15, MUTED, anchor="middle")
        for y in yticks:
            text(left - 12, Y(y) + 5, y, 15, MUTED, anchor="end")
        return X, Y

    text(34, 46, "Where the four light cones meet", 31, INK, 700)
    text(
        34,
        79,
        f"Upper half of an axial section at the closest allowed separation, {d} m. The shaded area satisfies every gate.",
        19,
        MUTED,
    )
    for x, color, name in [
        (36, AMBER, "Sphere A"),
        (200, BLUE, "Sphere B"),
        (366, INK, "Shorter ellipsoid"),
    ]:
        line(x, 114, x + 36, 114, color, 2.8, "4 4" if color == INK else "")
        text(x + 45, 120, name, 17)
    text(72, 165, "Transverse distance (m)", 17, INK, 600)
    X, Y = chart(
        "cut",
        72,
        182,
        600,
        480,
        0,
        200,
        0,
        160,
        [0, 40, 80, 120, 160, 200],
        [0, 40, 80, 120, 160],
    )
    for x, label in [(0, "A"), (d, "B")]:
        parts.append(f'<circle cx="{X(x):.2f}" cy="{Y(0)}" r="5.5" fill="{INK}"/>')
        text(
            X(x) + (15 if not x else 0), Y(0) - 13, label, 17, INK, 700, anchor="middle"
        )
    text(372, 715, "Distance along the station axis (m)", 17, INK, 600, anchor="middle")
    line(X(d / 2), Y(minor) - 8, X(d / 2) - 34, Y(minor) - 52, MUTED, 1.5)
    text(X(d / 2) - 40, Y(minor) - 60, "Outside sphere B", 16, MUTED, 600, anchor="end")
    text(X(109), Y(36), "Inside", 17, GREEN, 700, anchor="middle")
    text(X(109), Y(29), "all three", 17, GREEN, 700, anchor="middle")
    line(715, 148, 715, 712)
    text(762, 166, "Near the highest feasible point", 21, INK, 700)
    text(762, 193, "Vertical scale expanded", 16, MUTED)
    chart(
        "zoom",
        803,
        216,
        348,
        240,
        116,
        134,
        90,
        99,
        [116, 122, 128, 134],
        [90, 93, 96, 99],
    )
    text(811, 266, "Ellipsoid peak", 15, MUTED)
    text(977, 506, "Axial distance (m)", 16, MUTED, anchor="middle")
    text(759, 557, "Ellipsoid alone", 18, INK)
    text(
        1155,
        557,
        f"{data['registered']['radius_mm'] / 1000:.3f} m",
        21,
        INK,
        600,
        "end",
    )
    text(759, 595, "Joint limit", 18, GREEN, 600)
    text(1155, 595, f"{w['radius_mm'] / 1000:.3f} m", 24, GREEN, 700, "end")
    line(759, 614, 1155, 614)
    text(759, 645, "The two active limits meet at a point", 17, INK)
    text(759, 670, f"{peak_x:.3f} m from A along the axis.", 17, INK)
    text(759, 704, "Radii round outward to a millimetre.", 16, MUTED)
    text(
        34,
        750,
        "Illustrative survey bounds. A point in the projection still needs a compatible event time.",
        16,
        MUTED,
    )
    parts.append("</g></svg>")
    body = "\n".join(parts) + "\n"
    ET.fromstring(body)
    return body.encode("utf-8")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check", action="store_true")
    if args.parse_args().check:
        if OUT.read_bytes() != plot():
            raise SystemExit("different region figure")
        print("Joint region diagram matches projection")
    else:
        OUT.write_bytes(plot())
