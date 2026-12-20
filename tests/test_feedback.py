"""Independent small feedback paths, numerical bounds and delivery recurrences."""

import copy
import hashlib
import itertools
import json
import math
import unittest
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as F

from scripts import cadence, delivery
from scripts import feedback as fb


def interruptions(signs, cap, *, offset=0):
    used = k = 0
    last = False
    for j in range(len(signs) - 1 + cap):
        lost = cadence.missing("feedback", j + offset, cap - used, last)
        if lost:
            last = False
            used += 1
        else:
            last = signs[k]
            k += 1
        if k == len(signs):
            break
    return k, used


def serial(profile, kind, grid, ms, slots):
    """Use the integer recurrence without fp.delivery helpers."""
    width = 250 * ms
    t0 = profile["prepare_fixed_score"][1] + profile["reserve"][1]
    prod = t0 + profile["producer_load"]
    check = t0 + profile["checker_load"]
    start = max(t0, profile["detector_ready"][kind][1])
    period = grid["period_ps"]
    for k in range(width, slots + 1, width):
        at = (k - 1) * period
        visible = (
            start
            + at
            + grid["offset_ps"]
            + (at * grid["drift_ppb"] + 999999999) // 10**9
        )
        visible += max(grid["gates_ps"]) + profile["transport"][1]
        prod = (
            max(visible, prod)
            + profile["producer"]["fixed"]
            + width * profile["producer"]["per_slot"]
        )
        check = (
            max(prod, check)
            + profile["checker"]["fixed"]
            + width * profile["checker"]["per_slot"]
        )
    return check + profile["close"]


