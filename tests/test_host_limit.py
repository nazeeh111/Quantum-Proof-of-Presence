"""Necessary service diagnostics using the timed archives and separate recurrences."""

import gzip
import itertools
import json
import unittest

from scripts import host_limit as h


def fits(read_ns, width, p, prod=330_000_000_000):
    """Scalar recurrence with the registered constants, independent of the inverse."""
    for i, t in enumerate(read_ns, 1):
        offset = (i * width - 1) * 4_000_000
        latest = (
            80_000_000_000 + offset + 1000 + (offset + 999_999_999) // 10**9 + 2341800
        )
        prod = max(prod, latest) + p
        if t * 1000 > prod:
            return False
    return True


class ReadLimit(unittest.TestCase):
    def test_integer_inverse(self):
        for ready, first, interval in itertools.product(range(4), repeat=3):
            for p in range(8):
                t = ready
                for i in range(1, 6):
                    a = first + (i - 1) * interval
                    t = max(t, a) + p
                    for done in (t, max(t - 1, 0), t + 1):
                        self.assertEqual(
                            h.necessary(done, ready, first, a, i) <= p, t >= done
                        )

    def test_recorded_read_constraints(self):
        data = json.loads(h.FILE.read_bytes())
        self.assertEqual(
            data["origin_slack_and_readiness_ps"],
            [50 * 10**9, 330 * 10**9, 580 * 10**9],
        )
        rows = iter(data["rows"])
        for series in ("shared", "after"):
            body = gzip.decompress(
                (h.ROOT / "results" / f"cadence-{series}.json.gz").read_bytes()
            )
            for case in json.loads(body)["conditions"]:
                for k, run in enumerate(case["runs"]):
                    r = next(rows)
                    self.assertEqual(
                        [r["series"], r["tape"], r["launch"], r["checks"]],
                        [series, case["tape"]["name"], k, run["interval"]],
                    )
                    width = 5000 if r["checks"] == "20ms" else 250000
                    read = [v[2] for v in run["reads"]]
                    p = r["producer_needed_ps"]
                    self.assertTrue(fits(read, width, p))
                    if width == 5000:
                        budget = data["optimistic_producer_ceiling_ps"]
                        relaxed = r["necessary_readiness_at_optimistic_ps"]
                        self.assertTrue(fits(read, width, budget, relaxed))
                        if relaxed:
                            self.assertFalse(fits(read, width, budget, relaxed - 1))
                    if p:
                        self.assertFalse(fits(read, width, p - 1))
                        self.assertEqual(
                            r["first_binding_mark"]["read_end_ps"],
                            1000 * read[r["first_binding_mark"]["index"] - 1],
                        )
                    else:
                        self.assertIsNone(r["first_binding_mark"])
        self.assertIsNone(next(rows, None))
        self.assertEqual((data["marks"], data["marks_outside"]), (115572, 69646))
        self.assertEqual(
            (data["runs_outside_at_read"], data["runs_outside_at_join"]), (23, 24)
        )

    def test_relaxation_and_strict_lead(self):
        data = json.loads(h.FILE.read_bytes())
        cap = data["optimistic_producer_ceiling_ps"]
        relaxed = 145_027_000_000_000
        self.assertLess(7220 * cap, relaxed)
        self.assertGreaterEqual(7220 * (cap + 1), relaxed)
        self.assertLess(cap, 20087000000)
        self.assertEqual(data["minimum_needed_among_fine_crossings_ps"], 28038943000)
        for k in (7220, 7242):
            for b in range(76):
                self.assertGreaterEqual((k + 50 * b) * (cap + 1), relaxed + b * 10**12)
        fine = [
            r
            for r in data["rows"]
            if r["checks"] == "20ms" and r["status"] == "CROSSING"
        ]
        self.assertEqual(len(fine), 8)
        for row in fine:
            self.assertGreater(row["producer_needed_ps"], cap)
            self.assertLessEqual(
                row["blocks"], 7220 + 50 * {"clean": 0, "feedback": 75}[row["tape"]]
            )


if __name__ == "__main__":
    unittest.main()
