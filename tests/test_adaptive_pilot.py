"""Adaptive pilot costs, independent probability flow and exact prefix semantics."""

import copy
import io
import itertools
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

import check
import query_check as reader
from qpv.core import digest, wire
from scripts import adaptive_pilot as app
from scripts import channel
from scripts import query_policy as policy

PIN = "698b8bbd4d12924905998b23454f60cf62d5b9f131feef46581a1af6690d200f"


def all_clicks(coin):
    rec = bytearray([16] * 12500)
    for i in range(48):
        if coin >> i & 1:
            rec[i] |= 6
    return bytes(rec)


def observed(plan, receivers, bits):
    active = app.batches(plan, receivers)
    n = 0
    answer = None
    while True:
        try:
            ids = active.send(answer)
        except StopIteration as done:
            assert len(done.value[1]) == n
            packed = app.pack(bits[:n])
            assert done.value == reader.selection(plan, receivers, packed)
            assert done.value == app.resume(plan, receivers, packed)
            return done.value[0]
        answer = bits[n : n + len(ids)]
        n += len(ids)


class AdaptivePilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, raw = check.single(reader.DEFAULT)
        assert digest(raw) == PIN
        cls.summary = reader.verify(cls.plan, PIN)[1]

    def test_two_distinct_lower_bounds(self):
        s = self.summary
        self.assertEqual(reader.decimal(s["general"], 9), "1319.261961391")
        self.assertEqual(reader.decimal(s["lower"], 12), "1341.824653368359")
        self.assertEqual(reader.decimal(s["upper"], 12, up=True), "1341.824653368368")
        self.assertTrue(0 < s["upper"] - s["lower"] < F(748, 10**14))
        self.assertEqual(
            [int(v * 10**21) for v in s["errors"]],
            [22743844232285997882, 22749996214797998135],
        )
        self.assertEqual(s["cut"], 1706)
        self.assertEqual(reader.decimal(s["switch"], 9), "786.700107678")
        for choice in ((0, 1, 0), (-1, 0, 0)):
            with self.subTest(dual=choice), self.assertRaises(ValueError):
                reader.dual_bound(choice, [0, 0])
        with self.assertRaises(ValueError):
            reader.dual_bound((1, 1000, 1), [0, 0])

    def test_rebuild_independent_counts(self):
        self.assertEqual(wire(policy.rebuild()), wire(self.plan))
        for p, tail, original in zip(
            (19, 28),
            policy.tails(self.plan),
            ("1782.850199803078", "1499.369470137773"),
            strict=True,
        ):
            exact, err = reader.distribution(
                self.plan["knots"], self.plan["weights"], p
            )
            self.assertEqual(tail, exact)
            self.assertEqual(err, self.summary["errors"][int(p == 28)])
            self.assertEqual(reader.decimal(policy.original(p), 12), original)

    def test_pinned_design_and_strict_inputs(self):
        with self.assertRaises(ValueError):
            reader.verify(self.plan, "0" * 64)
        for key, bad in (
            ("weights", [1, 2, 3, 4]),
            ("knots", [[0, 0, 1]]),
            ("price_milli", False),
            ("prior_ppm", 1000001),
            ("endpoints", [1, 1, 1803]),
            ("endpoints", [0, 1803]),
            ("endpoints", [1, 1802]),
            ("endpoints", [1803]),
            ("scope", "other"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                changed = {**self.plan, key: bad}
                reader.verify(changed, digest(wire(changed)))
        changed = copy.deepcopy(self.plan)
        changed["parent"]["parent"]["budget"] = 479
        with self.assertRaises(ValueError):
            reader.verify(changed, digest(wire(changed)))
        with self.assertRaises(ValueError):
            app.price("0.0001")
        self.assertEqual(app.price("786.700"), 786700)

    def test_fixed_batches_and_first_irreversible_answer(self):
        plan = {
            **self.plan,
            "price_milli": 50000,
            "endpoints": [1175, 1423, 1594, 1717, 1803],
        }
        s = reader.verify(plan)[1]
        self.assertEqual(reader.decimal(s["cost"], 6, up=True), "1582.465981")
        with self.assertRaisesRegex(ValueError, "suboptimal"):
            reader.verify({**plan, "endpoints": [1174, 1423, 1594, 1717, 1803]})
        r = all_clicks(0)
        # Twenty-nine initial errors trigger F. Bits later in the same
        # delivery are charged, but cannot revise that decision.
        for after in (0, 1):
            choice = observed(plan, r, [0] * 29 + [after] * 1774)
            self.assertEqual(
                (choice["score"], choice["decisive"], choice["requested"]),
                ("F", 29, 1175),
            )
        self.assertEqual(app.resume(plan, r, [], True)[1], list(range(1175)))
        with self.assertRaises(ValueError):
            app.resume(plan, r, [1] * 4, True)
        with self.assertRaises(ValueError):
            app.resume(plan, r, [0] * 1423, True)
        with self.assertRaises(ValueError):
            app.resume(plan, r, bytes(148))
        with self.assertRaises(ValueError):
            reader.selection(plan, r, bytes(148))

    def test_lottery_and_packed_fallback(self):
        cutoff = 0
        for i, mass in enumerate(self.plan["weights"]):
            for coin in (cutoff, cutoff + mass - 1):
                x = observed(self.plan, all_clicks(coin), [0] * 1803)
                self.assertEqual(x["branch"], i)
            cutoff += mass
        self.assertEqual(cutoff, 1 << 48)
        shortage = bytes([16] * 1802 + [0] * 10698)
        x = observed(self.plan, shortage, [])
        self.assertTrue(x["shortage"])
        self.assertEqual(x["requested"], 0)
        self.assertEqual(x["score"], "F")
        for b in (8, 64, 128):
            r = bytes([b]) + bytes(12499)
            with self.assertRaises(ValueError):
                reader.selection(self.plan, r, b"")
            with self.assertRaises(ValueError):
                app.resume(self.plan, r, b"")
        with self.assertRaises(ValueError):
            reader.selection(self.plan, shortage, b"\0")
        with self.assertRaises(ValueError):
            app.read_bits(b"\x80", 1)
        with self.assertRaises(ValueError):
            reader.selection(self.plan, all_clicks(0), b"\0\0\0\x80")

    def test_exactly_one_step_changes_in_each_branch(self):
        pos = [(1086, 81, "F"), (1362, 61, "D"), (1802, 100, "D")]
        for i, (n, k, score) in enumerate(pos, 1):
            # Construct a surviving word ending at k errors at step n.
            base = policy.policies(self.plan["knots"], 0)
            allowed = {k}
            prev = []
            for j in range(n - 1, -1, -1):
                candidates = allowed | {v - 1 for v in allowed}
                a, b = base[j]
                allowed = {v for v in candidates if a < v < b and 0 <= v <= j}
                prev.append(allowed)
            self.assertIn(0, allowed)
            path = [k]
            for available in prev:
                c = path[-1]
                path.append(c if c in available else c - 1)
            path.reverse()
            word = [int(x == y) for x, y in itertools.pairwise(path)]
            bits = word + [1] * (1803 - len(word))
            old = observed(self.plan, all_clicks(0), bits)
            other = observed(self.plan, all_clicks(sum(self.plan["weights"][:i])), bits)
            self.assertGreater(old["decisive"], n)
            self.assertEqual((other["decisive"], other["score"]), (n, score))

    def test_replay_and_tamper(self):
        src = channel.Simulator(channel.model(visibility="63/64"), 9613)
        full = src.read(12500)
        r = bytes(v & 55 for v in full)
        queried = []

        def ask(ids):
            queried.extend(ids)
            return [(full[i] >> 3) & 1 for i in ids]

        a, choice = app.collect(self.plan, PIN, r, ask)
        self.assertEqual(len(queried), choice["requested"])
        self.assertEqual(queried, sorted(set(queried)))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder)
            (path / "receiver.bin").write_bytes(r)
            self.assertEqual(
                app.request(self.plan, PIN, path, 0)["indices"], queried[:1]
            )
            (path / "answers.bin").write_bytes(a)
            self.assertEqual(
                app.request(self.plan, PIN, path, len(queried))["selection"], choice
            )
        sink = io.BytesIO()
        result = app.issue(self.plan, r, a, src, sink)
        raw = sink.getvalue()
        checked = reader.evidence(self.plan, PIN, r, a, io.BytesIO(raw))
        self.assertEqual(wire(result), wire(checked))
        self.assertEqual(result["consumed"], 425000)
        self.assertEqual(
            reader.bits_check.require_deadline(self.plan["parent"], checked, "normal"),
            800000,
        )
        self.assertFalse(result["physical_verified"])
        for damaged in (raw[:-1], raw + b"\0", b"\x80" + raw[1:]):
            with self.assertRaises(ValueError):
                reader.evidence(self.plan, PIN, r, a, io.BytesIO(damaged))
        with self.assertRaises(ValueError):
            reader.evidence(self.plan, PIN, r, a + b"\0", io.BytesIO(raw))
        with self.assertRaises(ValueError):
            app.collect(self.plan, "f" * 64, r, ask)

    def test_batch_schedule_against_enumeration(self):
        for n in range(1, 8):
            for fee in (0, 1, 1000, 50000):
                for t in (
                    [10] * n,
                    [31 - i * i // 2 for i in range(n)],
                    [41 - 2 * i for i in range(n)],
                ):
                    xs = [x * 10**43 + i for i, x in enumerate(reversed(t))][::-1] + [0]

                    def loss(ends, xs=xs, fee=fee):
                        u, v = reader.billing(xs, ends)
                        return u * 1000 + v * fee

                    allcosts = [
                        loss([i + 1 for i, take in enumerate(flags) if take] + [n])
                        for flags in itertools.product((0, 1), repeat=n - 1)
                    ]
                    self.assertEqual(loss(policy.optimize(xs, fee)), min(allcosts))
                    self.assertEqual(reader.optimal_cost(xs, fee), min(allcosts))
                    self.assertEqual(
                        reader.optimal_cost(t + [0], fee), loss_plain(t + [0], fee)
                    )


def loss_plain(xs, fee):
    u, v = reader.billing(xs, policy.optimize(xs, fee))
    return u * 1000 + v * fee
