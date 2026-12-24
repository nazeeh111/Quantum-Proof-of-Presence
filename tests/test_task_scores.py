"""Blind task controls. No real input, settings or archive access in this suite."""

import copy
import hashlib
import random
import struct
import unittest
import zlib
from fractions import Fraction as Q

from scripts import task_check as reader
from scripts import task_factors as f
from scripts import task_study as s


def packed(raw):
    shots = len(raw) // 1800
    matrix = struct.pack(
        "<12I",
        14,
        len(raw) + 64,
        6,
        8,
        9,
        0,
        5,
        4 if shots == 1 else 8,
        1800,
        0 if shots == 1 else shots,
        1,
        11,
    )
    matrix += b"Expression1" + bytes(5) + struct.pack("<II", 2, len(raw)) + raw
    content = zlib.compress(matrix)
    return (
        b"MATLAB 5.0 MAT-file".ljust(124, b" ")
        + bytes((0, 1, 73, 77))
        + struct.pack("<II", 15, len(content))
        + content
    )


def tape():
    randomizer = random.Random(445172)
    inputs = bytes(randomizer.randrange(4) for _ in range(1800))

    def entry(s, t):
        good = (
            t < 600
            and randomizer.randrange(100) < 78
            or t >= 600
            and randomizer.randrange(100) < (94 if t < 1199 else 67)
        )
        parity = (inputs[t] == 3) ^ (not good)
        first = (s + t) % 2
        return 2 * first + (first ^ parity)

    return inputs, bytes(entry(s, t) for s in range(100) for t in range(1800))


