"""Deadline performance is a separate inference from false position acceptance."""

import hashlib
import io
import itertools
import json
import unittest
from fractions import Fraction as Q

from scripts import honest as h


def plan():
    raw = h.check.canonical(
        {
            "version": "bell-performance/1",
            "conditioning": "prior-resolved-pairs",
            "campaign": "control",
            "scope": "control",
            "candidate": "A",
            "reference": "B",
            "deadlines_ps": [100, 110, 120],
            "protocol_sha256": "a" * 64,
        }
    )
    return raw, hashlib.sha256(raw).hexdigest()


def row(n, a=(90, 100), b=(111, 120)):
    return h.check.canonical(
        {"ordinal": n, "candidate_ps": a, "reference_ps": b, "pair_sha256": f"{n:064x}"}
    )


class Campaign(unittest.TestCase):
    def test_first_joint_stop(self):
        class Pairs:
            n = 0

            def readline(self, limit):
                if self.n == 332:
                    raise AssertionError("future request")
                self.n += 1
                return row(self.n)

        result = h.monitor(*plan(), Pairs())
        self.assertEqual(result["jobs"], 332)
        self.assertEqual(result["conservative_counts"], [332, 0, 332])
        self.assertFalse(result["position_evidence"])
        self.assertEqual(result["decision"], "EARLIER-ON-PREFIX")
        tape = io.BytesIO(b"".join(row(j) for j in range(1, 332)))
        earlier = h.monitor(*plan(), tape)
        self.assertEqual(earlier["decision"], "INCONCLUSIVE")
        self.assertNotEqual(result["prefix_sha256"], earlier["prefix_sha256"])

    def test_overlapping_pairs_use_resolved_history(self):
        # Every candidate shares a single Bernoulli outcome. Before a
        # simultaneous launch its probability is .95. The first completed
        # candidate reveals the result to the mathematical history.
        mix = Q(19, 20)
        self.assertLess(mix, h.TARGET)
        for event in (True, False):
            a = (90, 90) if event else None
            b = io.BytesIO(b"".join(row(i, a, (115, 115)) for i in range(1, 333)))
            report = h.monitor(*plan(), b)
            self.assertEqual(report["decision"] == "EARLIER-ON-PREFIX", event)
            conditional = (mix + 331 * int(event)) / 332
            self.assertEqual(conditional > h.TARGET, event)
            self.assertEqual(
                report["registration"]["conditioning"], "prior-resolved-pairs"
            )
        invalid = json.loads(plan()[0])
        invalid["conditioning"] = "simultaneous-launch"
        data = h.check.canonical(invalid)
        with self.assertRaisesRegex(ValueError, "enrollment-order"):
            h.registration(data, hashlib.sha256(data).hexdigest())

    def test_deadlines_and_missing_returns(self):
        data = io.BytesIO(
            row(1, None, None)
            + row(2, (100, 101), (110, 121))
            + row(3, (99, 100), (110, 120))
        )
        r = h.monitor(*plan(), data)
        self.assertEqual(r["jobs"], 3)
        self.assertEqual(r["conservative_counts"], [1, 2, 1])
        self.assertEqual(r["decision"], "INCONCLUSIVE")
        self.assertEqual(
            h.indicators({"candidate_ps": None, "reference_ps": None}, [1, 2, 3]),
            (False, False, False),
        )
        # Even perfect candidate data cannot establish a lead when the
        # reference is also timely at the earlier reference deadline.
        for a, b in [((0, 100), (101, 109)), ((0, 100), None), (None, (115, 115))]:
            with self.subTest(a=a, b=b):
                tape = io.BytesIO(b"".join(row(i, a, b) for i in range(1, 410)))
                self.assertEqual(h.monitor(*plan(), tape)["decision"], "INCONCLUSIVE")

    def test_gaps_duplicates_and_units(self):
        first = json.loads(row(1))
        dup = dict(first, ordinal=2)
        for raw in (
            b"",
            row(2),
            row(1) + row(3),
            row(1) + h.check.canonical(dup),
            row(1, (-1, 0)),
            row(1, (False, 100)),
            row(1, (40, 25)),
            b" " + row(1),
            b"x" * 65537,
        ):
            with self.assertRaises(ValueError):
                h.monitor(*plan(), io.BytesIO(raw))
        with self.assertRaises(ValueError):
            h.monitor(plan()[0], "f" * 64, io.BytesIO(row(1)))

    def test_small_adaptive_tree(self):
        # Alternating or persistent outcomes depend strongly on the past.
        # Check the normalized law and arithmetic/geometric comparison
        # directly, in rationals, on each possible path at each time.
        for z in (Q(1, 4), Q(4)):
            queue = [(Q(1), Q(1), Q(), 0, False)]
            for n in range(1, 8):
                children = []
                for mass, mart, total, k, prev in queue:
                    prob = Q(9, 10) if prev else Q(1, 5)
                    for good in (True, False):
                        m = mass * (prob if good else 1 - prob)
                        w = mart * (1 if good else z) / (z + (1 - z) * prob)
                        t = total + prob
                        count = k + good
                        ratio = z ** (n - count) / (z + (1 - z) * t / n) ** n
                        self.assertGreaterEqual(w, ratio)
                        children.append((m, w, t, count, good))
                self.assertEqual(sum(v[0] * v[1] for v in children), 1)
                queue = children

    def test_tick_direction(self):
        for low in (True, False):
            coefs = h.coefficients(low, 3)
            for n, fail in itertools.product(
                (103, 232, 331, 332, 450, 1000), (0, 1, 4, 8, 30, 63)
            ):
                value = h.score(coefs, n, n - fail)
                exact = max(
                    z**fail / (z + (1 - z) * h.TARGET) ** n for z in h.tilts(low)
                )
                self.assertEqual(value >= 0, exact >= 300)
            self.assertLess(h.score(h.coefficients(True, 3), 131, 131), 0)

    def test_report(self):
        r = h.planning()
        self.assertEqual(r, json.loads(h.REPORT.read_bytes()))
        self.assertEqual(
            list(r["perfect_prefix_at_one_sided_5_percent"].values()), [131, 59914]
        )
        for source in r["historical_sensitivity"].values():
            self.assertLess(source["lower_ppb"], 977250000)
            self.assertGreater(source["upper_ppb"], 977250000)
            n, k = source["trials"], source["accepted"]
            for low in (True, False):
                edge = source["lower_ppb" if low else "upper_ppb"]
                if edge in (0, 10**9):
                    continue
                for idx, expected in [(edge, True), (edge + (1 if low else -1), False)]:
                    q = Q(idx, 10**9)
                    self.assertEqual(
                        any(
                            z ** (n - k) >= 400 * (z + (1 - z) * q) ** n
                            for z in h.tilts(low)
                        ),
                        expected,
                    )


if __name__ == "__main__":
    unittest.main()
