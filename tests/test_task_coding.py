import copy
import json
import unittest

from scripts import task_coding as coding


class CodingTests(unittest.TestCase):
    def test_every_orientation_and_registered_cells(self):
        d = json.loads(coding.OUTPUT.read_bytes())
        self.assertEqual(
            coding.src.canonical(d),
            coding.src.canonical(coding.aggregate(copy.deepcopy(d))),
        )
        self.assertEqual(d["disagreements_abxy"]["Washington91_98Circuit13"], [0] * 4)
        for name, n in (("history", 60000), ("test", 120000)):
            rows = [r[name]["orientations"] for r in d["counts"].values()]
            self.assertEqual(len(rows), 27)
            self.assertEqual(
                [sum(4 * t > 3 * n for t in col) for col in zip(*rows, strict=True)],
                [8, 0, 0, 0, 0, 0, 0, 0],
            )
            for z in rows:
                self.assertEqual(
                    [u + v for u, v in zip(z[:4], z[:3:-1], strict=True)], [n] * 4
                )
        first = next(iter(d["counts"].values()))
        first["test"]["equal"][0][0] += 1
        with self.assertRaises(ValueError):
            coding.aggregate(d)
