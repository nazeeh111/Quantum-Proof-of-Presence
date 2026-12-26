"""Ordered scores, exact decision controls and independent raw replay."""

import io
import itertools
import math
import tempfile
import unittest
from copy import deepcopy
from fractions import Fraction as Q
from pathlib import Path

import port_check as independent
from qpv import core, lab
from qpv.core import digest, wire
from scripts import ordered_power as power
from scripts import port_demo as demo
from scripts import port_geometry as geo
from scripts import ports


def table(s, t):
    values = [0] * 32
    for x, y in geo.XY:
        for a, d, e in geo.XYZ:
            j = geo.cell(x, y, a, d, e)
            # Both CHSH directions and all five types of affine identity.
            values[j] = (
                160
                + 5 * s[x + 2 * y] * (-1) ** (a + d)
                + 3 * t[x + 2 * y] * (-1) ** (a + e)
                + (-1) ** (a + y)
                + (-1) ** (d + x)
                + (-1) ** (e + x)
                + (-1) ** (d + e + x)
                + x
                - y
            )
    return values


def issued(plan, raw):
    out = io.BytesIO()
    trace = io.BytesIO()
    value = ports.consume(plan, io.BytesIO(raw), out, trace)
    return [wire(plan), trace.getvalue(), wire(value), out.getvalue()]


def replay(parts, pin=None):
    with tempfile.TemporaryDirectory() as home:
        files = [Path(home) / s for s in ("plan", "choices", "certificate", "raw")]
        for file, data in zip(files, parts, strict=True):
            file.write_bytes(data)
        return independent.verify(*files, pin if pin is not None else digest(parts[0]))


class Projection(unittest.TestCase):
    def test_witnesses_and_contrasts(self):
        seen = 0
        for s, t in itertools.product(geo.DIRECTIONS, repeat=2):
            u = table(s, t)
            if geo.compatible(s, t):
                seen += 1
                self.assertEqual(ports.table(u), independent.factors(u))
                self.assertEqual(ports.table(u)[1], core.ceiling(core.UNIT * 8, 164))
                p = geo.local(s, t)
                self.assertEqual(min(p), Q(1, 16))
                self.assertEqual(len(geo.extend(p)), 8)
                self.assertEqual(geo.mixture(p)[0], 0)
            else:
                for f in (ports.table, independent.factors):
                    with self.assertRaises(ValueError):
                        f(u)
        self.assertEqual(seen, 32)

    def test_single_cell_corruption(self):
        ok = ports.win(1_550_000_000)
        for j in range(32):
            row = ok.copy()
            row[j] += 1
            for f in (ports.table, independent.factors):
                with self.assertRaises(ValueError):
                    f(row)
        for u in ([True] * 32, [0] * 32, [1] * 31, [10**13 + 1] * 32):
            with self.assertRaises(ValueError):
                independent.factors(u)

    def test_two_pr_marginals_and_one_erasure(self):
        # Comparison geometry only. Both terminal bits carry the same
        # ideal nonsignaling correlation. This is not a quantum state.
        both = [Q()] * 32
        one = both.copy()
        for x, y in geo.XY:
            for a in geo.I:
                b = a ^ (x * y)
                both[geo.cell(x, y, a, b, b)] = Q(1, 2)
                one[geo.cell(x, y, a, b, 0)] = Q(1, 2)
        for p in (both, one):
            z = geo.summary(p)
            self.assertEqual(z["ordered_comparison"], "1/2")
            with self.assertRaisesRegex(ValueError, "nonlocal"):
                geo.extend(p)
        self.assertEqual(geo.summary(one)["symmetric_comparison"], "0")
        self.assertEqual(geo.summary(both)["symmetric_comparison"], "1/2")
        wrong = both.copy()
        wrong[geo.cell(0, 0, 0, 0, 0)] -= Q(1, 4)
        wrong[geo.cell(0, 0, 1, 0, 0)] += Q(1, 4)
        with self.assertRaisesRegex(ValueError, "marginal"):
            geo.mixture(wrong)

    def test_static_law(self):
        p = geo.erase(Q(99, 100), Q(41, 100), Q(12, 13), Q(5, 13))
        r, peaks, plus, minus = geo.mixture(p)
        self.assertEqual(r, Q(93, 2600))
        self.assertEqual(peaks[0] / 8 + Q(1, 2), Q(3993, 5200))
        for x, y in geo.XY:
            ctx = 4 * x + 3 * y
            for j in range(8):
                self.assertEqual(
                    (1 + r) * plus[ctx][j] - r * minus[ctx][j], p[x + 2 * y + 4 * j]
                )


