"""Checks on schedule, clock ordering, incomplete launches and paired intervals."""

import copy
import tempfile
import unittest
from pathlib import Path

from scripts import readiness as r

TOKEN = {
    "slots": 100000,
    "status": "TIMEOUT",
    "trace_chain": "1" * 64,
    "plan_sha256": "2" * 64,
    "certificate_sha256": "3" * 64,
}


def launch(mode, delay=10):
    origin = r.START
    frames = []
    prev = 15
    for j in range(20):
        at = origin + (j + 1) * r.STEP + r.c.DELAY
        frames.append([prev, at, at + 2, at + 4, at + delay, 190000 * (j + 1)])
        prev = at + delay
    marks = dict(
        zip(
            r.CLOCKS,
            [4, origin, 8, 15, 13, prev + 2, prev + 4, prev + 7, prev + 10],
            strict=True,
        )
    )
    return {**TOKEN, "mode": mode, "marks": marks, "frames": frames}


class Startup(unittest.TestCase):
    def test_descriptor_at_early_stop(self):
        # Real multi-block archived bytes. A buffered file can have a
        # correct logical tell() even after fetching part of the next block.
        archive = r.ROOT / r.REFERENCE
        stream = r.Tape(archive)
        self.addCleanup(stream.close)
        self.assertGreater(archive.stat().st_size, 2 * 190000)
        self.assertEqual(stream.position(), 0)
        data = stream.read(190000)
        self.assertEqual(stream.position(), 190000)
        self.assertEqual(data, archive.read_bytes()[:190000])
        with self.assertRaises(ValueError):
            stream.read(189999)
        self.assertEqual(stream.position(), 190000)
        self.assertEqual(stream.offsets, [190000])
        row = launch("early")
        row["frames"][0][-1] = 192512
        with self.assertRaisesRegex(ValueError, "read offset"):
            r.metrics(row, TOKEN)

    def test_registered_tapes(self):
        refs = r.references()
        self.assertEqual(("clean", "feedback", "timeout"), tuple(refs))
        self.assertEqual(
            [ref["decision"]["slots"] for ref in refs.values()],
            [31660000, 49965000, 60000000],
        )
        self.assertEqual(
            [ref["tape"]["seed"] for ref in refs.values()],
            [67291001, 67291002, 67291003],
        )

    def test_origin_and_block_clock(self):
        source = launch("early")
        got = r.metrics(source, TOKEN)
        self.assertEqual(got["tail"], 17)
        self.assertEqual(got["initial_peak"], 10)
        self.assertEqual(got["later_peak"], 10)
        self.assertEqual(got["imports_before_first_release"], [True, True])
        for field in (0, 1, 2, 3, 4):
            row = copy.deepcopy(source)
            row["frames"][1][field] -= 10
            with self.assertRaises(ValueError):
                r.metrics(row, TOKEN)
        for field, bad in (
            ("allocated", r.START + 5),
            ("p_load", 16),
            ("c_load", 7),
            ("before", 0),
            ("after", True),
            ("origin", r.START - 1),
            ("exit", source["marks"]["after"] - 1),
        ):
            row = copy.deepcopy(source)
            row["marks"][field] = bad
            with self.assertRaises(ValueError):
                r.metrics(row, TOKEN)
        with self.assertRaises(ValueError):
            r.metrics(dict(source, frames=source["frames"][:-1]), TOKEN)
        with self.assertRaises(ValueError):
            r.metrics(dict(source, trace_chain="4" * 64), TOKEN)

    def test_conservative_publication_differences(self):
        for name in r.NAMES:
            rows = [
                launch(mode, 90 if mode == "deferred" else 25) for mode in r.order(name)
            ]
            stats = r.summarize(rows, name, TOKEN)
            for pair in stats["pairs"]:
                self.assertEqual(pair["publication_saving_ns"], [62, 68])
                self.assertEqual(pair["first_flush_saving_ns"], 65)
            rows[0] = {"mode": rows[0]["mode"], "incomplete": True}
            missing = r.summarize(rows, name, TOKEN)
            self.assertIsNone(missing["pairs"][0])
            self.assertEqual(stats["pairs"][1], missing["pairs"][1])
            rows[0]["incomplete"] = 1
            with self.assertRaises(ValueError):
                r.summarize(rows, name, TOKEN)
            with self.assertRaises(ValueError):
                r.summarize(rows[1:], name, TOKEN)
        x = r.metrics(launch("early"), TOKEN)
        self.assertEqual(r.pair(x, x)["publication_saving_ns"], [-3, 3])

    @unittest.skipUnless(r.os.name == "posix", "POSIX measurement storage")
    def test_new_file_only(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "row.json.gz"
            r.pack(path, TOKEN)
            with self.assertRaises(FileExistsError):
                r.pack(path, {})
            self.assertEqual(TOKEN, r.unpack(path))


if __name__ == "__main__":
    unittest.main()
