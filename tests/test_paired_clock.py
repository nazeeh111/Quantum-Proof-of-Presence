"""Checks for the registered local-delivery study. No reserved streams are sampled."""

import importlib.util
import socket
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from qpv.core import wire
from scripts import paired_clock as c
from scripts import paired_stats as s


def fixture():
    row = {}
    for a, t in zip(s.ARMS, (244, 212, 171, 146, 146), strict=True):
        row[a] = {
            "receipt_ns": t * c.NS,
            "utc_elapsed_ns": t * c.NS,
            "status": "CROSSING",
        }
    return {"arms": row}


class Inference(unittest.TestCase):
    def test_exact_family_gate(self):
        self.assertTrue(s.reaches(144, 144, s.LOW))
        self.assertFalse(s.reaches(144, 143, s.LOW))
        self.assertTrue(s.reaches(144, 130, s.HIGH))
        self.assertFalse(s.reaches(144, 131, s.HIGH))
        self.assertEqual(s.LOW[1] + s.HIGH[1], Fraction(1, 20))
        for count in range(0, 145, 6):
            for bet, step in ((s.LOW, 1), (s.HIGH, -1)):
                x = s.confidence_ppm(144, count, bet)
                if 0 < x < 1000000:
                    self.assertTrue(s.reaches(144, count, bet, Fraction(x, 1000000)))
                    self.assertFalse(
                        s.reaches(144, count, bet, Fraction(x + step, 1000000))
                    )

    def test_uncertainty_late_timeout_and_interruption(self):
        pair = fixture()
        self.assertEqual(s.indicators(pair), (1, 0))
        pair["arms"][s.CANDIDATE]["utc_elapsed_ns"] = s.EARLY
        pair["arms"][s.STOP]["receipt_ns"] = s.BETWEEN
        self.assertEqual(s.indicators(pair), (0, 1))
        pair["arms"][s.STOP]["status"] = "TIMEOUT"
        self.assertEqual(s.indicators(pair), (0, 0))
        pair["interrupted"] = True
        self.assertEqual(s.indicators(pair), (0, 1))
        self.assertEqual(s.acceptance(pair, s.CANDIDATE), (0, None))

    def test_unconditional_rank(self):
        rows = [dict(fixture(), index=i) for i in range(c.N)]
        self.assertTrue(s.inference(rows)["qualifies"])
        hi = s.inference(rows)["target_ns"][s.END][1]
        for item in rows[:3]:
            item["interrupted"] = True
        self.assertFalse(s.inference(rows)["qualifies"])
        self.assertEqual(s.inference(rows)["target_ns"][s.END][1], hi)
        rows[-1]["interrupted"] = True
        self.assertIsNone(s.inference(rows)["target_ns"][s.END][1])
        for bad in (rows[:-1], rows[::-1], rows[1:] + rows[1:2]):
            with self.assertRaises(ValueError):
                s.inference(bad)

    def test_interrupted_index_never_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "000").mkdir()
            c.save(d / "mode.json", {"mode": "timeout"})
            with patch.object(c, "consume", side_effect=AssertionError("re-enrolled")):
                c.conduct(d, "timeout")
            self.assertTrue(c.records(d, 1, c.SMOKE, 3, False)[0]["interrupted"])
            (d / "002").mkdir()
            with self.assertRaisesRegex(ValueError, "disordered"):
                c.records(d, 3, c.SMOKE, 3, False)

    def test_full_packet_only(self):
        left, r = socket.socketpair()
        with left, r:
            pull = c.Pull(left, c.now())
            with self.assertRaises(ValueError):
                pull.read(c.SIZE - 1)
            r.sendall(b"x")
            r.shutdown(socket.SHUT_WR)
            with self.assertRaises(EOFError):
                pull.read(c.SIZE)
            self.assertEqual(r.recv(16), b"?")
            self.assertEqual(pull.observed, [])


