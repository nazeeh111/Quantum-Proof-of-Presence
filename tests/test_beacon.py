"""Transfer provenance tests. No external requests or republished pulse contents."""

import base64
import copy
import importlib.util
import json
import unittest
from datetime import datetime, timedelta
from hashlib import sha3_512
from pathlib import Path

from scripts import beacon_proof as bp

ROOT = Path(__file__).resolve().parents[1]


class Beacon(unittest.TestCase):
    def test_cid_and_encoding(self):
        self.assertEqual(
            bp.cbor({"/": bp.CURBY}), b"\xd8\x2a\x58\x45\x00" + bp.cid_bytes(bp.CURBY)
        )
        for obj, enc in [
            (True, "f5"),
            (False, "f4"),
            (None, "f6"),
            (23, "17"),
            (24, "1818"),
            (256, "190100"),
            (-1, "20"),
            (1.5, "fb3ff8000000000000"),
            ({"/": {"bytes": "AAE"}}, "420001"),
            ({"aa": [0], "z": True}, "a2617af56261618100"),
        ]:
            self.assertEqual(bp.cbor(obj), bytes.fromhex(enc))
        for bad in (
            float("inf"),
            float("nan"),
            {"/": bp.BELL, "k": 1},
            {"/": "x"},
            {"/": {"bytes": "AB"}},
            2**65,
        ):
            self.assertRaises(ValueError, bp.cbor, bad)
        self.assertRaises(ValueError, bp.cid_bytes, bp.BELL.upper())
        self.assertRaises(ValueError, bp.distinct, [("link", 0), ("link", 0)])
        self.assertRaises(ValueError, bp.mix, {"mixins": []}, bp.BELL)

    def test_recorded_commitments(self):
        r = json.loads((ROOT / "results/beacon.json").read_bytes())
        self.assertEqual(r["pins"], {"CURBy-Q": bp.CURBY, "Bell": bp.BELL})
        self.assertEqual([v["round"] for v in r["rows"]], list(range(28293, 28298)))
        self.assertEqual(r["chain_records"] + r["curby_pulses"] + r["bell_pulses"], 27)
        self.assertEqual(
            [k for row in r["rows"] for k in row["curby_indices"]],
            list(range(84632, 84647)),
        )
        self.assertEqual(
            [k for row in r["rows"] for k in row["bell_indices"]],
            list(range(59304, 59314)),
        )
        digests = set()
        for row in r["rows"]:
            self.assertEqual(len(bytes.fromhex(row["data_sha3_512"])), 64)
            for cid in row["curby_cids"] + row["bell_cids"]:
                digests.add(bp.cid_bytes(cid))
            self.assertEqual(
                row["request_to_queued_ms"] + row["queued_to_result_ms"],
                row["request_to_result_ms"],
            )
            self.assertEqual(
                row["request_to_result_ms"]
                + row["result_to_precommit_ms"]
                + row["precommit_to_release_ms"],
                row["request_to_release_ms"],
            )
        self.assertEqual(len(digests), 25)
        t = datetime.fromisoformat("2025-08-22T18:36:39.761+00:00")
        self.assertRaises(ValueError, bp.milliseconds, t, t)
        self.assertRaises(ValueError, bp.milliseconds, t, t + timedelta(microseconds=1))

    @unittest.skipUnless(
        importlib.util.find_spec("cryptography"), "optional signed beacon checks"
    )
    def test_altered_pulse(self):
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding, rsa

        def url(x):
            return base64.urlsafe_b64encode(x).decode().rstrip("=")

        def address(data):
            body = b"\x01\x71\x14\x40" + sha3_512(bp.cbor(data)).digest()
            return "b" + base64.b32encode(body).decode().rstrip("=").lower()

        signer = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        key = signer.public_key()
        body = {
            "chain": {"/": bp.BELL},
            "links": [{"/": bp.CURBY}],
            "index": 2,
            "payload": {"status": 0},
        }
        head = url(b'{"alg":"RS256"}') + "." + url(bp.multihash(body))
        sig = signer.sign(head.encode(), padding.PKCS1v15(), hashes.SHA256())
        data = {"content": body, "signature": head + "." + url(sig)}
        cid = address(data)
        packet = {"cid": {"/": cid}, "data": data}
        self.assertEqual(
            bp.checked_pulse(packet, cid, bp.BELL, key, (1, bp.CURBY)), (body, (2, cid))
        )
        for prior in ((0, bp.CURBY), (1, bp.BELL)):
            with self.assertRaisesRegex(ValueError, "predecessor"):
                bp.checked_pulse(packet, cid, bp.BELL, key, prior)
        with self.assertRaisesRegex(ValueError, "chain membership"):
            bp.checked_pulse(packet, cid, bp.CURBY, key, None)
        corrupt = copy.deepcopy(packet)
        corrupt["data"]["content"]["payload"]["status"] = 1
        with self.assertRaisesRegex(ValueError, "record digest"):
            bp.verify(corrupt, cid, key)
        altered = address(corrupt["data"])
        corrupt["cid"]["/"] = altered
        with self.assertRaisesRegex(ValueError, "signed digest"):
            bp.verify(corrupt, altered, key)
        # Recompute the payload hash and record address without touching the signature.
        h, _, s = data["signature"].split(".")
        corrupt["data"]["signature"] = (
            h + "." + url(bp.multihash(corrupt["data"]["content"])) + "." + s
        )
        altered = address(corrupt["data"])
        corrupt["cid"]["/"] = altered
        self.assertRaises(InvalidSignature, bp.verify, corrupt, altered, key)
        self.assertRaises(ValueError, bp.chain_key, packet, cid)
