"""An incomplete start cannot turn into a replacement observation."""

import json
import unittest
from unittest.mock import patch

from scripts import interruption as it


class Interruption(unittest.TestCase):
    def test_omitted_run_and_unavailable_comparison(self):
        data = it.study.unpack(it.ARCHIVE)
        record = json.loads(it.SOURCE.read_bytes())
        it.validate(record, data)
        self.assertEqual(10543, record["frames"])
        self.assertEqual(52_715_000, record["slots"])
        self.assertEqual(2_003_170_000, record["raw_bytes"])
        missing = [
            (row["name"], i)
            for row in data["conditions"]
            for i, entry in enumerate(row["rows"])
            if entry.get("incomplete")
        ]
        self.assertEqual(missing, [("timeout", 2)])
        with self.assertRaises(ValueError):
            it.validate(dict(record, frames=12000), data)
        data["conditions"][2]["summary"]["pairs"][1] = {"publication_saving_ns": [0, 0]}
        with self.assertRaises(ValueError):
            it.validate(record, data)

    def test_exact_sequence_and_raw_identity(self):
        chunk = b"x" * it.BYTES
        hist = [1250] * 4 + [0] * 28
        row = it.c.encode(
            {
                "choice": 0,
                "first": 0,
                "counts": hist,
                "packed_sha256": it.c.digest(chunk),
            }
        )
        with patch.object(
            it.study,
            "references",
            return_value={"timeout": {"tape": {"input_sha256": "digest"}}},
        ):
            direct = it.summary([(chunk, hist, row)])
            self.assertEqual(direct, it.summary([(chunk, hist, None)]))
            self.assertEqual(direct["trace_sha256"], it.c.digest(row))
            self.assertEqual(direct["raw_sha256"], it.c.digest(chunk))
            for malformed in [
                (chunk[:-1], hist, row),
                (b"y" * it.BYTES, hist, row),
                (chunk, hist, row.replace(b'"first":0', b'"first":5000')),
                (chunk, hist[1:] + [1], None),
            ]:
                with self.assertRaises(ValueError):
                    it.summary([malformed])
            with self.assertRaises(ValueError):
                it.summary([(chunk, hist, row)] * 2)
            with self.assertRaises(ValueError):
                it.summary([])


if __name__ == "__main__":
    unittest.main()