class TaskScores(unittest.TestCase):
    def test_logarithms(self):
        self.assertEqual(f.tick(Q(1)), 0)
        self.assertEqual(f.tick(Q(2)) + 1, f.BIT)
        for j, col in enumerate(f.columns("frequency")):
            for k, inc in enumerate(col):
                self.assertEqual(inc, reader.lower_ticks(j, k))
                self.assertEqual(
                    f.columns("threshold")[j][k],
                    reader.lower_ticks(j, 100 if k > 75 else 0),
                )
        self.assertEqual(f.mark(bytes(76) + bytes([1]) * 25), 75)
        self.assertEqual(f.mark(bytes(77) + bytes([2]) * 24), 76)
        for bad in (b"", bytes(100), bytes(101) + b"0", bytes([4]) + bytes(100)):
            with self.assertRaises(ValueError):
                f.mark(bad)

    def test_realistic_dimensions_and_alternative_reader(self):
        x, y = tape()
        a, b = packed(x), packed(y)
        self.assertEqual(s.arrays(a, 1), x)
        self.assertEqual(s.arrays(b, 100), y)
        self.assertEqual(s.rows(x, y)[603], bytes([x[603]]) + y[603::1800])
        report = s.record(x, y)
        reader.verify_pair(a, b, report)
        for name, field in (
            ("threshold_online", "choices_sha256"),
            ("frequency_fixed", "consumed_sha256"),
            ("threshold_endpoint", "log_ticks"),
            ("geometric", "debit_ticks"),
        ):
            bad = copy.deepcopy(report)
            bad["0"][name][field] = "tampered"
            with self.assertRaisesRegex(ValueError, "commitment"):
                reader.verify_pair(a, b, bad)
        for p in (
            b[:-1],
            b + b"x",
            a,
            packed(y[:-1] + b"\x04"),
            b.replace(b"MAT", b"mat", 1),
        ):
            with self.assertRaises((ValueError, zlib.error)):
                s.arrays(p, 100)
            with self.assertRaises((ValueError, zlib.error)):
                reader.decode(p, True)

    def test_no_read_ahead_and_budgets(self):
        prior = [bytes(101)] * 600
        for budget, z in ((0, 4), (480, 14)):

            def invalid_source(limit=z):
                yield from [bytes(101)] * limit
                raise AssertionError("read beyond a stop")

            v = f.Stream("invalid_product", budget, prior).run(invalid_source())
            self.assertEqual((v["status"], v["tasks"]), ("INVALID_HIT", z))
            self.assertEqual(v["debit_ticks"], budget * 10**15 // 4)
            self.assertEqual(
                v["consumed_sha256"], hashlib.sha256(bytes(101 * z)).hexdigest()
            )
            self.assertEqual(
                v["choices_sha256"], hashlib.sha256(bytes([4]) * z).hexdigest()
            )
        for name in f.METHODS:
            if name != "invalid_product":
                t = f.Stream(name, 480, prior).run([bytes(101)] * 1200)
                self.assertEqual((t["status"], t["tasks"]), ("TIMEOUT", 1200))
        a = f.Stream("threshold_fixed", 0, prior)
        report = a.run([bytes(101)] * 199)
        self.assertEqual(report["tasks"], 199)
        with self.assertRaises(ValueError):
            a.take(8, bytes(101))
        with self.assertRaises(ValueError):
            f.Stream("threshold_fixed", 0, prior).run([bytes(101)] * 198)
        with self.assertRaises(ValueError):
            f.Stream("frequency_online", 0, prior).take(1, bytes(101))

    def test_symmetry_and_shared_history(self):
        for family in f.NAMES:
            v = f.joint_factor(family, 8, 75, 76)
            self.assertEqual(v, f.joint_factor(family, 8, 76, 75))
            self.assertEqual(
                2 * v,
                f.joint_factor(family, 8, 75, 75) + f.joint_factor(family, 8, 76, 76),
            )
            with self.assertRaises(ValueError):
                f.joint_factor(family, (8, 0), 75, 76)
        self.assertEqual(f.joint_factor("threshold", 8, 75, 76), Q(3, 4))
        self.assertEqual(f.joint_factor("frequency", 8, 75, 76), Q(201, 200))
        t = bytes((0,)) + bytes((1,)) * 66 + bytes(34)
        a = f.Stream("threshold_online", 0, [t] * 600)
        b = f.Stream("threshold_locked", 0, [t] * 600)
        self.assertEqual(a.next_index(), 0)
        self.assertEqual(a.next_index(), b.next_index())
        self.assertEqual(a.run([bytes(101)] * 1200)["status"], "TIMEOUT")
        self.assertEqual(b.run([bytes(101)] * 1200)["switches"], 0)
        self.assertEqual(a.t, b.t)
        c = f.Stream("threshold_fixed", 0, [t] * 600)
        c.take(8, t)
        self.assertEqual(c.log, f.tick(Q(1, 4)))

    def test_census_on_synthetic_files_only(self):
        import io
        import json
        import zipfile
        from pathlib import Path
        from unittest.mock import patch

        # The public inventory contains only names and hashes. Replace
        # every payload by one of the two artificial MATLAB matrices.
        meta = json.loads(
            (
                Path(__file__).resolve().parents[1] / "data/task-archive.json"
            ).read_bytes()
        )
        x, y = tape()
        data = io.BytesIO()
        a, b = packed(x), packed(y)
        with zipfile.ZipFile(data, "w") as z:
            for file, v in meta["members"].items():
                if v["type"] == "file":
                    z.writestr(file, a if file.endswith("Input.mat") else b)
        work = list(s.pairs(data.getvalue(), meta))
        self.assertEqual(len(work), 27)
        for _, _, _, inputs, answers in work:
            self.assertEqual((inputs, answers), (x, y))
        result = s.record(x, y)
        fake = "e" * 64
        with patch.object(s, "record", return_value=result), patch("builtins.print"):
            report = s.produce(data.getvalue(), meta, fake)
        report["source_sha256"] = reader.BLOB
        reader.basic(report, fake, meta["members"])
        report["summary"]["curves"]["0"]["geometric"]["events"] += 1
        with self.assertRaisesRegex(ValueError, "summary"):
            reader.basic(report, fake, meta["members"])
