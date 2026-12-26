"""Publication requires a matching spool, trace, frame sequence and clean reader exit."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setting_check
from scripts import setting
from qpv.core import digest, wire


class Following(unittest.TestCase):
    def setUp(self):
        home = setting.ROOT / "build"
        home.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=home, ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.paths = [self.root / n for n in ("plan", "trace", "result", "captured")]
        self.plan = setting.template("follow-check", "manufactured", 1170, pairs=10)
        self.pin = digest(wire(self.plan))
        self.paths[0].write_bytes(wire(self.plan))
        self.tape = bytes([57]) * 1160 + bytes(10)
        self.source = self.root / "offer"
        self.source.write_bytes(self.tape + b"\xff")
        self.db = self.root / "spent.sqlite"

    def material(self):
        ready = io.BytesIO()
        with self.paths[1].open("xb") as tr, self.paths[3].open("xb") as cap:
            self.result = setting.consume(
                self.plan, io.BytesIO(self.tape), tr, cap, ready
            )
        self.assertEqual(ready.getvalue(), b"\1\1")
        self.paths[2].write_bytes(wire(self.result))

    def test_signal_is_a_barrier_only(self):
        self.material()
        self.assertEqual(
            setting_check.verify(*self.paths, self.pin, True, io.BytesIO(b"\1\1")),
            self.result,
        )
        for data in (b"", b"\1", b"\1\2", b"\1\1\1"):
            with self.assertRaisesRegex(ValueError, "signal"):
                setting_check.verify(*self.paths, self.pin, True, io.BytesIO(data))
        with self.assertRaisesRegex(ValueError, "exact prefix"):
            setting_check.verify(*self.paths, self.pin, False, io.BytesIO(b"\1\1"))
        # Neither a stale digest nor a valid prefix of an overlong spool is enough.
        self.paths[3].write_bytes(self.tape + b"\0")
        with self.assertRaisesRegex(ValueError, "extra raw"):
            setting_check.verify(*self.paths, self.pin, True, io.BytesIO(b"\1\1"))
        self.paths[3].write_bytes(self.tape[:-1] + b"\1")
        with self.assertRaisesRegex(ValueError, "observation"):
            setting_check.verify(*self.paths, self.pin, True, io.BytesIO(b"\1\1"))

    def test_files_grow_before_each_signal_and_candidate_at_eof(self):
        self.material()
        _, trace, result, raw = self.paths
        first, last = trace.read_bytes().splitlines(keepends=True)
        encoded = result.read_bytes()
        for path in (trace, raw, result):
            path.write_bytes(b"")

        def publish():
            with raw.open("ab") as src, trace.open("ab") as out:
                src.write(self.tape[:1160])
                out.write(first)
            yield b"\1"
            with raw.open("ab") as src, trace.open("ab") as out:
                src.write(self.tape[1160:])
                out.write(last)
            yield b"\1"
            result.write_bytes(encoded)
            yield b""

        steps = publish()

        class Events:
            def read(self, n):
                if n != 1:
                    raise ValueError("wrong notification size")
                return next(steps)

        self.assertEqual(
            setting_check.verify(*self.paths, self.pin, True, Events()), self.result
        )

    def test_rejection_spends_attempt_without_publishing(self):
        original = setting.consume

        def alter(*args):
            answer = original(*args)
            answer["log_lower_ticks"] += 1
            return answer

        out = self.root / "denied"
        with (
            patch.object(setting, "consume", side_effect=alter),
            self.assertRaisesRegex(ValueError, "independent rejection"),
        ):
            setting.run(self.paths[0], self.source, out, self.db, self.pin)
        self.assertTrue((out / "candidate").is_file())
        self.assertFalse((out / "certificate.json").exists())
        with self.assertRaisesRegex(ValueError, "attempt reuse"):
            setting.run(
                self.paths[0], self.source, self.root / "retake", self.db, self.pin
            )

    def test_isolated_reader_byte_identity(self):
        self.material()
        out = self.root / "accepted"
        result = setting.run(self.paths[0], self.source, out, self.db, self.pin)
        self.assertEqual(result, self.result)
        self.assertFalse((out / "candidate").exists())
        for old, name in zip(
            self.paths,
            ("plan", "trace.jsonl", "certificate.json", "prefix.slots"),
            strict=True,
        ):
            self.assertEqual((out / name).read_bytes(), old.read_bytes())
