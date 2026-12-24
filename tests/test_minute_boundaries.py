"""Protocol 2 file boundaries at full scale. The inputs are synthetic controls."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("the calibrated day adapter needs NumPy") from exc

from qpv import recordings as day
from qpv.core import digest, histogram, wire
from qpv.design import GATES, ROOT


class InventoryBoundary(unittest.TestCase):
    def test_complete_minutes_before_job_limit(self):
        policy = json.loads((ROOT / "data/policy.json").read_bytes())
        base = 15_000_000
        # The first job contains exactly n observations, the next n+1,
        # and the last one very short file. Distinct markers identify
        # exactly which side of each split is used.
        sizes = [211 + i for i in range(11)] + [base + 1, base - 1, base + 1, base, 481]
        rows = []
        bins = []
        cursor = 0
        scratch = ROOT / "build"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch, ignore_cleanup_errors=True) as td:
            d = Path(td)
            for i, n in enumerate(sizes):
                buf = bytes([i]) * (n - 1) + bytes([32 + i])
                p = d / f"{i:04d}.slots"
                p.write_bytes(buf)
                rows.append(
                    {
                        "index": i,
                        "file": p.name,
                        "start_ps": cursor * GATES["period_ps"],
                        "sha256": digest(buf),
                        "detector_error": i in (3, 11),
                    }
                )
                cursor += n
                bins.append(histogram(buf))
            path = d / "manifest.json"
            path.write_bytes(
                wire({"date": "control", "records": rows, "geometry": GATES})
            )
            obj = day.load_inventory(path, False)
            fit = day.calibrate
            observed = []

            def calibrate(counts, h):
                observed.append((counts.tolist(), h))
                return fit(counts, h)

            actual = day.policies

            def endpoint(*args, **kwargs):
                return {"paper_endpoint": actual(*args, **kwargs)["paper_endpoint"]}

            # A single reference endpoint exercises the full raw reader and
            # mathematical checker. Avoid repeating the same I/O for every arm.
            with (
                patch.object(day, "calibrate", calibrate),
                patch.object(day, "policies", endpoint),
            ):
                result = day.replay(d, obj, "basic", policy, d / "out")
            self.assertEqual(
                [z["available"] for z in result], [2 * base, 2 * base + 1, 481]
            )
            self.assertEqual([z["detector_errors"] for z in result], [1, 0, 0])
            for rec, (counts, h), start in zip(
                result, observed, [11, 13, 15], strict=True
            ):
                self.assertEqual(rec["first"], start)
                kept = [i for i in range(start) if not rows[i]["detector_error"]][-10:]
                self.assertEqual(
                    counts, np.sum([bins[i] for i in kept], axis=0).tolist()
                )
                self.assertEqual(h, digest(wire([rows[i]["sha256"] for i in kept])))
                job = d / "out" / str(start)
                cert = json.loads(
                    (job / "paper_endpoint/certificate.json").read_bytes()
                )
                self.assertEqual(cert["consumed"], min(rec["available"], 2 * base))
                self.assertEqual(cert["nominal_n"], 2 * base)
                raw = (job / "block.slots").read_bytes()
                self.assertEqual(len(raw), rec["available"])
                if start < 15:
                    self.assertEqual(
                        raw[base - 1 : base + 2], bytes([start, 32 + start, start + 1])
                    )
                if start == 13:
                    self.assertEqual(raw[cert["consumed"]], 32 + 14)
                if start == 15:
                    self.assertEqual(cert["status"], "TIMEOUT")
                    self.assertEqual(cert["frames"], 1)
