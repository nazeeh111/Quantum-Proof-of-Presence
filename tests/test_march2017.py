"""Boundaries and manufactured controls. No held-out inputs required."""

import importlib.util
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import march2017 as m


class Source(unittest.TestCase):
    def test_unique_s2_layout(self):
        info, _ = m.inventory()
        prior = m.parse(m.PREFIT.read_bytes())
        bins = prior["history"]
        self.assertEqual(sum(bins), m.CAL)
        self.assertEqual(
            [sum(c) for c in prior["development_counts"]], info["development"]
        )
        self.assertEqual(sum(r["bytes"] for r in info["files"]), 1435610248)
        self.assertEqual(
            [m.location(info["files"][4:], n) for n in (m.CAL, m.CAL + m.TEST)],
            [(0, 5_000_000), (9, 6_051_433)],
        )
        v = [
            bins[x + 2 * y + 4 * a + 24 * b]
            for x, y, a, b in itertools.product((0, 1), (0, 1), (1, 0), (1, 0))
        ]
        self.assertEqual(v, [k for row in info["table_s2"] for k in row])
        # Count every relabelling that leaves that table unchanged.
        self.assertEqual(len(set(v)), 16)
        wins = []
        for p in itertools.permutations(range(4)):
            for f in range(16):
                labels = [
                    v[f ^ sum(((j >> u) & 1) << k for k, u in enumerate(p))]
                    for j in range(16)
                ]
                if labels == v:
                    wins.append((p, f))
        self.assertEqual(wins, [((0, 1, 2, 3), 0)])

    def test_boundary_without_rereading_or_padding(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
            d = Path(scratch)
            data = b"".join(bytes([i]) * 8 for i in range(14))
            rows = [{"file": "first", "bytes": 40}, {"file": "second", "bytes": 72}]
            (d / "first").write_bytes(data[:40])
            (d / "second").write_bytes(data[40:])
            self.assertEqual(
                list(m.chunks(d, rows, 3, 10, 4)),
                [data[24:56], data[56:88], data[88:104]],
            )
            self.assertEqual(list(m.chunks(d, rows, 5, 9, 9)), [data[40:]])
            with self.assertRaises(ValueError):
                list(m.chunks(d, rows, 0, 15))
            (d / "second").write_bytes(data[40:-1])
            self.assertEqual(list(m.chunks(d, rows, 0, 5)), [data[:40]])
            with self.assertRaises(ValueError):
                list(m.chunks(d, rows, 7, 7))


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy required")
class Format(unittest.TestCase):
    def test_every_symbol(self):
        import numpy as np

        fields = list(itertools.product((1, 2), (1, 2), (0, 8193), (0, 32)))
        raw = np.asarray(fields, dtype="<u2")
        symbols, row = m.decode(raw.tobytes())
        self.assertEqual(row, [1] * 8 + [0] * 16 + [1] * 8)
        packed = m.transfer(symbols, np.random.default_rng(12))
        for s, (x, y, a, b) in zip(packed, fields, strict=True):
            self.assertEqual(
                (s & 1, ((s >> 1) ^ (s >> 2)) & 1, (s >> 3) & 1, s >> 4),
                (x - 1, y - 1, int(bool(a)), 3 * bool(b)),
            )
        for j, w in enumerate([0, 3, 16384, 65535]):
            bad = raw.copy()
            bad[0, j] = w
            self.assertRaises(ValueError, m.decode, bad.tobytes())
        self.assertRaises(ValueError, m.decode, raw.tobytes()[:-1])

    def test_exact_short_final_packet(self):
        # Keep the original resource charge on a short, zero-detection control.
        length = 360_210
        row = b"\x01\x00\x02\x00" + bytes(4)
        batches = [row * m.SIZE, row * (length - m.SIZE)]
        info, _ = m.inventory()
        prior = json.loads(m.PREFIT.read_bytes())
        prior["source"] = "control"
        for p in prior["plans"].values():
            p.update(expected_slots=length, job="control", source="control")
        with (
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,
            patch.object(m, "TEST", length),
            patch.object(m, "SOURCE", "control"),
            patch.object(m, "JOB", "control"),
            patch.object(m, "chunks", return_value=iter(batches)),
        ):
            root = Path(tmp)
            raw = root / "packed"
            data, online = m.collect(root, info, prior["plans"], raw)
            self.assertEqual([sum(t[0]) for t in data["frames"]], [250_000, 110_210])
            outcomes = m.audit(info, prior, data, root, raw, online)
            for o in outcomes.values():
                self.assertEqual(o["status"], "TIMEOUT")
                self.assertEqual(o["consumed"], length)
            data["frames"][1][1] = "0" * 64
            with self.assertRaisesRegex(ValueError, "packet commitment"):
                m.audit(info, prior, data, root, raw, online)
