"""Exact marginal and signed-mixture checks on ordered conditional laws.

This is comparison geometry on ideal probabilities. It does not measure
physical entanglement, estimate from frequencies or issue position evidence.
"""

import argparse
import hashlib
import math
import sys
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qpv.core import parse, require, wire

I = (0, 1)
XYZ = list(product(I, repeat=3))
XY = list(product(I, repeat=2))
DIRECTIONS = [s for s in product((-1, 1), repeat=4) if math.prod(s) < 0]
REPORT = ROOT / "results/ordered-geometry.json"


def cell(x, y, a, d, e):
    b, c = (e, d) if y else (d, e)
    return x + 2 * y + 4 * a + 8 * b + 16 * c


def validate(table):
    require(len(table) == 32 and min(table) >= 0, "negative mass or extent")
    for x, y in XY:
        require(sum(table[x + 2 * y :: 4]) == 1, "normalization")
        require(
            sum(table[cell(x, y, 0, d, e)] for d, e in XY)
            == sum(table[cell(x, 1 - y, 0, d, e)] for d, e in XY),
            "A marginal",
        )
        for d, e in XY:
            require(
                sum(table[cell(x, y, a, d, e)] for a in I)
                == sum(table[cell(1 - x, y, a, d, e)] for a in I),
                "return pair marginal",
            )


def chsh(table):
    validate(table)

    def value(direction, port):
        return sum(
            table[cell(x, y, a, d, e)]
            * direction[x + 2 * y]
            * (-1) ** (a + (d, e)[port])
            for x, y in XY
            for a, d, e in XYZ
        )

    return [{s: value(s, p) for s in DIRECTIONS} for p in I]


def compatible(s, t):
    return all(s[i] * t[i] == s[i + 1] * t[i + 1] for i in (0, 2))


def local(s, t):
    """Uniform local maximizer using four independent fair bits."""
    require(compatible(s, t), "mixed columns")
    table = [Q()] * 32
    for a0, a1, u, v in product(I, repeat=4):
        for x, y in XY:
            p = s[2 * y] * (-1) ** a0
            forced = p == s[2 * y + 1] * (-1) ** a1
            d, e = (int(p < 0), int(p < 0)) if forced else (u, v)
            e ^= int(s[2 * y] != t[2 * y])
            table[cell(x, y, (a0, a1)[x], d, e)] += Q(1, 16)
    values = chsh(table)
    require(
        values[0][s] == values[1][t] == 2
        and sorted(table) == [Q(1, 16)] * 24 + [Q(5, 16)] * 8,
        "support or active face",
    )
    return table


def extend(table):
    """Construct the two missing end contexts using couplings conditional on A."""
    validate(table)
    box = {}
    for x, y in XY:
        box[x, y, y] = [table[x + 2 * y + 4 * j] for j in range(8)]
    for port in I:
        # Port 0 is B_0,C_1. Port 1 in this loop is C_0,B_1.
        rows = {}
        for x, a in XY:
            w = sum(table[cell(x, 0, a, d, e)] for d, e in XY)
            p, q = (
                sum(table[cell(x, y, a, d, e)] for d, e in XY if (d, e)[port])
                for y in I
            )
            rows[x, a] = (w, p, q, max(Q(), p + q - w), min(p, q))
        goal = max(sum(rows[x, a][3] for a in I) for x in I)
        for x in I:
            left = goal - sum(rows[x, a][3] for a in I)
            joint = [Q()] * 8
            for a in I:
                w, p, q, lo, hi = rows[x, a]
                t = lo + min(left, hi - lo)
                left -= t - lo
                for d, e in XY:
                    b, c = (e, d) if port else (d, e)
                    joint[a + 2 * b + 4 * c] = [w - p - q + t, p - t, q - t, t][
                        d + 2 * e
                    ]
            require(not left, "nonlocal crossed marginal")
            box[x, port, 1 - port] = joint
    # Independent checks on all eight conditional laws. Compare the whole
    # remaining pair, never just two one-variable marginals.
    for key in XYZ:
        require(min(box[key]) >= 0 and sum(box[key]) == 1, "extension mass")
        for i in range(3):
            alt = tuple(u ^ int(i == j) for j, u in enumerate(key))
            for z in range(8):
                a, b = z, z ^ (1 << i)
                require(
                    box[key][a] + box[key][b] == box[alt][a] + box[alt][b],
                    "extension signal",
                )
    return [box[key] for key in XYZ]


