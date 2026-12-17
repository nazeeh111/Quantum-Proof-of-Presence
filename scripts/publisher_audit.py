"""Verify the specific publisher supplement and the axial length identity.

The geometric calculation and its tests are standard-library only.
Parsing the journal file requires pypdf. Only inspect pinned bytes.
"""

import argparse
import hashlib
import io
import json
import re
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUPPLEMENT = "https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-026-11247-3/MediaObjects/41586_2026_11247_MOESM1_ESM.pdf"
HASH = "67a911f9f7029967ca37a156314ee82b68ad40ebaabfdab6f15b01b7fd0293d5"
V = Q(299792458, 10**9)  # metres per ns
NOMINAL = tuple(map(Q, ("1291.0", "1429.1", "2340.3", "2207.7", "195.1")))
UNCERTAINTY = tuple(map(Q, ("0.5", "0.6", "0.5", "0.6", "0.3")))


def require(ok, why):
    if not ok:
        raise ValueError(why)


def axis(params, *, swap=False):
    s, t, r, u, d = params
    a, b = V * (r - s) / 2, V * (u - t) / 2
    left, right = V * (r - t), V * (u - s)
    require(
        0 < d <= min(left, right) and V * max(abs(s - t), abs(r - u)) < d,
        "causal conditions",
    )
    # S7 and S8 match the incoming ellipsoid to the receiver's sphere.
    # Check the alternative numbering of the cross conditions separately.
    if swap:
        left, right = right, left
    p, q = max(-a, (d - left) / 2), min(a, (d + left) / 2)
    h, k = max(d - b, (d - right) / 2), min(d + b, (d + right) / 2)
    require(p <= h < q <= k, "positive overlap")
    overlap = min(q, k) - max(p, h)
    union = q - p + k - h - overlap
    require(
        overlap == a + b - d and union == a + b and union - overlap == d,
        "axial identity",
    )
    return overlap, union, d / overlap, union / overlap, (q - p + k - h) / overlap


def geometry():
    nominal = axis(NOMINAL)
    corners = [
        tuple(x + 3 * j * y for x, y, j in zip(NOMINAL, UNCERTAINTY, s, strict=True))
        for s in product((-1, 1), repeat=5)
    ]
    v = [axis(params) for params in corners]
    require(
        v == [axis(params, swap=True) for params in corners], "ellipsoid assignment"
    )
    scales = [w[3] for w in v]
    require(max(scales) < Q("4.48"), "inconsistent sensitivity")
    return {
        "units": "metres for lengths, dimensionless size ratios",
        "nominal_exact": dict(
            zip(
                [
                    "overlap",
                    "union",
                    "ideal_over_overlap",
                    "union_over_overlap",
                    "sum_over_overlap",
                ],
                map(str, nominal),
                strict=True,
            )
        ),
        "nominal_ratios": [float(x) for x in nominal[2:]],
        "box_corners": len(corners),
        "same_axial_lengths_after_ellipsoid_swap": True,
        "union_ratio_exact_box": [str(min(scales)), str(max(scales))],
        "union_ratio_box": [float(min(scales)), float(max(scales))],
        "scope": "Symmetric ranges of three times each displayed uncertainty. This is a sensitivity check.",
    }


def columns(text, count, scale):
    rows = []
    for line in text.splitlines():
        found = re.search(r"\(([12])\s*,\s*([12])\)\s+([\d,. ]+)$", line.strip())
        if found:
            i, j, body = found.groups()
            values = [Q(z.replace(",", "")) * scale for z in body.split()]
            require(
                all(z.denominator == 1 for z in values) and len(values) == count,
                "table precision",
            )
            require(int(i) + 2 * int(j) - 3 == len(rows), "setting order")
            rows.append(list(map(int, values)))
    require(len(rows) == 4, "table size")
    return rows


def journal(source):
    from pypdf import PdfReader

    raw = source.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == HASH, "supplement hash")
    pdf = PdfReader(io.BytesIO(raw))
    require(len(pdf.pages) == 77, "page count")

    def page(i):
        text = pdf.pages[i - 1].extract_text().replace("\x00", "")
        return re.sub(r"(?<=\d) +\.(?=\d)", ".", text)

    ref = json.loads((ROOT / "data/reference.json").read_bytes())
    for i, field, width, unit in [
        (66, "counts", 5, 1),
        (67, "estimate", 4, 10**10),
        (68, "diagonal", 4, 10**10),
    ]:
        parsed = columns(page(i), width, unit)
        require(parsed == ref[field], field)
    const = re.search(r"constant value of (\d+\.\d+)", page(68))
    require(const and Q(const.group(1)) * ref["scale"] == ref["mismatch"], "mismatch")
    trial = page(18)
    times = {}
    for line in trial.splitlines():
        m = re.match(r"(\d+)\..*?(\d+\.\d)\((\d)\) ns$", line.strip())
        if m:
            times[int(m[1])] = (Q(m[2]), Q(int(m[3]), 10))
    require(
        [times[i] for i in (1, 2, 14, 13)] == list(zip(NOMINAL[:4], UNCERTAINTY[:4])),
        "event times",
    )
    require(
        times[5] == (Q("1738.8"), Q("0.4")) and times[6] == (Q("1874.5"), Q("0.3")),
        "local timing",
    )
    distances = page(20)
    require(
        "195.1(3) m" in distances
        and "192.2(3) m" in distances
        and "192.2(2) m" in distances,
        "distances",
    )
    published = [
        float(v) for v in re.findall(r"Classical\)\s+([\d.]+)\(\d\)", page(23))
    ]
    require(published == [2.47, 4.48, 4.02, 4.53], "comparison values")
    require(
        "union of the two" in page(34) and "union of these two regions" in page(22),
        "union language",
    )
    d = ref["diagonal"]
    witness = Q(d[0][3] + d[1][3] + 2 * ref["mismatch"], 4 * ref["scale"])
    require(witness > 1, "counterexample")
    return {
        "source": SUPPLEMENT,
        "sha256": HASH,
        "pages": 77,
        "pdf_pages_checked": [18, 20, 22, 23, 34, 66, 67, 68],
        "checked": "S1 six events, S2 station separation and A-prime distances, S4 four ratios, S5–S7 calibration rows and mismatch, classical union in S7–S8 equations and discussion.",
        "calibration_entries": 20 + 16 + 16 + 1,
        "displayed_expectation": str(witness),
        "table_s4": published,
        "geometry": geometry(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, nargs="?", help="official MOESM1 supplement")
    args = parser.parse_args()
    print(json.dumps(journal(args.file) if args.file else geometry(), indent=2))
