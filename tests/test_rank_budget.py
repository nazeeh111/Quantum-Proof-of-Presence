"""Certificates for the optimum number of reserved setting pairs."""

import importlib.util
import io
import json
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

import setting_check as check
from scripts import setting as s
from qpv.core import digest, wire
from scripts import rank_budget as r
from scripts import setting_replay as examples

FAMILIES = ((10, 3), (10, 22), (11, 22))


class Budget(unittest.TestCase):
    def test_all_widths_and_final_floors(self):
        receipt = json.loads(r.OUT.read_bytes())
        self.assertEqual(receipt["analytic"], r.analytic())
        self.assertEqual(receipt["probability_scale"], 10**14)
        attainable = {}
        for group in receipt["profiles"]:
            chosen = {q["b"] for q in group["at_deadline"]}
            floor = Q(group["implemented_floor"])
            target = group["first_total_slots"]
            self.assertEqual(group["nominal_us"], 4 * target)
            self.assertGreaterEqual(floor, Q(group["class_floor"]))
            for item in group["at_deadline"]:
                self.assertGreaterEqual(Q(item["power_lower"], 10**14), r.ETA)
                b = item["b"]
                attainable[b, floor.denominator.bit_length() - 1] = target
                self.assertEqual(
                    r.continuation(b, floor), item["joint_miss_at_most_two_to_minus"]
                )
            for b in (*range(15), 100, 100_000, target):
                (row,) = [
                    v
                    for v in group["exclusions"]
                    if v["b_min"] <= b and (v["b_max"] is None or b <= v["b_max"])
                ]
                self.assertLess(Q(row["power_upper"], 10**14), r.ETA)
                self.assertGreaterEqual(
                    row["last_ordinary_slots"], target - b - int(b in chosen)
                )
        self.assertEqual(attainable, {p: s.DEADLINES[p] for p in FAMILIES})

    def test_dyadic_edges_and_error(self):
        self.assertEqual(s.lower_series(2, 1), 693147180559945)
        for b, h in FAMILIES:
            m = 4**b
            rho = Q(1, 2**h)
            marks = {1, m, m - 1, examples.CONTROLS[b, h][0]}
            for e in range(1, 2 * b + 1):
                j = int((1 - rho) * m / (2**e - rho))
                marks.update((j, j + 1))
            previous = 100 * r.TICK
            for j in sorted(marks - {0}):
                value = rho + (1 - rho) * m / j
                self.assertEqual(j * value + (m - j) * rho, m)
                low, up = r.c.finish.logarithm(value)
                got = s.winning_ticks(j, b, h)
                self.assertEqual(check.large_prize(j, m, h), got)
                self.assertLess(got, previous)
                self.assertLessEqual(got, low)
                self.assertLess(up - got, 64)
                previous = got
            for j in (1, examples.CONTROLS[b, h][0], m):
                exact = r.GATE - s.winning_ticks(j, b, h)
                for net, answer in ((exact, j), (exact - 1, j - 1)):
                    self.assertEqual(s.select(net, r.GATE, b, h), answer)
                    self.assertEqual(check.cutoff(net, r.GATE, m, h)[0], answer)

    def test_losing_score_and_suffix_identity(self):
        for (b, h), (winners, lost, hit, miss) in examples.CONTROLS.items():
            plan = s.template("edge", "biased", pairs=b, reserve_bits=h)
            ticks, _, gate = s.rules(plan)
            n = plan["early_slots"] - b
            k = (gate - 690_000_000_000_000 - n * ticks[3]) // (ticks[0] - ticks[3])
            prefix = k * ticks[0] + (n - k) * ticks[3]
            self.assertEqual(lost, prefix - h * 693147180559946)
            self.assertEqual(s.select(prefix, gate, b, h), winners)
            for expected, counts in ((gate, hit), (gate - 1, miss)):
                self.assertEqual(sum(counts) + plan["early_slots"], 60_000_000)
                self.assertEqual(
                    lost + sum(t * v for t, v in zip(ticks[:4], counts, strict=True)),
                    expected,
                )

    def test_stream_boundary_and_exact_raw_reader(self):
        top = s.ROOT / "build"
        top.mkdir(exist_ok=True)
        for b, h in FAMILIES:
            self.exercise(b, h, top)

    def exercise(self, b, h, top):
        plan = s.template("small", "biased", 1160 + b, pairs=b, reserve_bits=h)
        table, _, gate = s.rules(plan)
        score = 1160 * table[check.MAP[57]]
        limit, _ = check.cutoff(score, gate, 4**b, h)
        self.assertTrue(0 < limit < 4**b)

        def raw(rank):
            return bytes([57]) * 1160 + bytes(
                (rank >> (2 * i)) & 3 for i in reversed(range(b))
            )

        file = io.BytesIO(raw(limit - 1) + b"\xff")
        trace = io.BytesIO()
        spool = io.BytesIO()
        cert = s.consume(plan, file, trace, spool)
        self.assertEqual(file.tell(), 1160 + b)
        self.assertEqual((cert["status"], cert["consumed"]), ("CROSSING", 1160 + b))
        self.assertEqual(
            (cert["risk_denominator"], cert["max_total_standard_robustness"]),
            (2**64, 480),
        )
        final = json.loads(trace.getvalue().splitlines()[-1])
        self.assertEqual((final["rank"], final["winning"]), (limit - 1, limit))
        with self.assertRaisesRegex(ValueError, "missing"):
            s.consume(plan, io.BytesIO(raw(limit)), io.BytesIO(), io.BytesIO())
        with tempfile.TemporaryDirectory(dir=top, ignore_cleanup_errors=True) as tmp:
            a, t, c, f = [
                Path(tmp) / name for name in ("plan", "trace", "cert", "slots")
            ]
            a.write_bytes(wire(plan))
            t.write_bytes(trace.getvalue())
            c.write_bytes(wire(cert))
            f.write_bytes(spool.getvalue())
            pin = digest(wire(plan))
            self.assertEqual(check.verify(a, t, c, f, pin, True), cert)
            f.write_bytes(raw(limit))
            with self.assertRaisesRegex(ValueError, "incorrect observation"):
                check.verify(a, t, c, f, pin, True)
            f.write_bytes(spool.getvalue())
            a.write_bytes(wire(dict(plan, reserve_bits=3 if h == 22 else 22)))
            with self.assertRaisesRegex(ValueError, "unregistered plan"):
                check.verify(a, t, c, f, pin, True)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "timed input needs NumPy")
    def test_record_order_and_synthetic_tag_origin(self):
        top = s.ROOT / "build"
        top.mkdir(exist_ok=True)
        for b, h, mode in (
            (10, 3, "timed-lab"),
            (10, 22, "timed-replay"),
            (11, 22, "timed-replay"),
        ):
            plan = s.template(
                "time-unit", "manufactured", 1160 + b, pairs=b, reserve_bits=h
            )
            plan["evidence"] = mode
            packed = bytes([57]) * 1160 + bytes(b)
            clock = plan["geometry"]
            tape = b"".join(
                examples.tagged([packed[:301], packed[301:]], clock["gates_ps"])
            )
            self.assertEqual(s.lab.convert(tape, 0, clock), packed)
            self.assertEqual(s.lab.fast_convert(tape, 0, clock), packed)
            trace = io.BytesIO()
            result = s.consume(plan, io.BytesIO(tape + b"unused"), trace, io.BytesIO())
            self.assertEqual(result["status"], "CROSSING")
            self.assertEqual(result["plan"]["evidence"], mode)
            with tempfile.TemporaryDirectory(
                dir=top, ignore_cleanup_errors=True
            ) as tmp:
                paths = [Path(tmp) / v for v in ("plan", "trace", "cert", "spool")]
                for file, value in zip(
                    paths,
                    (wire(plan), trace.getvalue(), wire(result), tape),
                    strict=True,
                ):
                    file.write_bytes(value)
                pin = digest(wire(plan))
                self.assertEqual(check.verify(*paths, pin, True), result)
                duplicate = tape[:-38] + tape[-76:-38]
                paths[-1].write_bytes(duplicate)
                with self.assertRaisesRegex(ValueError, "clock sequence"):
                    check.verify(*paths, pin)
                with self.assertRaisesRegex(ValueError, "clock sequence"):
                    s.consume(plan, io.BytesIO(duplicate), io.BytesIO(), io.BytesIO())
                paths[0].write_bytes(
                    wire(
                        dict(
                            plan,
                            evidence="timed-lab"
                            if mode == "timed-replay"
                            else "timed-replay",
                        )
                    )
                )
                with self.assertRaisesRegex(ValueError, "unregistered plan"):
                    check.verify(*paths, pin)

    def test_reject_schema_mixup(self):
        new = s.template("small", "biased", pairs=11, reserve_bits=22)
        legacy = s.template("small", "biased")
        for p in (
            dict(new, pairs=9),
            dict(new, early_slots=11),
            dict(new, reserve_bits=3),
            dict(new, pairs=True),
            dict(new, schedule="three-pairs"),
            dict(new, version="bell-xy/1"),
            dict(legacy, reserve_bits=22),
            dict(new, expected_slots=35_818_981),
        ):
            for method in s.rules, check.parse:
                with self.assertRaises((KeyError, ValueError)):
                    method(p)
