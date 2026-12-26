"""Interruption and tampering controls for offline audits only."""

import argparse
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from scripts import resume as r

try:
    import numpy
except ImportError:
    numpy = None


class Records(unittest.TestCase):
    @unittest.skipIf(numpy is None, "scientific audit needs NumPy")
    def test_original_freeze_covers_every_core_module(self):
        from qpv.reproduce import verify_freeze

        # Extensions must leave the original study's closed input set intact.
        with redirect_stdout(StringIO()):
            verify_freeze()

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)

    def test_lock_and_crash(self):
        with (
            r.exclusive(self.path),
            self.assertRaisesRegex(ValueError, "another process"),
            r.exclusive(self.path),
        ):
            pass
        data = r.encode({"n": 1})
        r.atomic(self.path / "state", data)
        with (
            patch.object(r.os, "replace", side_effect=OSError("lost power")),
            self.assertRaises(OSError),
        ):
            r.atomic(self.path / "state", r.encode({"n": 2}))
        self.assertEqual((self.path / "state").read_bytes(), data)
        self.assertEqual(r.restore(self.path, "abc", {}, {}), {k: {} for k in r.STAGES})

    def test_names_and_enrollment(self):
        for name in ("", "a/b", "..", "_", "../artifact", "ü", "a" * 65):
            self.assertRaises(ValueError, r.workspace, name)
        spec = {"input": "one"}
        key = r.enrollment(self.path, spec, True)
        self.assertEqual(key, r.enrollment(self.path, spec, False))
        self.assertRaises(ValueError, r.enrollment, self.path, {"input": "two"}, True)
        (self.path / "inputs.json").write_bytes(b'{"input": "one"}\n')
        self.assertRaises(ValueError, r.enrollment, self.path, spec, False)

    def test_reordered_checkpoint(self):
        path = self.path / "certificates-001.part"
        tag = "first"
        data = [["p", "a", 0, "x"], ["p", "a", 1, "y"]]
        tasks = {"certificates": data}
        record = r.envelope(tag, "certificates", 1, data[1])
        r.atomic(path, r.encode(record))
        self.assertEqual(
            r.restore(self.path, tag, tasks, tasks)["certificates"], {1: data[1]}
        )
        self.assertRaises(ValueError, r.restore, self.path, "second", tasks, tasks)
        for payload in [
            r.envelope(tag, "certificates", 0, data[0]),
            r.envelope(tag, "certificates", 1, data[0]),
        ]:
            r.atomic(path, r.encode(payload))
            self.assertRaises(ValueError, r.restore, self.path, tag, tasks, tasks)
        path.write_bytes(r.encode(record)[:-2])
        self.assertRaises(ValueError, r.restore, self.path, tag, tasks, tasks)

    @unittest.skipIf(
        numpy is None or numpy.__version__ != "2.3.5",
        "requires the pinned science runtime",
    )
    def test_reference_tables(self):
        jobs = r.make_jobs()
        want = r.targets()
        self.assertEqual([len(v) for v in jobs.values()], [64, 384, 256, 512])
        self.assertEqual(len(want["certificates"]), 512)
        for sample, amount in [("evaluation", 32), ("replication", 16)]:
            raw = want[sample]
            rows = [line.decode().strip().split(",") for line in raw[1:]]
            cached = {
                i: rows[i * amount : (i + 1) * amount] for i in range(len(jobs[sample]))
            }
            for i, row in cached.items():
                r.validate(sample, i, row, want)
            r.confirm(sample, cached, jobs[sample])
            cached[1][0][-1] = "-1"
            self.assertRaises(ValueError, r.validate, sample, 1, cached[1], want)
            self.assertRaises(ValueError, r.confirm, sample, cached, jobs[sample])
        complete = r.confirm(
            "certificates", dict(enumerate(want["certificates"])), jobs["certificates"]
        )
        self.assertEqual(
            complete,
            json.loads((r.ROOT / "results/certificates.json").read_bytes())[
                "root_sha256"
            ],
        )

    @unittest.skipIf(
        numpy is None or numpy.__version__ != "2.3.5",
        "requires the pinned science runtime",
    )
    def test_status_is_read_only(self):
        args = argparse.Namespace(name="sim", workers=1, status=True, limit=None)
        with patch.object(r, "BUILD", self.path), redirect_stdout(StringIO()) as output:
            self.assertRaises(ValueError, r.run, args)
            folder = r.workspace("sim")
            self.assertFalse(folder.exists())
            with r.exclusive(folder):
                tag = r.enrollment(folder, r.identity(), True)
                data = r.targets()["certificates"][1]
                r.atomic(
                    folder / "certificates-001.part",
                    r.encode(r.envelope(tag, "certificates", 1, data)),
                )
                r.run(args)
                self.assertIn("certificates 1/512", output.getvalue())
            self.assertFalse((folder / "complete.json").exists())
            r.atomic(folder / "complete.json", b"{}\n")
            with self.assertRaisesRegex(ValueError, "missing completed batch"):
                r.run(args)
