"""Negative controls and budget checks for the signed-input timing study."""

import copy
import os
import random
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from qpv.core import wire
from scripts import ingest as reader
from scripts import ingest_clock as controller
from scripts import ingest_stats as study

TARGET = reader.targets()


def record(index=0, seed=study.SEED):
    n = study.NS
    base = (index + 1) * 200 * n
    delays = {"streamed": 6, "staged": 65, "endpoint": 47, "stopped": 7}
    arms = {}
    for key in study.ARMS:
        value = delays[key] * n
        marks = {
            "entry": 100,
            "libraries": [105, 135],
            "authentication": [120, 160],
            "build": [120, 140],
            "ready": 200,
            "available": 300,
            "fit": 350,
            "registered": 383,
            "published": value - 100,
        }
        reads = [[400 + 5 * j, 402 + 5 * j] for j in range(TARGET[key]["frames"])]
        arms[key] = {
            "receipt_ns": value,
            "utc_elapsed_ns": value + 1,
            "reads": reads,
            "stamps": marks,
            "spawn_ns": 30,
            "arrival_ns": 30,
            "release_ns": 30,
            "fallback": False,
            "identity": copy.deepcopy(TARGET[key]),
            "cpu_ns": 420,
        }
    return {
        "index": index,
        "seed": seed,
        "enrolled": base,
        "utc": base + 10,
        "settled": base + 90 * n,
        "session": 50,
        "start": base + 11,
        "order": study.order(seed, index),
        "services": arms,
    }


