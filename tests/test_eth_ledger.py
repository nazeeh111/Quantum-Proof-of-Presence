"""Check the standalone reader on published clocks, with negative controls."""

import copy
import unittest

from scripts import eth_ledger as ledger


class Published(unittest.TestCase):
    def test_all_ranks(self):
        args = ledger.load()
        stats = ledger.check(*args)
        expected = {
            "warm": 472_561_395,
            "ready": -392_985_757,
            "cold": 44_905_054,
            "disk": -381_417_910,
        }
        self.assertEqual({k: v["margin_ns"] for k, v in stats.items()}, expected)
        for mode, entry in stats.items():
            self.assertTrue(all(m * expected[mode] > 0 for m in entry["drop_one_ns"]))

    def test_bad_receipts_do_not_contribute(self):
        raw, summary, data, keys = ledger.load()
        for error in [
            "early",
            "overlap",
            "duration",
            "omitted",
            "changed rank",
            "miscount",
            "wrong plan",
        ]:
            a = copy.deepcopy(raw)
            b = copy.deepcopy(summary)
            x = a["rows"][0]["arms"]
            if error == "early":
                x["reference"]["test"][0][2] = 19_999_999
            elif error == "overlap":
                x["adaptive"]["start"] = 0
            elif error == "duration":
                x["forecast"]["receipt"] = 1
            elif error == "omitted":
                a["rows"].pop()
            elif error == "changed rank":
                b["panels"]["warm"]["arms"]["reference"]["target_ns"][0] -= 1
            elif error == "miscount":
                b["panels"]["warm"]["arms"]["locked"]["steps"][-1][1] = 19
            else:
                x["forecast"]["plan_sha256"] = "0" * 64
            with self.subTest(error=error), self.assertRaises(ValueError):
                ledger.check(a, b, data, keys)
