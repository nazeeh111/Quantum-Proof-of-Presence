"""Stopped receipts from raw vector records, including negative controls."""

import io
import sqlite3
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

import vector_check as alt
import vector_run as v
from scripts import task_power as power
from scripts import vector_demo as demo


def packet(p, i, x=1, y=1, miss=0, miss2=None, late=None):
    m = p["rule"]["width"]
    n = (m + 7) // 8
    a, b, A, B, h, k = p["geometry"]["gates_ps"]
    if miss2 is None:
        miss2 = miss
    target = ((1 << m) - 1) if x * y else 0
    hdr = v.HEADER.pack(i, x, y, 0, a, b, h, k, late if late is not None else A, B)
    return (
        hdr
        + bytes(n)
        + (target ^ ((1 << miss) - 1)).to_bytes(n, "little")
        + (target ^ ((1 << miss2) - 1)).to_bytes(n, "little")
    )


def create(p, src, out):
    (out / "plan.json").write_bytes(v.wire(p))
    with (out / "capture.raw").open("xb") as a, (out / "trace.jsonl").open("xb") as b:
        r = v.stream(p, src, a, b)
    (out / "certificate.json").write_bytes(v.wire(r))
    return r


def vector_plan(method, b, kind):
    return v.make_plan(
        "control", "simulation", "f" * 64, demo.demo_plan()["geometry"], method, b, kind
    )


