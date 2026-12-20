"""Check the serialized base-two endpoint scores before any float conversion.

Only the pinned Fig. 4 workbook is supported. The error envelopes describe
the printed endpoints. They cannot bound errors upstream of the workbook.
"""

import argparse
import hashlib
import io
import json
import math
import re
import zipfile
from fractions import Fraction as F
from pathlib import Path
from statistics import median
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TARGET = F(3909, 4000)
GATE = 64  # bits. The bounded series already includes the resource adjustment.
PIN = "2cb29773af2ad3b39530e79cbd84d4be80879c3a5a6d98c7aec2eafdba294e26"
RESULT = ROOT / "results/workbook-precision.json"


def require(value, message):
    if not value:
        raise ValueError(message)


def parse_score(value):
    """Read only the finite decimal representation used in the two columns."""
    require(
        type(value) is str and re.fullmatch(r"-?[0-9]{1,4}(?:\.[0-9]{1,40})?", value),
        "decimal cell",
    )
    return F(value)


def interval(scores, delta):
    """Exact extremal pass counts under simultaneous +/- delta bits per score."""
    require(isinstance(delta, (int, F)) and delta >= 0, "nonnegative absolute error")
    return [
        sum(value - delta >= GATE for value in scores),
        sum(value + delta >= GATE for value in scores),
    ]


def analyze(records, expected):
    scores = []
    decimals = []
    failures = []
    digest = hashlib.sha256(b"bell-figure4-rational-v1\0")
    for i, (ordinal, text, verdict) in enumerate(records, 1):
        require(ordinal == str(i), "ordinal")
        value = parse_score(text)
        require(verdict == ("Pass" if value >= GATE else "Fail"), "published label")
        if value < GATE:
            failures.append(i)
        scores.append(value)
        decimals.append(text)
        digest.update(f"{i} {value} {verdict}\n".encode("ascii"))
    n = len(scores)
    yes = n - len(failures)
    required = math.ceil(n * TARGET)
    require(
        n == expected["n"]
        and yes == expected["accepted"]
        and failures == expected["failure_ordinals_1based"]
        and 0 < yes < n,
        "different counts or ordering",
    )
    nearest_pass = min(p - GATE for p in scores if p >= GATE)
    nearest_miss = min(GATE - p for p in scores if p < GATE)
    for field, value in (
        ("median_bits", median(scores)),
        ("minimum_bits", min(scores)),
        ("maximum_bits", max(scores)),
        ("min_distance_to_threshold_bits", min(nearest_pass, nearest_miss)),
    ):
        require(
            round(value, 6) == F(str(expected[field])), "different summary " + field
        )
    # One common absolute envelope covers all observed binary64 conversion errors.
    # Use it only after the exact thresholds and labels have been checked.
    read_error = max(
        abs(F.from_float(float(text)) - value)
        for text, value in zip(decimals, scores, strict=True)
    )
    require(
        interval(scores, read_error) == [yes, yes], "conversion envelope not decisive"
    )
    # The target rate is attained iff the required-th largest score is >= 64.
    gap = sorted(scores, reverse=True)[required - 1] - GATE
    require((gap >= 0) == (yes >= required), "rank")
    return {
        "rows": n,
        "passes": yes,
        "required_passes": required,
        "ordered_rational_rows_sha256": digest.hexdigest(),
        "nearest_pass_margin_bits": str(nearest_pass),
        "nearest_failure_deficit_bits": str(nearest_miss),
        "maximum_binary64_read_error_bits": str(read_error),
        "target_rank_minus_gate_bits": str(gap),
        "pass_count_ranges": {
            str(d): interval(scores, d)
            for d in (
                F(0),
                F(1, 10**6),
                F(1),
                max(F(0), abs(gap) - F(1, 10**12)),
                abs(gap),
                abs(gap) + F(1, 10**12),
            )
        },
    }


def rows(blob, n):
    """Reject formulas, gaps and unexpected labels. No formula engine runs."""
    table = ET.fromstring(blob).find("{*}sheetData")
    require(table is not None and len(table) == n + 1, "sheet length")
    for index, row in enumerate(table, 1):
        require(row.get("r") == str(index) and len(row) == 3, "sheet order")
        for name, cell in zip("ABC", row, strict=True):
            require(
                cell.get("r") == f"{name}{index}" and cell.find("{*}f") is None,
                "cell order or formula",
            )
        if index == 1:
            continue
        a, b, c = row
        require(
            a.get("t") == b.get("t") == "n" and c.get("t") == "inlineStr", "cell types"
        )
        yield a.findtext("{*}v"), b.findtext("{*}v"), c.findtext("{*}is/{*}t")


def inspect(path):
    body = path.read_bytes()
    source = json.loads((ROOT / "results/endpoints.json").read_bytes())
    require(
        hashlib.sha256(body).hexdigest() == source["sha256"] == PIN, "workbook hash"
    )
    report = {
        "scope": "Post-evaluation precision check of the serialized endpoint columns. No claim about upstream arithmetic, stopping times or independent sampling.",
        "sha256": PIN,
        "gate_bits": GATE,
        "target_rate": str(TARGET),
    }
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        sheets = ET.fromstring(z.read("xl/workbook.xml")).find("{*}sheets")
        targets = {
            i.get("Id"): i.get("Target")
            for i in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        }
        for i, label in enumerate(("basic", "bounded"), 1):
            title = "Fig 4a" if i == 1 else "Fig 4b"
            sheet = sheets[i - 1]
            location = f"xl/worksheets/sheet{i}.xml"
            require(
                sheet.get("name") == title
                and targets[
                    sheet.get(
                        "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
                    )
                ]
                == "/" + location,
                "worksheet identity",
            )
            expected = source[label]
            report[label] = analyze(rows(z.read(location), expected["n"]), expected)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workbook", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    values = inspect(args.workbook)
    data = json.dumps(values, indent=2) + "\n"
    if args.check:
        require(data.encode() == RESULT.read_bytes(), "different rational score audit")
        print(
            "Exact XML decimal audit matched all 335 labels and the full conversion envelope."
        )
    else:
        print(data, end="")


if __name__ == "__main__":
    main()
