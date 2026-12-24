"""Public, offline reconciliation of historical workloads and actual enrollments."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

if os.name == "posix":
    from scripts import recorded_replay as replay


@unittest.skipUnless(os.name == "posix", "POSIX service archive")
class RecordedDecisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = replay.ROOT / "build"
        work.mkdir(exist_ok=True)
        temp = TemporaryDirectory(dir=work, ignore_cleanup_errors=True)
        cls.addClassCleanup(temp.cleanup)
        cls.dest = Path(temp.name) / "issued"
        cls.decisions, cls.report = replay.audit(cls.dest)

    def test_all_five_references_and_loss(self):
        self.assertEqual(self.report["n"], 608)
        self.assertTrue(self.report["qualifies"])
        self.assertEqual(
            {k: x["consumed"] for k, (_, x) in self.decisions.items()},
            {
                "paper_stop": 7750000,
                "paper_endpoint": 60000000,
                "range_adapt": 5750000,
                "range_fixed": 5750000,
                "constant_ns_tuned": 6500000,
                "timeout": 60000000,
            },
        )
        for name, (old, projection) in self.decisions.items():
            self.assertEqual(
                projection["status"], "TIMEOUT" if name == "timeout" else "CROSSING"
            )
            self.assertEqual(projection["plan"]["evidence"], "binned-replay")
            self.assertNotEqual(old["plan_sha256"], projection["plan_sha256"])
            self.assertNotEqual(old["chain_sha256"], projection["chain_sha256"])
            self.assertEqual(projection["risk_denominator"], 1 << 64)
            self.assertEqual(projection["max_total_standard_robustness"], 480)

    def test_consistent_changes_to_reported_decisions_do_not_suffice(self):
        for kind, key, bad in (
            ("endpoint", "frames", 1),
            ("stopped", "status", "TIMEOUT"),
            ("timeout", "status", "CROSSING"),
            ("stopped", "raw_sha256", "0" * 64),
        ):
            with self.subTest(kind=kind, key=key):
                obj = replay.released_service()
                for label in ("endpoint", "cold") if kind == "endpoint" else (kind,):
                    obj["profile"]["expected"][label][key] = bad
                    for row in obj["data"][label]:
                        for rec in row["services"].values():
                            rec[key] = bad
                with self.assertRaisesRegex(ValueError, "wrong recorded workload"):
                    replay.check_identities(obj, self.decisions)

    def test_partial_receipt_checks_and_no_replacement(self):
        obj = replay.released_service()
        part = {
            r["index"]: r["services"]
            for r in obj["data"]["endpoint"]
            if r["interrupted"]
        }
        self.assertEqual(
            {k: sorted(v) for k, v in part.items()}, {341: [], 362: ["projected"]}
        )
        part[362]["projected"]["trace_sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "different delivery"):
            replay.check_identities(obj, self.decisions)
        with self.assertRaises(FileExistsError):
            replay.audit(self.dest)

    def test_archive_pin_checked_before_inflation(self):
        import gzip

        data = (replay.ROOT / "results/packed-study.json.gz").read_bytes()
        p = self.dest.parent / "wrong.gz"
        p.write_bytes(data + gzip.compress(b""))
        self.assertEqual(gzip.decompress(data), gzip.decompress(p.read_bytes()))
        with self.assertRaisesRegex(ValueError, "release digest"):
            replay.released_service(p)

    def test_every_slot_retained_by_loss_control(self):
        rows = replay.counts()
        self.assertEqual(len(rows["zero"]), 240)
        for blank, measured in zip(rows["zero"], rows["recorded"], strict=True):
            self.assertEqual(sum(blank), 250_000)
            self.assertFalse(any(blank[4:]))
            self.assertEqual(blank[:4], [sum(measured[j::4]) for j in range(4)])
