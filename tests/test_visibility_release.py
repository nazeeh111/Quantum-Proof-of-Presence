"""Keep the follow-up sealed and its interpretation separate from sample size."""

import gzip
import io
import unittest
from fractions import Fraction as F
from unittest.mock import patch

from scripts import broadcast_audit as audit
from scripts import visibility_study as study


class FollowUp(unittest.TestCase):
    def test_read_only(self):
        report, rows = audit.paired()
        self.assertEqual([r["id"] for r in rows], list(range(70000, 70064)))
        self.assertEqual(report["paired_interval_ppm"], [943990, 1000000])
        self.assertEqual(report["joint"], 64)
        for j, (label, expected) in enumerate((("finite", 64), ("fog", 0))):
            a = report[label]
            self.assertEqual(a["choices_D"], expected)
            self.assertEqual(a["arms"]["contrast"]["in_time"], 64)
            self.assertEqual(a["arms"]["original"]["in_time"], expected)
            self.assertEqual(a["arms"]["contrast"]["timeouts"], 0)
            self.assertEqual(a["arms"]["original"]["timeouts"], 64 - expected)
            self.assertEqual(a["arms"]["contrast"]["rank63"], [575000, 15237500][j])
            self.assertEqual(
                F(a["arms"]["contrast"]["restricted_mean_seconds"]),
                [F(2169, 1280), F(351, 8)][j],
            )
            errors = [r["pair"][j]["selection"][2] for r in rows]
            self.assertEqual((min(errors), max(errors)), [(255, 320), (368, 474)][j])

    def test_shape_only_cannot_establish_a_decision(self):
        # An internally consistent altered packet ordinal is structurally
        # possible. Compare the uncompressed recording with the release pin.
        with gzip.open(study.RESULT, "rb") as f:
            b = f.read(1500001)
        wrong = b.replace(b"337500,", b"350000,", 1)
        self.assertNotEqual(b, wrong)
        with (
            patch.object(gzip, "open", return_value=io.BytesIO(wrong)),
            self.assertRaisesRegex(ValueError, "archive pin"),
        ):
            audit.paired()
