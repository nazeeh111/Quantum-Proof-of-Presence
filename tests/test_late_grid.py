"""Independent checks for release just before a final bet, timing and power."""

import itertools
import json
import math
import unittest
from fractions import Fraction as Q

import setting_check
from qpv.core import wire
from scripts import late_delivery as d
from scripts import late_grid as g
from scripts import setting


class Walk(unittest.TestCase):
    def test_damped_fourier_coefficients(self):
        for r in (0, 1, 3, 4, 16, 189, 4096):
            values = [complex(a, b) / den for a, b, den in g.coeff(r)]
            s = 1 + r * 0.25j
            expected = [s**-2, 1 / (s * (s + 1)), 2 / s**3, 1 / (s * s * (s + 1))]
            for x, y in zip(values, expected, strict=True):
                self.assertLess(abs(x - y), 1e-13 * abs(y))
            self.assertLess(abs(values[0] - values[1] - values[3]), 1e-14)

    def test_ties_and_mixed_moment(self):
        # Enumerate paths directly, retaining repeated maxima and exact returns.
        rows = []
        for length in range(1, 6):
            paths = list(itertools.product((-1, 0, 1, 2), repeat=length))
            n = len(paths)
            totals = [0, 0, 0]
            for path in paths:
                w = max(-sum(path), 0)
                totals[0] += w
                totals[1] += round((1 - math.exp(-w)) * 10**12)
                totals[2] += w * w
            a = Q(totals[0], n)
            b = Q(totals[1], n * 10**12)
            c = Q(totals[2], n)
            e = Q(1, 10**12)
            rows.append(((a, a), (b - e, b + e), (c, c), (a - b - e, a - b + e)))
            lower = g.moment_side(rows, Q(1, 2), False)
            upper = g.moment_side(rows, Q(1, 2), True)
            actual = [[] for _ in range(5)]
            for path in paths:
                high = max(itertools.accumulate(path, initial=0))
                drop = high - sum(path)
                t = math.exp(-drop)
                v = drop + t - 1
                for dest, x in zip(
                    actual, (drop, t, v, drop * drop, high * v), strict=True
                ):
                    dest.append(x)
            for group, lo, hi in zip(actual, lower, upper, strict=True):
                value = math.fsum(group) / n
                self.assertLessEqual(float(lo) - 1e-15, value)
                self.assertLessEqual(value, float(hi) + 1e-15)
                self.assertLess(hi - lo, Q(1, 10**8))

    def test_discrete_time_calendar(self):
        for step, n in ((50, 121), (100, 61)):
            plan = setting.template(
                "job", "source", pairs=10, reserve_bits=22, late_ms=step
            )
            self.assertEqual(setting_check.parse(plan), g.N)
            self.assertEqual(setting.rules(plan)[-1], g.rank.GATE)
            self.assertEqual(
                (plan["first_grid_slot"], plan["grid_slots"]), (g.START, step * 250)
            )
            self.assertEqual(
                plan["first_grid_slot"] + (n - 1) * plan["grid_slots"] + 10, g.N
            )
            for key, value in (
                ("grid_slots", 0),
                ("first_grid_slot", 34_250_000),
                ("schedule", "reserved-pairs"),
                ("pairs", 11),
                ("reserve_bits", 3),
                ("early_slots", g.N - 1),
                ("attempt", 2),
                ("version", "bell-xy/2"),
                ("future_hit", True),
            ):
                for parser in (setting.rules, setting_check.parse):
                    with self.assertRaises(ValueError):
                        parser(dict(plan, **{key: value}))


class Service(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analytic = json.loads(g.OUT.read_bytes())
        cls.raw = d.EXAMPLE.read_bytes()
        cls.report = d.analyze(cls.raw, 100, cls.analytic)

    def test_release(self):
        self.assertEqual(self.report, json.loads(d.OUT.read_bytes()))
        self.assertLess(
            self.analytic["one_look_success_lower"] / self.analytic["scale"], 0.97725
        )
        for step, row in self.report["grids_ms"].items():
            power = self.analytic["grids_ms"][step]
            self.assertTrue(power["qualifies"])
            self.assertEqual(
                power["success_lower"],
                self.analytic["one_look_success_lower"] + power["gain_lower"],
            )
            self.assertGreaterEqual(row["after_exception_lower_ppb"], 977250000)
            for path in row["times"].values():
                self.assertTrue(path["all_leads_certified"])
                self.assertGreater(path["margins_ps"]["average"], 1800000000000)
                self.assertGreater(
                    path["deferred_upper_ps"],
                    path["reference_intervals_ps"]["average"][1],
                )
        self.assertEqual(self.report["joint_miss_upper_ppb_before_service"], 3300)

    def test_exception_gate(self):
        changed = json.loads(self.raw)
        changed["bad_ppb"] = self.report["grids_ms"]["100"]["max_exception_ppb"] + 1
        r = d.analyze(wire(changed), 100, self.analytic)
        for k in ("cold", "warm"):
            self.assertFalse(r["grids_ms"]["100"]["times"][k]["all_leads_certified"])
            self.assertTrue(r["grids_ms"]["50"]["times"][k]["all_leads_certified"])

    def test_queue_bound_and_every_earlier_look(self):
        spec = d.service.d.profile(self.raw)
        geometry = d.service.d.plans()
        for step in (50, 100):
            for mode in ("cold", "warm"):
                row = self.report["grids_ms"][str(step)]["times"][mode]
                widths = (
                    [250_000] * 136 + [249_990] + [step * 250] * (6000 // step) + [10]
                )
                self.assertEqual(sum(widths), g.N)
                self.assertEqual(len(widths), row["packet_count"])
                _, late, producer, checker = d.service.d.origin(spec, mode)

                def costs(key, widths=widths):
                    return [
                        spec[key]["fixed"] + v * spec[key]["per_slot"] for v in widths
                    ]

                a, b = costs("producer"), costs("checker")
                times = [
                    late + d.service.d.last_slot(geometry, n)[1] + spec["transport"][1]
                    for n in itertools.accumulate(widths)
                ]
                times[0] = max(times[0], producer)
                sa = list(itertools.accumulate(a, initial=0))
                sb = list(itertools.accumulate(b, initial=0))
                ending = []
                first = -1
                # Unroll every possible path to each authorized early stop.
                for j in range(len(widths)):
                    first = max(
                        first,
                        max(times[i] + sa[j + 1] - sa[i] - sb[j] for i in range(j + 1)),
                    )
                    if j >= 136:
                        ending.append(
                            max(first, checker)
                            + sb[j + 1]
                            + spec["close"]
                            + 100 * 10**9
                        )
                self.assertEqual(max(ending), row["latest_completion_ps"])
                for delta in (0, 1):
                    x = d.service.costs(
                        spec,
                        geometry,
                        mode,
                        g.N,
                        row["max_additional_ps"] + delta,
                        grid=step * 250,
                    )
                    self.assertEqual(x["margin_ps"], 1 - delta)


if __name__ == "__main__":
    unittest.main()
