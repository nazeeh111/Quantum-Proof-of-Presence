"""Independent inventory arithmetic, release clocks and optional source controls."""

import importlib.util
import json
import unittest
from datetime import datetime, timedelta
from hashlib import sha256
from unittest.mock import patch

from scripts import reserved_curby as d
from scripts import reserved_proof as s

FOLDER = d.ROOT / "raw" / "reserved-curby"


class Separated(unittest.TestCase):
    def test_whole_file_clocks_and_coverage(self):
        recorded = json.loads(d.OUT.read_bytes())
        report = json.loads(s.OUT.read_bytes())
        pins = d.pins()
        self.assertEqual(report["anchors"], [s.CURBY, s.BELL])
        origin = datetime.fromisoformat(pins[1]["requested_utc"].replace("Z", "+00:00"))
        release = {}
        signed_ids = []
        for pin, raw, proof in zip(
            pins, recorded["files"], report["segments"], strict=True
        ):
            i = pin["round"]
            self.assertEqual((raw["round"], proof["round"]), (i, i))
            self.assertEqual(raw["sha3_512"], proof["sha3_512"])
            self.assertEqual(raw["total_slots"], raw["unused"] + 15_000_000)
            left, right, both = raw["unused_clicks"]
            self.assertTrue(
                0 <= both <= min(left, right) and left + right - both <= raw["unused"]
            )
            stages = (
                ["request", "queued"]
                + (["status"] if i == 26000 else [])
                + ["result", "precommit", "randomness"]
            )
            self.assertEqual(stages, proof["order"])
            self.assertEqual(len(stages), len(proof["cids"]))
            signed_ids.extend(proof["cids"])
            ids = proof["indices"]
            self.assertEqual(len(stages), len(ids))
            self.assertEqual(ids[-2:], [ids[0] + 1, ids[0] + 2])
            self.assertEqual(ids[1:-2], list(range(ids[1], ids[1] + len(ids) - 3)))
            t = datetime.fromisoformat(pin["requested_utc"].replace("Z", "+00:00"))
            times = [t]
            for gap in proof["gaps_ms"]:
                self.assertGreater(gap, 0)
                t += timedelta(milliseconds=gap)
                times.append(t)
            self.assertEqual(len(times), len(stages))
            for when, field in zip(
                times[-2:], ("precommitted", "released"), strict=True
            ):
                self.assertEqual(
                    when,
                    datetime.fromisoformat(pin[field + "_utc"].replace("Z", "+00:00")),
                )
            release[i] = times[-1] - origin
        self.assertEqual(len(set(signed_ids)), 26)
        for cid in signed_ids:
            s.b.cid_bytes(cid)
        self.assertEqual(sum(f["unused"] for f in recorded["files"]), 1053453)
        self.assertIs(recorded["fallback"], False)
        expected = {
            "paper_endpoint": 240,
            "paper_stop": 20,
            "constant_ns_tuned": 17,
            "range_adapt": 15,
            "range_fixed": 15,
        }
        self.assertEqual(set(expected), set(recorded["decisions"]))
        for name, n in expected.items():
            result = recorded["decisions"][name]
            self.assertEqual(result["status"], "CROSSING")
            self.assertEqual(result["packets"], n)
            self.assertEqual(result["consumed"], n * 250000)
            source = pins[1 + (n - 1) // 60]["round"]
            self.assertEqual(source, result["last_round"])
            self.assertEqual(
                release[source], timedelta(milliseconds=result["whole_file_offset_ms"])
            )
        self.assertEqual(
            sha256(d.OUT.read_bytes()).hexdigest(),
            "7121bd2e5e64d7b0ecd7988dd42827b2f8f2ed31ad2a5be4523f68ebac0cec4e",
        )

    @unittest.skipUnless(
        (FOLDER / "bell-26000-2.json").exists()
        and importlib.util.find_spec("cryptography"),
        "local signed archive required",
    )
    def test_active_status_and_raw_commitment(self):
        challenge(FOLDER)


def challenge(folder):
    """Exercise an actual extra message and damaged copies in memory only."""
    keys = {
        chain: s.b.chain_key(
            json.loads(
                (folder.parent / "beacon" / (name + "-chain.json")).read_bytes()
            ),
            chain,
        )
        for name, chain in [("curbyq", s.CURBY), ("bell", s.BELL)]
    }
    e = d.pins()[-1]
    want = json.loads(s.OUT.read_bytes())["segments"][-1]
    case = unittest.TestCase()
    case.assertEqual(s.segment(folder, e, keys, False), want)
    original = s.b.read_source

    def changed(path, fetch, url, maximum):
        if path.name == target:
            if replacement is None:
                raise FileNotFoundError(path)
            return replacement
        return original(path, fetch, url, maximum)

    status = "bell-26000-1.json"
    data = "26000.bin"
    burst = (folder / data).read_bytes()
    controls = [
        (status, None, FileNotFoundError),
        (status, (folder / "bell-26000-2.json").read_bytes(), ValueError),
        (
            status,
            (folder / status).read_bytes().replace(b"ACTIVE", b"CLOSED"),
            ValueError,
        ),
        (data, bytes([burst[0] ^ 1]) + burst[1:], ValueError),
    ]
    for target, replacement, error in controls:
        with patch.object(s.b, "read_source", changed), case.assertRaises(error):
            s.segment(folder, e, keys, False)
    case.assertEqual(s.segment(folder, e, keys, False), want)
