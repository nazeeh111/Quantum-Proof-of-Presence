"""Broadcast controls. Only pre-reservation development streams are used."""

import io
import sys
import unittest
from copy import deepcopy

import memory_check
from qpv.core import digest, wire
from scripts import memory_math as law
from scripts import memory_records as log
from scripts import memory_stream as issuer

try:
    import numpy as np
except ImportError:
    np = None


class Rules(unittest.TestCase):
    def test_exact_bounds(self):
        report = law.compute()
        self.assertEqual(wire(report), law.OUT.read_bytes())
        self.assertGreaterEqual(report["pair_success_lower_ppb"], 977250000)
        self.assertGreater(law.LATE, 50 * law.FAST)

    def test_history(self):
        # Sole port one, sole port two, agreement. No packet reset.
        first, m = issuer.update(bytes([8, 16, 24]), b"\0", 1)
        self.assertEqual(sum(first), 2)
        self.assertEqual(first[16], 1)
        self.assertEqual(first[24], 1)
        second, m = issuer.update(bytes([8, 8]), m, 1)
        self.assertEqual(sum(second), 1)
        third, _ = issuer.update(bytes([16]), m, 1)
        self.assertEqual(third[16], 1)
        lag, _ = issuer.update(bytes([8, 16, 2]), b"\0\0", 2)
        self.assertEqual(sum(lag), 1)
        self.assertEqual(lag[2], 1)

    def test_all_rules_and_damage(self):
        for name in issuer.RULES:
            p = issuer.plan(name, "SIMULATED.boundary", cap=37500)
            blob = b"\x00" * 12500 + b"\x10" * 25000
            store = io.BytesIO()
            c = issuer.consume(p, io.BytesIO(blob), store)
            prefix = store.getvalue()
            pin = digest(wire(p))
            self.assertFalse(c["physical_verified"])
            self.assertEqual(
                memory_check.verify(p, pin, io.BytesIO(prefix), wire(c)), c
            )
            self.assertEqual(
                c["threshold_upper_ticks"],
                (66 if name == "cover" else 64) * 693147180559946,
            )
            for key, value in (
                ("risk_denominator", 1),
                ("physical_verified", True),
                ("raw_sha256", "0" * 64),
                ("debit_upper_ticks", [0]),
            ):
                with self.assertRaises(ValueError):
                    memory_check.verify(
                        p, pin, io.BytesIO(prefix), wire({**c, key: value})
                    )
            for b in (
                prefix[:-1],
                prefix + b"\0",
                b"\x01" + prefix[1:],
                b"\x80" + prefix[1:],
            ):
                with self.assertRaises(ValueError):
                    memory_check.verify(p, pin, io.BytesIO(b), wire(c))
            with self.assertRaises(ValueError):
                memory_check.verify(p, "0" * 64, io.BytesIO(prefix), wire(c))

    def test_calibration_trigger(self):
        for i, k in ((2906, "directed"), (2907, "plain")):
            p = issuer.plan("predict", "SIMULATED.threshold", cap=25000)
            raw = b"\x10" * i + bytes(25000 - i)
            c = issuer.consume(p, io.BytesIO(raw))
            self.assertEqual(c["selected"], k)
            self.assertEqual(c["status"], "TIMEOUT")
            self.assertEqual(c["active_slots"], [0])
            memory_check.verify(p, digest(wire(p)), io.BytesIO(raw), wire(c))
            with self.assertRaises(ValueError):
                memory_check.verify(p, digest(wire(p)), io.BytesIO(raw), wire(c), True)

    def test_raw_boundaries_and_covariance(self):
        p = issuer.plan("predict", "SIMULATED.orientation", cap=50000)
        # Two markers ensure the first slot of a packet matters.
        raw = (
            bytes(12500)
            + bytes(12499)
            + b"\x10"
            + bytes(12499)
            + b"\x20"
            + bytes(12500)
        )
        rotated = raw.translate(
            bytes((j & 15) + ((j & 16) << 1) + ((j & 32) >> 1) for j in range(256))
        )
        a, b = (issuer.consume(p, io.BytesIO(x)) for x in (raw, rotated))
        self.assertEqual(a["active_slots"], [2])
        self.assertEqual(a["lower_log_ticks"], b["lower_log_ticks"])
        self.assertNotEqual(a["raw_sha256"], b["raw_sha256"])
        self.assertEqual(a["chain_sha256"], b["chain_sha256"])

    def test_first_hit_and_budget_split(self):
        # Only port one clicks. The ordered factor succeeds on every trial
        # when x=y=0 and the isolated outcome is 1.
        stream = bytes(12500) + bytes([24]) * 25000
        for name in ("predict", "cover"):
            p = issuer.plan(name, "SIMULATED.first-hit", cap=37500)
            data = io.BytesIO(stream)
            c = issuer.consume(p, data)
            self.assertEqual(
                (c["status"], c["consumed"], data.tell()), ("CROSSING", 25000, 25000)
            )
            memory_check.verify(
                p, digest(wire(p)), io.BytesIO(stream[:25000]), wire(c), True
            )
            with self.assertRaises(ValueError):
                memory_check.verify(
                    p, digest(wire(p)), io.BytesIO(stream), wire(c), True
                )


