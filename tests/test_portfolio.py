"""Risk sharing, erasure certificates and exact first-look replay."""

import copy
import io
import math
import unittest

import check
import portfolio_check as independent
from qpv import core, lab
from scripts import portfolio


class Portfolio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan, raw = check.single(portfolio.DEMO)
        cls.pin = core.digest(raw)
        independent.verify(cls.plan, cls.pin)

    def test_optimum(self):
        p = self.plan
        self.assertEqual(
            self.pin, "0b44827555c05a9f68c8224691b7b6ed04f50b4bf7a9d36c514899f232d5bed4"
        )
        self.assertEqual(p["slots"], [725000, 3137500, 24625000, 412500, 1212500])
        self.assertEqual(sum(p["weights"]), 1 << 24)
        self.assertEqual(p["extra_packets"], 7)
        self.assertEqual(independent.continuous_floor(p), 17527459)
        self.assertGreater(independent.continuous_floor(p), independent.POOL)
        self.assertEqual(p, portfolio.allocate(p["designs"], 50000, 4))
        tables = independent.verify(p)
        spare = []
        for z, (design, table) in enumerate(zip(p["designs"], tables, strict=True)):
            x = independent.arithmetic(design, table, 50000, 4)
            n = p["baseline"][z]
            edge = n + 6 * 12500
            t = p["obstruction"][z]
            self.assertGreaterEqual(x(edge), independent.fee(t))
            if t > 1:
                self.assertLess(x(edge), independent.fee(t - 1))
            # Ceil log(5) exact for the equal-weight comparison.
            first = next(
                k
                for k in range(100)
                if x(n + k * 12500) >= check.ln_bounds(portfolio.F(5))[1]
            )
            spare.append(first)
        self.assertEqual(spare, [1, 7, 54, 0, 2])
        self.assertEqual(max(spare) * 12500 / 250000, 2.7)

    def test_unfamiliar_subset_and_duplicate(self):
        a, b = self.plan["designs"][:2]
        p = portfolio.allocate([a, a], 38100, 9)
        self.assertEqual(p["weights"], [independent.POOL] * 2)
        self.assertEqual(p["extra_packets"], 0)
        q = portfolio.allocate([a, b, a], 11500, 8)
        self.assertEqual(q["weights"][0], q["weights"][2])
        self.assertEqual(sum(q["weights"][:2]), independent.POOL)
        independent.verify(q)
        no_cut = portfolio.allocate(self.plan["designs"])
        self.assertEqual(no_cut["extra_packets"], 6)
        self.assertGreaterEqual(independent.continuous_floor(no_cut), independent.POOL)
        self.assertRaises(ValueError, portfolio.allocate, [a], 10**6, 1)
        self.assertRaises(ValueError, portfolio.allocate, [a], 0, 3)
        other = copy.deepcopy(b)
        other["model"]["packet"] = 6250
        self.assertRaises(ValueError, portfolio.allocate, [a, other])

    def test_opposite_notation_for_one_score(self):
        p = self.plan["designs"][2]
        alias = copy.deepcopy(p)
        w = alias["policy"]
        w["polarity"] *= -1
        w["table"] = [w["table"][independent.basic.flip(j)] for j in range(32)]
        self.assertEqual(independent.behavior(w), independent.behavior(p["policy"]))
        a = portfolio.allocate([p, alias], 50000, 4)
        self.assertEqual(a["weights"], [independent.POOL] * 2)
        self.assertEqual(a["baseline"], a["slots"])
        self.assertEqual(a["extra_packets"], 0)
        line = portfolio.Limit(alias, 50000, 4)
        self.assertEqual(line.look(independent.POOL // 2) - line.baseline, 24)
        # With a longer streak the two polarities trigger on different histories.
        w = copy.deepcopy(w)
        w["streak"] = 2
        other = copy.deepcopy(p["policy"])
        other["streak"] = 2
        self.assertNotEqual(independent.behavior(w), independent.behavior(other))
        p0, p1 = self.plan["designs"][:2]
        unique = portfolio.allocate([p0, p1, p], 50000, 4)
        all_four = portfolio.allocate([p0, p1, p, alias], 50000, 4)
        self.assertEqual(unique["extra_packets"], all_four["extra_packets"])
        self.assertEqual(
            independent.continuous_floor(unique), independent.continuous_floor(all_four)
        )

    def test_reject_spoiled_design_at_new_digest(self):
        for field in (
            "weights",
            "obstruction",
            "baseline",
            "slots",
            "extra_packets",
            "scope",
        ):
            bad = copy.deepcopy(self.plan)
            if field == "extra_packets":
                bad[field] -= 1
            elif field == "scope":
                bad[field] = "unconditional"
            else:
                bad[field][0] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                independent.verify(bad, core.digest(core.wire(bad)))
        duplicate = portfolio.allocate([self.plan["designs"][1]] * 2)
        duplicate["weights"][0] -= 1
        self.assertRaises(ValueError, independent.verify, duplicate)
        for outer in ("outage_ppm", "bursts_per_million"):
            q = copy.deepcopy(self.plan)
            q[outer] = 10**6
            self.assertRaises(ValueError, independent.verify, q)

    def test_stream_and_early_stop(self):
        src = portfolio.Example(self.plan, 1, True)
        spool = io.BytesIO()
        r = portfolio.issue(self.plan, src, spool)
        self.assertEqual(r["status"], "CROSSING")
        self.assertEqual(r["consumed"], 300000)
        self.assertEqual(src.j * 12500, r["consumed"])
        self.assertEqual(
            r["debit_upper_ticks"],
            [480 * price for _, price in independent.verify(self.plan)],
        )
        raw = spool.getvalue()
        spool.seek(0)
        self.assertEqual(independent.evidence(self.plan, self.pin, spool), r)
        for bad in (raw[:-1], raw + b"\x00", b"\x40" + raw[1:]):
            with self.assertRaises(ValueError):
                independent.evidence(self.plan, self.pin, io.BytesIO(bad))

    def test_activation_and_packet_reset(self):
        # After the complete neutral packet the previous sign is unknown.
        # Every later packet starts with the last observation of the preceding one.
        p = portfolio.allocate([self.plan["designs"][0]] * 2)
        data = bytes([24]) * 37500
        out = io.BytesIO()
        result = portfolio.issue(p, io.BytesIO(data), out)
        self.assertEqual(result["winner"], 0)
        self.assertEqual(result["consumed"], 25000)
        self.assertEqual(result["active"], [12499, 12499])
        pin = core.digest(core.wire(p))
        out.seek(0)
        self.assertEqual(result, independent.evidence(p, pin, out))
        tags = b"".join(
            lab.TAG.pack(
                j,
                0,
                0,
                0,
                1,
                1,
                1,
                1291000,
                1429000,
                1750000,
                1860000,
                2341800,
                2209501,
            )
            for j in range(result["consumed"])
        )
        tagged = io.BytesIO()
        r = portfolio.issue(p, io.BytesIO(tags), tagged, timed=True)
        tagged.seek(0)
        self.assertEqual(independent.evidence(p, pin, tagged, True), r)
        self.assertEqual(r["lower_log_ticks"], result["lower_log_ticks"])
        self.assertNotEqual(r["raw_sha256"], result["raw_sha256"])
        self.assertRaises(
            ValueError, independent.evidence, p, pin, io.BytesIO(tags[38:]), True
        )

    def test_small_monotone_fees(self):
        grid = {1, independent.POOL}
        for j in range(1, 25):
            grid.update((2**j, 2**j - 1))
        previous = math.inf
        for n in sorted(grid):
            now = independent.fee(n)
            self.assertLess(now, previous)
            self.assertEqual(now, portfolio.surcharge(n))
            previous = now
