"""Reduced cases for the probability calculation, separate from verifier validity."""

import itertools
import json
import unittest
from fractions import Fraction as Q
from unittest.mock import patch

from qpv.core import digest, table, wire
from scripts import advance_credit as adv
from scripts import advance_power as base
from scripts import delivery
from scripts import lag_kernel as k
from scripts.law_link import GOAL, PPB, laws

DATA = json.loads(base.OUT.read_bytes())
CREDIT = json.loads(adv.OUT.read_bytes())


def hit(tape, level):
    return next(
        (j for j, s in enumerate(itertools.accumulate(tape), 1) if s >= level), 999
    )


class Credit(unittest.TestCase):
    def test_commitments_and_endpoints(self):
        self.assertEqual(digest(wire(DATA["walk"])), base.WALK_SHA)
        self.assertEqual(digest(wire(CREDIT["walk"])), adv.WALK_SHA)
        self.assertEqual(wire(adv.summarize(DATA, CREDIT["walk"])), wire(CREDIT))
        self.assertEqual(digest(wire(DATA)), CREDIT["base_sha256"])
        self.assertEqual(DATA["paired_seconds_at_least"], 42)
        self.assertEqual(DATA["reference_whole_seconds"], 216)
        self.assertEqual(DATA["advanced_by_seconds"], 147)
        self.assertLess(DATA["walk"]["paired_proxy"][42][2], GOAL)
        self.assertGreater(DATA["paired_delivered_lower_ppb"], GOAL)
        self.assertEqual(CREDIT["lead_at_least_seconds"], 44)
        self.assertGreater(CREDIT["delivered_lower_ppb"], GOAL)
        self.assertLess(CREDIT["separate_suffix_lower_ppb"], GOAL)
        self.assertLess(CREDIT["tilt"]["mgf_upper_1e15"], 10**15)

    def test_all_atoms_and_threshold(self):
        plan, p, t, a, b, x, c = base.parameters()
        old, r = table(plan["candidates"][0], plan["extension"])
        self.assertEqual((b - a) * 10**15, 480 * (r - c))
        self.assertEqual(sum(p), 1)
        self.assertTrue(any(v < w for v, w in zip(old, x, strict=True)))
        for i, (v, w) in enumerate(zip(old, x, strict=True)):
            self.assertGreaterEqual(w, v)
            self.assertGreaterEqual(p[t.index(v)], laws()[0][i])
        with (
            patch.object(adv, "THETA", Q(1)),
            self.assertRaisesRegex(ValueError, "tilt"),
        ):
            adv.cap()

    def test_perturbation_and_clocks(self):
        self.assertEqual(
            CREDIT["nominal_lower_ppb"] + CREDIT["penalty_upper_ppb"],
            CREDIT["shifted_paired_lower_ppb"],
        )
        raw = delivery.EXAMPLE.read_bytes()
        self.assertEqual(
            CREDIT["changed_lower_ppb"] - CREDIT["delivered_lower_ppb"],
            2 * delivery.profile(raw)["bad_ppb"],
        )
        for name in ("cold", "warm"):
            low, high = base.clock(raw, name)
            self.assertEqual(sorted(low), low)
            self.assertEqual(sorted(high), high)
            d = CREDIT["lead_at_least_seconds"]
            lead = CREDIT["paired_lead_at_least_ps"][name]
            self.assertGreater(lead, 43 * 10**12)
            self.assertEqual(
                lead, min(b - a for a, b in zip(high[:-d], low[d:], strict=True))
            )
            bound = DATA["service"][name]
            self.assertEqual(bound["quantile_lead_at_least_ps"], low[215] - high[146])
            self.assertGreater(bound["quantile_lead_at_least_ps"], 68 * 10**12)

    def test_stopped_history_inclusion_exhaustive(self):
        # Three joint old-score and gain atoms, including ties, backwards
        # steps and overshoots. A fresh suffix starts just after tau.
        n = 7
        a, b, h = 4, 7, 2
        lost = 0
        for path in itertools.product(((-2, 1), (1, 0), (3, 1)), repeat=n):
            old = [o for o, _ in path]
            new = [o + g for o, g in path]
            t, r, w = hit(old, a - h), hit(old, b), hit(new, a)
            if r > n:
                continue
            self.assertLessEqual(w, hit(old, a))
            for d in (1, 2, 3):
                if r - t < d or r - w >= d:
                    continue
                lost += 1
                self.assertLess(sum(g for o, g in path[:t]), h)
                suffix = old[t:]
                f, j = hit(suffix, h), hit(suffix, b - a)
                self.assertLessEqual(j, n - t)
                self.assertLessEqual(j - f, d - 1)
        self.assertGreater(lost, 0)

    def test_proof_domain(self):
        for width, limit in [(0, 10**6), (Q(-1), 10**5), (Q(1, 10**8), k.TERMS)]:
            with self.assertRaisesRegex(ValueError, "proof domain"):
                k.budgets([Q(1)], [1], width=width, largest=limit)
        with self.assertRaisesRegex(ValueError, "coefficient error"):
            k.verify_constants(Q(1, 1000))

    def test_nesting_and_timeout_convention(self):
        x = DATA["walk"]
        for key in ("reference", "proxy"):
            col = x[key]
            self.assertEqual(len(col), 240)
            for j, (lo, hi) in enumerate(col):
                self.assertTrue(0 <= lo <= hi <= PPB)
                if j:
                    self.assertLessEqual(col[j - 1][0], hi)
        self.assertLess(x["reference"][-1][1], PPB)
        self.assertEqual(x["paired_proxy"][-1][1], 0)
        low = up = PPB
        for i, (d, l, h) in enumerate(x["paired_proxy"], 1):
            self.assertEqual(i, d)
            self.assertTrue(0 <= l <= h <= up and l <= low)
            self.assertLessEqual(l, x["reference"][-1][1])
            low, up = l, h