class Sequence(unittest.TestCase):
    def test_decision_and_mutations(self):
        plan = demo.setup(demo.MODEL)
        plan.update(block=8, expected_slots=11)
        data = b"".join(itertools.islice(demo.tagged(demo.MODEL, plan), 11))
        parts = issued(plan, data)
        self.assertEqual(replay(parts)["status"], "TIMEOUT")
        self.assertEqual(parts[1], b"\0\0")
        for i in range(4):
            for change in (
                lambda b: b[:-1],
                lambda b: b + b"\0",
                lambda b: bytes([b[0] ^ 1]) + b[1:],
            ):
                bad = parts[:]
                bad[i] = change(bad[i])
                with self.assertRaises((ValueError, UnicodeError)):
                    replay(bad, digest(parts[0]))
        tampered = core.parse(parts[2])
        tampered["max_total_standard_robustness"] = 0
        with self.assertRaisesRegex(ValueError, "certificate"):
            replay([parts[0], parts[1], wire(tampered), parts[3]])
        with self.assertRaisesRegex(ValueError, "short"):
            issued(plan, data[:-1])
        bad = bytearray(data)
        bad[lab.TAG.size] = 0
        with self.assertRaisesRegex(ValueError, "gap"):
            issued(plan, bad)

    def test_predictable_switch_at_boundary(self):
        p = demo.setup(demo.BOUNDARY)
        p.update(
            block=4,
            expected_slots=12,
            evidence="packed-replay",
            schedule="adaptive",
            candidates=[ports.win(1_550_000_000), ports.win(800_000_000, True)],
        )
        denial = bytes([16]) * 4
        data = denial + bytes([0]) * 8
        parts = issued(p, data)
        v = replay(parts)
        self.assertEqual(parts[1][:2], b"\0\1")
        self.assertEqual(v["max_slope_ticks"], 155_000_000_000_000)
        self.assertEqual(v["debit_upper_ticks"], v["max_slope_ticks"] * 480)
        parts[1] = b"\1" + parts[1][1:]
        with self.assertRaisesRegex(ValueError, "selection"):
            replay(parts)

    def test_scope_and_schedule(self):
        p = demo.setup(demo.BOUNDARY)
        p.update(evidence="packed-replay", block=100, expected_slots=2000)
        data = bytes(2000)
        hit = issued(p, data)
        self.assertLess(replay(hit)["consumed"], 2000)
        self.assertEqual(replay(hit)["status"], "CROSSING")
        p["schedule"] = "endpoint"
        self.assertEqual(replay(issued(p, data))["consumed"], 2000)
        for key, value in [
            ("attempt", 2),
            ("evidence", "binned-replay"),
            ("assumptions", []),
            ("slots", 3),
            ("block", 0),
            ("extension", "range"),
        ]:
            q = deepcopy(p)
            q[key] = value
            for f in (ports.validate, independent.policy):
                with self.assertRaises(ValueError):
                    f(q)

    def test_exhaustive_small_recursion(self):
        for bounds in [
            [2, 2, 3, 3, 4],
            [2, 3, 4, 5, 5],
            [2, 3, 3, 3, 3],
            [1, 1, 3, 3, 4],
        ]:
            count = 0
            for wins in itertools.product((0, 1), repeat=len(bounds)):
                if any(
                    a >= b
                    for a, b in zip(itertools.accumulate(wins), bounds, strict=True)
                ):
                    count += 3 ** sum(wins)
            exact = Q(count, 4 ** len(bounds))
            for up in (True, False):
                val = power.reach(bounds, 3, up, 4 ** len(bounds), 2)[-1]
                self.assertEqual(Q(val, 4 ** len(bounds)), exact)

    def test_exact_tail_and_gate(self):
        for j in range(7):
            a, b = power.binomial_tail(7, j, 3, 5)
            masses = [math.comb(7, t) * 3**t * 2 ** (7 - t) for t in range(8)]
            self.assertEqual((a, b), (masses[j], sum(masses[j + 1 :])))
        self.assertEqual(power.fixed(5459, power.logs()), 4608)
        self.assertEqual(power.fixed(5458, power.logs()), 4608)
