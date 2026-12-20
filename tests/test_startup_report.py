"""Time display and independent reconstruction of the launch comparison."""

import unittest
from xml.etree import ElementTree as ET

from scripts import startup_report as s


class Report(unittest.TestCase):
    def test_outward_rounding_and_ties(self):
        self.assertEqual(s.bracket((-1, 1)), "[-0.001, 0.001]")
        self.assertEqual(s.bracket((-1999999, -1000000)), "[-0.002, -0.001]")
        self.assertEqual(s.bracket((999999, 1000000)), "[0.000, 0.001]")
        self.assertEqual(s.sign((0, 2)), "Unresolved")
        self.assertEqual(s.sign((-2, 0)), "Unresolved")
        self.assertEqual(s.sign((-2, -1)), "Deferred")
        self.assertEqual(s.sign((1, 2)), "Early")
        self.assertEqual(s.seconds(499999), "0.000")
        self.assertEqual(s.seconds(-500000), "-0.001")

    def test_opposite_ends(self):
        a = {"publication": [10, 18], "first_flush": 15, "exit": 20, "tail": 7}
        b = {"publication": [11, 13], "first_flush": 5, "exit": 15, "tail": 2}
        got = s.comparison({"early": b, "deferred": a})
        self.assertEqual(got["publication_saving_ns"], [-3, 7])
        self.assertEqual(got["first_flush_saving_ns"], 10)
        self.assertIsNone(s.comparison({"deferred": a, "early": None}))
        self.assertEqual(got, s.r.pair(a, b))

    def test_render_mixed_outcomes(self):
        pairs = []
        for i, t in enumerate([15, 0, None, -9, 3, -1]):
            sample = (
                None
                if t is None
                else {
                    "publication_saving_ns": [t * 10**9 - 1, t * 10**9 + 1],
                    "first_flush_saving_ns": t * 10**8,
                    "exit_saving_ns": t * 10**9,
                    "tail_saving_ns": t * 10**8,
                }
            )
            pairs.append((list(s.NAMES.values())[i // 2], i % 2 + 1, "early", sample))
        doc = ET.fromstring(s.graph(pairs))
        self.assertEqual(len(doc.findall(".//{*}circle")), 10)
        self.assertEqual(s.tex_rows(pairs).count("n/a"), 3)
        self.assertEqual(len(s.table(pairs, False)), 6)
        # Cover the larger absolute endpoint, including an exact boundary
        # and a change of just one nanosecond across it.
        for value, expected in (
            (1_200_000, 1_500_000),
            (1_500_000, 1_500_000),
            (1_500_001, 2_000_000),
            (2_892_000_000, 3_000_000_000),
            (22_309_000_000, 25_000_000_000),
        ):
            self.assertEqual(s.span([[-value, 300_000], None]), expected)
            self.assertEqual(s.span([[-300_000, value], None]), expected)


if __name__ == "__main__":
    unittest.main()
