"""Pure timing and synthetic service controls. No measurements on reserved inputs."""

import copy
import io
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, histogram, wire
from scripts import eth_calendar as a
from scripts import eth_clock as c
from scripts import eth_policy as p


def control(home, number):
    """Compare to an independently issued synthetic receipt, outside the calendar."""
    head = c.order(number)
    name = head["block"]
    history = (bytes(781) + bytes([8]) * 219) * 1000
    data = (bytes(788) + bytes([8]) * 212) * 140
    tape = home / (name + ".slots")
    with tape.open("xb") as f:
        f.seek(p.CFG["fixed"])
        f.write(history)
        f.write(data)
    index = {
        "history": a.pack(history, c.HISTORY_PACKET),
        "prior": histogram(history),
        "test": a.pack(data, p.PACKET),
    }
    a.util.save(home / (name + ".index"), index)
    pin = digest(wire(index))
    with (home / "lease").open("ab") as lease:
        refs = {}
        for arm in p.ARMS:
            prior = [0] * 32 if arm == "reference" else index["prior"]
            plan = p.make_plan(name, arm, prior)
            target = p.issue(home / ("synthetic-" + arm), plan, io.BytesIO(data))
            refs[arm] = {
                "certificate_sha256": digest(wire(target)),
                "plan_sha256": target["plan_sha256"],
                "status": target["status"],
                "consumed": target["consumed"],
            }
        d = home / f"{number:03}"
        d.mkdir()
        head["enrolled"] = time.time_ns()
        a.util.save(d / "enrolled.json", head)
        times = {}
        for k in head["order"]:
            times[k] = a.launch(d / k, home, k, head, index, pin, refs[k], lease)
            a.reconcile(d / k / "checked", refs[k])
            print("Synthetic receipt matched", head["mode"], k, flush=True)
        done = {"settled": time.time_ns(), "interrupted": False}
        a.util.save(d / "settled.json", done)
        result = {**head, **done, "arms": times}
        c.check_group(result, number, {name: refs})
        return result, refs


class Timing(unittest.TestCase):
    def test_calendar(self):
        for i, mode in enumerate(c.MODES):
            rows = [c.order(c.N * i + j) for j in range(c.N)]
            self.assertEqual([r["block"] for r in rows], p.CFG["blocks"])
            for pos in range(4):
                self.assertEqual(
                    sorted(r["order"][pos] for r in rows), sorted(p.ARMS * 5)
                )
            self.assertEqual(
                c.floor(mode, 1000),
                {
                    "warm": 20_000_000,
                    "ready": 20_000_000,
                    "disk": 0,
                    "cold": 20_020_000_000,
                }[mode],
            )
        self.assertEqual(c.bounds(10**9, 10**9 + 1), [998899999, 1001100002])
        self.assertEqual(c.floor("cold", 6_108_864), 142_177_280_000)

    def test_processing_never_implies_an_early_release(self):
        timeline = [
            [1000, 9, 20_000_000, 20_000_007],
            [2, 20_000_008, 20_040_000, 20_040_002],
        ]
        self.assertEqual(
            c.stage(timeline, 0, "ready", 1002, False), (20_040_002, 20_039_983, 9)
        )
        for k, i, x in ((1, 2, 20_039_999), (0, 0, 999), (1, 1, 20_000_000)):
            bad = copy.deepcopy(timeline)
            bad[k][i] = x
            self.assertRaises(ValueError, c.stage, bad, 0, "ready", 1002, False)

    def test_input_and_scope(self):
        events = {"history": [], "test": []}
        raw = a.Reader(
            io.BytesIO(b"A"), "disk", a.now(), {"test": [digest(b"B")]}, events
        )
        with self.assertRaisesRegex(ValueError, "input packet"):
            raw.read(1)
        self.assertEqual(events, {"history": [], "test": []})
        with self.assertRaisesRegex(ValueError, "ordinal"):
            c.order(c.SCHEDULE)

    def test_descriptive_ranks_and_unknown(self):
        def group():
            return {
                arm: {
                    "stages_ns": dict.fromkeys(c.STAGES, 1),
                    "status": "CROSSING",
                    "elapsed_ns": [1, 3] if arm == "forecast" else [4, 7],
                    "release_low_ns": 4,
                }
                for arm in p.ARMS
            }

        g = [group() for _ in range(c.N)]
        self.assertEqual(c.panel(g)["forecast_vs"]["reference"]["target_margin_ns"], 1)
        g[0] = {}
        v = c.panel(g)
        self.assertIsNone(v["forecast_vs"]["reference"]["target_margin_ns"])
        self.assertEqual(v["arms"]["reference"]["steps"][-1], [7, 19, 20])
        g[1]["reference"]["status"] = "TIMEOUT"
        self.assertEqual(c.panel(g)["arms"]["reference"]["target_ns"], [None, None])

    def test_receipt_tamper_and_serial_order(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            r, refs = control(Path(d), 60)
            expected = {r["block"]: refs}
            rows = c.check_group(r, 60, expected)
            overlap = copy.deepcopy(r)
            for arm in overlap["arms"].values():
                arm["start"] = 0
            with self.assertRaisesRegex(ValueError, "reversed"):
                c.check_group(overlap, 60, expected)
            for arm, result in rows.items():
                self.assertEqual(
                    sum(result["stages_ns"].values()), r["arms"][arm]["receipt"]
                )
            for k, val in (
                ("registered", 0),
                ("utc", 0),
                ("plan_sha256", "0" * 64),
                ("receipt", 0),
                ("history", [[5, 0, 1, 2]]),
            ):
                bad = copy.deepcopy(r)
                bad["arms"][p.ARMS[0]][k] = val
                with self.assertRaises(ValueError):
                    c.check_group(bad, 60, expected)
            r["interrupted"] = True
            self.assertFalse(c.check_group(r, 60, expected))

    def test_resume_never_promotes_pending_or_replaces_a_failed_ordinal(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            home = Path(d)
            key = p.CFG["blocks"][0]
            root = home / "000"
            root.mkdir()
            header = c.order(0)
            a.util.save(root / "enrolled.json", dict(header, enrolled=time.time_ns()))
            arm = header["order"][0]
            plan = p.make_plan(key, arm, [0] * 32)
            folder = root / arm / "checked"
            cert = p.issue(folder, plan, io.BytesIO(bytes(4000)))
            refs = {
                key: {
                    arm: {
                        "plan_sha256": cert["plan_sha256"],
                        "certificate_sha256": digest(wire(cert)),
                    }
                }
            }
            candidate = folder / "candidate"
            (folder / "certificate.json").rename(candidate)
            candidate.write_bytes(wire(dict(cert, consumed=1)))
            with self.assertRaises(ValueError):
                a.retained(home, refs, resume=True)
            self.assertFalse((root / "settled.json").exists())
            candidate.write_bytes(wire(cert))
            rows = a.retained(home, refs, resume=True)
            self.assertEqual(len(rows), 1)
            self.assertTrue(rows[0]["interrupted"])
            self.assertFalse(rows[0]["arms"])
            self.assertEqual(rows, a.retained(home, refs, resume=True))
            self.assertFalse((folder / "certificate.json").exists())
            candidate.write_bytes(wire(dict(cert, status="TIMEOUT")))
            with self.assertRaises(ValueError):
                a.retained(home, refs, resume=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--cold-control"]:
        with tempfile.TemporaryDirectory(
            dir=ROOT / "build", ignore_cleanup_errors=True
        ) as d:
            control(Path(d).resolve(), 40)
    else:
        unittest.main()
