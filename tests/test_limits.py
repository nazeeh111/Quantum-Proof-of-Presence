"""Independent checks of the comparison witnesses and manuscript tables."""

import itertools
import json
import math
import re
import unittest
from decimal import Decimal
from fractions import Fraction as Q
from pathlib import Path

from scripts import local_response as lr
from scripts import power as pw
from scripts import power_limits as pl

ROOT = Path(__file__).resolve().parents[1]
PAPER = (ROOT / "paper/power.tex").read_text()


class Witness(unittest.TestCase):
    def test_receipts(self):
        self.assertEqual(
            pl.signature(), json.loads((ROOT / "results/limits.json").read_bytes())
        )
        data = json.loads((ROOT / "results/local_response.json").read_bytes())
        self.assertEqual(lr.prove(), data)
        self.assertEqual(len(data["general_positive"]), 12)
        self.assertEqual(
            Q(data["general_overlap"]), Q(82896118507393, 685009600000000000)
        )

    def test_full_alphabet_from_assignments(self):
        rows = json.loads((ROOT / "results/local_response.json").read_bytes())[
            "general_positive"
        ]
        rate = Q(480, 34250000)
        result = [Q(0)] * 32
        for i, j, s, t, k in [*rows, [0, 0, 1, 2, "-1"]]:
            mass = -rate if k == "-1" else (1 + rate) * Q(k)
            for x, y, orient0, orient1 in itertools.product(range(2), repeat=4):
                a = (i, j)[x]
                symbol = (s, t)[y]
                bit = (orient0, orient1)[y]
                b, c = (symbol, symbol) if symbol < 2 else (bit, 1 - bit)
                result[x + 2 * y + 4 * a + 8 * b + 16 * c] += mass / 16
        self.assertEqual(sum(result), 1)
        self.assertGreater(min(result), 0)
        merged = list(
            map(
                Q,
                json.loads((ROOT / "results/limits.json").read_bytes())[
                    "general_nonsignaling"
                ]["comparison_law"],
            )
        )
        for index, v in enumerate(result):
            a = (index // 4) % 2
            b = (index // 8) % 2
            c = index // 16
            offset = 6 * (index % 4) + 3 * a
            self.assertEqual(
                v, merged[offset + b] if b == c else merged[offset + 2] / 2
            )
        for xy in range(4):
            self.assertEqual(sum(result[xy::4]), Q(1, 4))

    def test_mismatch_constant_beyond_ns(self):
        def g(x, y, a, z):
            return Q(2, 3) * (
                1
                + 2 * int((x, y, a) == (0, 1, 0) and z != 2)
                - (-1) ** (a + x * y) * int(z == 1)
            )

        means = [
            sum(g(x, y, t[x], t[y + 2]) for x, y in pw.SETTINGS) / 4
            for t in itertools.product(range(2), range(2), range(3), range(3))
        ]
        self.assertEqual((min(means), max(means)), (Q(1, 3), 1))
        table = pw.boxes(pw.DATA["plus"])[0]
        ns_mean = (
            sum(
                g(x, y, a, z) * table[x + 2 * y][3 * a + z]
                for x, y in pw.SETTINGS
                for a, z in pw.CELLS
            )
            / 4
        )
        self.assertEqual(ns_mean, Q(120000182663, 120000000000))
        self.assertGreater(ns_mean, 1)

    def test_manuscript_inputs(self):
        matrices = re.findall(
            r"\\begin\{pmatrix\}(.*?)\\end\{pmatrix\}", PAPER, re.DOTALL
        )
        self.assertEqual(len(matrices), 2)
        counts = [list(row) for row in pw.REF["estimate"]]
        counts[2][0] -= 1
        counts[3][3] += 1
        self.assertEqual(
            [int(v) for v in re.findall(r"\d+", matrices[0])],
            [v for row in counts for v in row],
        )
        self.assertEqual(
            [int(v) for v in re.findall(r"\d+", matrices[1])], pw.averaged()[0]
        )
        rows = re.findall(
            r"(?<!\d)([012]{4})&(\d+)",
            PAPER.split("Assignment & Weight", 1)[1].split(r"\bottomrule", 1)[0],
        )
        self.assertEqual(
            sorted([*map(int, bits), int(w)] for bits, w in rows),
            sorted(pl.INPUTS["local_plus"]),
        )
        flat = PAPER.replace("\\,", "")
        for coord in pl.INPUTS["general_agreement_coordinates"]:
            self.assertIn(str(coord), flat)
        self.assertIn("82896118507393/685009600000000000", flat)
        for v in (977651, 976793, 974302):
            self.assertIn(f"0.{v:06d}", PAPER)

    def test_error_control(self):
        signed = json.loads((ROOT / "results/limits.json").read_bytes())
        p = pw.honest()[0]
        for name, probs in [
            ("local_constant", pw.collapse(p)),
            ("general_nonsignaling", [v / 4 for row in p for v in row]),
        ]:
            rec = signed[name]
            q = list(map(Q, rec["comparison_law"]))
            z = [math.log(float(pi / qi)) for pi, qi in zip(probs, q, strict=True)]
            m = math.fsum(float(pi) * xi for pi, xi in zip(probs, z, strict=True))
            v = math.fsum(
                float(pi) * (xi - m) ** 2 for pi, xi in zip(probs, z, strict=True)
            )
            b = (
                math.fsum(
                    float(pi) * abs(xi - m) ** 3
                    for pi, xi in zip(probs, z, strict=True)
                )
                / v**1.5
            )
            n, k = rec["n"], rec["grid"]
            err = 0.3328 * (b + 0.429) / math.sqrt(n)
            mean = (
                sum(
                    math.erfc((n * m - math.log(2**57 * k / j)) / math.sqrt(2 * n * v))
                    / 2
                    for j in range(1, k + 1)
                )
                / k
            )
            self.assertLess(err, rec["berry_esseen_upper_1e6"] / 10**6)
            self.assertGreater(mean, rec["mean_normal_lower_1e6"] / 10**6)
            upper = 1 - mean + err + 1 / 128
            self.assertTrue(upper < rec["success_upper_1e6"] / 10**6 < 0.97725)
        # Exact component-wise maximum in the shared host-cost scenario.
        data = json.loads(
            (ROOT / "results/host.json").read_text(), parse_float=Decimal
        )["p50"]

        def worst(field):
            return max(
                v[field] for key, v in data.items() if key.startswith("bounded_")
            )

        initial = sum(map(worst, ["fit", "per_block", "independent_setup"])) + Decimal(
            ".027"
        )
        projected = [initial + (1 + worst("independent_block")) * t for t in [147, 164]]
        self.assertEqual([str(round(v, 1)) for v in projected], ["199.8", "222.6"])
