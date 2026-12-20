"""Post-evaluation audit of serialized endpoint scores, with boundary controls."""

import itertools
import json
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from scripts import workbook_precision as w


class ScorePrecision(unittest.TestCase):
    def test_tie_and_binary_rounding(self):
        text = "63.999999999999999"
        self.assertEqual(float(text), 64.0)
        self.assertLess(w.parse_score(text), 64)
        self.assertEqual(w.interval([F(63), F(64), F(65)], F(0)), [2, 2])
        self.assertEqual(w.interval([F(63), F(64), F(65)], F(1)), [1, 3])
        self.assertEqual(w.interval([F(text)], F(1, 10**15)), [0, 1])
        summary = {
            "n": 2,
            "accepted": 1,
            "median_bits": 65,
            "minimum_bits": 64,
            "maximum_bits": 66,
            "min_distance_to_threshold_bits": 0,
            "failure_ordinals_1based": [1],
        }
        with self.assertRaisesRegex(ValueError, "conversion envelope"):
            w.analyze([("1", text, "Fail"), ("2", "66", "Pass")], summary)
        with self.assertRaisesRegex(ValueError, "published label"):
            w.analyze([("1", "64", "Fail")], summary)
        with self.assertRaisesRegex(ValueError, "ordinal"):
            w.analyze([("2", "63", "Fail")], summary)

    def test_exhaustive_perturbations(self):
        for scores in itertools.product(map(F, (63, 64, 65)), repeat=4):
            for gap in (F(0), F(1, 10**9), F(1), F(2)):
                counts = [
                    sum(q + u >= 64 for q, u in zip(scores, offsets, strict=True))
                    for offsets in itertools.product((-gap, 0, gap), repeat=len(scores))
                ]
                self.assertEqual(w.interval(scores, gap), [min(counts), max(counts)])
        for invalid in ("64/1", "1e5", "NaN", "64 ", "-Infinity", True, None, ""):
            with self.assertRaises(ValueError):
                w.parse_score(invalid)

    def test_order_and_formula_cells(self):
        def page(i, middle):
            return f"""<worksheet><sheetData>
              <row r="1"><c r="A1"/><c r="B1"/><c r="C1"/></row>
              <row r="{i}"><c r="A2" t="n"><v>1</v></c>
                <c r="B2" t="n">{middle}</c>
                <c r="C2" t="inlineStr"><is><t>Pass</t></is></c></row>
              </sheetData></worksheet>""".encode()

        value = "<v>64</v>"
        self.assertEqual(list(w.rows(page(2, value), 1)), [("1", "64", "Pass")])
        for raw in (page(3, value), page(2, "<f>32+32</f>" + value)):
            with self.assertRaises(ValueError):
                list(w.rows(raw, 1))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            fake = Path(d) / "new.xlsx"
            fake.write_bytes(page(2, value))
            with self.assertRaisesRegex(ValueError, "workbook hash"):
                w.inspect(fake)

    def test_published_limits(self):
        receipt = json.loads(w.RESULT.read_bytes())
        source = json.loads((w.ROOT / "results/endpoints.json").read_bytes())
        self.assertEqual(receipt["sha256"], source["sha256"])
        self.assertEqual(receipt["sha256"], w.PIN)
        self.assertEqual(receipt["gate_bits"], 64)
        self.assertEqual(F(receipt["target_rate"]), F(3909, 4000))
        for key, n, target, yes, margin in (
            ("basic", 232, 227, 224, "-4.520666"),
            ("bounded", 103, 101, 102, "25.636071"),
        ):
            row = receipt[key]
            self.assertEqual(
                (row["rows"], row["required_passes"], row["passes"]), (n, target, yes)
            )
            self.assertEqual(row["passes"], source[key]["accepted"])
            gap = F(row["target_rank_minus_gate_bits"])
            self.assertEqual(gap, F(margin))
            self.assertLess(F(row["maximum_binary64_read_error_bits"]), F(15, 10**15))
            counts = row["pass_count_ranges"]
            self.assertEqual(counts["1"], [yes, yes])
            for eps in (F(-1, 10**12), 0, F(1, 10**12)):
                d = abs(gap) + eps
                low, high = counts[str(d)]
                self.assertEqual(low >= target, gap >= d)
                self.assertEqual(high >= target, gap >= -d)


if __name__ == "__main__":
    unittest.main()
