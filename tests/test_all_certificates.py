"""Controls for replaying the full simulation corpus with the streaming checker."""

import csv
import hashlib
import json
import tempfile
import unittest
from itertools import islice
from pathlib import Path
from unittest.mock import patch

try:
    import numpy  # noqa: F401
except ImportError as exc:
    raise unittest.SkipTest("recorded simulations use NumPy") from exc

from scripts import all_certificates as ac


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = list(ac.batches())
        cls.inputs = ac.sources()

    def setUp(self):
        (ac.ROOT / "build").mkdir(exist_ok=True)
        self.folder = tempfile.TemporaryDirectory(
            dir=ac.ROOT / "build", ignore_cleanup_errors=True
        )
        self.addCleanup(self.folder.cleanup)
        self.scratch = Path(self.folder.name)

    def test_primary_choice_and_minute_grid(self):
        key, rows = self.groups[0]
        records = list(islice(ac.day(241007, 0, "basic", "reference", 32), 1))
        with patch.object(ac, "day", return_value=records):
            good = ac.run_batch((self.scratch, key, rows[:1]))
            self.assertEqual(good[4], 13)
            self.assertEqual(good[5], 0)
            self.assertEqual(
                good[6],
                sum(int(rows[0][n]) for n in ac.METHODS if n != "minute_looks")
                + int(rows[0]["minute_looks"]) // 60,
            )
            bad = dict(rows[0], constant_adapt_changes="1000")
            with self.assertRaisesRegex(ValueError, "choices mismatch"):
                ac.run_batch((self.scratch, key, [bad]))

    def test_replication_timeout_and_calibration(self):
        with ac.REPEAT.open() as f:
            records = list(csv.DictReader(f))
        # The same model input times out at the endpoint and crosses at an early look.
        row = records[295]
        key = ("replication", "basic", "reference", 295)
        self.assertEqual(row["paper_endpoint"], "0")
        self.assertEqual(row["paper_stop"], "77")
        self.assertEqual(ac.run_batch((self.scratch, key, [row]))[4:6], [5, 1])
        with self.assertRaisesRegex(ValueError, "stop mismatch"):
            ac.run_batch((self.scratch, key, [dict(row, paper_endpoint="120")]))
        with self.assertRaisesRegex(ValueError, "replication history"):
            ac.run_batch((self.scratch, key, [dict(row, calibration_digest="1" * 64)]))

    def test_coverage(self):
        self.assertEqual(len(self.groups), 512)
        sizes = [ac.measures(*g) for g in self.groups]
        self.assertEqual(sum(g[0] for g in sizes[:384]), 159744)
        self.assertEqual(sum(g[0] for g in sizes[384:]), 20480)
        self.assertEqual(
            self.groups[-1][0], ("replication", "bounded", "reference", 2016)
        )

    def test_bound_order_and_counts(self):
        sample = self.groups[:2]
        receipt = [
            [
                *key,
                *ac.measures(key, rows),
                hashlib.sha256(ac.check.canonical(key)).hexdigest(),
            ]
            for key, rows in sample
        ]
        one = ac.summary(self.inputs, sample, receipt)
        altered = json.loads(json.dumps(receipt))
        altered[0][-1] = "0" * 64
        two = ac.summary(self.inputs, sample, altered)
        self.assertNotEqual(one["root_sha256"], two["root_sha256"])
        for bad in [
            receipt[::-1],
            receipt[:-1],
            receipt + receipt,
            [[*receipt[0][:4], 415, *receipt[0][5:]], receipt[1]],
        ]:
            with self.assertRaises(ValueError):
                ac.summary(self.inputs, sample, bad)
