"""Independent deadline checks, unfamiliar laws and chronological replay tests."""

import copy
import io
import json
import unittest
from fractions import Fraction as F
from itertools import product

import channel_check as reader
from qpv import core, lab
from scripts import channel as planner

FIXTURE = planner.ROOT / "data/broadcast-design.json"


def receipt(plan, data, *, timed=False):
    spool = io.BytesIO()
    ticket = planner.issue(plan, io.BytesIO(data), spool, timed=timed)
    spool.seek(0)
    answer = reader.evidence(
        plan, reader.sha(reader.canonical(plan)), spool, timed=timed
    )
    if ticket != answer:
        raise ValueError("issuer and reader differ")
    return answer


class Planning(unittest.TestCase):
    def test_any_coupling(self):
        # The independent-coin witness is not a certificate for all couplings.
        p = json.loads(FIXTURE.read_bytes())
        p["model"]["coupling"] = "all"
        with self.assertRaisesRegex(ValueError, "contraction"):
            reader.verify(p)
        for label in ("finite", "drift"):
            full = planner.propose_design(planner.model(label, coupled=True))
            self.assertIsNotNone(reader.verify(full))
            self.assertTrue(full["policy"])
        # The lower Frechet face changes at an edge interior.
        model = planner.model(high=".65:.85", low=".2:.4", coupled=True)
        box, axis, d = reader.inputs(model)
        corners = reader.vertices(box)
        self.assertIn((F(4, 5), F(1, 5), F(0)), corners)
        self.assertIn((F(13, 20), F(7, 20), F(0)), corners)
        cases, _ = planner.process(planner.corners(model), axis, d, model)
        # A fair z gates both links. Doubling the observed one frequencies
        # therefore recovers each marginal and the joint reception rate.
        laws = {
            tuple(2 * sum(p[j] for j in range(32) if j & mask == mask)
                  for mask in (8, 16, 24))
            for p in cases
        }
        self.assertEqual(laws, corners)

    def test_first_design(self):
        published = json.loads(FIXTURE.read_bytes())
        self.assertEqual(published["policy"]["slots"], 587500)
        self.assertGreater(
            published["symmetric"]["through"], 55 * published["policy"]["slots"]
        )
        self.assertEqual(planner.seconds(32314493), "129.257972")
        self.assertTrue(reader.verify(published))
        self.assertEqual(
            core.wire(planner.propose_design(planner.model())), FIXTURE.read_bytes()
        )

    def test_malformed_and_changed(self):
        x = json.loads(FIXTURE.read_bytes())
        for path, value in (
            (("risk_bits",), 63),
            (("physical",), True),
            (("policy", "slots"), 12500),
            (("policy", "rate"), 1),
            (("policy", "streak"), True),
            (("policy", "polarity"), -1),
            (("policy", "table", 0), 10000000000),
            (("model", "rho", 0), "0"),
            (("model", "lag"), 2),
            (("geometry", "target_mm", 0), 120000),
            (("symmetric", "through"), 60000000),
            (("symmetric", "q", 1), "1/8"),
            (("symmetric", "point", 0), "1/4"),
        ):
            p = copy.deepcopy(x)
            z = p
            for k in path[:-1]:
                z = z[k]
            z[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                reader.verify(p)

    def test_new_box_and_reversed_roles(self):
        for settings in (
            {
                "high": ".982:.989",
                "low": ".54:.57",
                "visibility": ".977:.988",
                "rho": ".61:.75",
                "tangent": "7/33",
            },
            {
                "high": ".99",
                "low": ".5",
                "visibility": ".995",
                "rho": "-.92:-.85",
                "tangent": "1/4",
            },
            {
                "high": ".995",
                "low": ".51",
                "visibility": "1",
                "rho": ".94",
                "tangent": "2/3",
                "lag": 2,
            },
        ):
            p = planner.propose_design(planner.model(**settings))
            w = p["policy"]
            self.assertTrue(w and w["streak"] > 0)
            self.assertEqual(
                w["polarity"], -1 if settings["rho"].startswith("-") else 1
            )
            self.assertEqual(w["order"], -1 if settings["tangent"] == "2/3" else 1)
            self.assertIsNotNone(reader.verify(p))
            # Stationary interior and both endpoints must remain covered by
            # the original vector, with no renewed search.
            for frac in (F(0), F(2, 5), F(1)):
                q = copy.deepcopy(p)
                q["symmetric"] = None
                for name in reader.KEYS:
                    a, b = map(F, p["model"][name])
                    q["model"][name] = [str(a + (b - a) * frac)] * 2
                reader.verify(q)
            # Neither implementation can cross on a short all-zero prefix.
            with self.assertRaises(ValueError):
                receipt(p, bytes(25000))

    def test_delayed_boundary(self):
        m = planner.model("stale")
        p = planner.propose_design(m)
        self.assertTrue(p["exclusion"])
        reader.verify(p)
        p["model"]["lag"] = 1
        with self.assertRaises(ValueError):
            reader.verify(p)
        for args in (
            {"high": "0", "low": "0"},
            {"high": "0.5", "low": "0.5", "rho": "-1"},
            {"high": "1", "low": "0", "rho": "0", "tangent": "1"},
            {"high": ".99", "low": ".44", "rho": "-.4:.9"},
        ):
            q = planner.propose_design(planner.model(**args))
            self.assertTrue(q["exclusion"])
            reader.verify(q)
        self.assertRaises(ValueError, planner.model, lag=0)
        self.assertRaises(ValueError, planner.model, low=".8:.99", high=".94")
        self.assertRaises(ValueError, planner.model, packet=0)

    def test_d_step_intervals(self):
        for a, b in ((-1, -1), (-4, 8), (-6, -2), (1, 1), (3, 8)):
            p = (F(a, 8), F(b, 8))
            for d in range(1, 9):
                q = {"rho": list(map(str, p))}
                self.assertEqual(
                    planner.correlation(q, d),
                    tuple(2 * x - 1 for x in reader.lag_interval(p, d)),
                )

    def test_exact_continuation_table(self):
        # Against explicit update of the length and sign for either flip.
        for k in range(1, 5):
            for polarity, order in product((-1, 1), repeat=2):
                maps = planner.maps(k, polarity, order)
                for j, pair in enumerate(maps):
                    m = j - k
                    for (a, l, z, r), f in zip(pair, (1, -1), strict=True):
                        self.assertEqual(
                            a,
                            0
                            if abs(m) < k
                            else 1
                            if m * f * polarity * order > 0
                            else 2,
                        )
                        self.assertEqual(z, k)
                        for i, signal in ((l, -1), (r, 1)):
                            cont = m * f * polarity * signal > 0
                            self.assertEqual(
                                i, k + signal * min(k, 1 + abs(m) if cont else 1)
                            )

    def test_no_overread_and_exact_raw_gate(self):
        p = json.loads(FIXTURE.read_bytes())
        blob = bytes([24]) * (2 * p["model"]["packet"])
        result = receipt(p, blob)
        self.assertEqual(result["status"], "CROSSING")
        self.assertEqual(result["consumed"], 12500)
        self.assertEqual(result["active"], 12499)
        pin = reader.sha(reader.canonical(p))
        for data in (blob, blob[:12499], b"\x7f" + blob[1:12500]):
            with self.assertRaises(ValueError):
                reader.evidence(p, pin, io.BytesIO(data))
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
            for j in range(12500)
        )
        timed = receipt(p, tags, timed=True)
        self.assertEqual(result["lower_log_ticks"], timed["lower_log_ticks"])
        self.assertNotEqual(result["raw_sha256"], timed["raw_sha256"])
        with self.assertRaises(ValueError):
            reader.evidence(p, pin, io.BytesIO(tags[38:]), timed=True)
