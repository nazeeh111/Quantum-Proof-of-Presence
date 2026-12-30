"""Chronological transfer. Independent replay, drift edges and bad recordings."""

import copy
import io
import math
import random
import unittest
from fractions import Fraction as F
from unittest.mock import patch

import channel_check
import check
from qpv import core, lab
from scripts import channel, pilot_control, pilot_plan, pilot_reader


class Pilot(unittest.TestCase):
    def test_numerical_tails(self):
        for n, p in ((4606, F(1, 100)), (4363, F(51, 4000))):
            # Truncated positive series proves exp(c) > 1/p exactly.
            self.assertGreater(
                sum(F(n, 1000) ** i / math.factorial(i) for i in range(40)), 1 / p
            )
        self.assertEqual(pilot_plan.law.TICKS, channel_check.GATE)

    def test_blind_and_exact(self):
        actual, upper, shifted, deadline = pilot_control.control()
        self.assertLess(actual, upper)
        self.assertLess(upper, 0)
        self.assertLess(0, shifted)
        self.assertLess(deadline, 1087500)
        data = pilot_plan.Unusual(7187).read(pilot_plan.EXAMPLE)
        issued = pilot_plan.learn(io.BytesIO(data), len(data))
        p, raw = check.single(pilot_control.PLAN)
        self.assertEqual(core.wire(issued), raw)
        pilot_reader.verify(p, io.BytesIO(data))
        self.assertEqual(p["forecast"]["slots"], 1087500)
        self.assertEqual(p["policy"]["mask"], 13)
        self.assertEqual(p["policy"]["polarity"], -1)
        self.assertEqual(p["model"]["lag"], 3)
        spool = io.BytesIO()
        stopped = channel.issue(p, pilot_plan.Unusual(7188), spool)
        spool.seek(0)
        checked = channel_check.evidence(p, pilot_control.PIN, spool)
        self.assertEqual(stopped, checked)
        self.assertEqual(stopped["consumed"], 262500)
        self.assertEqual(stopped["active"], 65761)
        self.assertEqual(stopped["status"], "CROSSING")
        self.assertFalse(stopped["physical_verified"])
        self.assertEqual(
            stopped["raw_sha256"],
            "78289ab842d756588479482031c0613d22c117132b329dec78d8516fcda451ae",
        )

    def test_drift_breakpoint(self):
        p, _ = check.single(pilot_control.PLAN)
        tag = p["pilot"]
        z = pilot_reader.ceiling_cube(p["policy"]["table"])
        for v in (0, 500, 647, 648, 1000000):
            tag["drift_ppm"] = v
            f = pilot_plan.forecast(
                tag["length"],
                3,
                p["policy"]["table"],
                tag["lambda_ticks"],
                z,
                tag["validation"],
                v,
            )
            self.assertEqual(f["max_drift_ppm"], 647)
            self.assertEqual(bool(f["slots"]), v <= 647)
            p["forecast"] = f
            channel_check.verify(p)

    def test_corruption_with_fresh_pin(self):
        p, _ = check.single(pilot_control.PLAN)
        for group, name in (
            ("policy", "mask"),
            ("policy", "stake"),
            ("policy", "polarity"),
            ("model", "lag"),
            ("pilot", "lambda_ticks"),
            ("pilot", "length"),
            ("pilot", "drift_ppm"),
            ("forecast", "slots"),
            ("forecast", "max_drift_ppm"),
            ("forecast", "validation_ticks"),
        ):
            q = copy.deepcopy(p)
            # A drift change within a packet plateau can be arithmetically
            # valid with a *new* pin. First require the old pin to reject
            # all changes. Then cross the proven boundary without updating
            # the forecast, which must fail even under its own new pin.
            q[group][name] += 1
            self.assertRaises(ValueError, channel_check.verify, q, pilot_control.PIN)
            if name == "drift_ppm":
                q[group][name] = 648
            with self.subTest(section=group, key=name), self.assertRaises(ValueError):
                channel_check.verify(q, core.digest(core.wire(q)))
        for name in (
            "transfer",
            "scope",
            "calibration_error_ppm",
            "future_error_ppm",
            "risk_bits",
            "budget",
        ):
            q = copy.deepcopy(p)
            q[name] = None
            self.assertRaises(ValueError, channel_check.verify, q)

    def test_impossible_compact_histories(self):
        p, _ = check.single(pilot_control.PLAN)
        p["pilot"]["training"][-1] = [0] * 32
        with self.assertRaisesRegex(ValueError, "lag trigger"):
            channel_check.verify(p, core.digest(core.wire(p)))
        # A correlation of +1 at lag one and -1 at lag two cannot coexist.
        x = [0] * 32
        x[8] = 100
        rows = [x]
        for d in range(1, 9):
            r = [0] * 32
            r[16 if d == 2 else 8] = 100 - d
            rows.append(r)
        with self.assertRaisesRegex(ValueError, "lag correlation"):
            pilot_reader.consistency(rows, 100)
        rows[1][8] -= 1
        rows[1][0] += 1
        with self.assertRaisesRegex(ValueError, "lag orbit"):
            pilot_reader.consistency(rows, 100)
        pilot_reader.consistency([[100] + [0] * 31] + [[0] * 32 for _ in range(8)], 100)

    def test_frozen_before_suffix(self):
        n = 812
        train = pilot_plan.Unusual(110).read(n // 3)
        locks = []
        original = pilot_plan.fit
        for sym in (0, 16, 63):
            stream = io.BytesIO(train + bytes([sym]) * (n - len(train)))

            def before(*args, stream=stream):
                self.assertEqual(stream.tell(), n // 3)
                return original(*args)

            with patch.object(pilot_plan, "fit", side_effect=before) as fit:
                result = pilot_plan.learn(stream, n)
                self.assertEqual(fit.call_count, 1)
            locks.append(result["pilot"]["freeze"])
            pilot_reader.verify(result, io.BytesIO(stream.getvalue()))
            wrong = stream.getvalue()[:-1] + bytes([sym ^ 1])
            self.assertRaises(
                ValueError, pilot_reader.verify, result, io.BytesIO(wrong)
            )
        self.assertEqual(len(set(locks)), 1)

    def test_unfamiliar_cases_and_uninformative(self):
        rng = random.Random(95)
        for seq in [
            bytes(318),
            bytes([63]) * 300,
            bytes(range(64)) * 9,
            bytes([0, 63, 17]) * 100,
        ] + [
            bytes(rng.randrange(64) for _ in range(n)) for n in (301, 348, 511, 75007)
        ]:
            plan = pilot_plan.learn(io.BytesIO(seq), len(seq))
            pilot_reader.verify(plan, io.BytesIO(seq))
            self.assertEqual(plan["forecast"]["slots"], 0)
        self.assertRaises(ValueError, pilot_plan.learn, io.BytesIO(b""), 299)
        for data in (
            bytes(299),
            bytes(301),
            b"\x40" + bytes(299),
            bytes(299) + b"\xff",
        ):
            self.assertRaises(ValueError, pilot_plan.learn, io.BytesIO(data), 300)

    def test_timed_pilot(self):
        raw = b"".join(
            lab.TAG.pack(
                i,
                0,
                0,
                0,
                1,
                1,
                1,
                1291000,
                1429000,
                1750000,
                1860000,
                2341800,
                2209501,
            )
            for i in range(300)
        )
        p = pilot_plan.learn(io.BytesIO(raw), 300, timed=True)
        q = pilot_plan.learn(io.BytesIO(bytes([24]) * 300), 300)
        self.assertEqual(p["pilot"]["training"], q["pilot"]["training"])
        self.assertEqual(p["forecast"], q["forecast"])
        pilot_reader.verify(p, io.BytesIO(raw))
        for broken in (raw[:-1], raw + b"\x00", raw[38:] + raw[:38]):
            self.assertRaises(ValueError, pilot_reader.verify, p, io.BytesIO(broken))
            self.assertRaises(
                ValueError, pilot_plan.learn, io.BytesIO(broken), 300, timed=True
            )

    def test_all_chsh_orientations(self):
        # All eight signs and both representations are calibrated.
        for mask in range(16):
            if mask.bit_count() % 2:
                for directed in (True, False):
                    r, _ = pilot_plan.terms(directed, mask)
                    w = [core.SCALE + 15625 * t * 100 for t in r]
                    self.assertEqual(
                        pilot_plan.ports.table(w), pilot_reader.port_check.factors(w)
                    )
