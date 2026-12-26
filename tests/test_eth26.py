"""Held-out design controls. Never open the ETH archive here."""

import hashlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qpv.core import digest, histogram, wire
from scripts import eth_policy as p
from scripts import eth_source as s


class Design(unittest.TestCase):
    def test_inputs_first_and_unconditional_probabilities(self):
        bins = [1] * 4 + [0] * 12
        self.assertEqual(p.bell(bins), {"trials": 4, "chsh": "2", "mdl": "-3/800"})
        from fractions import Fraction

        for j in range(16):
            other = bins[:]
            other[j] += 1
            coefficient = 197**2 if j == 0 else -(203**2) if j in (3, 5, 10) else 0
            self.assertEqual(
                Fraction(p.bell(other)["mdl"]),
                Fraction(197**2 - 203**2 + coefficient, 5 * 400**2),
            )

    def test_unresolved_rounding_gap_and_tally_conservation(self):
        from scripts import eth26

        with patch.object(p, "bracket", return_value=(p.LOW_GATE, p.LOW_GATE, 20)):
            v = p.frontier([750])
            self.assertEqual(v["earliest_possible"], 1000)
            self.assertFalse(v["feasible"])
            self.assertIsNone(v["witness"])
        bins = [1] * 4 + [0] * 12
        eth26.accounting(bins, [0] * 32, [1], [2], (2, 2))
        for primary in ([0], [2]):
            with self.assertRaisesRegex(ValueError, "observed"):
                eth26.accounting(bins, [0] * 32, primary, [2], (2, 2))

    def test_factor_accounting(self):
        p.verify_menu()
        self.assertEqual(p.terms(p.FIXED)[-1], 33400000000000)
        self.assertEqual(p.GATE, 44361419555836544)
        self.assertEqual(
            p.stake_menu("forecast", [0] * 4 + [1_000_000] + [0] * 27), (p.FIXED,)
        )
        with self.assertRaisesRegex(ValueError, "reference"):
            p.stake_menu("reference", [1] * 32)

    def test_bound_covers_grid_and_witness(self):
        for n in (1, 1000, 18000, 90000, 6_108_864):
            for w in (0, n * 3 // 4, n * 79 // 100, n - 1, n):
                upper, lower, t = p.bracket(n, w)
                self.assertLessEqual(lower, upper)
                self.assertEqual(lower, p.value(t, w, n) - 480 * p.terms(t)[2])
                self.assertLessEqual(3 * t, 10**10)
                for stake in (
                    *p.STAKES,
                    0,
                    3_333_333_332,
                    max(t - 2, 0),
                    min(3_333_333_332, t + 2),
                ):
                    score = p.value(stake, w, n) - 480 * p.terms(stake)[2]
                    self.assertLessEqual(score, upper)
        self.assertTrue(p.frontier([1000, 1000])["feasible"])
        with self.assertRaisesRegex(ValueError, "escaped"):
            p.frontier([750])

    def test_converted_tape_and_checker(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            home = Path(tmp)
            name = p.CFG["blocks"][0]
            prior = [780000, 0, 0, 0, 220000] + [0] * 27
            for arm in p.ARMS:
                h = prior if arm != "reference" else [0] * 32
                plan = p.make_plan(name, arm, h)
                src = io.BytesIO((bytes(780) + bytes([8]) * 220) * 180)
                cert = p.issue(home / arm, plan, src)
                self.assertEqual(cert["status"], "CROSSING")
                counts = [780] * cert["frames"]
                expected, _ = p.summary(name, arm, h, counts, cert["prefix_sha256"])
                self.assertEqual(wire(expected), wire(cert))
                self.assertEqual(cert["consumed"], src.tell())
                self.assertEqual(cert["max_total_standard_robustness"], 480)
                with self.assertRaises(ValueError):
                    p.summary(name, arm, h, counts[:-1], cert["prefix_sha256"])

    def test_partial_timeout_and_predictability(self):
        cfg = dict(p.CFG, evaluation=2105)
        old = [750000, 0, 0, 0, 250000] + [0] * 27
        with (
            patch.object(p, "CFG", cfg),
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,
        ):
            key = cfg["blocks"][0]
            plan = p.make_plan(key, "adaptive", old)
            data = bytes([8]) * 2105
            cert = p.issue(Path(tmp) / "checked", plan, io.BytesIO(data))
            self.assertEqual(cert["status"], "TIMEOUT")
            self.assertEqual(cert["frames"], 3)
            self.assertEqual(p.frontier([0, 0, 0])["earliest_possible"], None)
            self.assertEqual(
                p.summary(key, "adaptive", old, [0, 0, 0], digest(data))[0], cert
            )
            with self.assertRaisesRegex(ValueError, "packet"):
                p.frontier([0, 0, 106])

    def test_opaque_export(self):
        bit = b"one" * 300
        a = s.BitExport(io.BytesIO(b"header" + bit + b"two" + b"xx"), 8)
        a.compare(bit)
        a.compare(b"two")
        self.assertEqual(a.finish(len(bit) + 3)["offset"], 6)
        for damaged in (b"ha" + bit[1:], b"ha" + bit[:-1] + b"q"):
            with self.assertRaises(ValueError):
                s.BitExport(io.BytesIO(damaged), 2).compare(bit)
        with self.assertRaisesRegex(ValueError, "alignment"):
            s.BitExport(io.BytesIO(bytes(20)), 1).compare(bytes(19))


@unittest.skipUnless(shutil.which("cc"), "needs C11")
class Conventions(unittest.TestCase):
    def test_every_byte_and_boundaries(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("requires NumPy")
        a = bytes(range(256))
        b = a[::-1]
        u = hashlib.shake_256(b"control").digest(128)
        data, lanes, counts = s.unpack(a, b, u)
        self.assertEqual(len(data), 1024)
        self.assertEqual(sum(counts), 1024)
        self.assertFalse(any(histogram(data)[8:24]))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            native = s.Independent(Path(tmp))
            self.assertEqual(native.counts(a, b, u, data), counts)
            for i in (0, 127, 128, 129, 1023):
                for bit in range(8):
                    changed = bytearray(data)
                    changed[i] ^= 1 << bit
                    with self.assertRaisesRegex(ValueError, "mismatch"):
                        native.counts(a, b, u, bytes(changed))
            with self.assertRaisesRegex(ValueError, "extent"):
                native.counts(a, b[:-1], u, data)
        for j, v in enumerate(lanes):
            bits = np.unpackbits(np.frombuffer(v, dtype="u1"), bitorder="little")
            for i in (0, 1, 127, 128, 1023):
                pos = (i ^ 127) * 2 + (j % 2)
                expect = (((a if j < 2 else b)[pos // 8] >> (7 - pos % 8)) & 1) ^ (
                    j >= 2
                )
                self.assertEqual(bits[i], expect)
