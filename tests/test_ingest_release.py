"""Unchanged conclusions on the frozen log and failure on inconsistent inputs."""

import gzip
import json
import os
import unittest

if os.name == "posix":
    from scripts import ingest_release as release


@unittest.skipUnless(os.name == "posix", "POSIX timing archive")
class SignedInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.primary, cls.strict, cls.minima = release.inspect()

    def test_all_comparisons(self):
        expected = {
            "staged minus streamed": (512, 4, 4856429163),
            "endpoint minus streamed": (512, 4, 3582498235),
            "stopped minus streamed": (419, None, -122006874),
            "endpoint minus stopped": (512, 4, 3445786565),
        }
        for report in (self.primary, self.strict):
            self.assertEqual(report["tests"], 196)
            self.assertEqual(
                report["open_left_s"],
                {
                    "streamed": [5, 8],
                    "stopped": [5, 8],
                    "endpoint": [12, 18],
                    "staged": [12, 18],
                },
            )
            self.assertEqual(
                {
                    k: (v["wins"], v["strict_lead_s"], self.minima[k])
                    for k, v in report["comparisons"].items()
                },
                expected,
            )
        self.assertEqual(self.report["gates"], [511, 483])
        self.assertEqual(self.report["six_gates"], [512, 481])

    def test_release_must_be_complete(self):
        rows = json.loads(gzip.decompress(release.ingest_clock.ARCHIVE.read_bytes()))[
            "records"
        ]
        with self.assertRaisesRegex(ValueError, "release population"):
            release.reconcile(rows[1:], self.report)
        rows[22]["services"]["staged"]["identity"]["frames"] = 2
        with self.assertRaisesRegex(ValueError, "different answer"):
            release.reconcile(rows, self.report)

    def test_window_rounds_up_at_ns(self):
        self.assertEqual(
            release.interval({"utc_elapsed_ns": 10**9 + 1, "receipt_ns": 10**9}),
            (998899999, 1001100002),
        )
