"""Synthetic clock fixtures. Never enter the reserved operator tree."""

import itertools
import tempfile
import unittest
from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

from qpv.core import wire
from scripts import triples as t

REFS = t.old.record()["decisions"]


def example(index):
    names = t.order(index)
    arms = {}
    for j, name in enumerate(names):

        def packets(offset, size):
            out = []
            start = offset * t.NS + 80
            for k in range(1, size + 1):
                due = (offset + k) * t.NS
                out.append([start, due, due + 1, due + 2])
                start = due + 4
            return out

        finish = (20 + REFS[name]["packets"]) * t.NS
        arms[name] = {
            "spawn": 1 + j,
            "arrival": 10 + j,
            "release": 20 + j,
            "build": [30, 200],
            "calibration": packets(0, 20),
            "calibrated": 20 * t.NS + 6,
            "fitted": 20 * t.NS + 8,
            "registered": 20 * t.NS + 10,
            "test": packets(20, REFS[name]["packets"]),
            "published": finish + 10,
            "receipt_ns": finish + 1000,
            "utc_elapsed_ns": finish + 900,
            "identity": t.old.identity(REFS[name]),
        }
    base = (index + 1) * 1000 * t.NS
    return {
        "mode": "cold",
        "order": names,
        "index": index,
        "enrolled": base,
        "settled": base + 500 * t.NS,
        "interrupted": False,
        "arms": arms,
    }


class Triples(unittest.TestCase):
    def test_design(self):
        self.assertEqual(t.RANK, 387)
        self.assertEqual(
            Counter(tuple(t.order(i)) for i in range(396)),
            {j: 66 for j in itertools.permutations(t.ARMS)},
        )
        with localcontext() as ctx:
            ctx.prec = 50
            x = Decimal("9.009")
            y = (4 + 3 * x + x * x + x * x * x / 6) * (-x).exp() * 10**12
            self.assertLess(y, t.risk())
            self.assertLess(t.risk() - 1, y)
        self.assertEqual(t.risk(), 28625756934)
        self.assertRaises(ValueError, t.order, 396)

    def test_all_arms_must_qualify(self):
        r = example(0)
        t.check(r, 0, 1, REFS)
        self.assertTrue(t.success(r))
        for name in t.ARMS:
            for clock in ("receipt_ns", "utc_elapsed_ns"):
                x = example(0)
                x["arms"][name][clock] = (300 if name == t.REF else 160) * t.NS
                self.assertFalse(t.success(x))
            x = example(0)
            x["arms"][name]["identity"]["status"] = "TIMEOUT"
            self.assertFalse(t.success(x))
            self.assertRaises(ValueError, t.check, x, 0, 1, REFS)
        x = example(0)
        x["arms"][t.REF]["utc_elapsed_ns"] = 167980000000
        self.assertFalse(t.success(x))

    def test_premature_read_tamper_partial_and_inversion(self):
        for name in t.ARMS:
            r = example(0)
            r["arms"][name]["test"][0][1] -= 1
            self.assertRaises(ValueError, t.check, r, 0, 1, REFS)
            r = example(0)
            r["arms"][name]["identity"]["plan_sha256"] = "1" * 64
            self.assertRaises(ValueError, t.check, r, 0, 1, REFS)
            r = example(0)
            del r["arms"][name]
            self.assertRaises(ValueError, t.check, r, 0, 1, REFS)
            r["interrupted"] = True
            t.check(r, 0, 1, REFS)
            self.assertFalse(t.success(r))
            self.assertEqual(t.old.interval(r, name), (0, None))
        r = example(0)
        r["order"].reverse()
        self.assertRaises(ValueError, t.check, r, 0, 1, REFS)
        self.assertRaises(ValueError, t.check, example(0), 0, 10**14, REFS)

    def test_one_fixed_look(self):
        rows = [example(i) for i in range(t.N)]
        self.assertRaises(ValueError, t.report, rows[:-1])
        self.assertRaises(ValueError, t.report, [*rows, example(0)])
        for i in (4, 7, 19):
            rows[i].update(interrupted=True, arms={})
        result = t.report(rows)
        self.assertTrue(result["qualified"])
        self.assertEqual(result["misses"], [4, 7, 19])
        self.assertEqual(sum(result["hits_by_order"]), 393)
        for name in t.ARMS:
            self.assertEqual(
                result["arms"][name]["target_ns"], list(t.old.interval(rows[0], name))
            )
            self.assertEqual(result["arms"][name]["empirical_cdf"][0], (0, 0, 3, t.N))
        rows[20].update(interrupted=True, arms={})
        self.assertFalse(t.report(rows)["qualified"])

    def test_exclusive_retirement_and_unreadable_input(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            folder = Path(td)
            d = folder / "000"
            d.mkdir()
            row = example(0)
            head = {k: row[k] for k in ("mode", "index", "enrolled", "order")}
            (d / "enrolled.json").write_bytes(wire(head))
            data = t.old.record()
            self.assertRaises(ValueError, t.load, folder, data, False, False)
            diag = d / "problem.log"
            diag.write_text("unresolved")
            self.assertRaises(ValueError, t.load, folder, data, False, True)
            diag.write_text("")
            work = d / t.ADAPT
            work.mkdir()
            (work / "plan").write_bytes(wire({"test": "incomplete"}))
            self.assertRaises(ValueError, t.load, folder, data, False, True)
            self.assertFalse((d / "settled.json").exists())
            (work / "plan").unlink()
            rows = t.load(folder, data, False, True)
            self.assertTrue(rows[0]["interrupted"])
            self.assertEqual(rows, t.load(folder, data, False, False))
            self.assertFalse(t.success(rows[0]))

    def test_partial_never_trusts_a_detached_spool(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as base:
            path = Path(base)
            donor, raw = path / "prior", path / "capture"
            good = b"a" * 250000
            bad = b"z" * 250000
            frames = [(None, t.digest(good))] * 2
            donor.write_bytes(bad * 2)
            raw.write_bytes(bad)
            self.assertRaisesRegex(
                ValueError,
                "frame",
                t.verify_partial_packets,
                raw,
                donor,
                500000,
                frames,
            )
            raw.write_bytes(good + bad[:7])
            self.assertRaisesRegex(
                ValueError,
                "fragment",
                t.verify_partial_packets,
                raw,
                donor,
                500000,
                frames,
            )
            donor.write_bytes(good * 2)
            self.assertRaisesRegex(
                ValueError,
                "fragment",
                t.verify_partial_packets,
                raw,
                donor,
                500000,
                frames,
            )
            raw.write_bytes(good + good[:7])
            t.verify_partial_packets(raw, donor, 500000, frames)
