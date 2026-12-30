"""Integer separation, query budgets, tie rules and masked-pilot receipt tests."""

import copy
import io
import unittest
from fractions import Fraction as F

import bits_check as b
import check
from qpv.core import digest, wire
from scripts import channel
from scripts import pilot_bits as app


class Individual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, raw = check.single(b.DEFAULT)
        cls.pin = digest(raw)

    def test_exact_threshold(self):
        self.assertEqual(
            self.pin, "2d8033146b515019e2cbccf52ea09e9b565f823b81c32bf6b2bf86845d2889f7"
        )
        self.assertEqual(wire(app.design()), wire(self.plan))
        b.verify(self.plan, self.pin)
        self.assertEqual(self.plan["necessary"], 1803)
        self.assertEqual(self.plan["query"], [1803, 101, 21])
        e, f, a, c = [F(x, 10**15) for x in self.plan["probability_ticks"]]
        (h, x), (l, y) = b.points(1802, 100)
        self.assertGreater(((F(3909, 4000) - a) / (1 - a) - h) / x, F(96732, 100000))
        self.assertLess((F(91, 4000) / (1 - c) - l) / y, F(96087, 100000))
        (h, x), (l, y) = b.points(1803, 101)
        self.assertGreater(h + F(21, 1024) * x - e - b.FEE, F(97725978, 10**8))
        self.assertGreater(1 - l - F(21, 1024) * y - f - b.FEE, F(97726734, 10**8))

    def test_changed_clocks(self):
        q = app.design(875000, 28750000, 990000)
        self.assertEqual((q["necessary"], q["query"][0]), (2443, 2443))
        bound = app.design(600000, 16700000)
        self.assertEqual(bound["necessary"], 1803)
        self.assertIsNone(bound["query"])
        self.assertRaises(ValueError, app.indices, bound, bytes(12500))
        for x in (0, 12500, 800001, 60012500):
            self.assertRaises(ValueError, app.design, x)
        for x in (0, 1000000, True):
            self.assertRaises(ValueError, app.design, target=x)
        # Trivial targets may be met by randomizing with no individual queries.
        little = app.design(800000, 30000000, 200000)
        self.assertEqual(little["necessary"], 0)
        self.assertEqual(little["query"][0], 0)
        self.assertEqual(app.indices(little, bytes(12500)), [])
        self.assertEqual(b.request(little, bytes(12500)), [])

    def test_necessity_and_power_are_independent(self):
        for field, value in (
            ("necessary", 1804),
            ("separating_count", 5),
            ("query", [1803, 101, 0]),
            ("query", [1803, 101, 25]),
            ("query", [1803, 101, True]),
            ("probability_ticks", [1] * 4),
            ("target_ppm", 990000),
        ):
            q = copy.deepcopy(self.plan)
            q[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                b.verify(q, digest(wire(q)))
        weak = copy.deepcopy(self.plan)
        weak["necessary"] = 0
        weak["separating_count"] = None
        b.verify(weak)
        self.assertRaises(ValueError, b.verify, weak, self.pin)

    def test_deadline_is_not_horizon(self):
        r = {"status": "CROSSING", "consumed": 800000}
        self.assertEqual(b.require_deadline(self.plan, r, "normal"), 800000)
        r["consumed"] += 12500
        self.assertRaises(ValueError, b.require_deadline, self.plan, r, "normal")
        self.assertEqual(b.require_deadline(self.plan, r, "faint"), 30000000)
        r["status"] = "TIMEOUT"
        self.assertRaises(ValueError, b.require_deadline, self.plan, r, "faint")

    def test_boundary_probability(self):
        # Changing both shares keeps parity zero and changes only the tie.
        for coin, key in ((20, "D"), (21, "F")):
            raw = bytearray([24]) * 12500
            for j in range(101):
                raw[j] = 16
            for j in range(10):
                raw[j] |= 6 * ((coin >> j) & 1)
            rx, answers = app.mask(self.plan, bytes(raw))
            self.assertEqual(app.select(self.plan, rx, answers), [key, 1803, 101, coin])
            self.assertEqual(
                b.selection(self.plan, rx, answers), [key, 1803, 101, coin]
            )
            self.assertEqual(len(answers), 226)
            self.assertEqual(b.request(self.plan, rx), list(range(1803)))
            # Omitting or changing a never-requested isolated outcome has
            # no effect on the available inputs or the resulting decision.
            for j in range(1803, 12500):
                raw[j] ^= 8
            self.assertEqual(app.mask(self.plan, bytes(raw)), (rx, answers))

    def test_shortage_and_padding(self):
        short = bytes([16]) * 1802 + bytes(12500 - 1802)
        self.assertEqual(b.selection(self.plan, short, bytes(226))[0], "F")
        self.assertRaises(ValueError, b.request, self.plan, b"\x08" + short[1:])
        self.assertRaises(ValueError, b.request, self.plan, short[:-1])
        for stub in (bytes(225), bytes(227), bytes(225) + b"\x04"):
            self.assertRaises(ValueError, b.selection, self.plan, short, stub)
            self.assertRaises(ValueError, app.select, self.plan, short, stub)

    def test_no_unrequested_inputs_reach_reader(self):
        s = channel.Simulator(channel.model(), 9613)
        raw = s.read(12500)
        rx, bits = app.mask(self.plan, raw)
        self.assertTrue(all(x & 8 == 0 for x in rx))
        self.assertEqual(b.request(self.plan, rx), app.indices(self.plan, rx))
        self.assertEqual(len(bits), 226)
        out = io.BytesIO()
        result = app.issue(self.plan, rx, bits, s, out)
        self.assertEqual(result["consumed"], 425000)
        self.assertEqual(s.position, 425000)
        self.assertEqual(result["selection"][0], "D")
        out.seek(0)
        self.assertEqual(b.evidence(self.plan, self.pin, rx, bits, out), result)
        self.assertFalse(result["physical_verified"])
        for x in (
            out.getvalue()[:-1],
            out.getvalue() + b"\x00",
            b"\xff" + out.getvalue()[1:],
        ):
            self.assertRaises(
                ValueError, b.evidence, self.plan, self.pin, rx, bits, io.BytesIO(x)
            )
