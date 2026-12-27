"""Real event clocks, unresolved pairs and altered receipts. No new measurements."""

import csv
import gzip
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

from qpv.core import digest, verify, wire
from scripts import clock_audit
from scripts import measured as m
from scripts import receipts as r


class MeasurementAudit(unittest.TestCase):
    def test_raw_ranges_preserve_every_index(self):
        for workers in (1, 2, 3, 4, 7, 16):
            for n in (1, 144, 208, 240, 272, 304):
                segments = clock_audit.cover(n, workers)
                self.assertEqual(len(segments), min(n, workers))
                self.assertEqual(
                    [v for lo, hi in segments for v in range(lo, hi)], list(range(n))
                )
        for n, w in ((0, 2), (1, 0), (1, 17)):
            with self.assertRaises(ValueError):
                clock_audit.cover(n, w)

    def test_missing_cost_is_not_finite_acceptance(self):
        self.assertEqual(m.rank(144), 141)
        self.assertEqual(m.rank(352), 344)
        self.assertEqual(
            m.curve([(0, None), (None, None), (5, 7), (5, 5)]),
            [[0, 0, 1], [5, 1, 3], [7, 2, 3]],
        )
        self.assertEqual(m.envelope([(0, None)] * 4 + [(1, 2)] * 140), [1, None])
        self.assertEqual(m.envelope([(None, None)] * 4 + [(1, 2)] * 140), [None, None])
        self.assertEqual(m.envelope([(None, None)] * 3 + [(1, 2)] * 141), [1, 2])
        self.assertEqual(m.subtract([3, None], [1, 3]), [0, None])
        for times in ([(-1, None)], [(2, 0)], [(None, 5)], [(True, 1)]):
            with self.assertRaises(ValueError):
                m.curve(times)

    def test_projection_overlap_preserves_nonresponses(self):
        def slot(seconds, imported, frame):
            return {
                "receipt_ns": seconds * m.CLOCK,
                "utc_elapsed_ns": seconds * m.CLOCK,
                "startup_ns": [imported * m.CLOCK, 0, 0, 0],
                "frames": frame,
                "status": "CROSSING",
            }

        v = {"arms": {a: slot(130, 2, 120) for a in m.paired_stats.ARMS}}
        proof = m.prior_sensitivity([v])["arms"][m.ARM]
        a, b = proof["serial_target_ns"]
        l, h = proof["overlapping_target_ns"]
        self.assertLess(l, 728 * m.CLOCK)
        self.assertLess(728 * m.CLOCK, h)
        self.assertLess(h, a)
        self.assertLess(a, 730 * m.CLOCK)
        self.assertGreater(b, 730 * m.CLOCK)
        v["arms"][m.ARM]["status"] = "TIMEOUT"
        self.assertEqual(
            m.prior_sensitivity([v])["arms"][m.ARM]["overlapping_target_ns"],
            [None, None],
        )
        v = {"arms": {"same_score": slot(55, 1, 51), "coupled": slot(29, 1, 25)}}
        unknown = {"interrupted": True}
        counts = m.prefix_savings([v, unknown], "same_score", "coupled")["at_least_s"]
        self.assertEqual(counts["26"]["both_with_packet_lead"], [1, 2])
        self.assertEqual(counts["26"]["both_with_receipt_lead"], [0, 2])
        self.assertEqual(counts["27"]["both_with_receipt_lead"], [0, 1])

    def test_partition_both_archival_clocks(self):
        signed = json.loads(
            gzip.decompress((m.ROOT / "results" / m.BEACON).read_bytes())
        )
        for rec in signed:
            mode = rec["mode"]
            results, panels = m.packet_group([rec], mode, rec["release_ns"])
            for a, series in panels.items():
                t = rec["arms"][a]
                partition = results["arms"][a]["complete_pair_costs"]["stage_totals_ns"]
                self.assertEqual(sum(partition.values()), t["receipt_ns"])
                if mode == "seconds":
                    self.assertEqual(
                        partition["remaining_release"], t["frames"] * 10**9 + 27_000_000
                    )
                else:
                    self.assertEqual(
                        partition["remaining_release"] + t["origin_ns"],
                        rec["release_ns"][(t["frames"] - 1) // 60],
                    )
                self.assertEqual(series[-1][1:], [1, 1])
                a0, b0 = m.paired_stats.bracket(t)
                self.assertEqual((series[1][0], series[-1][0]), (a0, b0))
            self.assertEqual(results["n"], 1)
        row = signed[0]["arms"][m.ARM]
        row["service_ns"][-1][1] = 0
        with self.assertRaises(ValueError):
            m.paced(row, "seconds", ())

    def test_timeout_kept_for_costs_and_both_pairs_for_uncertainty(self):
        def channel(k):
            return {
                "status": "TIMEOUT",
                "frames": 240,
                "receipt_ns": k * 10**9,
                "utc_elapsed_ns": k * 10**9,
                "milestones_ns": [1, 2, 3, 4],
                "child_cpu_ns": k,
            }

        s = [
            {
                "interrupted": False,
                "services": {"reference": channel(8), "projected": channel(4)},
            },
            {"interrupted": True, "services": {"reference": channel(4)}},
        ]
        out, chart = m.stored_group(s)
        self.assertEqual(out["n"], 2)
        self.assertEqual(chart["reference"], [[0, 0, 1]])
        gain = out["contrasts"]["reference minus projected"]
        self.assertEqual(gain["target_acceptance_ns"], [None, None])
        self.assertGreater(gain["median_pair_service_saving_ns"][0], 3_900_000_000)
        self.assertEqual(gain["same_stop_and_result"], 1)
        self.assertEqual(
            out["arms"]["reference"]["complete_pair_costs"]["elapsed_ns"]["sum"],
            8_000_000_000,
        )
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            path = Path(td) / "steps"
            m.export_table({"panels": {"sample": out}}, {"sample": chart}, path)
            with path.open() as f:
                table = list(csv.DictReader(f))
            self.assertEqual(len(table), 2)
            self.assertTrue(all(row["enrolled"] == "2" for row in table))
            with self.assertRaises(FileExistsError):
                m.export_table({}, {}, path)

    def test_cold_start_and_release_overlap(self):
        end = 600 * m.CLOCK + 27_000_000
        v = {
            "startup_ns": [end - 31, end + 5, end + 9, end + 11],
            "origin_ns": end + 14,
            "cal_end_ns": end + 1,
            "cal_packets": 600,
            "handoff_ns": end + 2,
            "frames": 1,
            "service_ns": [
                [end + 15, end + m.CLOCK + 27_000_019, end + m.CLOCK + 27_000_021]
            ],
            "pull_ns": [[end + 15, end + m.CLOCK + 27_000_022]],
            "published_ns": end + m.CLOCK + 27_000_030,
            "receipt_ns": end + m.CLOCK + 27_000_050,
        }
        for imported, lag, read in [(end - 31, 0, 3), (end + 3, 1, 2), (end + 5, 3, 0)]:
            v["startup_ns"][0] = imported
            segments = m.cold_time(v)
            self.assertEqual(sum(segments.values()), v["receipt_ns"])
            self.assertEqual(segments["import_after_history"], lag)
            self.assertEqual(segments["prior_read"], read)
            self.assertEqual(segments["calibration_lag"], 1)
        with self.assertRaises(ValueError):
            m.cold_time({**v, "handoff_ns": end + 6})
        with self.assertRaises(ValueError):
            m.cold_time({**v, "cal_end_ns": end - 1})

    def test_separate_overhead_and_immutable_measurements(self):
        x = m.setup({"preparation_ns": [1, 2, 4, 10000], "compile_ns": 5}, 4)
        self.assertEqual(
            x["per_request_extra_ns_ceiling"], {"reference": 2, "projected": 3}
        )
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            base = Path(td)
            proof = base / "pins"
            (base / "results").mkdir()
            entries = []
            for name in m.EVIDENCE:
                dest = base / "results" / name
                dest.write_bytes(name.encode())
                entries.append(
                    hashlib.sha256(name.encode()).hexdigest() + "  results/" + name
                )
            proof.write_text("\n".join(entries))
            self.assertEqual(len(m.pins(proof, base)), len(m.EVIDENCE))
            for wrong in (entries[:2], entries + entries[-1:]):
                proof.write_text("\n".join(wrong))
                with self.assertRaises(ValueError):
                    m.pins(proof, base)
            proof.write_text("\n".join(entries))
            dest.write_bytes(b"")
            with self.assertRaises(ValueError):
                m.pins(proof, base)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "optional generated source")