class Feedback(unittest.TestCase):
    def test_every_short_history_and_late_forcing(self):
        # n+1 potential active draws detect strictly more than n arrivals.
        for n in range(1, 10):
            for b in range(n + 1):
                mass = F(0)
                for signs in itertools.product((False, True), repeat=n + 1):
                    positive = sum(signs[:n])
                    k, u = interruptions(signs, b)
                    self.assertEqual(k > n, positive < b)
                    self.assertEqual(u < b, k > n)
                    if k > n:
                        count = positive + signs[-1]
                        mass += F(18, 25) ** count * F(7, 25) ** (n + 1 - count)
                    # With the deadline guard, more outages can only help
                    # spend the allowance. Ending at 240 forces it here.
                    _, end = interruptions(signs, b, offset=240 - (n + b))
                    self.assertEqual(end, b)
                self.assertEqual(mass, fb.shortage(n, b))
        # Fifteen triggered outages before the last minute are not certain.
        used = 0
        for j in range(240):
            used += cadence.missing("feedback", j, 75 - used, False)
        self.assertEqual(used, 60)

    def test_do_not_condition_on_spending(self):
        # None of the short paths invoke the final guard.
        signs = list(itertools.product((False, True), repeat=2))
        spent = [s for s in signs if interruptions(s, 1)[1]]
        self.assertEqual(sum(s[0] for s in spent), len(spent))
        self.assertEqual(sum(s[0] for s in signs), len(signs) // 2)

    def test_padding_preserves_likelihood(self):
        # Draw from two stacks. Keep an acceptance event that may use fewer
        # than n active coins, and may hit on a zero-response slot.
        p, q = F(3, 5), F(1, 4)
        n, b = 5, 3
        observed = converted = short = zero = F(0)
        for bits in itertools.product((0, 1), repeat=n + b):
            active, blank = bits[:n], bits[n:]
            yes = sum(active)
            a, c = 0, 0
            past = 0
            score = 0
            for _ in range(n + b):
                lost = past and c < b
                if lost:
                    score += 2 * blank[c] - 1
                    past = 0
                    c += 1
                elif a < n:
                    past = active[a]
                    score += 3 * past - 1
                    a += 1
                else:
                    break
                if score >= 3:
                    w = p**yes * (1 - p) ** (n - yes) / 2**b
                    observed += w
                    short += w * (a < n)
                    zero += w * bool(lost)
                    converted += (
                        q**yes
                        * (1 - q) ** (n - yes)
                        / 2**b
                        * (p / q) ** yes
                        * ((1 - p) / (1 - q)) ** (n - yes)
                    )
                    break
        self.assertEqual(observed, converted)
        self.assertTrue(0 < short < observed < 1)
        self.assertGreater(zero, 0)

    def test_trigger_and_grid_sign(self):
        p, ticks, _ = fb.fp.model()
        with localcontext() as c:
            c.prec = 70
            law = [D(x.numerator) / x.denominator for x in p]
            mean = sum(a * b for a, b in zip(law, ticks))
            var = sum(a * (b - mean) ** 2 for a, b in zip(law, ticks))
            third = sum(a * abs(b - mean) ** 3 for a, b in zip(law, ticks))
            berry = third / (2 * (D(250000) * var**3).sqrt())
            z = mean * (D(250000) / var).sqrt()
            self.assertLess(berry, D("0.065925"))
            self.assertGreater(z, D("0.79380"))
            self.assertGreater(
                0.5 * (1 + math.erf(float(z) / math.sqrt(2))) - float(berry), 0.72
            )
        self.assertLess(fb.shortage(165, 75), F(24, 10**14))
        self.assertLess(fb.shortage(139, 75), F(2, 10**6))
        self.assertLess(fb.shortage(142, 75), F(4, 10**7))
        with self.assertRaises(ValueError):
            fb.shortage(1, 2)

    def test_profile_and_deadlines(self):
        receipt = json.loads((fb.ROOT / "results/feedback.json").read_bytes())
        prob = fb.probability(False)
        self.assertEqual(prob, receipt["probability"])
        self.assertLess(prob["single"]["success_upper_ppb"], fb.TARGET)
        self.assertLess(prob["constant_class"]["success_upper_ppb"], fb.TARGET)
        self.assertLess(prob["whole_early"]["success_upper_ppb"], fb.TARGET)
        for row in (prob["whole"], prob["fine"], *prob["pairs"]):
            self.assertGreater(row["success_lower_ppb"], fb.TARGET)
        raw = delivery.EXAMPLE.read_bytes()
        self.assertEqual(fb.comparison(prob, raw), receipt["delivery"])
        clock = receipt["delivery"]
        self.assertEqual(clock["profile_sha256"], hashlib.sha256(raw).hexdigest())
        profile = delivery.profile(raw)
        geometry = delivery.plans()
        for kind in ("warm", "cold"):
            self.assertTrue(clock[kind]["all_caps_earlier"])
            for b, row in enumerate(clock[kind]["rows"]):
                self.assertEqual(b, row["cap_seconds"])
                for interval, n, key in (
                    (20, 36100000, "fine_finish_upper_ps"),
                    (1000, 36250000, "reference_finish_upper_ps"),
                ):
                    self.assertEqual(
                        row[key],
                        serial(profile, kind, geometry, interval, n + b * 250000),
                    )
        for j in (0, 1):
            profile["bad_ppb"] = clock["maximum_exception_ppb"] + j
            got = fb.comparison(prob, json.dumps(profile).encode())
            self.assertEqual(got["probability_conditions_met"], j == 0)
            self.assertEqual(got["cold"]["all_caps_earlier"], j == 0)

    def test_closed_form_under_backlog(self):
        config = delivery.profile(delivery.EXAMPLE.read_bytes())
        g = delivery.plans()
        for service in ("checker", "producer", "producer_load", "checker_load"):
            model = copy.deepcopy(config)
            if service.endswith("load"):
                model[service] = 50 * 10**12
            else:
                model[service]["fixed"] = 5 * 10**10
            for k in (1, 2, 39, 900):
                self.assertEqual(
                    fb.finish(model, "warm", g, 20, k * 5000),
                    serial(model, "warm", g, 20, k * 5000),
                )
        altered = dict(g, period_ps=4000001)
        with self.assertRaisesRegex(ValueError, "fractional"):
            fb.finish(config, "warm", altered, 20, 5000)
        with self.assertRaisesRegex(ValueError, "scheduled"):
            fb.finish(config, "warm", g, 20, 4999)


if __name__ == "__main__":
    unittest.main()
