"""Controls for the offline audit, using the published receipts and toy boundaries."""

import copy
import gzip
import json
import sys
import unittest
from unittest.mock import patch

from scripts import compact_audit as c


def row(t, interrupted=False, status="CROSSING"):
    return {
        "interrupted": interrupted,
        "arms": {"x": {"receipt_ns": t, "utc_elapsed_ns": t, "status": status}},
    }


class Compact(unittest.TestCase):
    def test_boundaries(self):
        # Duplicate returns share a jump. A partial return only adds possibility
        # from zero, while a checked timeout never contributes.
        group = [row(10_000_000)] * 2 + [row(2, True), row(4, status="TIMEOUT")]
        self.assertEqual(
            c.sweep(group, "x"),
            [[0, 0, 1], [8_999_000, 0, 3], [11_001_000, 2, 3]],
        )
        self.assertEqual(c.sweep([row(0)], "x"), [[0, 0, 1], [1_000_000, 1, 1]])

    def test_counts_are_typed(self):
        for value in (True, 1.0, 2):
            with self.assertRaises(ValueError):
                c.same([[0, 0, value]], [[0, 0, 1]], "altered count")

    @classmethod
    def setUpClass(cls):
        cls.archive = c.study_report.OUT.read_bytes()
        cls.page = json.loads(
            cls.archive.split(b"\nconst DATA=", 1)[1].split(b";\n", 1)[0]
        )

    def test_closed_march_steps_and_partial_receipts(self):
        count = 0
        for name in c.MARCH:
            paths = c.march_steps(name)
            self.assertEqual(paths, self.page["curves"][name])
            count += sum(len(v) for v in paths.values())
        self.assertEqual(count, 4029)
        with gzip.open(c.ROOT / "results/triples.json.gz") as stream:
            rows = json.load(stream)["records"]
        self.assertTrue(rows[95]["interrupted"])
        arm = c.ledger.ADAPT
        self.assertIn(arm, rows[95]["arms"])
        expected = self.page["curves"]["triples"][arm]
        rows[95]["interrupted"] = False
        self.assertNotEqual(c.sweep(rows, arm), expected)

    def test_explorer_checks_claims_as_well_as_curves(self):
        # Rebuild each changed page including its new script integrity digest.
        # Even a consistent web page must agree with the source observations.
        c.compare_explorer(self.page, self.archive)
        triples = ["panels", "triples"]
        service = triples + ["arms", c.ledger.ADAPT]
        costs = service + ["complete_pair_costs", "stage_totals_ns"]
        for path in (
            ["tests", "paired", "qualifies"],
            *([scope, "prior", "qualifies"] for scope in ("five", "six", "seven")),
            triples + ["march", "qualified"],
            triples + ["march", "misses"],
            triples + ["n"],
            service + ["unresolved"],
            service + ["target_acceptance_ns", 0],
            costs + ["startup"],
            ["curves", "triples", c.ledger.ADAPT, 0, 2],
        ):
            with self.subTest(path=path):
                modified = copy.copy(self.page)
                leaf = modified
                for key in path[:-1]:
                    leaf[key] = copy.copy(leaf[key])
                    leaf = leaf[key]
                old = leaf[path[-1]]
                leaf[path[-1]] = not old if type(old) is bool else old + 1
                changed = c.study_report.build(modified)
                with self.assertRaisesRegex(ValueError, "different delivery explorer"):
                    c.compare_explorer(self.page, changed)
        with self.assertRaises(ValueError):
            c.compare_explorer(self.page, self.archive + b"\nconst DATA={};\n")

    def test_reject_other_modes_before_execution(self):
        for args in (["--fetch"], ["--full"], ["--all-checks"], ["--workbook"]):
            with (
                patch.object(sys, "argv", ["compact", *args]),
                patch.object(c.subprocess, "run") as execute,
                patch("sys.stderr"),
            ):
                with self.assertRaises(SystemExit) as err:
                    c.main()
                self.assertEqual(err.exception.code, 2)
                execute.assert_not_called()
