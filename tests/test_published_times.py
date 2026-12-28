"""Keep the public timing tables aligned with the complete release records."""

import gzip
import json
import statistics
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NS = 10**9
METHODS = {
    "paper_endpoint": "Endpoint",
    "paper_stop": "Stopped",
    "completed": "Completed",
    "constant_ns_tuned": "Tuned common",
    "range_adapt": "Tuned average",
    "range_fixed": "Locked average",
}


def read(filename):
    return json.loads((ROOT / "results" / filename).read_bytes())


def table_rows(file, header):
    content = (ROOT / "paper" / file).read_text(encoding="utf8")
    head = header + "\\\\\n\\midrule\n"
    if content.count(head) != 1:
        raise AssertionError("missing or ambiguous table " + header)
    table = content.split(head, 1)[1].split("\\bottomrule", 1)[0]
    return [line[:-2].split("&") for line in table.splitlines() if line.endswith(r"\\")]


class QuantitativeTables(unittest.TestCase):
    def test_crossings_on_all_six_methods(self):
        rows = table_rows("transfer.tex", "Method&Reference&Drift&Stress")
        info = read("service-transfer.json")["cases"]
        with gzip.open(ROOT / "results/service-transfer.json.gz") as f:
            episodes = json.load(f)
        want = []
        for i, (method, label) in enumerate(METHODS.items()):
            self.assertEqual(episodes["arms"][i], method)
            row = [label]
            for regime in ("reference", "drift", "stress"):
                raw = episodes["cases"][regime]
                hits = sum(episode[3][i] > 0 for episode in raw)
                self.assertEqual(len(raw), 2048)
                self.assertEqual(info[regime]["methods"][method]["crossings"], hits)
                row.append(str(hits))
            want.append(row)
        self.assertEqual(rows, want)
        paired = [r[3][-2:] for r in episodes["cases"]["stress"]]
        self.assertEqual(sum(a == b != 0 for a, b in paired), 1196)
        self.assertEqual(sum(a == b == 0 for a, b in paired), 838)

    def test_times_use_distinct_preparation_costs(self):
        rows = table_rows("transfer.tex", "Source&Method&Cold (s)&Ready (s)&Share (s)")
        cases = read("service-transfer.json")["cases"]
        want = []
        for regime in ("reference", "drift", "stress"):
            group = regime.title()
            for method, label in METHODS.items():
                times = []
                for prep in ("cold", "ready", "share"):
                    block = cases[regime][prep]
                    t = block[method]["unit_ns"][1]
                    if method == "range_fixed":
                        self.assertEqual(t, block["range_adapt"]["unit_ns"][1])
                    times.append(t)
                if all(t is None for t in times) or method == "range_fixed":
                    continue
                self.assertNotIn(None, times)
                title = "Either average" if method == "range_adapt" else label
                want.append([group, title, *[f"{Decimal(t) / NS:.3f}" for t in times]])
                group = ""
        self.assertEqual(rows, want)

    def test_lead_is_outward_even_when_negative(self):
        rows = table_rows("transfer.tex", "Candidate&Zero&Recorded&Double")
        block = read("service-transfer.json")["cases"]["reference"]["cold"]
        scales = ["kept_failure_ns", "unit_ns", "doubled_ns"]
        for label, method, row in zip(
            ("Completed", "Tuned common", "Either average"),
            ("completed", "constant_ns_tuned", "range_adapt"),
            rows,
            strict=True,
        ):
            self.assertEqual(label, row[0])
            for cost, printed in zip(scales, row[1:], strict=True):
                lead = -block["vs_stop." + method][cost][2]
                bound = Decimal(printed.strip("$")) * NS
                self.assertLessEqual(bound, lead)
                self.assertLess(lead - bound, 1_000_000)

    def test_three_way_measurements(self):
        data = read("triples.json")
        with gzip.open(ROOT / "results/triples.json.gz") as f:
            groups = json.load(f)["records"]
        complete = [row["arms"] for row in groups if not row["interrupted"]]
        self.assertEqual(sum(len(row["arms"]) for row in groups), 1183)
        self.assertEqual(len(complete), 393)
        records = table_rows(
            "triples.tex", "Method & Median (s) & Empirical rank 387 (s)"
        )
        order = ("range_adapt", "range_fixed", "paper_stop")
        for k, row in zip(order, records, strict=True):
            deliveries = [r[k]["receipt_ns"] for r in complete]
            x, y = data["arms"][k]["target_ns"]
            self.assertEqual(
                row,
                [
                    METHODS[k],
                    f"{Decimal(statistics.median(deliveries)) / NS:.3f}",
                    f"$[{Decimal(x) / NS:.9f},{Decimal(y) / NS:.9f}]$",
                ],
            )
        rows = table_rows("triples.tex", "Second&Tuned&Locked&Stopped&Tuned band")
        self.assertEqual(len(rows), 8)
        for t, *cols in rows:
            for arm, value in zip(order, cols[:3], strict=True):
                step = next(
                    r
                    for r in reversed(data["arms"][arm]["empirical_cdf"])
                    if r[0] <= int(t) * NS
                )
                self.assertEqual(value, f"{step[1]}--{step[2]}")
        sums = [sum(row[k]["receipt_ns"] for row in complete) for k in order]
        total = table_rows("triples.tex", "Mean elapsed seconds&Tuned&Locked&Stopped")[
            -1
        ]
        self.assertEqual(
            total, ["Full request", *[f"{Decimal(v) / NS / 393:.3f}" for v in sums]]
        )

    def test_100khz_rank_charges_every_interruption(self):
        rows = table_rows(
            "native_rate.tex", "Method & Median (s) & Empirical rank 137 (s)"
        )
        with gzip.open(ROOT / "results/native-rate.json.gz") as f:
            assignments = json.load(f)["rows"]
        self.assertEqual(
            [g["index"] for g in assignments if g["interrupted"]], [46, 52, 89]
        )
        self.assertEqual(len(assignments), 140)
        rank = (3909 * len(assignments) + 3999) // 4000
        want = []
        for method in ("range_adapt", "paper_stop"):
            times, early, late = [], [], []
            for group in assignments:
                if group["interrupted"]:
                    early.append(0)
                    continue
                receipt = group["arms"][method]
                t, u = receipt["receipt_ns"], receipt["utc_elapsed_ns"]
                pad = 10**6 + (max(t, u) + 9999) // 10000
                times.append(t)
                early.append(min(t, u) - pad)
                late.append(max(t, u) + pad)
            self.assertEqual(len(late), rank)
            left = Decimal(sorted(early)[rank - 1]) / NS
            right = Decimal(max(late)) / NS
            want.append(
                [
                    METHODS[method],
                    f"{Decimal(statistics.median(times)) / NS:.3f}",
                    f"$[{left:.9f},{right:.9f}]$",
                ]
            )
        self.assertEqual(rows, want)