def mixture(table):
    values = chsh(table)
    peaks = [max(row.values()) for row in values]
    r = max(Q(), Q(max(peaks) - 2, 4))
    active = [max(v, key=v.get) if max(v.values()) > 2 else None for v in values]
    a = active[0] or active[1] or DIRECTIONS[0]
    b = active[1] or a
    require(compatible(a, b), "incompatible simultaneous violations")
    minus = local(tuple(-x for x in a), tuple(-x for x in b))
    plus = [(p + r * m) / (1 + r) for p, m in zip(table, minus, strict=True)]
    for p, u, v in zip(table, plus, minus, strict=True):
        require((1 + r) * u - r * v == p, "signed representation")
    require(max(max(v.values()) for v in chsh(plus)) <= 2, "positive law")
    return r, peaks, extend(plus), extend(minus)


def erase(left, right, cosine, sine):
    """Independent fixed losses after a common binary measurement."""
    require(
        0 <= left <= 1 and 0 <= right <= 1 and cosine**2 + sine**2 == 1,
        "loss parameters",
    )
    table = [Q()] * 32
    for x, y in XY:
        moment = cosine if not y else (-1) ** x * sine
        for a, z in XY:
            prob = (1 + (-1) ** (a + z) * moment) / 4
            for l, r in XY:
                q = prob * (left if l else 1 - left) * (right if r else 1 - right)
                table[x + 2 * y + 4 * a + 8 * l * z + 16 * r * z] += q
    return table


def swapped(table):
    return [table[(j & 7) + ((j & 8) << 1) + ((j & 16) >> 1)] for j in range(32)]


def summary(table, boxes=False):
    r, peaks, p, m = mixture(table)
    other = swapped(table)
    middle = [(x + y) / 2 for x, y in zip(table, other, strict=True)]
    s, mid, _, _ = mixture(middle)
    d = sum(table[cell(x, y, a, b, c)] for x, y in XY for a, b, c in XYZ if b != c) / 4
    require(s <= r <= s + d, "mismatch inequality")

    def rational_rows(rows):
        return [[str(v) for v in row] for row in rows]

    data = {
        "peaks": [str(v) for v in peaks],
        "symmetric_peaks": [str(v) for v in mid],
        "ordered_comparison": str(r),
        "symmetric_comparison": str(s),
        "mismatch": str(d),
    }
    if boxes:
        data["plus"] = rational_rows(p)
        data["minus"] = rational_rows(m)
    return data


def controls():
    signatures = []
    for s, t in product(DIRECTIONS, repeat=2):
        if compatible(s, t):
            top = local(s, t)
            joint = extend(top)
            signatures.append([s, t, [[str(q) for q in row] for row in joint]])
    require(len(signatures) == 32, "orientation count")
    branch = erase(Q(99, 100), Q(41, 100), Q(12, 13), Q(5, 13))
    example = summary(branch, True)
    require(
        example["ordered_comparison"] == "93/2600"
        and example["symmetric_comparison"] == "0",
        "static loss comparison",
    )
    require(60_000_000**2 < 2 * (480 * 10**6) ** 2, "low mismatch control")
    return {
        "compatible": len(signatures),
        "checked_contexts": 8 * len(signatures),
        "witnesses_sha256": hashlib.sha256(wire(signatures)).hexdigest(),
        "static": example,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--law",
        type=Path,
        help="canonical JSON, 32 exact conditional probabilities as strings",
    )
    mode.add_argument("--write", type=Path)
    args = parser.parse_args()
    if args.law:
        with args.law.open("rb") as f:
            v = parse(f.read(65537))
        require(
            type(v) is list
            and len(v) == 32
            and all(
                type(x) is str and len(x) <= 80 and all(c in "0123456789/" for c in x)
                for x in v
            ),
            "rational law format",
        )
        x = [Q(s) for s in v]
        require([str(q) for q in x] == v, "canonical probability strings")
        sys.stdout.buffer.write(wire(summary(x, True)))
        return
    result = controls()
    if args.write:
        with args.write.open("xb") as out:
            out.write(wire(result))
    else:
        require(REPORT.read_bytes() == wire(result), "geometry controls changed")
    print(
        "Verified 32 compatible CHSH pairs, full-support local witnesses and all extension marginals."
    )
    print("Comparison coefficients describe measured probabilities only.")


if __name__ == "__main__":
    main()
