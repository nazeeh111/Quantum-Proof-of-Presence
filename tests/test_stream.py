"""Check the installed streaming interface with a real pipe and independent readers."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from qpv import core, lab
from scripts import advance_demo, finish_demo, port_demo, setting, stake_demo

ROOT = Path(__file__).resolve().parents[1]


class Pipe(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.ledger = self.home / "attempts.sqlite"

    def emit(self, p, raw, *, table=None, fail=False, leaf="out"):
        spec = self.home / (leaf + ".plan")
        spec.write_bytes(core.wire(p))
        pin = core.digest(spec.read_bytes())
        output = self.home / leaf
        cmd = [
            ROOT / "stream",
            spec,
            "-",
            output,
            "--ledger",
            self.ledger,
            "--pin",
            pin,
        ]
        if table:
            cmd.extend(["--table", table])
        proc = subprocess.run(
            cmd,
            input=raw,
            check=False,
            cwd=self.home,
            capture_output=True,
            env={**os.environ, "PYTHON": sys.executable},
            timeout=180,
        )
        cert = output / "certificate.json"
        if fail:
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(cert.exists())
            return proc.stderr
        self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))
        v = core.parse(cert.read_bytes())
        self.assertEqual(v["plan_sha256"], pin)
        self.assertEqual(v["plan"], p)
        self.assertIn(b"Checked " + v["status"].encode(), proc.stdout)
        with sqlite3.connect(self.ledger) as db:
            self.assertEqual(
                db.execute(
                    "select plan from spent where job=?", (p["job"],)
                ).fetchall(),
                [(pin,)],
            )
        return v

    @staticmethod
    def plan(kind):
        p = core.parse((ROOT / "data/curby.plan").read_bytes())
        p.update(job="pipe-" + kind, evidence=kind, expected_slots=6, block=3)
        return p

    @staticmethod
    def tags(p, n):
        t, u, v, w, low, hi = p["geometry"]["gates_ps"]
        return b"".join(
            lab.TAG.pack(i, 0, 1, 0, 1, 0, 1, t, u, low, hi, v, w + 1) for i in range(n)
        )

    def test_partial_packed(self):
        for n in (1, 3, 5):
            p = self.plan("packed-replay")
            p["job"] += str(n)
            with self.subTest(n=n):
                v = self.emit(p, bytes(n), leaf="offer" + str(n))
                self.assertEqual(
                    (v["status"], v["reason"], v["consumed"]),
                    ("TIMEOUT", "premature-eof", n),
                )
                self.assertEqual(
                    (self.home / ("offer" + str(n)) / "captured.raw").read_bytes(),
                    bytes(n),
                )

    def test_partial_tagged(self):
        p = self.plan("timed-lab")
        v = self.emit(p, self.tags(p, 4))
        self.assertEqual(
            (v["status"], v["reason"], v["consumed"]), ("TIMEOUT", "premature-eof", 4)
        )

    def test_torn_spends_attempt(self):
        p = self.plan("timed-lab")
        self.emit(p, self.tags(p, 4)[:-1], fail=True)
        self.assertIn(
            b"attempt reuse", self.emit(p, self.tags(p, 6), fail=True, leaf="again")
        )

    def test_reserved_stdin(self):
        for pairs in (3, 10):
            name = "reserve-" + str(pairs)
            p = setting.template(name, "constructed", 1160 + pairs, pairs=pairs)
            tape = bytes([57]) * 1160 + bytes(pairs)
            v = self.emit(p, tape + b"\xff", leaf=name)
            self.assertEqual(v["status"], "CROSSING")
            self.assertEqual((self.home / name / "prefix.slots").read_bytes(), tape)

    def test_binned(self):
        p = core.parse((ROOT / "data/demo.plan").read_bytes())
        v = self.emit(p, (ROOT / "data/demo.jsonl").read_bytes() + b"bad line\n")
        self.assertEqual((v["status"], v["consumed"]), ("CROSSING", 30500000))

    def test_ordered(self):
        p = port_demo.setup(port_demo.BOUNDARY)
        p.update(evidence="packed-replay", block=100, expected_slots=2000)
        v = self.emit(p, bytes(2000))
        self.assertEqual(v["status"], "CROSSING")
        self.assertLess(v["consumed"], 2000)
        self.assertEqual((self.home / "out/prefix.bin").stat().st_size, v["consumed"])

    def test_one_switch(self):
        plan, raw, *_ = finish_demo.construct("ordinary")
        v = self.emit(plan, raw)
        self.assertEqual((v["status"], v["consumed"]), ("CROSSING", 1599))

    def test_variable_stake(self):
        p, raw = stake_demo.control("joint", "last")
        v = self.emit(p, raw, table=ROOT / "results/stake-joint.bin.gz")
        self.assertEqual((v["status"], v["consumed"]), ("CROSSING", 5409))

    def test_advance(self):
        plan, tape = advance_demo.example()
        v = self.emit(plan, tape)
        self.assertEqual(v["status"], "CROSSING")
