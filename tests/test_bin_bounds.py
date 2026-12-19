"""Use exhaustive finite alphabets to check the resolution argument."""

import itertools
import unittest

from scripts import bin_bounds as b


class Ordering(unittest.TestCase):
    def test_all_small_orders(self):
        steps = [-3, 0, 2]
        bins = ([2, 0, 2], [0, 1, 1], [1, 1, 1])

        def arrangements(r):
            return set(
                itertools.permutations(
                    [x for x, n in zip(steps, r, strict=True) for _ in range(n)]
                )
            )

        walks = [
            tuple(itertools.accumulate(v for group in path for v in group))
            for path in itertools.product(*(arrangements(r) for r in bins))
        ]
        n = len(walks[0])
        for width, gate in itertools.product(range(1, n + 3), range(-2, 9)):
            looks = sorted({*range(width, n, width), n})
            hits = [
                next((k for k in looks if walk[k - 1] >= gate), n + 1) for walk in walks
            ]
            expected = tuple(k if k <= n else None for k in (min(hits), max(hits)))
            self.assertEqual(b.extremes(bins, steps, gate, width), expected)

    def test_ties_and_short_final(self):
        self.assertEqual(b.extremes([[1, 2]], [-2, 3], 4, 5), (3, 3))
        self.assertEqual(b.extremes([[1, 1]], [4, -2], 4, 1), (1, None))
        self.assertEqual(b.extremes([[1, 1]], [4, -2], 4, 2), (None, None))
        for rows in ([], [[0, 0]], [[1, -1]], [[True, 0]], [[1.0, 2]], [[3]]):
            with self.assertRaises(ValueError):
                b.extremes(rows, [1, 2], 2, 1)

    def test_transfer(self):
        proof = b.proof()
        self.assertEqual(proof["ordered_rows"], 240)
        ranges = [(v["earliest"], v["latest"]) for v in proof["cases"]]
        self.assertEqual(
            ranges,
            [
                (1105000, 6250000),
                (1200000, 7000000),
                (6250000, 6250000),
                (1207500, 12075000),
            ],
        )
        self.assertTrue(
            all(r["observed"] == r["resolved_by_union"] for r in proof["cases"])
        )


if __name__ == "__main__":
    unittest.main()
