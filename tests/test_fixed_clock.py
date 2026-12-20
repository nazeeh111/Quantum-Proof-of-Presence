"""Discrete generator, timing and selection checks using non-study controls."""

import importlib.util
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from qpv.core import digest, wire
from scripts import fixed_audit as audit
from scripts import fixed_clock as c
from scripts import fixed_stats as stat
from scripts import law_link as law
from scripts import paired_stats as p
from scripts.paired_clock import tape_hash


def fixture(i):
    def t(x):
        return {
            "status": "CROSSING",
            "receipt_ns": x * p.NS,
            "utc_elapsed_ns": x * p.NS,
        }

    return {
        "seed": stat.SEED,
        "index": i,
        "arms": {
            "reference": t(220),
            "same_score": t(222),
            "coupled": t(180),
            "average": t(155),
        },
    }


class Calendar(unittest.TestCase):
    def test_bounds_and_stop(self):
        self.assertEqual(2 * stat.LOW[1] + stat.HIGH[1], Q(1, 20))
        for n, low_misses, high_misses in [
            (208, 0, 15),
            (240, 0, 16),
            (272, 0, 18),
            (304, 1, 20),
        ]:
            self.assertTrue(p.reaches(n, n - low_misses, stat.LOW))
            self.assertFalse(p.reaches(n, n - low_misses - 1, stat.LOW))
            self.assertTrue(p.reaches(n, n - high_misses, stat.HIGH))
            self.assertFalse(p.reaches(n, n - high_misses + 1, stat.HIGH))
        hits = [fixture(i) for i in range(304)]
        self.assertTrue(stat.review(hits[:208], True)[0]["both"])
        with self.assertRaisesRegex(ValueError, "continued"):
            stat.review(hits, True)
        hits[3]["interrupted"] = True
        with self.assertRaisesRegex(ValueError, "incomplete"):
            stat.review(hits[:272], True)
        self.assertEqual(
            [h["both"] for h in stat.review(hits, True)], [False, False, False, True]
        )
        hits[1]["arms"]["coupled"]["status"] = "TIMEOUT"
        g = stat.review(hits, True)[-1]
        self.assertTrue(g["average_vs_reference"])
        self.assertFalse(g["coupled_vs_same_score"])
        self.assertTrue(stat.stop(hits))
        with self.assertRaises(ValueError):
            stat.inspect(hits[::-1])

    def test_interval_conservatism(self):
        v = fixture(0)
        self.assertEqual(stat.indicators(v), (1, 1, 0))
        for key, t in [("reference", 200), ("average", 168), ("coupled", 194)]:
            v["arms"][key].update(receipt_ns=t * p.NS, utc_elapsed_ns=t * p.NS)
        self.assertEqual(stat.indicators(v), (0, 0, 1))
        v["arms"]["reference"]["status"] = "TIMEOUT"
        self.assertEqual(stat.indicators(v), (0, 0, 0))
        v["interrupted"] = True
        self.assertEqual(stat.indicators(v), (0, 0, 1))

    def test_recovery_does_not_reenroll(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            root = Path(td)
            (root / "000").mkdir()
            lost = c.enrolled(root, "study")
            self.assertEqual(stat.indicators(lost[0]), (0, 0, 1))
            audit.verify_row(lost[0], "study", 0)
            (root / "002").mkdir()
            with self.assertRaisesRegex(ValueError, "indexes"):
                c.enrolled(root, "study")
            (root / "001").mkdir()
            (root / "000/integrity.fault").touch()
            with self.assertRaisesRegex(ValueError, "worker"):
                c.enrolled(root, "study")

    def test_templates(self):
        for blocks in (3, 240):
            a = c.templates(stat.CONTROL, 0, blocks)
            for key in stat.ARMS:
                self.assertEqual(a[key]["expected_slots"], blocks * 250000)
                self.assertEqual(a[key]["evidence"], "packed-replay")
                self.assertEqual(
                    a[key]["candidates"],
                    c.template(key, stat.SEED, 18, 240)["candidates"],
                )
            self.assertEqual(
                a["coupled"], {**a["same_score"], "extension": "constant_ns"}
            )
        with self.assertRaisesRegex(ValueError, "control"):
            c.templates(stat.SEED, 1, 3)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy")
class Exact(unittest.TestCase):
    def test_no_index_spent_if_numpy_is_wrong(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            root = Path(td) / "unused"
            with (
                patch("numpy.__version__", "different"),
                self.assertRaisesRegex(ValueError, "pinned NumPy"),
            ):
                c.conduct(root, "timeout")
            self.assertFalse(root.exists())

    def test_full_distribution(self):
        reference = law.laws()[0]
        for xy, edges in enumerate(c.edges()):
            for j, (left, right) in enumerate(
                zip([0, *edges[:-1]], edges, strict=True), 1
            ):
                self.assertEqual(Q(right - left, 512 * c.D * 4), reference[xy + 4 * j])
            self.assertEqual(Q(512 * c.D - edges[-1], 512 * c.D * 4), reference[xy])

    def test_mask_ticket_boundaries_and_full_nonzero_support(self):
        import numpy as np

        bits = []
        tickets = []
        correct = []
        for setting in range(8):
            x, u, v = (setting >> j & 1 for j in range(3))
            xy = x + 2 * (u ^ v)
            for j, cut in enumerate(c.edges()[xy], 1):
                bits.extend((setting, setting))
                tickets.extend((cut - 1, cut))
                correct.extend((setting + 8 * j, setting + 8 * ((j + 1) % 8)))
        n = len(bits)

        class Edges:
            def integers(self, high, size, dtype):
                if high == 4096:
                    return np.array(
                        [*bits, *range(8, 16), *([4095] * (size - n - 8))], dtype=dtype
                    )
                if high != c.D or size != (n, 1):
                    raise AssertionError("unexpected generator request")
                return np.array(tickets, dtype=dtype).reshape(size)

        s = c.packet(Edges(), np.asarray(c.edges()))
        self.assertEqual(s, bytes([*correct, *range(8)]) + b"\x07" * (250000 - n - 8))

    def test_recovered_tiny_timeout_and_substitution(self):
        import io

        import numpy as np

        from qpv.core import verify
        from scripts.paired_audit import folded

        if np.__version__ != "2.3.5":
            self.skipTest("pinned NumPy")
        src = c.source(stat.CONTROL, 0, 3)
        plans = c.templates(stat.CONTROL, 0, 3)
        records = {}
        for k, plan in plans.items():
            out = io.BytesIO()
            cert = verify(plan, iter(folded(src)), out)
            self.assertEqual(cert["status"], "TIMEOUT")
            records[k] = {
                **cert,
                "trace_sha256": digest(out.getvalue()),
                "certificate_sha256": digest(wire(cert)),
            }
        row = {**c.header(0, "timeout"), "arms": records, "tape_sha256": tape_hash(src)}
        audit.recover(row, plans)
        records["coupled"]["trace_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "different evidence"):
            audit.recover(row, plans)
