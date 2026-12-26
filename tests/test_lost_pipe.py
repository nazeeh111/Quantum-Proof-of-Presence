"""Mutation controls for the two interrupted receipt commitments."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from qpv.core import parse
from scripts import lost_pipe as log


class Lost(unittest.TestCase):
    def test_precise_commitments(self):
        for name, (_, revision, _, index, head, errors) in log.SPECS.items():
            binding = parse(log.pin(name).read_bytes())
            self.assertEqual(binding["frozen_sha"], revision)
            self.assertEqual(binding["index"], int(index))
            self.assertEqual(binding["diagnostic_sha256"], errors)
            self.assertEqual(binding["enrolled_sha256"], head)
            self.assertEqual(
                binding["partial_sha256"], log.PARTIAL if name == "serial" else {}
            )
            self.assertEqual(binding["status"], "unknown on all arms")
            self.assertEqual(len(binding["settled_prefix_sha256"]), 64)

    def test_restored_outcome_and_changed_history(self):
        # A short artificial prefix checks the refusal paths independently of
        # private logs or the clock results of later enrollments.
        item = {"index": 1, "interrupted": True, "settled": 12, "arms": {}}
        marker = log.digest(log.wire({"index": 1}))
        spec = {"paired": (None, "rev", None, "001", marker, {"s": "pin"})}
        x = {"registration": {"control": None}, "records": [{"x": 0}, item]}
        with patch.object(log, "SPECS", spec):
            base = log.commitment("paired", x)
            for changed in ({"interrupted": False}, {"arms": {"s": {}}}, {"index": 0}):
                with self.assertRaises(ValueError):
                    log.commitment(
                        "paired", dict(x, records=[{}, dict(item, **changed)])
                    )
            y = deepcopy(x)
            y["records"][0]["x"] = 1
            self.assertNotEqual(log.commitment("paired", y), base)
            x["records"].append({"x": 2})
            self.assertEqual(log.commitment("paired", x), base)
