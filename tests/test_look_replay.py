"""Checks on the four-clock diagnostic, including the nonnested grid."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts import look_replay as looks


class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.sha = looks.read()
        cls.expected = json.loads(looks.REPORT.read_bytes())
        cls.edges = looks.boundaries()

    def test_coarse_consistency(self):
        self.assertEqual(len(self.rows), 12075)
        self.assertEqual(self.sha, self.expected["counts_sha256"])
        self.assertEqual(self.edges[-1], 60_000_000)
        self.assertEqual(min(b - a for a, b in zip(self.edges, self.edges[1:])), 1250)
        for ms in looks.RULES:
            out = list(looks.blocks(self.edges, self.rows, 250 * ms))
            self.assertEqual(
                [v[0] for v in out],
                list(range(250 * ms, 60_000_000, 250 * ms)) + [60_000_000],
            )
            for edge, counts in out:
                self.assertEqual(sum(counts), edge % (250 * ms) or 250 * ms)
                self.assertFalse(any(counts[8:24]))
        self.assertEqual(sum(out[-1][1]), 228750)

    def test_missing_or_changed_bin(self):
        with self.assertRaisesRegex(ValueError, "incomplete grid"):
            looks.validate(self.rows[:-1])
        first = self.rows[0][:]
        rows = [first, *self.rows[1:]]
        first[0] -= 1
        first[1] += 1
        with self.assertRaisesRegex(ValueError, "one-second disagreement"):
            looks.validate(rows)
        first[0] = float(first[0])
        with self.assertRaisesRegex(ValueError, "fractional bin"):
            looks.validate(rows)

    def test_no_read_past_stop(self):
        def until(n):
            for edge, row in zip(self.edges, self.rows, strict=True):
                if edge > n:
                    self.fail("crossing followed by a future bin request")
                yield row

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            plans = looks.plans(self.sha)
            for row in self.expected["calendars"]:
                ms = row["interval_ms"]
                self.assertEqual(plans[ms]["evidence"], "two-party-surrogate")
                replay = looks.replay_one(
                    until(row["slots"]), plans[ms], Path(temp) / str(ms), None
                )
                self.assertEqual(replay, row)

    def test_timestamp_is_virtual(self):
        records = self.expected["calendars"]
        self.assertEqual(
            [r["elapsed_ms"] for r in records], [24400, 24800, 25000, 26565]
        )
        self.assertEqual(len({r["plan_sha256"] for r in records}), 4)
        for r in records:
            self.assertEqual(r["slots"], r["accepted_ms"] * 250)
            self.assertEqual(
                r["debit_ticks"] + r["threshold_ticks"], 69_819_562_211_836_544
            )


if __name__ == "__main__":
    unittest.main()
