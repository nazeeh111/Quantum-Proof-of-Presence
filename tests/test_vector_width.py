"""Cross-check the full-setting theorem and stopped raw vector certificates."""

import copy
import io
import itertools
import json
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from test_vector_verifier import create, packet, vector_plan

import vector_check as separate
import vector_run as v
import width_check as reader
from scripts import shared_robustness as law
from scripts import vector_width as w
from scripts.task_factors import tick


class WidthTests(unittest.TestCase):
    def test_withdrawal_and_width_exclusion(self):
        proof = w.calculation()
        self.assertEqual(reader.read(w.FILE), proof)
        row = proof["obstruction"]
        self.assertEqual(row["hit_upper"], 977144044254)
        with self.assertRaises(ValueError):
            w.obstruction((*w.PACKING, ((59, 59, 59, 59), 10**5)))
        witness = reader.read(reader.ROOT / "results/shared-236.json")
        self.assertEqual(witness, law.certificate(236))
        counts = reader.read(law.FILE)
        self.assertEqual(reader.audit(witness, proof, counts), 976983941219)
        changed = copy.deepcopy(proof)
        changed["compact"]["branches"][24]["gross_ticks"] += 1
        with self.assertRaises(ValueError):
            reader.audit(witness, changed, counts)

    def test_local_masks_and_witnesses(self):
        law.inequalities()
        for m in [*range(1, 29), 59, 60, 63, 159, 160, 161, 162, 163, 231, 259]:
            doc = law.certificate(m)
            q = reader.mixture(doc)
            self.assertEqual(q == (law.RHO.a, law.RHO.b), m <= 11)
        for degree in [[1, 2, 3, 3], [0, 0, 0, 4], [9, 9, 9, 9]]:
            with self.assertRaises(ValueError):
                reader.joint_degree(degree, 9 if degree != [1, 2, 3, 3] else 10)
        for terms in ("negative", "sign", "mask", "width", "marginal"):
            x = law.certificate(13)
            if terms == "negative":
                x["terms"][0][2] = ["-2", "1"]
            elif terms == "sign":
                x["terms"][0][1] *= -1
            elif terms == "width":
                x["width"] = 14
            elif terms == "mask":
                x["terms"][1][0] = [0] * 4
            else:
                x["terms"][0][0] = [1, 3, 3, 6]
            with self.assertRaises(ValueError):
                reader.mixture(x)
        with self.assertRaises(ValueError):
            law.basis_system([[1], [0]], [law.ZERO, law.ONE])

    def test_all_new_score_alphabets(self):
        for method in ("recovery", "compact"):
            p = v.rule(method, 480, "dual")
            m = p["width"]
            factors = {v.base_factor(method, m, F(p["d"]), 0, k) for k in range(m + 1)}
            self.assertEqual(len(factors), 4 if method == "recovery" else 2)
            bets = [(F(0), 0)]
            if method == "recovery":
                bets.extend(
                    (F(z, 1000), k) for z, k in zip(w.RECOVERY, (2, 4, 4), strict=True)
                )
            else:
                bets.extend((F(z, 10**6), 8) for z in w.SCHEDULE)
            for s, prize in bets:
                c = (1 - s) * 3 * F(p["d"])
                self.assertEqual(v.extra(c), separate.price_adjust(c))
                for a, b, reward in itertools.product(factors, factors, {0, prize}):
                    x = (1 - s) * (a + b) / 2 + s * reward
                    self.assertGreater(x, 0)
                    self.assertEqual(tick(x), separate.units(x))

    def exercise(self, method, first, late=False):
        p = vector_plan(method, 480, "dual")
        root = v.ROOT / "build"
        root.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        d = Path(temp.name)

        def packets():
            for i in range(1650):
                if method == "recovery":
                    start = 1612 if late else 1
                    yield packet(
                        p, i, int(i != start + first), 0, 58 if i == start else 0
                    )
                elif i == first - 1:
                    yield packet(p, i, 0, 0)
                else:
                    # X=Y=0 despite U=V=1. This must not score as the eight-point bet.
                    q = packet(p, i, 0, 0)
                    yield q[:9] + bytes([1, 1]) + q[11:]

        src = io.BytesIO(b"".join(packets()))
        r = create(p, src, d)
        pin = v.digest(v.wire(p))
        self.assertEqual(separate.verify(d, pin, True), r)
        self.assertEqual(r["consumed"], 1616 if method == "recovery" else 1615)
        self.assertEqual(src.tell(), r["consumed"] * r["bytes_per_task"])
        self.assertLess(src.tell(), len(src.getvalue()))
        item = reader.read(w.FILE)[method]["branches"][first - (method == "compact")]
        for k in ("gross_ticks", "debit_ticks"):
            self.assertEqual(item[k], r[k])
        return d, pin

    def test_near_miss_only_changes_the_following_stakes(self):
        for first in (1, 2, 3):
            d, pin = self.exercise("recovery", first, late=first == 3)
            path = d / "trace.jsonl"
            rows = [json.loads(b) for b in path.read_bytes().splitlines()]
            i = 1612 if first == 3 else 1
            self.assertEqual(rows[i]["preselected"], [0, "none"])
            self.assertEqual(rows[i + 1]["preselected"], [280, "X=0"])
            if i + first + 1 < len(rows):
                self.assertEqual(rows[i + first + 1]["preselected"], [0, "none"])
            rows[i]["preselected"] = [280, "X=0"]
            path.write_bytes(b"".join(map(v.wire, rows)))
            with self.assertRaises(ValueError):
                separate.verify(d, pin)
        self.assertEqual(v.choose("recovery", 7, False, 3), (0, "none"))

    def test_eight_point_trigger(self):
        for first in (1, 25, 34):
            d, pin = self.exercise("compact", first)
            rows = [
                json.loads(r) for r in (d / "trace.jsonl").read_bytes().splitlines()
            ]
            self.assertEqual(
                [x["settings_score"] for x in rows[:first]], [0] * (first - 1) + [8]
            )
            self.assertEqual(rows[first]["preselected"], [0, "none"])
            plan = reader.read(d / "plan.json")
            plan["rule"]["blend_ppm"][0] += 1
            with self.assertRaises(ValueError):
                separate.specification(plan)
            with self.assertRaises(ValueError):
                v.validate(plan)
            self.assertEqual(len(pin), 64)
