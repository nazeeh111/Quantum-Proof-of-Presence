"""Independent checks of the look-grid comparison and tie handling."""

import itertools
import json
import tempfile
import unittest
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as Q
from pathlib import Path

import check
from qpv import core
from scripts import first_passage as fp

ROOT = Path(__file__).resolve().parents[1]


def decimal_char(p, scores, odd, count):
    """Direct unsplit Taylor in Decimal, then successive binary products."""
    x = y = D(0)
    for a, s in zip(p, scores, strict=True):
        v = D(s * odd) / (4 * fp.TICK)
        u, t = D(1), D(0)
        for i in range(220, 0, -1):
            u, t = 1 - v * t / i, v * u / i
        x += a.numerator * u / a.denominator
        y += a.numerator * t / a.denominator
    re, im = D(1), D(0)
    while count:
        if count & 1:
            re, im = re * x - im * y, re * y + im * x
        x, y = x * x - y * y, 2 * x * y
        count //= 2
    return re, im


def walk(increments):
    return (0, *itertools.accumulate(increments))


class Passage(unittest.TestCase):
    def test_cyclic_with_atoms_and_repeated_minima(self):
        for n in range(1, 7):
            drops = weight = 0
            for xs in itertools.product((-1, 0, 2), repeat=n):
                w = max(0, -sum(xs))
                ds = [max(0, -max(walk(xs[i:] + xs[:i])[1:])) for i in range(n)]
                self.assertEqual(sum(ds), w)
                self.assertLessEqual(sum(v**2 for v in ds), w**2)
                drops += max(walk(xs)) - sum(xs)
                weight += sum(
                    (Q(max(0, -v), i) for i, v in enumerate(walk(xs)[1:], 1)), Q()
                )
            self.assertEqual(drops, weight)

    def test_last_hit_ties(self):
        observed = set()
        for xs in itertools.product((-1, 0, 1), repeat=6):
            sums = walk(xs)
            hits = [i for i, v in enumerate(sums) if v >= 1]
            for i in range(1, len(xs)):
                suffix = walk(xs[i:])[1:]
                gap = max(0, -max(suffix))
                last = bool(hits and hits[-1] == i)
                self.assertEqual(last, 1 <= sums[i] < 1 + gap)
                if sums[i] == 1:
                    observed.add((last, gap == 0))
        self.assertEqual(observed, {(False, True), (True, False)})

    def test_product_error(self):
        p, scores, _ = fp.model()
        with localcontext() as ctx:
            ctx.prec = 90
            for r in (1, 7, 101, 599):
                a = fp.characteristic(p, scores, r)
                for n in (5000, 500000, 6000000):
                    x, y = decimal_char(p, scores, r, n)
                    l, h = fp.power(a, n)
                    err = abs(D(l) - x * fp.U) + abs(D(h) - y * fp.U)
                    self.assertLess(err, fp.PAD)
        with self.assertRaises(ValueError):
            fp.phase(max(map(abs, scores)), 1999)

    def test_envelopes(self):
        record = json.loads((ROOT / "results/first_passage.json").read_bytes())
        self.assertGreater(record["fine"]["success_lower_1e9"], 977250000)
        self.assertLess(record["coarse"]["success_upper_1e9"], 977250000)
        self.assertLess(record["endpoint"]["success_upper_1e9"], 977250000)
        self.assertGreater(record["terminal_145_lower_1e9"], 977250000)
        self.assertEqual(len(record["coarse"]["terms"]), 24)
        self.assertEqual(record["coarse"]["slots"], 144 * 250000)
        self.assertEqual(record["fine"]["slots"], 7220 * 5000)
        # The large estimates must not be improved by an arbitrary zero
        # drawdown or by a missing upper moment.
        p, ticks, gate = fp.model()
        rates = {
            Q(k): Q(v, 10**12) for k, v in record["one_second_mgf_upper_1e12"].items()
        }
        with self.assertRaisesRegex(ValueError, "Taylor center"):
            fp.fine_grid(p, ticks, gate, [Q(0)] * 100, rates)
        with self.assertRaisesRegex(ValueError, "insufficient early-stopping"):
            lower = [Q(t, 10**12) - Q(1, 50) for t in record["fine_lower"]]
            fp.fine_grid(p, ticks, gate, lower, rates)
        with self.assertRaisesRegex(ValueError, "moment coverage"):
            fp.coarse_grid(p, ticks, gate, [Q(1)] * 7, rates)

    def test_bridge_and_common_cover(self):
        record = json.loads((ROOT / "results/first_passage.json").read_bytes())
        end = record["endpoint"]
        early = json.loads((ROOT / "results/limits.json").read_bytes())[
            "general_nonsignaling"
        ]
        self.assertEqual(end["from_slots"], early["n"])
        self.assertEqual(end["from_slots"], 34250000)
        self.assertEqual(end["through_slots"], 36225000)
        self.assertLessEqual(
            1000 * early["success_upper_1e6"], end["success_upper_1e9"]
        )
        p, ticks, _ = fp.model()
        self.assertEqual(
            [r[-1] for r in fp.common_cover(p, ticks)], [10975, 11120, 14727]
        )
        with self.assertRaisesRegex(ValueError, "frequency interval"):
            fp.common_cover(p, [0] * len(ticks))

    def test_a_hit_visible_only_on_the_fine_grid(self):
        # A deterministic continuation in the supported alphabet. This
        # exercises the stopping procedure, not the probability estimate.
        plans = [ROOT / f"math/deadline-{name}.plan" for name in ("20ms", "1s")]
        menus = [json.loads(src.read_bytes()) for src in plans]
        logs, slope = check.factors(menus[0]["candidates"][0], "range")
        self.assertEqual(slope, 53037797200000)
        baseline = [1250] * 4 + [0] * 28
        peak = [0] * 32
        peak[logs.index(max(logs))] = 5000
        dip = [0] * 32
        dip[logs.index(min(logs))] = 5000

        def blocks(n):
            for i in range(0, 12000, n):
                seq = [
                    peak if j == 7219 else (dip if j == 7220 else baseline)
                    for j in range(i, i + n)
                ]
                yield [sum(v) for v in zip(*seq, strict=True)], None

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            trace = Path(folder) / "trace"
            receipt = Path(folder) / "result"
            for source, plan, n, crossing in zip(
                plans, menus, (1, 50), (True, False), strict=True
            ):
                with trace.open("wb") as sink:
                    cert = core.verify(plan, blocks(n), sink)
                receipt.write_bytes(core.wire(cert))
                pin = core.digest(source.read_bytes())
                self.assertEqual(check.check(source, trace, receipt, pin=pin), cert)
                self.assertEqual(cert["status"], "CROSSING" if crossing else "TIMEOUT")
                self.assertEqual(cert["consumed"], 36100000 if crossing else 60000000)
                self.assertEqual(cert["debit_upper_ticks"], slope * 480)
                self.assertEqual(cert["risk_denominator"], 2**64)


if __name__ == "__main__":
    unittest.main()
