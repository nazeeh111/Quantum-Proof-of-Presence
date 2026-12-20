"""The stored schedule is independently checked against observed starts."""

import unittest

from scripts.service_study import chronology


def row(i, first, second, session=10):
    return {
        "order": ["a", "b"],
        "services": {
            k: {
                "session_utc_ns": session,
                "launch_utc_ns": session + t,
                "launch_ns": t,
                "receipt_ns": 5,
                "utc_elapsed_ns": 5,
            }
            for k, t in zip(("a", "b"), (first, second), strict=True)
        },
        "index": i,
    }


class ClockOrder(unittest.TestCase):
    def test_adjacency_across_pairs_and_sessions(self):
        chronology([row(0, 0, 5), row(1, 10, 15), row(2, 0, 5, 40)])
        with self.assertRaisesRegex(ValueError, "UTC overlap"):
            chronology([row(0, 0, 5), row(1, 9, 15)])
        with self.assertRaisesRegex(ValueError, "session overlap"):
            chronology([row(0, 0, 5), row(1, 15, 20, 14)])
        changed = row(0, 0, 5)
        changed["services"]["b"]["launch_ns"] = 2
        with self.assertRaisesRegex(ValueError, "monotone"):
            chronology([changed])
