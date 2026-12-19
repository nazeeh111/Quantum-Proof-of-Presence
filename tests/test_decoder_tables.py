"""The timing comparison must retain slow runs, reversed order and timeouts."""

import copy
import os
import unittest


@unittest.skipUnless(os.name == "posix", "timed station study is POSIX only")
class DecoderComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from scripts import decoder_tables as dt

        cls.study = dt
        cls.data = dt.read(dt.SOURCE.read_bytes())

    def test_sign_and_medians(self):
        a, b = self.data["conditions"]
        self.assertEqual({x["result"]["status"] for x in a["runs"]}, {"CROSSING"})
        self.assertEqual({x["result"]["status"] for x in b["runs"]}, {"TIMEOUT"})
        for case in (a, b):
            values = self.study.paired(case["runs"], "elapsed_ns")
            self.assertEqual(
                self.study.paired(case["runs"][::-1], "elapsed_ns"), values[::-1]
            )
            for group in self.study.prepared(case):
                self.assertTrue(group["span"][0] <= group["median"] <= group["span"][1])
                self.assertTrue(0 <= group["wins"] <= 12)
        self.assertEqual(
            self.study.paired(a["runs"], "elapsed_ns"), [4875762876, 84926133126]
        )
        self.assertEqual(
            self.study.paired(b["runs"], "elapsed_ns"), [92318427208, 12296203500]
        )
        self.assertEqual(self.study.markdown(self.data), self.study.OUT.read_text())

    def test_incomplete_or_forged_times(self):
        for mutation in (
            "omit",
            "order",
            "time",
            "type",
            "receipt",
            "digest",
            "source",
            "timeout",
            "extra",
        ):
            with self.subTest(mutation=mutation):
                d = copy.deepcopy(self.data)
                case = d["conditions"][1]
                rows = case["runs"]
                if mutation == "omit":
                    rows.pop(1)
                if mutation == "order":
                    rows.reverse()
                    rows[0], rows[1] = rows[1], rows[0]
                if mutation == "time":
                    rows[2]["stages"]["collection"]["elapsed_ns"] = (
                        rows[2]["elapsed_ns"] + 1
                    )
                if mutation == "type":
                    case["prepared"][0]["native"]["cpu_ns"] = True
                if mutation == "receipt":
                    rows[3]["result"]["certificate"] = "a" * 64
                if mutation == "digest":
                    case["prepared"][4]["result_sha256"] = "zzz"
                if mutation == "source":
                    d["inputs"]["station.py"] = "b" * 64
                if mutation == "timeout":
                    case["tape"]["consumed"] -= 5000
                raw = self.study.encode(d) + (b"\n" if mutation == "extra" else b"")
                with self.assertRaises(ValueError):
                    self.study.read(raw)


if __name__ == "__main__":
    unittest.main()
