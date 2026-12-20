"""Target binding, file integrity and fail-closed behaviour for NIST metadata."""

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import nist_2024 as n


def sample(body=b"not a recording"):
    key = "ark:/88434/" + n.ITEM
    return {
        "@id": key,
        "ediid": key,
        "@type": ["nrdp:DataPublication"],
        "doi": "doi:10.18434/" + n.ITEM,
        "version": "control",
        "components": [
            {
                "@type": ["nrdp:DataFile"],
                "filepath": "control.csv",
                "downloadURL": "https://data.nist.gov/od/ds/" + key + "/control.csv",
                "size": len(body),
                "checksum": {
                    "algorithm": {"tag": "sha256"},
                    "hash": hashlib.sha256(body).hexdigest(),
                },
            }
        ],
    }


def read(obj):
    return n.inventory(json.dumps(obj).encode())


class Response(io.BytesIO):
    status = 200


class Catalog(unittest.TestCase):
    def test_wrong_record(self):
        for field in ["@id", "ediid", "doi"]:
            obj = sample()
            obj[field] = obj[field].replace("4322", "3331")
            with self.assertRaisesRegex(ValueError, "wrong DOI"):
                read(obj)
        with self.assertRaisesRegex(ValueError, "duplicate metadata"):
            n.inventory(b'{"doi":0,"doi":1}')

    def test_incomplete_inventory(self):
        for replacement in [
            "https://example.com/x",
            "http://data.nist.gov/",
            "https://data.nist.gov:8443/x",
            "https://data.nist.gov/od/ds/ark:/88434/mds2-4322/../control.csv",
            "https://data.nist.gov/od/ds/ark:/88434/mds2-4322/%2E%2E/control.csv",
        ]:
            v = sample()
            v["components"][0]["downloadURL"] = replacement
            self.assertEqual(read(v)["unsupported_components"], [0])
        v = sample()
        del v["components"][0]["checksum"]
        self.assertEqual(read(v)["objects"], [])
        v = sample()
        v["components"] *= 2
        with self.assertRaisesRegex(ValueError, "duplicate file"):
            read(v)

    def test_verified_then_reused_without_network(self):
        data = b"ordered byte control"
        info = read(sample(data))["objects"][0]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            root = Path(d)
            dst = root / info["sha256"]
            for bad in [data[:-1], data + b"x", data[::-1]]:
                with (
                    patch.object(n, "public", return_value=Response(bad)),
                    self.assertRaises(ValueError),
                ):
                    n.acquire(root, info)
                self.assertFalse(dst.exists())
            with patch.object(n, "public", return_value=Response(data)) as fetch:
                n.acquire(root, info)
                n.acquire(root, info)
                self.assertEqual(fetch.call_count, 1)
                self.assertEqual(dst.read_bytes(), data)
                dst.write_bytes(data[::-1])
                with self.assertRaisesRegex(ValueError, "existing object"):
                    n.acquire(root, info)
                self.assertEqual(dst.read_bytes(), data[::-1])

    def test_distinct_terminal_calendar_lengths(self):
        for days, basic, bounded in [(474, 232, 116), (420, 205, 103)]:
            options = [
                k
                for k in range(10, days)
                if (days - k + 1) // 2 == basic and (days - k + 3) // 4 == bounded
            ]
            self.assertEqual(options, [10, 11])
