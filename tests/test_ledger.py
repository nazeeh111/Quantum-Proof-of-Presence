"""The public stream client requires a real ledger, before it reads a slot."""

import tempfile
import unittest
from pathlib import Path

from qpv import core, lab
from scripts import finish, finish_demo, ledger, stake_issue, stream

ROOT = Path(__file__).resolve().parents[1]


class Registry(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)

    def test_refuse_before_read(self):
        spec = self.root / "registered"
        spec.write_bytes(core.wire(finish_demo.plan("ordinary")))
        pin = core.digest(spec.read_bytes())
        # The input does not exist. A FileNotFoundError indicates opening too early.
        for name in (
            ":memory:",
            "file::memory:",
            "file:session?mode=memory&cache=shared",
            "file:session.sqlite",
            "nested/:memory:",
            "",
            "/dev/null",
        ):
            with self.subTest(name=name):
                self.assertRaises(ValueError, ledger.persistent_path, name)
                for run in (finish.run, stream.run, stake_issue.run):
                    path = self.root / "output"
                    args = (spec, self.root / "never", path, Path(name), pin)
                    if run == stake_issue.run:
                        args = (*args, self.root / "missing-table")
                    self.assertRaisesRegex(ValueError, "ledger", run, *args)
                    self.assertFalse(path.exists())

    def test_alias(self):
        path = self.root / "ptr"
        path.symlink_to(self.root / "fresh")
        self.assertRaises(ValueError, ledger.persistent_path, path)
        self.assertEqual(
            ledger.persistent_path(self.root / "real"), self.root.resolve() / "real"
        )

    def test_checked_base_and_persistent_reuse(self):
        p = core.parse((ROOT / "data/curby.plan").read_bytes())
        p.update(
            job="tiny-tagged-ledger", block=3, expected_slots=6, evidence="timed-lab"
        )
        spec = self.root / "plan"
        spec.write_bytes(core.wire(p))
        pin = core.digest(spec.read_bytes())
        s, t, u, v, lo, hi = p["geometry"]["gates_ps"]
        src = self.root / "synthetic"
        src.write_bytes(
            b"".join(
                lab.TAG.pack(i, 0, 1, 1, 0, 0, 1, s, t, lo, hi, u, v + 1)
                for i in range(6)
            )
        )
        db = self.root / "spent"
        self.assertRaises(
            ValueError, stream.run, spec, src, self.root / "bad", db, "0" * 64
        )
        self.assertFalse(db.exists())
        out = self.root / "first"
        result = stream.run(spec, src, out, db, pin)
        self.assertEqual((result["status"], result["consumed"]), ("TIMEOUT", 6))
        self.assertEqual(core.wire(result), (out / "certificate.json").read_bytes())
        self.assertEqual((out / "captured.raw").read_bytes(), src.read_bytes())
        self.assertRaisesRegex(
            ValueError,
            "reuse",
            stream.run,
            spec,
            self.root / "never",
            self.root / "again",
            db,
            pin,
        )
        self.assertFalse((self.root / "again/certificate.json").exists())