@unittest.skipUnless(importlib.util.find_spec("numpy"), "requires science environment")
class Source(unittest.TestCase):
    def test_grid_error(self):
        from qpv.design import law

        p = law()
        for xy, edges in enumerate(c.thresholds(p).tolist()):
            q = [4 * Fraction(t) for t in p[xy + 4 :: 4]]
            self.assertLessEqual(edges[-1], 2**53)
            prev = [0, *edges[:-1]]
            dist = [Fraction(b - a, 2**62) for a, b in zip(prev, edges, strict=True)]
            err = sum(abs(x - y) for x, y in zip(q, dist, strict=True))
            self.assertLessEqual(
                (err + abs(sum(q) - sum(dist))) / 2, Fraction(7, 2**63)
            )

    def test_all_settings_and_cut_ties(self):
        import numpy as np

        from qpv.design import law

        e = c.thresholds(law())
        # At the first mark after a cut select the next response. Traverse all 64 bytes.
        marks = [
            0 if i < 8 else e[(i & 3) ^ ((i >> 1) & 2), i // 8 - 1] for i in range(64)
        ]

        class Control:
            def integers(self, high, size, dtype):
                if high == 8:
                    return np.arange(size, dtype=dtype) % 8
                return np.asarray(marks, dtype=dtype).reshape(size)

            def binomial(self, n, p):
                return 64

            def choice(self, n, size, replace, shuffle):
                return np.arange(size)

        data = c.packet(Control(), e)
        self.assertEqual(data[:64], bytes(range(8, 64)) + bytes(range(8)))
        self.assertEqual(data[64:72], bytes(range(8)))

    def test_deterministic_development_prefix(self):
        import numpy as np

        from fastpacked import histogram

        if np.__version__ != "2.3.5":
            self.skipTest("requires pinned generator")
        h, t = c.sample(c.SMOKE, 0, 3)
        self.assertEqual((h, t[:1]), c.sample(c.SMOKE, 0, 1))
        self.assertEqual(sum(c.parse(h)), 150000000)
        self.assertTrue(all(sum(histogram(b)) == c.SIZE for b in t))
        self.assertEqual(sum(len(b) for b in t), 3 * c.SIZE)
        self.assertEqual(wire(c.parse(h)), h)


class Integrity(unittest.TestCase):
    def test_preserve_other_receipts_and_block_resume(self):
        from concurrent.futures import Future

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "000"
            d.mkdir()
            futures = {}
            for name in c.ARMS:
                f = Future()
                futures[f] = name
                if name == s.END:
                    f.set_exception(ValueError("control mismatch"))
                else:
                    f.set_result({"arm": name})
            rows = c.drain(d, futures)
            self.assertEqual(len(rows), 4)
            self.assertEqual(len(list(d.glob("*.json"))), 4)
            error = c.parse(next(d.glob("*.fault")).read_bytes())
            self.assertEqual(error["reason"], "control mismatch")
            with self.assertRaisesRegex(ValueError, "preserved"):
                c.records(root, 1, c.SMOKE, 3, False)

    def test_inflight_group_blocks_advance(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            c.save(d / "arm.group", 212121)
            with patch.object(c.os, "killpg", return_value=None) as probe:
                with self.assertRaises(RuntimeError):
                    c.retired(d)
                probe.assert_called_once_with(212121, 0)
            with patch.object(c.os, "killpg", side_effect=ProcessLookupError):
                c.retired(d)

    def test_clock_guard(self):
        from scripts.paired_audit import timing

        due = c.NS + c.LINK + 5
        row = {
            "arm": s.END,
            "frames": 1,
            "status": "TIMEOUT",
            "startup_ns": [1, 2, 3, 4],
            "pull_ns": [[5, due + 1]],
            "service_ns": [[6, due, due + 2]],
            "origin_ns": 5,
            "published_ns": due + 4,
            "receipt_ns": due + 5,
            "exited_ns": due + 6,
            "utc_elapsed_ns": due + 5,
            "cpu_ns": [52, 83],
            "spawned_ns": 0,
            "fallback": False,
        }
        row.update(
            {k + "_sha256": "a" * 64 for k in ("trace", "chain", "certificate", "plan")}
        )
        timing(s.END, row, 1, False)
        row["service_ns"][0][1] -= 1
        with self.assertRaisesRegex(ValueError, "early release"):
            timing(s.END, row, 1, False)
        row["service_ns"][0][1] += 1
        row["receipt_ns"] = due
        with self.assertRaisesRegex(ValueError, "noncausal"):
            timing(s.END, row, 1, False)

    def test_reconcile_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "raw"
            block = bytes(c.SIZE)
            for extra in (b"X", b""):
                path.write_bytes(block + extra)
                if extra:
                    with self.assertRaisesRegex(ValueError, "past"):
                        c.reconcile(path, [block], 1)
                else:
                    c.reconcile(path, [block], 1)
            path.write_bytes(block[:-1])
            with self.assertRaisesRegex(ValueError, "differs"):
                c.reconcile(path, [block], 1)
