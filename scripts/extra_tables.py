"""Additional tables for the separate clock and Monte Carlo checks."""

import json
import sys
from pathlib import Path

from check_paced import inspect
from validation import summary

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results"
OUT = ROOT / "paper"
POLICIES = [
    ("paper_endpoint", "Reconstructed endpoint"),
    ("paper_stop", "Same, early looks"),
    ("constant_ns_tuned", "Coupling, retuned"),
    ("range_adapt", "Range, retuned"),
    ("range_fixed", "Range, locked"),
]


def paced():
    data = inspect(json.loads((DATA / "clock.json").read_text()))
    t = [
        r"\begin{tabular}{@{}lrrrrrr@{}}",
        r"\toprule",
        r"Policy & Blocks & Min. & Median & Max. & Launch & Tail\\",
        r"\midrule",
    ]
    for name, title in POLICIES[:4]:
        row = data[name]
        if row["status"] != "CROSSING":
            raise ValueError("update paced results text to account for a timeout")
        times = row["min_median_max"] + [row["median_launch"], row["median_tail"]]
        t.append(
            " & ".join([title, str(row["blocks"]), *(f"{v:.2f}" for v in times)])
            + r"\\"
        )
    return "\n".join(t + [r"\bottomrule", r"\end{tabular}"])


def show(t):
    return r"\infty" if t is None else f"{t:.1f}"


def validation():
    data = summary(DATA / "validation.csv")
    if json.loads(json.dumps(data)) != json.loads(
        (DATA / "validation.json").read_text()
    ):
        raise ValueError("stale secondary summaries")
    t = [
        r"\begin{tabular}{@{}lrrlrrl@{}}",
        r"\toprule",
        r" & \multicolumn{3}{c}{Basic} & \multicolumn{3}{c}{Bounded}\\",
        r"\cmidrule(lr){2-4}\cmidrule(l){5-7}",
        r"Policy & Miss & Ready & Interval & Miss & Ready & Interval\\",
        r"\midrule",
    ]
    for name, title in POLICIES:
        values = [title]
        for arm in ("basic", "bounded"):
            m = data[arm]["methods"][name]
            low, med, high = m["ready"]
            values.extend(
                [
                    str(m["timeouts"]),
                    "$" + show(med) + "$",
                    "$[" + show(low) + "," + show(high) + "]$",
                ]
            )
        t.append(" & ".join(values) + r"\\")
    return "\n".join(t + [r"\bottomrule", r"\end{tabular}"])


if __name__ == "__main__":
    for label, fn in [("paced", paced), ("replication", validation)]:
        if len(sys.argv) == 1 or label in sys.argv[1:]:
            (OUT / (label + ".tex")).write_text(fn() + "\n")