class VectorReader(unittest.TestCase):
    def scratch(self):
        root = demo.ROOT / "build"
        root.mkdir(exist_ok=True)
        context = tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True)
        self.addCleanup(context.cleanup)
        return Path(context.name)

    def test_two_sided_and_one_bit_failures(self):
        p = vector_plan("threshold", 0, "max")
        g = p["geometry"]
        a, b, A, B, h, k = g["gates_ps"]
        t = packet(p, 0, miss=24, miss2=25)
        self.assertEqual(v.parse_task(t, 0, g, 100), (1, 1, 76, 75, [False, False]))
        self.assertEqual(alt.extract(t, 0, 100, g), ((1, 1), [False, False], [76, 75]))
        for late, expected in ((A, 76), (A + 1, 0), (-1, 0)):
            t = packet(p, 0, miss=24, miss2=25, late=late)
            self.assertEqual(v.parse_task(t, 0, g, 100)[2:4], (expected, 75))
            self.assertEqual(alt.extract(t, 0, 100, g)[2], [expected, 75])
        for broken in [
            t[:-1],
            t[:-1] + bytes((128,)),
            packet(p, 1),
            packet(p, 0, late=-2),
            v.HEADER.pack(0, 1, 1, 0, a - 1, b, h, k, A, B) + bytes(39),
            v.HEADER.pack(0, 1, 2, 0, a, b, h, k, A, B) + bytes(39),
        ]:
            with self.assertRaises(ValueError):
                alt.extract(broken, 0, 100, g)
            with self.assertRaises(ValueError):
                v.parse_task(broken, 0, g, 100)
        initial = packet(p, 0, miss=24, miss2=25)
        raw = initial + b"".join(packet(p, i) for i in range(1, 400))
        out = self.scratch()
        r = create(p, io.BytesIO(raw), out)
        with (out / "trace.jsonl").open("rb") as f:
            self.assertEqual(v.parse(f.readline())["gross_ticks"], alt.units(F(3, 4)))
        self.assertEqual(r, alt.verify(out, v.digest(v.wire(p)), True))

    def test_all_modes_first_decision_and_continuation(self):
        for method, b, kind in [
            ("clip", 480, "product"),
            ("wide", 480, "max"),
            ("threshold", 0, "max"),
            ("frequency", 0, "product"),
            ("setting", 480, "dual"),
        ]:
            p = vector_plan(method, b, kind)
            raw = b"".join(packet(p, i, x=0) for i in range(4000))
            out = self.scratch()
            src = io.BytesIO(raw)
            r = create(p, src, out)
            pin = v.digest(v.wire(p))
            self.assertEqual(r, alt.verify(out, pin, True))
            self.assertEqual(src.tell(), r["bytes_per_task"] * r["consumed"])
            self.assertLess(src.tell(), len(raw))
            if method == "setting":
                self.assertEqual(r["consumed"], 1615)
            if method == "wide":
                self.assertEqual(r["consumed"], 1812)
            with (out / "capture.raw").open("ab") as f:
                f.write(b"0")
            with self.assertRaises(ValueError):
                alt.verify(out, pin)

    def test_plan_and_mutations(self):
        p = demo.demo_plan()
        for k, z in (
            ("assumptions", p["assumptions"][:-1]),
            ("horizon", True),
            ("slots", 3),
            ("rule", {**p["rule"], "price": "1/2"}),
            ("geometry", {**p["geometry"], "window_ps": [0, 1234]}),
            ("geometry", {**p["geometry"], "target_mm": [82000, 140000, 88000]}),
        ):
            with self.assertRaises(ValueError):
                v.validate({**p, k: z})
            with self.assertRaises(ValueError):
                alt.specification({**p, k: z})
        out = self.scratch()
        r = create(
            p, io.BytesIO(b"".join(packet(p, i, miss=512) for i in range(4000))), out
        )
        pin = v.digest(v.wire(p))
        self.assertEqual("TIMEOUT", r["status"])
        self.assertEqual(4000, alt.verify(out, pin)["consumed"])
        with self.assertRaises(ValueError):
            alt.verify(out, pin, True)
        with self.assertRaises(ValueError):
            alt.verify(out, "0" * 64)
        for filename in ("capture.raw", "trace.jsonl", "certificate.json", "plan.json"):
            path = out / filename
            old = path.read_bytes()
            path.write_bytes(old[:123] + bytes([old[123] ^ 1]) + old[124:])
            with self.assertRaises((ValueError, KeyError)):
                alt.verify(out, pin)
            path.write_bytes(old)
        self.assertEqual(v.wire(r), v.wire(alt.verify(out, pin)))

    def test_first_seven_favorable_branches(self):
        p = demo.demo_plan()
        for j, expected in enumerate(power.adaptive_certificate()["branches"], 1):
            data = b"".join(
                packet(p, i, x=0 if i == j - 1 else 1, y=0) for i in range(4000)
            )
            r = v.stream(p, io.BytesIO(data), io.BytesIO(), io.BytesIO())
            if j < 8:
                self.assertEqual(r["consumed"], 1615)
                self.assertEqual(
                    r["gross_ticks"] - r["debit_ticks"] - r["risk_ticks"],
                    expected["margin_ticks"],
                )
            else:
                self.assertGreater(r["consumed"], 1615)

    def test_nonrollback_spend_and_retry_price(self):
        p = vector_plan("frequency", 0, "max")
        p["slots"] = 2
        out = self.scratch()
        plan = out / "plan"
        data = out / "data"
        guard = out / "registry.sqlite"
        plan.write_bytes(v.wire(p))
        data.write_bytes(b"partial")
        pin = v.digest(v.wire(p))
        with self.assertRaises(ValueError):
            v.run(plan, data, out / "fail", guard, "1" * 64)
        self.assertFalse(guard.exists())
        with self.assertRaisesRegex(ValueError, "truncated"):
            v.run(plan, data, out / "short", guard, pin)
        with self.assertRaisesRegex(ValueError, "reuse"):
            v.run(plan, data, out / "replace", guard, pin)
        self.assertFalse((out / "short" / "certificate.json").exists())
        p["attempt"] = 2
        plan.write_bytes(v.wire(p))
        pin = v.digest(v.wire(p))
        data.write_bytes(b"".join(packet(p, i) for i in range(4000)))
        r = v.run(plan, data, out / "verified", guard, pin)
        self.assertEqual(
            (r["risk_ticks"], r["risk_denominator"]), (65 * power.BIT, 1 << 65)
        )
        self.assertEqual(r, alt.verify(out / "verified", pin, True))
        with sqlite3.connect(guard) as con:
            self.assertEqual(con.execute("select count(*) from spent").fetchone(), (2,))

    def test_refused_publication_preserves_spend(self):
        root = self.scratch()
        p = vector_plan("frequency", 0, "max")
        plan = root / "plan"
        data = root / "in"
        pin = v.digest(v.wire(p))
        plan.write_bytes(v.wire(p))
        data.write_bytes(b"".join(packet(p, i) for i in range(201)))
        with (
            patch.object(v.subprocess, "check_output", return_value=b"bad\n"),
            self.assertRaisesRegex(ValueError, "independent"),
        ):
            v.run(plan, data, root / "output", root / "ledger", pin)
        self.assertFalse((root / "output" / "certificate.json").exists())
        with self.assertRaisesRegex(ValueError, "reuse"):
            v.run(plan, data, root / "second", root / "ledger", pin)
