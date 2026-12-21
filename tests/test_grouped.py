"""Independent finite enumeration and fail-closed controls for grouped shots."""

import io
import itertools
import math
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scripts import grouped as g
from scripts import grouped_bounds as b


class Integrity(unittest.TestCase):
    def test_reader_and_order(self):
        bits = b"0 0\n1 0\n0 1\n1 1\n" * (g.ROWS // 4)
        code = g.decode(bits)
        self.assertEqual(code, bytes((0, 2, 1, 3)) * (g.ROWS // 4))
        for invalid in (
            bits[1:],
            bits + b"\n",
            b"2" + bits[1:],
            bits.replace(b" ", b","),
        ):
            with self.assertRaises(ValueError):
                g.decode(invalid)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as where:
            d = Path(where)
            f = d / g.FILES[0][0]
            f.write_bytes(bits)
            with self.assertRaises(ValueError):
                g.read_blob(d, 0, True)
            self.assertEqual(f.read_bytes(), bits)
        inputs = ([str(i) for i in range(4)], [code] * 4)
        arrays = [g.batch(inputs, i)[0] for i in range(4)]
        self.assertEqual(b"".join(arrays), code[g.WARMUP :])
        with self.assertRaises(ValueError):
            g.batch(inputs, 4)

    def test_xor_and_both_replies(self):
        for x, u, v, a, r in itertools.product(range(2), repeat=5):
            q = [b""] * 4
            idx = x + 2 * (u ^ v)
            q[idx] = bytes([2 * a + r])
            used = [0] * 4
            packed = g.packet(q, used, bytes([x + 2 * u + 4 * v]))
            self.assertEqual(packed, bytes([x + 2 * u + 4 * v + 8 * a + 48 * r]))
            self.assertEqual(used[idx], 1)
            self.assertEqual(sum(used), 1)
            self.assertEqual(g.histogram(packed)[idx + 4 * a + 24 * r], 1)

    def test_gate_arithmetic(self):
        self.assertEqual(set(g.gates()), {g.RANGE, g.FIXED})
        self.assertEqual(
            [b.needed(g.HORIZON, x) for x in g.GATES.values()], [46917, 47028]
        )
        for gate in g.GATES.values():
            for t in b.DATES:
                k = b.needed(t, gate)
                self.assertTrue(b.score(t, k - 1) < gate <= b.score(t, k))

    def test_no_lookahead_and_no_padding_on_exhaustion(self):
        cursors = [0] * 4
        packet = g.packet([b"\x01"] * 4, cursors, bytes([0, 2, 0, 7]))
        self.assertEqual(cursors, [1, 0, 1, 0])
        self.assertEqual(packet, bytes([48, 50]))
        supplied = []
        p = g.plan(g.parse(g.BASE.read_bytes()), g.RANGE, "0" * 64, 0, "control", 1)
        # Rows 0,1,2 use equal zeros. Queue 3 uses opposite bits. All win.
        arr = [bytes(5000)] * 3 + [bytes([1]) * 5000]
        f = io.BytesIO()
        c = g.verify(p, g.stream(arr, "control", 1, f, supplied.append), io.BytesIO())
        self.assertEqual(supplied, [1, 2, 3, 4])
        self.assertEqual(
            (c["consumed"], len(f.getvalue()), c["status"]), (2000, 2000, "CROSSING")
        )
        f = io.BytesIO()
        c = g.verify(p, g.stream([z[:10] for z in arr], "control", 1, f), io.BytesIO())
        self.assertEqual(c["reason"], "premature-eof")
        self.assertLessEqual(c["consumed"], 40)


class Analysis(unittest.TestCase):
    @staticmethod
    def curves(n):
        return [
            list(
                itertools.accumulate(
                    (int((3 * i + r * r + r * i) % 7 < 4) for i in range(n)), initial=0
                )
            )
            for r in range(4)
        ]

    def test_extrema_on_every_feasible_small_tuple(self):
        for n in range(1, 15):
            f = self.curves(n)
            (lo, hi), slopes = b.supports(f, n)
            values = []
            for a, c, d in itertools.product(range(n + 1), repeat=3):
                e = n - a - c - d
                if e >= 0:
                    values.append(f[0][a] + f[1][c] + f[2][d] + f[3][e])
            self.assertLessEqual(lo, min(values))
            self.assertGreaterEqual(hi, max(values))
            for price, k, op in zip(slopes, [lo, hi], [min, max], strict=True):
                value = n * price + sum(
                    op(1000 * w - i * price for i, w in enumerate(r)) for r in f
                )
                self.assertLess(abs(value - 1000 * k), 1000)

    def test_tail_charge(self):
        self.assertEqual(sum(b.outside(t) for t in b.DATES), 196_368)
        for t in b.DATES:
            a, z = b.interval(t)
            self.assertTrue(0 <= a < z <= 15600 < g.LENGTH)
            self.assertGreater((4 * z + 4 - t) ** 2, 96 * t)
            self.assertGreater((4 * a - 4 - t) ** 2, 96 * t)
            self.assertLessEqual((4 * a - t) ** 2, 96 * t)
            self.assertLessEqual((4 * z - t) ** 2, 96 * t)

    def test_binomial_directed(self):
        for n in [1, 2, 5, 12, 18, 90, 111, 503, 801, 1500, 20001, 60000]:
            l = max(0, n // 2 - 12)
            h = min(n, n // 2 + 19)
            k = math.comb(n, l)
            for i, x in enumerate(b.weights(n, l, h), l):
                self.assertLessEqual(x * 2**n, k * b.D)
                self.assertGreater((x + n + 1) * 2**n, k * b.D)
                k = k * (n - i) // (i + 1)

    def test_enumerated_every_path_and_terminal_atom(self):
        for n, allowed in [(5, (0, 5)), (6, (0, 2)), (7, (1, 4)), (8, (1, 3))]:
            f = self.curves(n)
            count = Counter()
            for steps in itertools.product(range(4), repeat=n):
                sizes = [steps.count(i) for i in range(4)]
                if min(sizes) >= allowed[0] and max(sizes) <= allowed[1]:
                    count[sum(v[i] for i, v in zip(sizes, f, strict=True))] += 1
            for k, (lo, hi) in enumerate(b.terminal(f, n, range(n + 2), allowed)):
                num = sum(v for w, v in count.items() if w >= k)
                self.assertLessEqual(lo * 4**n, num * b.Q)
                self.assertLessEqual(num * b.Q, hi * 4**n)
                self.assertLessEqual(hi - lo, 2)

    def test_enumerated_segment(self):
        f = self.curves(8)
        limits = {
            (i, j): b.segment_high(f, i, j) for i in range(9) for j in range(i, 9)
        }
        for steps in itertools.product(range(4), repeat=6):
            values = [sum(f[k][steps[:t].count(k)] for k in range(4)) for t in range(7)]
            for t in range(7):
                self.assertLessEqual(
                    b.score(6 - t, values[-1] - values[t]), limits[t, 6]
                )

    def test_known_all_win_and_no_win_queues(self):
        # Both outcomes of the lag calculation are possible on valid queues.
        for v in (True, False):
            f = [[0] * (g.LENGTH + 1)] * 4 if not v else [list(range(g.LENGTH + 1))] * 4
            rows = [
                {
                    "t": t,
                    "prices": [0, 0],
                    "wins": [int(v) * t] * 2,
                    "mass": [
                        [b.Q - b.outside(t), b.Q]
                        if v and b.score(t, t) >= gate
                        else [0, 0]
                        for gate in g.GATES.values()
                    ],
                }
                for t in b.DATES
            ]
            d = b.delay(f, rows)
            observed = b.analyse(rows, d)
            self.assertEqual(
                observed["quantile_difference_slots"], [500, 500] if v else None
            )
            self.assertEqual(d["paired_lead_slots"], [500, 500] if v else None)
