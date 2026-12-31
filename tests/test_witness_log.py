"""External witness receipts on real controller output with synthetic time tags."""

import importlib.util
import io
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import check_witness as w

ROOT = Path(__file__).resolve().parents[1]
AVAILABLE = os.name == "posix" and importlib.util.find_spec("cryptography") is not None


@unittest.skipUnless(
    AVAILABLE, "POSIX controller and optional cryptography package required"
)
class Witness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from scripts.witness_demo import exercise

        # Isolate every tag, journal and mutation, including partial setup.
        root = ROOT / "build"
        root.mkdir(exist_ok=True)
        scratch = tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True)
        parent = Path(scratch.name)

        def cleanup():
            scratch.cleanup()
            if any(p.is_file() for p in parent.rglob("*")):
                raise AssertionError("temporary witness files survived cleanup")

        cls.addClassCleanup(cleanup)
        with redirect_stdout(io.StringIO()):
            base, command, cls.report = exercise(parent=parent)
        if base.parent != parent:
            raise AssertionError("witness demo escaped the test directory")
        cls.command_python = command[0]
        cls.base = base
        cls.file = base / "witness.jsonl"
        cls.records = cls.file.read_bytes().splitlines(keepends=True)
        cls.kw = {"raw": base / "originals"}
        for key in ("pin", "key", "challenge"):
            cls.kw[key] = command[command.index("--" + key) + 1]

    def check(self, journal=None, **changed):
        return w.verify(
            self.base / "registration.json",
            self.base / "events",
            journal or self.file,
            **{**self.kw, **changed},
        )

    def rejected(self, lines):
        file = self.base / f"test-{secrets.token_hex(10)}.jsonl"
        with file.open("xb") as f:
            f.writelines(lines)
        with self.assertRaises(ValueError):
            self.check(file)

    def test_all_ordinals(self):
        r = self.check()
        self.assertEqual(r, self.report)
        self.assertEqual(len(self.records), 8)
        self.assertEqual(r["checkpoint_sha256"], w.sha(self.records[-1]))
        self.assertEqual(r["physical_premises"], "unverified")
        self.assertEqual(r["history"]["attempt_risk_denominator"], 2**66)
        self.assertEqual(
            [x["status"] for x in r["history"]["attempts"]],
            ["ABORT", "TIMEOUT", "CROSSING"],
        )
        self.assertEqual(r["region_mm"], [76000, 159000, 100000])

    def test_only_timeout_earns_no_claim(self):
        from scripts import job_demo as j
        from scripts.witness_demo import Control, encode

        folder = self.base / "timeout"
        folder.mkdir()
        reg, events, raw, journal = [
            folder / k for k in ("job", "events", "raw", "witness")
        ]
        template = folder / "template"
        raw.mkdir()
        template.write_bytes(
            encode(dict(j.example(), job="synthetic-only-timeout", slots=1))
        )
        c = Control()
        c.order = (*c.order[:3], ("checkpoint", 1))
        pin = j.invoke(
            "station.py",
            "register",
            template,
            reg,
            "--starts-ps",
            0,
            "--duration-ms",
            300000,
        )["registration_sha256"]
        c.observe("register", 0, pin)
        args = [reg, events, "--pin", pin, "--attempt", 1]
        stamp = j.invoke("station.py", "reserve", *args, "--head", pin)[
            "reserved_sha256"
        ]
        c.observe("reserve", 1, stamp)
        data = j.tape(False)
        (raw / "attempt-01.raw").write_bytes(data)
        result = j.invoke(
            "station.py", "collect", *args, "--reservation", stamp, source=data
        )
        self.assertEqual(result["status"], "TIMEOUT")
        c.observe("close", 1, result["head_sha256"])
        nonce = secrets.token_hex(32)
        c.observe("checkpoint", 1, c.head, nonce)
        journal.write_bytes(b"".join(c.lines))
        kwargs = {"pin": pin, "key": c.key.hex(), "challenge": nonce, "raw": raw}
        report = w.verify(reg, events, journal, **kwargs)
        self.assertEqual(report["decision"], "NO-CROSSING")
        self.assertEqual(report["checked_signatures"], 4)
        self.assertNotIn("claim", report)
        self.assertTrue(report["registered_claim"])
        self.assertIsNone(report["conditional_claim"])
        with self.assertRaisesRegex(ValueError, "no crossing"):
            w.verify(reg, events, journal, require_crossing=True, **kwargs)
        run = subprocess.run(
            [
                self.command_python,
                "-I",
                str(ROOT / "check_witness.py"),
                reg,
                events,
                journal,
                "--pin",
                pin,
                "--raw",
                raw,
                "--key",
                c.key.hex(),
                "--challenge",
                nonce,
                "--require-crossing",
            ],
            capture_output=True,
            check=False,
        )
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stdout, b"")
        self.assertIn(b"REJECTED no crossing", run.stderr)

    def test_external_inputs_are_required(self):
        for field in ("key", "challenge", "pin"):
            for obj in (
                "",
                self.kw[field] + "0",
                "A" + self.kw[field][1:],
                secrets.token_hex(32),
            ):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    self.check(**{field: obj})
        with self.assertRaises(ValueError):
            self.check(raw=self.base / "absent")

    def test_full_signature_sequence(self):
        for k, line in enumerate(self.records):
            row = w.jobs.check.decode(line)
            old = row["signature"]
            row["signature"] = ("0" if old[0] != "0" else "1") + old[1:]
            with self.subTest(changed=k):
                self.rejected(
                    [*self.records[:k], w.canonical(row), *self.records[k + 1 :]]
                )
        for j in range(len(self.records)):
            with self.subTest(missing=j):
                self.rejected(self.records[:j] + self.records[j + 1 :])
        self.rejected([*self.records, self.records[-1]])
        self.rejected(
            [self.records[0], self.records[2], self.records[1], *self.records[3:]]
        )

    def test_exact_bytes(self):
        self.rejected([b" " + self.records[0], *self.records[1:]])
        self.rejected([b"x" * 65537, *self.records[1:]])
        row = json.loads(self.records[1])
        row["event"]["attempt"] = True
        self.rejected([self.records[0], w.canonical(row), *self.records[2:]])

    def test_signatures_cannot_replace_source_replay(self):
        altered = self.base / "altered-originals"
        shutil.copytree(self.kw["raw"], altered)
        early = altered / "attempt-02.raw"
        data = early.read_bytes()
        early.write_bytes(data[38:])
        with self.assertRaises(ValueError):
            self.check(raw=altered)

    def test_unexpected_validly_signed_record(self):
        # A signature authenticates the supplied fields. The checker also
        # reconstructs the expected record from the requested registration.
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        sk = Ed25519PrivateKey.generate()
        key = sk.public_key().public_bytes_raw().hex()
        prior = "a" * 64
        expected = w.event(key, self.kw["pin"], prior, "reserve", 1, "b" * 64)
        other = {**expected, "attempt": 2}
        line = w.canonical(
            {"event": other, "signature": sk.sign(w.message(other)).hex()}
        )
        self.assertEqual(w.checked_line(line, other, key), w.sha(line))
        with self.assertRaisesRegex(ValueError, "different witnessed event"):
            w.checked_line(line, expected, key)

    @unittest.skipUnless(shutil.which("node"), "optional Node cross-check")
    def test_other_library(self):
        subprocess.run(
            [
                "node",
                str(ROOT / "tests/witness_bytes.cjs"),
                self.file,
                self.kw["key"],
                self.kw["challenge"],
            ],
            check=True,
        )


if __name__ == "__main__":
    unittest.main()