class Ingestion(unittest.TestCase):
    def test_watchdog_and_no_reenrollment_of_a_stalled_tree(self):
        root = controller.ROOT / "build"
        root.mkdir(exist_ok=True)
        # Each fake service holds the response pipe open in a grandchild.
        # Use the real dispatch, pipe timeout, fault publication and resume.
        child = (
            "import sys, subprocess, time\n"
            "p = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(35)'])\n"
            "sys.stdout.buffer.write(b'+'); sys.stdout.buffer.flush()\n"
            "sys.stdin.buffer.read(1); p.wait()\n"
        )
        command = [sys.executable, "-I", "-c", child]
        receive = controller.receive

        def fast_timeout(pipe, start):
            return receive(
                pipe, controller.clock() - study.NS * study.LIMIT + 200000000
            )

        with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as name:
            d = Path(name)
            with (
                patch.object(controller, "worker_command", return_value=command),
                patch.object(controller, "receive", side_effect=fast_timeout),
                self.assertRaisesRegex(ValueError, "pipe timeout|exceeded deadline"),
            ):
                controller.measure(d, d, True)
            group = d / "000"
            self.assertEqual(len(list(group.glob("*.group"))), 4)
            self.assertTrue((group / "fault.json").is_file())
            deadline = time.monotonic() + 5
            while True:
                try:
                    controller.c.retired(group)
                    break
                except RuntimeError:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(0.02)
            with self.assertRaisesRegex(ValueError, "recorded fault"):
                controller.measure(d, d, True)
            self.assertFalse((group / "interrupted.json").exists())

    def test_short_output_and_archived_deadline(self):
        r, w = os.pipe()
        with os.fdopen(r, "rb") as pipe:
            with os.fdopen(w, "wb") as sink:
                sink.write(b"partial")
                sink.flush()
                with self.assertRaises(ValueError):
                    controller.receive(
                        pipe, controller.clock() - study.LIMIT * study.NS
                    )
            self.assertEqual(controller.receive(pipe, controller.clock()), b"partial")
        item = record()
        item["services"]["staged"]["receipt_ns"] = study.LIMIT * study.NS + 1
        with self.assertRaises(ValueError):
            study.check([item], study.SEED, TARGET, False)
        invalid_fit = record()
        for v in invalid_fit["services"].values():
            v["fallback"] = True
        with self.assertRaises(ValueError):
            study.check([invalid_fit], study.SEED, TARGET, False)

    def test_reuse_validated_prefix(self):
        items = [record(i) for i in range(5)]
        for i in (2, 3):
            items[i] = {
                k: v
                for k, v in items[i].items()
                if k not in ("start", "session", "utc", "services")
            }
            items[i]["interrupted"] = True
        study.check(items, study.SEED, TARGET, False, appended=True)
        items[4]["start"] = items[1]["start"]
        for appended in (True, False):
            with self.assertRaises(ValueError):
                study.check(items, study.SEED, TARGET, False, appended=appended)

    def test_require_overlap_and_no_unqualified_lead(self):
        item = record()
        item["services"][item["order"][-1]]["arrival_ns"] = 89
        with self.assertRaisesRegex(ValueError, "dispatch order"):
            study.check([item], study.SEED, TARGET, False)
        item = record()
        for i, arm in enumerate(item["order"]):
            v = item["services"][arm]
            delta = i * 80 * study.NS
            for k in ("receipt_ns", "utc_elapsed_ns"):
                v[k] += delta
            v["stamps"] = {
                k: ([a + delta for a in t] if type(t) is list else t + delta)
                for k, t in v["stamps"].items()
            }
            v["reads"] = [[x + delta, y + delta] for x, y in v["reads"]]
        item["settled"] += 300 * study.NS
        with self.assertRaisesRegex(ValueError, "nonoverlapping"):
            study.check([item], study.SEED, TARGET, False)
        for interval in ([8, None], [5, 10]):
            q = study.qualification([3, 6], interval)
            self.assertFalse(q["qualifies"])
            self.assertIsNone(q["strict_lead_s"])

    def test_incremental_frames(self):
        raw = random.Random(207).randbytes(1_500_000) + bytes(500000)
        v = reader.Inflater(zlib.compress(raw))
        sizes = (11, 65536, 1, 1000000, 934452)
        self.assertEqual(sum(sizes), len(raw))
        self.assertEqual(b"".join(v.read(k) for k in sizes), raw)
        with self.assertRaises(ValueError):
            v.read(1)
        with self.assertRaises((ValueError, zlib.error)):
            reader.Inflater(zlib.compress(raw)[:200]).read(1024)
        with self.assertRaises(ValueError):
            reader.Inflater(b"").read(-1)

    def test_marker_requires_independent_verifier(self):
        target = TARGET["streamed"]
        marked = b"CHECKED packed-replay CROSSING 5750000 slots. External registration and physical facts remain unverified.\n"
        value = wire({"test": True})
        self.assertEqual(
            controller.checked_response(marked + value, target), {"test": True}
        )
        for raw in (
            value,
            marked + marked + value,
            marked + value + b"\n",
            marked.replace(b"575", b"576") + value,
        ):
            with self.assertRaises(ValueError):
                controller.checked_response(raw, target)

    def test_timing_cutoffs_and_strata(self):
        self.assertEqual(study.PROTECTED, study.F(1, 20))
        for mode, bound in (("low", 511), ("high", 483)):
            self.assertEqual(study.cut(mode), bound)
        rows = [record(i) for i in range(512)]
        outcome = study.report(rows, TARGET)
        self.assertEqual(outcome["rank"], 501)
        self.assertTrue(outcome["contrasts"]["staged minus streamed"]["qualifies"])
        self.assertEqual(
            outcome["arms"]["streamed"]["startup_overlap_total_ns"], 512 * 35
        )
        for i in range(2):
            rows[i].pop("services")
            for k in ("start", "session", "utc"):
                rows[i].pop(k)
            rows[i]["interrupted"] = True
            outcome = study.report(rows, TARGET)
            self.assertEqual(outcome["retired"], list(range(i + 1)))
            self.assertEqual(outcome["arms"]["streamed"]["steps"][0], [0, 0, i + 1])
            gap = outcome["contrasts"]["staged minus streamed"]
            self.assertEqual(gap["qualifies"], i == 0)
            self.assertFalse(gap["six"]["qualifies"])
        with self.assertRaises(ValueError):
            study.report(rows[:-1], TARGET)

    def test_synthetic_order_and_times(self):
        item = record()
        study.check([item], study.SEED, TARGET, False)
        v = item["services"]["staged"]
        parts, duplicate = study.parts(v)
        self.assertEqual(duplicate, 35)
        self.assertEqual(sum(parts.values()), v["receipt_ns"])
        self.assertEqual(study.timing({"interrupted": True}, "staged"), (0, None))
        for part in (
            "identity",
            "stamps",
            "reads",
            "release_ns",
            "utc_elapsed_ns",
            "fallback",
            "clock",
        ):
            bad = copy.deepcopy(item)
            a = bad["services"]["staged"]
            if part == "identity":
                a[part]["trace_sha256"] = "0" * 64
            elif part == "stamps":
                a["stamps"]["fit"] = 0
            elif part == "reads":
                a[part][-1] = [234, 231]
            elif part == "release_ns":
                a[part] = 1
            elif part == "utc_elapsed_ns":
                a[part] = 10**15
            elif part == "fallback":
                a[part] = True
            else:
                bad["order"].reverse()
            with self.assertRaises(ValueError):
                study.check([bad], study.SEED, TARGET, False)
        with self.assertRaises(ValueError):
            study.check(
                [item, {**record(1), "start": item["start"]}], study.SEED, TARGET, False
            )

    def test_no_replacement_of_an_interruption(self):
        root = controller.ROOT / "build"
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as d:
            base = Path(d) / "000"
            base.mkdir()
            meta = {
                "seed": study.CONTROL,
                "index": 0,
                "order": study.order(study.CONTROL, 0),
                "enrolled": 20,
            }
            controller.publish(base / "enrolled.json", meta)
            with self.assertRaises(FileExistsError):
                controller.publish(base / "enrolled.json", {"changed": True})
            with self.assertRaises(ValueError):
                controller.read(Path(d), study.CONTROL)
            with (
                patch.object(controller.c, "retired", side_effect=RuntimeError),
                self.assertRaises(RuntimeError),
            ):
                controller.read(Path(d), study.CONTROL, True)
            v = controller.read(Path(d), study.CONTROL, True)
            self.assertTrue(v[0]["interrupted"])
            self.assertEqual(controller.read(Path(d), study.CONTROL), v)
            controller.publish(base / "settled.json", record(0, study.CONTROL))
            with self.assertRaises(ValueError):
                controller.read(Path(d), study.CONTROL)
