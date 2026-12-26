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
    def test_direct_rmm_preserves_the_entire_response(self):
        obj = sample()
        envelope = {"ResultData": [obj], "ResultCount": 1, "Metrics": {}}
        blob = json.dumps(envelope).encode()
        result = n.inventory(blob, rmm=True)
        self.assertEqual(result["metadata_sha256"], hashlib.sha256(blob).hexdigest())
        self.assertEqual(result["objects"], read(obj)["objects"])
        self.assertEqual(n.provenance(False, "p", False, rmm=True)["source"], n.RMM)
        self.assertEqual(
            n.provenance(True, "p", True, rmm=True)["source"], "local copy"
        )
        for patch_ in (
            {"ResultCount": True},
            {"ResultCount": 2},
            {"ResultData": []},
            {"ResultData": [obj, obj]},
            {"ResultData": [None]},
            {"httpStatus": "404"},
            {"message": "not found"},
            {"ResultData": [dict(obj, status="withdrawn")]},
            {"ResultData": [dict(obj, doi="doi:10.18434/mds2-3331")]},
        ):
            with self.subTest(fields=patch_.keys()), self.assertRaises(ValueError):
                n.inventory(json.dumps({**envelope, **patch_}).encode(), rmm=True)
        with self.assertRaisesRegex(ValueError, "RMM record"):
            n.inventory(b'{"message":"Record not found","httpStatus":"404"}', rmm=True)
        with self.assertRaisesRegex(ValueError, "duplicate metadata"):
            n.inventory(b'{"ResultCount":1,"ResultCount":1}', rmm=True)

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

    def test_known_nerdm_sidecar_shape(self):
        v = sample()
        v.update(status="available", accessLevel="public")
        obj = v["components"][0]
        obj["@id"] = "cmps/control.csv"
        checksum = obj["checksum"]["hash"]
        txt = {
            "@id": "cmps/control.csv.sha256",
            "@type": [
                "nrdp:ChecksumFile",
                "nrdp:DownloadableFile",
                "dcat:Distribution",
            ],
            "filepath": "control.csv.sha256",
            "downloadURL": obj["downloadURL"] + ".sha256",
            "describes": "cmps/control.csv",
            "algorithm": {"tag": "sha256"},
            "checksum": {
                "algorithm": {"tag": "sha256"},
                "hash": hashlib.sha256(checksum.encode("ascii")).hexdigest(),
            },
            "size": 64,
            "valid": True,
        }
        v["components"].insert(0, txt)
        self.assertEqual(read(v)["objects"][0]["sha256"], checksum)
        for k, val in (
            ("describes", "cmps/other.dat"),
            ("valid", False),
            ("size", 65),
            ("@type", ["nrdp:ChecksumFile", "nrdp:DataFile"]),
            ("checksum", obj["checksum"]),
        ):
            with self.subTest(field=k), self.assertRaises(ValueError):
                read({**v, "components": [obj, {**txt, k: val}]})
        with self.assertRaises(ValueError):
            read({**v, "components": [txt]})

    def test_inconsistent_publication_types_and_resource_state(self):
        v = sample()
        for k, x in [
            ("@type", "other:nrdp:DataPublicationControl"),
            ("accessLevel", "non-public"),
            ("status", "withdrawn"),
            ("valid", False),
        ]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                read({**v, k: x})
        primary = v["components"][0]
        for k, x in [
            ("@type", ["nrdp:DataFile", "nrdp:Subcollection"]),
            ("@id", "cmps/other.csv"),
            ("status", "invalid"),
            ("accessLevel", "non-public"),
        ]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                read({**v, "components": [{**primary, k: x}]})
        for x in ["%252e%252e/control.csv", "%00", "%rr", "bad\tcontrol.csv"]:
            with self.assertRaises(ValueError):
                n.target(primary["downloadURL"].replace("control.csv", x), v["@id"])

    def test_local_snapshot_is_distinct_from_https(self):
        import contextlib
        import sys

        data = json.dumps(sample()).encode()
        pin = hashlib.sha256(data).hexdigest()
        with (
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            root = Path(d)
            loc = root / "private.json"
            loc.write_bytes(data)
            cmd = ["inventory", str(root), "--metadata", str(loc)]
            with (
                patch.object(sys, "argv", cmd + ["--pin", "0" * 64]),
                self.assertRaisesRegex(ValueError, "metadata drift"),
            ):
                n.main()
            self.assertFalse((root / pin).exists())
            with (
                patch.object(sys, "argv", cmd),
                patch.object(n, "public", side_effect=AssertionError),
            ):
                n.main()
            snap = root / pin
            before = (snap / "origin-local.json").read_bytes()
            self.assertEqual(json.loads(before), n.provenance(True, pin, False))
            self.assertNotIn(b"private.json", before)
            with (
                patch.object(sys, "argv", cmd[:2] + ["--pin", pin]),
                patch.object(n, "public", return_value=Response(data)),
            ):
                n.main()
            self.assertEqual(
                json.loads((snap / "origin-nist-pinned.json").read_bytes()),
                n.provenance(False, pin, True),
            )
            self.assertEqual(before, (snap / "origin-local.json").read_bytes())
            self.assertEqual(data, (snap / "nerdm.json").read_bytes())
