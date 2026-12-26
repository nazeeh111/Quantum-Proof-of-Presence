"""A clock lead and a probability guarantee are different conditions."""

import json
import unittest

from scripts import rank_delivery as p


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = p.d.EXAMPLE.read_bytes()
        cls.inputs = p.law.prove()["bounds"]
        cls.report = p.analyze(cls.raw, p.DEFAULT_EXTRA_MS, cls.inputs)

    def test_supplied_profiles(self):
        self.assertEqual(self.report, json.loads(p.OUT.read_bytes()))
        small, early, later = self.report["methods"]
        self.assertEqual(
            [x["slots"] for x in (small, early, later)], [35825000, 35850000, 35855000]
        )
        for row in (small, early, later):
            self.assertLess(row["any_suffix_upper_ppb"], p.TARGET)
            self.assertGreaterEqual(row["changed_law_lower_ppb"], p.TARGET)
            for t in row["times"].values():
                self.assertGreater(t["margin_ps"], 0)
                self.assertEqual(t["strict_lead"], row is not early)
                self.assertGreater(t["deferred_ceiling_ps"], t["reference_floor_ps"])
        self.assertEqual(small["after_exception_lower_ppb"] - p.TARGET, 573)
        self.assertEqual(early["after_exception_lower_ppb"] - p.TARGET, -23728)

    def test_exact_latency_and_failure_edges(self):
        cfg = json.loads(self.raw)
        for delta in (0, 1):
            cfg["bad_ppb"] = 50573 + delta
            result = p.analyze(json.dumps(cfg).encode(), 0, self.inputs)
            self.assertEqual(
                result["methods"][0]["times"]["cold"]["strict_lead"], delta == 0
            )
        cfg = p.d.profile(self.raw)
        geo = p.d.plans()
        for study in self.report["methods"]:
            for mode in ("cold", "warm"):
                room = study["times"][mode]["maximum_extra_ps"]
                args = cfg, geo, mode, study["slots"]
                self.assertEqual(p.costs(*args, room)["margin_ps"], 1)
                self.assertEqual(p.costs(*args, room + 1)["margin_ps"], 0)
        for k in (1588, 1589):
            row = p.analyze(self.raw, k, self.inputs)["methods"][0]
            self.assertEqual(row["times"]["cold"]["strict_lead"], k == 1588)
            self.assertTrue(row["times"]["warm"]["strict_lead"])

    def test_overlapping_clock_is_maximum_over_paths(self):
        # Expand the two queues into all possible critical paths. Include
        # the loader-only path and an exactly divisible ordinary prefix.
        spec = p.d.profile(self.raw)
        g = p.d.plans()
        for slots in (11, 250010, 35825000):
            for load in (0, 160 * 10**12):
                spec["checker_load"] = load
                answer = p.costs(spec, g, "warm", slots)
                p0, c0 = p.d.origin(spec, "warm")[2:]
                ends = [*range(250000, slots - 10, 250000), slots - 10, slots]
                lengths = [r - l for r, l in zip(ends, [0, *ends[:-1]], strict=True)]
                ready = [
                    answer["origin_ps"][1]
                    + p.d.last_slot(g, e)[1]
                    + spec["transport"][1]
                    for e in ends
                ]
                ready[0] = max(p0, ready[0])
                a = [p.d.service(spec["producer"], b) for b in lengths]
                b = [p.d.service(spec["checker"], b) for b in lengths]
                latest = max(
                    start + sum(a[i : j + 1]) + sum(b[j:])
                    for i, start in enumerate(ready)
                    for j in range(i, len(ends))
                )
                bound = max(c0 + sum(b), latest) + spec["close"]
                self.assertEqual(bound, answer["concurrent_ceiling_ps"])
