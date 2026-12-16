"""Post-freeze diagnostic. Bounds on a possible prefix, no recovered trial order."""

import argparse
import io
import json
import math
import sys
from decimal import ROUND_FLOOR, Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from qpv.archive import FIG_HASH, WORKBOOK, pinned, sheet
from qpv.core import verify
from qpv.design import DIAG, plan


def audit(rows):
    next(rows)
    scores = [Decimal(str(row["B"])) for row in rows]
    results = {}
    for delta in (Decimal("0.000001"), Decimal(1)):
        margins = sorted((s - 64 - delta for s in scores), reverse=True)
        rank = math.ceil(len(scores) * 0.97725)

        def guaranteed(m):
            return (
                int((m / 2).to_integral_value(rounding=ROUND_FLOOR)) if m >= 0 else None
            )

        results[str(delta)] = {
            "required_passes": rank,
            "latest_common_lead_slots_at_target": guaranteed(margins[rank - 1]),
            "all_passes_lead_slots": guaranteed(min(m for m in margins if m >= 0)),
            "prefix_lower_counts_at_lead_slots": {
                str(r): sum(m >= 2 * r for m in margins)
                for r in (0, 1, 5, 8, 9, 10, 15, 20, 25, 30, 50, 100, 250000)
            },
        }
    return results


def nonidentifiable():
    # Two artificial sequences share all counts, settings and endpoint evidence.
    result = []
    for bad in (100, 140):
        p = plan(
            arm="basic",
            candidates=[DIAG],
            schedule="anytime",
            block=1,
            expected_slots=1000 + bad,
        )
        orders = [([28] * 1000 + [31] * bad), ([31] * bad + [28] * 1000)]

        def trial(j):
            return [int(k == j) for k in range(32)], None

        for seq in orders:
            a = verify(p, map(trial, seq), io.BytesIO())
            b = verify({**p, "schedule": "endpoint"}, map(trial, seq), io.BytesIO())
            result.append(
                {
                    "positive_first": seq[0] == 28,
                    "negative_trials": bad,
                    "terminal_bits": round(
                        b["log_lower_ticks"] / 1e15 / math.log(2), 6
                    ),
                    "first_hit": a["consumed"] if a["status"] == "CROSSING" else None,
                }
            )
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workbook", type=Path)
    args = ap.parse_args()
    data = pinned(args.workbook, FIG_HASH, WORKBOOK)
    print(
        json.dumps(
            {
                "scope": "conditional, retrospective. Assume all nonnegative pre-debit factors at most four, full terminal debit paid at every look and stated maximum absolute score error in bits.",
                "basic": audit(sheet(data, 1)),
                "bounded": audit(sheet(data, 2)),
                "synthetic_order_control": nonidentifiable(),
            },
            indent=2,
        )
    )