class ReceiptAudit(unittest.TestCase):
    def test_control_source_read_through_unchanged_independent_checker(self):
        import numpy as np

        if np.__version__ != "2.3.5":
            self.skipTest("frozen generator")
        row = r.paired_clock.metadata(r.paired_clock.SMOKE, 0, 1, False)
        hist, tape = r.paired_clock.sample(row["seed"], row["index"], row["blocks"])
        row.update(
            history_sha256=digest(hist), tape_sha256=r.paired_clock.tape_hash(tape)
        )
        r.identity(row, hist, tape)
        with self.assertRaises(ValueError):
            r.identity(row, hist, (bytes(250000),))
        key = m.ARM
        menus, fallback = r.paired_clock.fit_plans(
            hist, r.paired_clock.job_name(row["seed"], 0), "synthetic-150M-prior", 1
        )
        p = menus[key]
        trace = io.BytesIO()
        cert = verify(p, iter(r.paired_audit.folded(tape)), trace)
        receipt = {
            k: cert[k] for k in ("frames", "status", "plan_sha256", "chain_sha256")
        }
        receipt.update(
            trace_sha256=digest(trace.getvalue()),
            certificate_sha256=digest(wire(cert)),
            fallback=fallback,
        )
        row["arms"] = {key: receipt}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            path = Path(td) / "menus.gz"
            r.write_menus([row], path)
            plans = r.saved([row], path)[0]
            flags = {"selected": [key], "kernel": None, "basic": True, "node": None}
            ans = r.materialize(
                Path(td) / "valid", hist, tape, plans, row["arms"], **flags
            )
            self.assertEqual(ans["checked_slots"], 250000)
            self.assertEqual(ans["TIMEOUT"], 1)
            receipt["certificate_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "different trace"):
                r.materialize(Path(td) / "bad", hist, tape, plans, row["arms"], **flags)
            receipt["plan_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "plan commitment"):
                r.saved([row], path)
