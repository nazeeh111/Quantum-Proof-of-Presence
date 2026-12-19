"""Integer delivery bounds, including a one-picosecond failure margin."""

import copy
import itertools
import json
import unittest

from scripts import delivery as d


class Service(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = d.EXAMPLE.read_bytes()
        cls.base = d.profile(cls.raw)
        cls.g = d.plans()
        cls.result = d.comparison(cls.raw, recompute=False)

    def test_profile(self):
        for key, value in [
            ("unit", "ms"),
            ("version", "measurement"),
            ("bad_ppb", -1),
            ("bad_ppb", 1_000_000_001),
            ("reserve", [5, 4]),
            ("close", 0.1),
            ("close", True),
            ("transport", [-4, 7]),
            ("detector_ready", {"warm": [1, 2]}),
            ("checker", {"fixed": 4}),
            ("extra", 0),
        ]:
            raw = json.dumps({**self.base, key: value}).encode()
            with self.assertRaises(ValueError):
                d.profile(raw)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            d.profile(b'{"close":0,"close":1}')
        self.assertEqual(d.fixed(-1, 3), "-0.001")
        self.assertEqual(d.fixed(10**45 + 1, 6), "1" + "0" * 39 + ".000001")

    def test_shared_geometry_and_activation(self):
        lo, hi, producer, checker = d.origin(self.base, "warm")
        self.assertEqual((lo, hi), (100_000_000_000, 105_000_000_000))
        self.assertEqual((producer, checker), (330_000_000_000, 580_000_000_000))
        v = d.last_slot(self.g, 1)
        self.assertEqual(v, (-1000, 2_342_800))
        self.assertEqual(d.last_slot(self.g, 2), (3998999, 6342801))
        self.assertEqual(d.last_slot(self.g, 36_250_000)[0], 144_999_995_854_000)
        with self.assertRaises(ValueError):
            d.pipeline(self.base, "warm", self.g, 20, 4999)

    def test_exact_capacity(self):
        for r in self.result["rows"]:
            cap = r["largest_checker_cap_for_strict_lead_ps"]
            for x in (0,) if cap is None else (cap, cap + 1):
                with self.subTest(clock=r["look_ms"], kind=r["mode"], upper=x):
                    p = {**self.base, "checker": {"per_slot": 0, "fixed": x}}
                    trial = d.pipeline(
                        p,
                        r["mode"],
                        self.g,
                        r["look_ms"],
                        r["look_count"] * r["block_slots"],
                    )
                    self.assertEqual(
                        trial["signed_margin_ps"] > 0, cap is not None and x == cap
                    )
        self.assertEqual(
            [v["strict_lead_established"] for v in self.result["rows"]],
            [True, True, False] * 2,
        )
        self.assertEqual(
            {r["binding_block"] for r in self.result["rows"]}, {0, 1, 60, 181}
        )

    def test_reported_checker_limit(self):
        want = [(20_068_614_613, 20_069_000_000), (20_016_204_411, 20_017_000_000)]
        for kind, (limit, rounded) in zip(("cold", "warm"), want, strict=True):

            def margin(time, kind=kind):
                p = {**self.base, "checker": {"per_slot": 0, "fixed": time}}
                return d.pipeline(p, kind, self.g, 20, 36_100_000)["signed_margin_ps"]

            self.assertGreater(margin(limit), 0)
            self.assertLessEqual(margin(limit + 1), 0)
            self.assertLess(margin(rounded), 0)
            if kind == "cold":
                self.assertEqual(margin(limit), 5320)
                self.assertEqual(margin(rounded), -2782488820)

    def test_departure_formula(self):
        # Independent unfolded expression for each candidate source of backlog.
        samples = [0, 25_000_000_000, 100_000_000_000]
        for a, b in itertools.product(samples, repeat=2):
            p = copy.deepcopy(self.base)
            p["producer"] = {"fixed": a, "per_slot": 0}
            p["checker"] = {"fixed": b, "per_slot": 0}
            p["producer_load"] = p["checker_load"] = 0
            r = d.pipeline(p, "warm", self.g, 20, 50000)
            arrivals = [
                d.last_slot(self.g, k * 5000)[1] + 105_000_000_000 + 30_000_000_000
                for k in range(1, 11)
            ]
            peak = max(
                arrivals[i - 1] + (j - i + 1) * a + (11 - j) * b
                for i in range(1, 11)
                for j in range(i, 11)
            )
            self.assertEqual(peak + 30_000_000_000, r["finish_upper_ps"])

    def test_job_probability_budget(self):
        rows = self.result["rows"][:3]
        for i, r in enumerate(rows):
            upper = r["largest_common_exception_ppb"]
            for bad in (upper, upper + 1):
                raw = json.dumps({**self.base, "bad_ppb": bad}).encode()
                out = d.comparison(raw, recompute=False)
                q = out["rows"][i]
                self.assertEqual(q["probability_conditions_met"], bad == upper)
                self.assertEqual(q["timely_success_lower_ppb"], d.TARGET + upper - bad)
                self.assertGreaterEqual(
                    out["reference_success_by_cap_lower_ppb"], d.TARGET
                )
                self.assertLess(out["reference_early_upper_ppb"], d.TARGET)
                if bad > upper:
                    self.assertFalse(q["strict_lead_established"])
        self.assertEqual(
            [r["largest_common_exception_ppb"] for r in rows], [121297, 110836, 80912]
        )

    def test_profile_only(self):
        self.assertIn("assumptions", self.result["scope"])
        self.assertEqual(
            self.result, json.loads((d.ROOT / "results/delivery.json").read_bytes())
        )
        self.assertGreater(
            self.result["reference_cap_ps"]["cold"],
            self.result["reference_cap_ps"]["warm"],
        )


if __name__ == "__main__":
    unittest.main()
