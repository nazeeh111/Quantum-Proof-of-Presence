"""Synthetic timing and recovery checks. No actual shots or test workloads."""

import copy
import gzip
import io
import itertools
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from scripts import grouped as g
from scripts import grouped_audit as audit
from scripts import grouped_stats as s


def record(series="control", i=0):
    # A path of wins. The two gates force the fourth and fifth looks.
    sample = {
        "index": i,
        "series": series,
        "batch": i % 4,
        "order": s.order(series, i),
        "arms": {},
    }
    start = 10**9
    for mode, arm in sample["order"]:
        n = {g.RANGE: 2000, g.FIXED: 2500, g.ENDPOINT: 60000}[arm]
        events = []
        t = reg = 991
        for k in range(n // 500):
            delivered = (
                t if mode == "stored" else reg + 27 * 10**6 + (k + 1) * 2 * 10**6
            )
            events.append([t, delivered])
            t = delivered + 100
        receipt = t + 5000
        a = g.RANGE if arm == g.RANGE else g.FIXED
        row = {
            "status": "CROSSING",
            "reason": "threshold",
            "consumed": n,
            "log_lower_ticks": n * g.WIN,
            "debit_upper_ticks": g.GATES[a] - g.CUT,
            "utc": start,
            "start": start,
            "utc_elapsed_ns": receipt,
            "receipt_ns": receipt,
            "cpu_ns": 200,
            "stream_ns": t,
            "published_ns": t + 10,
            "registration_ns": reg,
            "release": events,
        }
        for field in ("plan", "chain", "raw", "trace", "certificate"):
            row[field + "_sha256"] = "0" * 64
        if series.endswith("-cold"):
            row.update(
                {
                    "cold": {
                        "start": start - 100,
                        "utc": start - 100,
                        "receipt_ns": receipt + 1000,
                        "utc_elapsed_ns": receipt + 1000,
                    },
                    "load_ns": 70,
                }
            )
        sample["arms"].setdefault(mode, {})[arm] = row
        start += receipt + 10000
    return sample


def items():
    out = []
    for k, (series, i, cold) in enumerate(s.calendar(True)):
        body = record(series, i)
        for a, b in body["order"]:
            v = body["arms"][a][b]
            for clk in [v, v["cold"]] if cold else [v]:
                for name in ("start", "utc"):
                    clk[name] += k * 10**10
        ready = (
            None if k else {"start": 100, "utc": 100, "source_ns": 10, "ready_ns": 30}
        )
        out.append(
            {
                "enrollment": {
                    "index": i,
                    "series": series,
                    "enrolled": k * 10**10 + 300,
                    "ready": ready,
                },
                "row": body,
            }
        )
    return out


class Calendar(unittest.TestCase):
    def test_scheduled_labels_and_archive(self):
        actual = s.calendar(False)
        self.assertEqual(len(actual), 2056)
        self.assertEqual(
            actual[:2048], [["measurement", i, False] for i in range(2048)]
        )
        for series, i, _ in actual:
            self.assertEqual(
                {tuple(r) for r in s.order(series, i)},
                set(itertools.product(s.MODES, g.ARMS)),
            )
        conf = {
            "inputs": ["0" * 64] * 4,
            "calendar": actual,
            "pins": "1" * 64,
            "control": False,
        }
        self.assertEqual(g.parse(g.wire(conf)), conf)
        archive = {"registration": conf, "records": items()}
        v = g.wire(archive)
        self.assertGreater(len(v), 65536)
        self.assertEqual(audit.unpack(gzip.compress(v)), archive)
        with self.assertRaises(ValueError):
            audit.unpack(gzip.compress(b" " + v))
        with self.assertRaises(ValueError):
            g.parse(v)

    def test_grid_tails(self):
        self.assertEqual(
            (len(s.GRID), s.GRID[-1], s.ALPHA), (58, 10995, Fraction(1, 13920))
        )
        self.assertEqual(s.limits(s.N), (2028, 1968))
        n = 2048
        for k, z, desire in [
            (2028, Fraction(2, 5), True),
            (2027, Fraction(2, 5), False),
            (1968, Fraction(9, 5), True),
            (1969, Fraction(9, 5), False),
        ]:
            self.assertEqual(
                z ** (n - k) >= 13920 * ((3909 + 91 * z) / 4000) ** n, desire
            )
        self.assertEqual(
            s.quantiles([(i, i + 1) for i in range(1, n + 1)]), [2002, 2003]
        )
        self.assertEqual(s.quantiles([(3, 5)] * (n - 47) + [(0, None)] * 47), [3, None])

    def test_missing_group(self):
        tag = "control"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            d = Path(temp)
            (d / "enroll").write_bytes(
                g.wire({"series": tag, "index": 0, "enrolled": 110, "ready": None})
            )
            with self.assertRaises(ValueError):
                s.status(d, tag, 0)
            (d / "retired").write_bytes(
                g.wire({"series": tag, "index": 0, "retired": 125})
            )
            unknown, end = s.status(d, tag, 0)
            self.assertEqual(end, 125)
            self.assertEqual(s.timing(unknown["row"], "paced", g.FIXED), (0, None))
            (d / "fault").write_bytes(b"fault")
            with self.assertRaises(ValueError):
                s.status(d, tag, 0)
        with self.assertRaises(ValueError):
            s.analyse([], False)
        missed = [{"retired": 10}] * 2048
        res = s.margin(missed, "stored", g.RANGE, False)
        self.assertEqual(res["conditional_ms_open_left"], [None, None])
        self.assertEqual(res["empirical_quantile_ns"], [0, None])

    def test_altered_service(self):
        v = record()
        s.check_row(v, "control", 0)
        w = record("control-cold")
        s.check_row(w, "control-cold", 0)
        for field, value in [
            ("status", "TIMEOUT"),
            ("utc_elapsed_ns", -1),
            ("consumed", 500),
            ("debit_upper_ticks", 0),
            ("raw_sha256", "ab" * 32),
            ("registration_ns", 992),
        ]:
            changed = copy.deepcopy(v)
            changed["arms"]["paced"][g.ENDPOINT][field] = value
            with self.assertRaises(ValueError, msg=field):
                s.check_row(changed, "control", 0)
        w["arms"]["stored"][g.RANGE]["load_ns"] = 10**9
        with self.assertRaises(ValueError):
            s.check_row(w, "control-cold", 0)
        late = copy.deepcopy(v)
        late["arms"]["paced"][g.FIXED]["release"][1][1] -= 1
        with self.assertRaises(ValueError):
            s.check_row(late, "control", 0)
        v["order"].reverse()
        with self.assertRaises(ValueError):
            s.check_row(v, "control", 0)

    def test_between_groups_and_preload(self):
        rows = items()
        s.analyse(rows, True)
        v = copy.deepcopy(rows)
        v[0]["enrollment"]["ready"]["ready_ns"] = 10**15
        with self.assertRaises(ValueError):
            s.analyse(v, True)
        u = rows[1]["row"]
        for a, b in u["order"]:
            u["arms"][a][b]["start"] -= 10**10
        with self.assertRaises(ValueError):
            s.analyse(rows, True)

    def test_second_reader(self):
        data = g.controls()
        for j in range(4):
            f = io.BytesIO()
            list(g.stream(g.batch(data, j), "test", j, f))
            self.assertEqual(f.getvalue(), audit.full_tape(data, "test", j))

    @unittest.skipIf(sys.platform == "win32", "POSIX study controller")
    def test_control_never_spends_a_measurement(self):
        from scripts import grouped_clock as clock

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            d = Path(temp)
            (d / "registered").write_bytes(b"wrong\n")
            with self.assertRaises(ValueError):
                clock.launch(d, None, True)
            self.assertEqual((d / "registered").read_bytes(), b"wrong\n")
            self.assertFalse((d / "0000").exists())
            with self.assertRaises(ValueError):
                clock.launch(d, d, False)

    @unittest.skipIf(sys.platform == "win32", "POSIX study controller")
    def test_interrupted_launch_retires_and_never_continues_that_index(self):
        from unittest.mock import patch

        from scripts import grouped_clock as clock

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            d = Path(temp)
            item = d / "0000"
            item.mkdir()
            original = g.wire(
                {"index": 0, "series": "control", "enrolled": 42, "ready": None}
            )
            (item / "enroll").write_bytes(original)
            with (
                patch.object(clock, "boot", return_value=(None, None)),
                patch.object(s, "calendar", return_value=[["control", 0, False]]),
                patch.object(clock, "request") as service,
            ):
                clock.launch(d, None, True)
                retired = (item / "retired").read_bytes()
                clock.launch(d, None, True)
                self.assertEqual((item / "retired").read_bytes(), retired)
                self.assertEqual((item / "enroll").read_bytes(), original)
                service.assert_not_called()

    def test_both_readings_of_original_table(self):
        v = g.headings()
        self.assertEqual(v["notebook_wins"], 321455)
        self.assertEqual(v["readme_wins_using_labels"], 228036)
        self.assertEqual(v["notebook_per_setting"], [100000] * 4)
        self.assertEqual(
            v["readme_per_labeled_setting"], [129185, 77015, 61096, 132704]
        )
