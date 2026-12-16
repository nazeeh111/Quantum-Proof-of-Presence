"""Controls for the separate post-evaluation theorem and its printed matrix."""

import copy
import json
import random
import re
import unittest
from fractions import Fraction as Q
from pathlib import Path

from scripts import diagonal_lp as lp
from scripts import verify_diagonal as verifier

ROOT = Path(__file__).resolve().parents[1]


class Tripartite(unittest.TestCase):
    def test_regenerate(self):
        data = json.loads((ROOT / "results/diagonal.json").read_text())
        self.assertEqual(data, lp.reference())
        verifier.check(data)

    def test_general_scores(self):
        rng = random.Random(4253)
        for j in range(12):
            # Include degenerate, signed and asymmetric-in-(x,y) cases.
            f = {c: Q(rng.randint(-j, 2 * j), 11) for c in lp.CELLS}
            h = {c: Q(rng.randint(-j, 2 * j), 13) for c in lp.PAIRS}
            t = [
                [f[x, y, a, b] for b in (0, 1) for a in (0, 1)]
                for y in (0, 1)
                for x in (0, 1)
            ]
            alt = [[h[x, y, a] for a in (0, 1)] for y in (0, 1) for x in (0, 1)]
            for sign in (1, -1):
                claim = lp.extreme(f, h, sign)
                attained = verifier.verify(t, alt, claim, sign)
                self.assertLessEqual(
                    attained * sign, min(sign * m for m in verifier.local_means(t))
                )
                average = {c: (f[(*c, 0)] + f[(*c, 1)]) / 2 for c in h}
                best = Q(lp.extreme(f, average, sign)["value"])
                self.assertEqual(
                    best * sign, min(sign * m for m in verifier.local_means(t))
                )

    def test_embedded_certificate(self):
        paper = (ROOT / "paper/experiment.tex").read_text()
        matrix = paper.split(r"\begin{pmatrix}", 1)[1].split(r"\end{pmatrix}")[0]
        numbers = [Q(int(v), 2 * 10**10) for v in re.findall(r"\d+", matrix)]
        self.assertEqual(len(numbers), 16)
        support = [numbers[j : j + 4] for j in range(0, 16, 4)]
        data = json.loads((ROOT / "results/diagonal.json").read_text())
        raw = json.loads((ROOT / "data/reference.json").read_text())
        t = [[Q(x, raw["scale"]) for x in row] for row in raw["diagonal"]]
        k = Q("0.911840908350")
        w = copy.deepcopy(data["repaired"]["lower"])
        w["supporting_table"] = support
        self.assertTrue(
            all((row[a] + row[a + 2]) / 2 <= k for row in support for a in (0, 1))
        )
        self.assertEqual(verifier.verify(t, [[k, k]] * 4, w, 1), Q("0.876966629975"))
        for field in ("local_mix", "supporting_table", "mismatch_coupling", "value"):
            bad = copy.deepcopy(w)
            if field == "value":
                bad[field] = "1"
            elif field == "supporting_table":
                bad[field][1][1] = "2"
            else:
                bad[field][0] = "1"
            self.assertRaises(ValueError, verifier.verify, t, [[k, k]] * 4, bad, 1)
