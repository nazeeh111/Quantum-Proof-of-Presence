"""Run this module with the locked NumPy dependency. The offline smoke test needs none."""

import base64
import io
import json
import math
import tempfile
import unittest
import zlib
from pathlib import Path

try:
    import numpy as np
except ImportError as e:
    raise unittest.SkipTest("scientific checks require numpy") from e

import check
from qpv.archive import decode_pulse, summarize_endpoints
from qpv.calibration import FACETS, estimate, fit, projection, reference
from qpv.core import Stream, digest, verify, wire
from qpv.design import GATES, ROOT, law, plan
from qpv.models import damaged, day
from qpv.policies import calibrate, groups, paper_scale, policies, simulate_score
from qpv.recordings import load_inventory, replay
from qpv.study import curve, quantiles, times

POLICY = json.loads((ROOT / "data/policy.json").read_text())


class Science(unittest.TestCase):
    def test_reference(self):
        record = reference()
        self.assertLess(record["mle_max_absolute_difference"], 1e-7)
        self.assertLess(record["pbr_max_absolute_difference"], 2e-5)
        self.assertAlmostEqual(
            record["constant"]["gain_bits"] / 1e-6, 3.79135, places=4
        )
        self.assertAlmostEqual(
            record["constant"]["variance_bits2"] / 1e-5, 1.13029, places=4
        )
        self.assertLess(record["range"]["bounded_budget_clt"]["trials"], 37e6)
        self.assertGreater(record["constant"]["bounded_budget_clt"]["trials"], 53e6)
        self.assertGreater(
            record["constant"]["bounded_budget_clt"]["trials"],
            record["constant"]["bounded_rate_clt"]["trials"],
        )
        q = np.array(law())
        t = calibrate(np.rint(q * 150000000))
        self.assertFalse(t.fallback)
        self.assertLess(abs(paper_scale(t) - 583), 10)
        self.assertTrue(calibrate([0] * 32).fallback)
        self.assertAlmostEqual(sum(damaged(q, 0.07, 0.01)), 1)
        self.assertAlmostEqual(sum(damaged(q, outage=True)[:4]), 1)
        self.assertEqual(estimate(np.arange(32)).sum(), sum(range(32)))

    def test_active_face(self):
        v = np.array([[100, 1, 1, 100]] * 3 + [[1, 100, 100, 1]])
        q, theta = projection(v, math.sqrt(8))
        self.assertAlmostEqual(max(FACETS @ q), math.sqrt(8))
        p, _ = projection(q, 2.0, theta)
        self.assertAlmostEqual(max(FACETS @ p), 2.0)
        pred, f = fit(np.full((4, 4), 15))
        np.testing.assert_allclose(pred, 0.25)
        np.testing.assert_allclose(f, 1.0)

    def test_simulator_equivalence(self):
        for arm in ("basic", "bounded"):
            tr, bins, _, _ = next(day(160919, 82, arm, "drift", 1))
            for name, p in policies(arm, tr, POLICY).items():
                with self.subTest(arm=arm, method=name):
                    r, switches, q = simulate_score(p, bins)
                    answer = verify(p, ((f.tolist(), None) for f in bins), io.BytesIO())
                    self.assertEqual(
                        q, answer["log_lower_ticks"] - answer["debit_upper_ticks"]
                    )
                    self.assertEqual(
                        r, answer["frames"] if answer["status"] == "CROSSING" else 0
                    )
                    self.assertEqual(type(q), int)
                    self.assertLess(switches, len(bins))
        # Dense worst-case, would wrap if the int64 sparse path lacked a guard.
        p = plan(block=15000000)
        bins = np.zeros((4, 32), dtype=np.int64)
        bins[:, -1] = 15000000
        n, _, q = simulate_score(p, bins)
        result = verify(p, ((r.tolist(), None) for r in bins), io.BytesIO())
        self.assertEqual(n, 0)
        self.assertEqual(q, result["log_lower_ticks"] - result["debit_upper_ticks"])
        self.assertGreater(abs(q), 2**63)

    def test_prefix_invariance(self):
        p = plan()

        # High scoring trial repeated. A second read is an error.
        def frames():
            row = [0] * 32
            row[28] = p["block"]
            yield row, None
            raise AssertionError("post-stop read")

        out = verify(p, frames(), io.BytesIO())
        self.assertEqual(out["status"], "CROSSING")
        self.assertEqual(out["frames"], 1)
        # Put a large spike in one block and its inverse next, forcing policy changes.
        s = Stream(plan(prior=[0] * 32))
        for j in (28, 31, 28, 0):
            if s.accepted:
                break
            f = [0] * 32
            f[j] = s.p["block"]
            s.take(f, None, s.next_choice())
        self.assertEqual(s.finish()["debit_upper_ticks"], 480 * s.slope)

    def test_publication_parser(self):
        z = lambda v: base64.b64encode(zlib.compress(v))
        shots = bytes([1, 1, 0, 0, 2, 1, 1, 0, 1, 2, 0, 1, 2, 2, 1, 1])
        records, n = decode_pulse(z(shots), 4, 2)
        self.assertEqual(n, 4)
        self.assertEqual(np.nonzero(records[0])[0].tolist(), [0, 5])
        self.assertEqual(np.nonzero(records[1])[0].tolist(), [26, 31])
        self.assertRaises(ValueError, decode_pulse, z(b"\x03" + shots[1:]), 4, 2)
        self.assertRaises(ValueError, decode_pulse, z(shots[:-1]), 4, 2)

        def rows():
            yield {"A": "Instance", "B": "log2"}
            for i in range(103):
                yield {"A": i + 1, "B": 64 if i else 63, "C": "pass"}

        parsed = summarize_endpoints(rows(), "bounded")
        self.assertEqual(parsed["unmatched_result_cells_1based"], [1])
        self.assertEqual(parsed["accepted"], 102)

    def test_moving_history_and_tail(self):
        rs = [{"error": i in (2, 11, 12), "id": i} for i in range(16)]
        pairs = list(groups(rs, "basic"))
        self.assertEqual([len(v) for _, v in pairs], [2, 2, 1])
        self.assertEqual([r["id"] for r in pairs[0][1]], [11, 12])
        self.assertEqual(pairs[0][0], pairs[1][0])
        self.assertEqual([r["id"] for r in pairs[-1][0]][-2:], [13, 14])
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            records = []
            for j in range(14):
                data = bytes([j]) * 2000
                name = f"{j:04d}.slots"
                (folder / name).write_bytes(data)
                records.append(
                    {
                        "index": j,
                        "file": name,
                        "start_ps": j * 2000 * 4000000,
                        "sha256": digest(data),
                        "detector_error": j == 11,
                    }
                )
            m = {"date": "development", "records": records, "geometry": GATES}
            path = folder / "manifest.json"
            path.write_bytes(wire(m))
            self.assertEqual(m, load_inventory(path, False))
            self.assertRaises(ValueError, load_inventory, path)
            for boundary in (1, 10, 12):
                for offset in (60 * 10**12, 1 - 2000 * 4000000):
                    for row in records[boundary:]:
                        row["start_ps"] += offset
                    path.write_bytes(wire(m))
                    self.assertRaises(ValueError, load_inventory, path, False)
                    for row in records[boundary:]:
                        row["start_ps"] -= offset
            path.write_bytes(wire(m))
            reports = replay(folder, m, "bounded", POLICY, folder / "results")
            self.assertEqual(reports[0]["available"], 8000)
            self.assertEqual(reports[0]["detector_errors"], 1)
            out = folder / "results/10/range_adapt"
            cert = check.check(
                out / "plan.json",
                out / "trace.jsonl",
                out / "certificate.json",
                out.parent / "block.slots",
            )
            self.assertEqual(cert["max_total_standard_robustness"], 480)
            self.assertEqual(cert["consumed"], 8000)
            (folder / "0003.slots").write_bytes(b"bad")
            self.assertRaises(ValueError, load_inventory, path, False)

    def test_paired_cluster(self):
        y = np.array([[1, 2], [2, 0]])
        weights = np.array([[2, 0], [1, 1], [0, 2]])
        f, ci, boot = curve(y, weights, 2)
        np.testing.assert_allclose(f, [0.25, 0.75])
        np.testing.assert_allclose(boot, [1.0, 0.75, 0.5])
        np.testing.assert_equal(
            quantiles(np.where(y, y, np.inf), weights), [2, np.inf, np.inf]
        )
        # Cal/station/link startup overlap. Slow transport approaches one block per two seconds.
        host = {
            "startup": {"controller": 4.0, "independent": 0.1},
            "basic_range": {
                "fit": 1.0,
                "per_block": 0.01,
                "independent_setup": 0.2,
                "independent_block": 0.02,
            },
        }
        t = times(host, "basic", "range_adapt", 120, 600, "cold")
        self.assertAlmostEqual(t[0], 631.037)
        self.assertAlmostEqual(t[60], 692.574)
        s = times(host, "basic", "range_adapt", 120, 600, "slow_link")
        self.assertAlmostEqual(s[10] - s[9], 2.02)


class ClusterExtremes(unittest.TestCase):
    def test_deadlines(self):
        for missing in (0, 32, 46, 47, 2048):
            t = np.ones(2048)
            t[:missing] = np.inf
            self.assertEqual(
                np.isfinite(
                    quantiles(t.reshape(64, 32), np.ones((1, 64), dtype=int))[0]
                ),
                missing <= 46,
            )
        t = np.full((64, 32), np.inf)
        t[1:] = 1.0
        w = np.ones((1, 64), dtype=int)
        w[0, :2] = [2, 0]
        self.assertTrue(np.isinf(quantiles(t, w)[0]))
