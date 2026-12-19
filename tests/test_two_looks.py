"""Two-look witnesses, execution and independent checking on both calendars."""

import copy
import itertools
import json
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

import check
from qpv import core
from scripts import first_passage as f
from scripts import two_looks as t

ROOT = Path(__file__).resolve().parents[1]
PAIRS = json.loads((ROOT / "results/two_looks.json").read_bytes())["pairs"]


class Calendars(unittest.TestCase):
    def test_fixed_score(self):
        template = json.loads((ROOT / "math/deadline-1s.plan").read_bytes())
        p, ticks, gate = f.model()
        for w, duration in zip(PAIRS, (800, 2415), strict=True):
            plan = json.loads((ROOT / f"math/looks-{duration}ms.plan").read_bytes())
            self.assertEqual(
                plan,
                dict(template, job=f"finite-law-{duration}ms", block=duration * 250),
            )
            stream = core.Stream(plan)
            table, slope = check.factors(plan["candidates"][0], plan["extension"])
            self.assertEqual(stream.menu, [(table, slope)])
            self.assertEqual(stream.cut + 480 * slope, int(gate * f.TICK))
            self.assertEqual(plan["block"], w["gap"])
            self.assertEqual(w["second"], w["gap"] * w["uniform_looks"])
            self.assertEqual(w["first"], w["second"] - w["gap"])
            self.assertGreater(w["success_lower_1e9"], 977250000)
            self.assertLessEqual(w["second"], 36225000)
            tri = Q(w["triangle_lower_1e12"], 10**12)
            actual = t.pair(p, ticks, gate, w["first"], w["gap"], tri)
            self.assertEqual(dict(actual, uniform_looks=w["uniform_looks"]), w)
            with self.assertRaisesRegex(ValueError, "drawdown interval"):
                t.pair(p, ticks, gate, w["first"], w["gap"], Q(0))

    def test_positive_part_variance(self):
        for xs in itertools.product((-2, 0, 1, 3), repeat=4):

            def mean(v):
                return Q(sum(v), len(v))

            r = mean(xs)
            v = mean([x * x for x in xs]) - r * r
            pos = [max(0, x) for x in xs]
            neg = [max(0, -x) for x in xs]
            d = mean(neg)
            upper = v - 2 * d * (r + d)
            var = mean([x * x for x in pos]) - mean(pos) ** 2
            self.assertEqual(upper - var, mean([x * x for x in neg]) - d**2)
            self.assertGreaterEqual(upper, var)

    def test_registered_witnesses_and_timeout(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
            base = Path(name)
            trace = base / "trace"
            cert = base / "certificate"
            for ms, w in zip((800, 2415), PAIRS, strict=True):
                source = ROOT / f"math/looks-{ms}ms.plan"
                plan = json.loads(source.read_bytes())
                pin = core.digest(source.read_bytes())
                log = core.Stream(plan).menu[0][0]
                small = min((i for i in range(32) if log[i] < 0), key=lambda i: -log[i])
                high = log.index(max(log))
                for target in (w["first"], w["second"], None):

                    def frames(target=target, plan=plan, small=small, high=high):
                        for lo in range(0, 60_000_000, plan["block"]):
                            n = min(plan["block"], 60_000_000 - lo)
                            counts = [0] * 32
                            counts[high if lo + n == target else small] = n
                            if target is not None and lo + n > target:
                                self.fail("read after crossing")
                            yield counts, None

                    with trace.open("wb") as sink:
                        receipt = core.verify(plan, frames(), sink)
                    cert.write_bytes(core.wire(receipt))
                    self.assertEqual(check.check(source, trace, cert, pin=pin), receipt)
                    self.assertEqual(receipt["consumed"], target or 60_000_000)
                    self.assertEqual(
                        receipt["status"], "CROSSING" if target else "TIMEOUT"
                    )
                    changed = copy.deepcopy(receipt)
                    changed["plan"]["block"] = 250000
                    cert.write_bytes(core.wire(changed))
                    with self.assertRaises(ValueError):
                        check.check(source, trace, cert, pin=pin)


if __name__ == "__main__":
    unittest.main()