class Registers(unittest.TestCase):
    def records(self):
        items = []
        for i in range(10000, 10320):
            day = {
                "id": i,
                "slots": [25000, 0, 20012500] + [0] * 9,
                "calibration": [12500] + [0] * 31,
                "fast_identity": ["e" * 64, "f" * 64, "a" * 64],
            }
            t = {
                "id": i,
                "utc_ns": 10**9,
                "elapsed_ns": 10**9,
                "service": {
                    "status": "CROSSING",
                    "pilot": 0,
                    "consumed": 25000,
                    "pin": "e" * 64,
                    "prefix": "f" * 64,
                    "certificate": "a" * 64,
                    "ready": 1,
                    "emitted": 128000000,
                    "checked": 129000000,
                    "packets": [
                        [1, 77000000, 77000001],
                        [77000002, 127000000, 127000001],
                    ],
                    "wait": 126999997,
                    "decode": 2,
                },
            }
            items.append((day, t))
        return list(zip(*items))

    def test_boundary_and_missing(self):
        days, host = self.records()
        self.assertEqual(log.decision(host, days)[0], [])
        days[0]["slots"][2] = 20000000
        days[1]["slots"][2] = 0
        days[2]["slots"][2] = 60000000
        host[3]["utc_ns"] = 64000000000
        host[4].clear()
        host[4].update({"id": 10004, "reason": "interruption"})
        self.assertEqual(log.decision(host, days)[0], [10000, 10001, 10003, 10004])

    def test_fail_closed(self):
        days, host = self.records()
        for key in ("pin", "prefix", "certificate"):
            copy = deepcopy(host[0])
            copy["service"][key] = "0" * 64
            with self.assertRaises(ValueError):
                log.check_pair(copy, days[0])
        with self.assertRaises(ValueError):
            log.shape({"id": 10002}, "finite", 10002)
        with self.assertRaises(ValueError):
            log.decision(host[:-1], days)
        host[0]["service"]["packets"][0][1] -= 1
        with self.assertRaises(ValueError):
            log.decision(host, days)


@unittest.skipIf(
    np is None or np.__version__ != "2.3.5" or sys.platform == "win32",
    "pinned simulation runtime",
)
class Generator(unittest.TestCase):
    def test_orientations_and_tags(self):
        import shutil

        if not shutil.which("cc"):
            self.skipTest("optional C compiler")
        from qpv import lab
        from scripts import memory_source as src
        from scripts import memory_study as study
        from scripts import memory_vectors as vec

        with src.compiled() as lib:
            for case in vec.LAWS:
                n = 262500 if case == "outages" else 37500
                a, info, p = src.collect(lib, case, 901, n, True, 2507)
                b, detail = vec.statistics(case, 901, n)
                self.assertEqual(info, detail)
                self.assertTrue(np.array_equal(a, b))
                self.assertEqual(p.size, n)
                if case == "finite":
                    tags = vec.Source(case, 901, True)
                    plan = issuer.plan("predict", "SIMULATED.tags", timed=True, cap=n)
                    data = b"".join(tags.read(475000) for _ in range(n // 12500))
                    self.assertEqual(
                        lab.convert(data, 0, plan["geometry"]), p.tobytes()
                    )
                    c = issuer.consume(plan, io.BytesIO(data))
                    memory_check.verify(
                        plan, digest(wire(plan)), io.BytesIO(data), wire(c)
                    )
                    for rule in issuer.RULES:
                        study.raw_control(case, 901, b, p.tobytes(), rule)
