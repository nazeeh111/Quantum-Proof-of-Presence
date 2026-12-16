"""Independent rational checks on the printed reference numbers. No inference from raw trials."""

import json
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

ref = json.loads(
    (Path(__file__).resolve().parents[1] / "data/reference.json").read_text()
)
f = [[Q(v, ref["scale"]) for v in row] for row in ref["diagonal"]]
scores = [
    sum(f[x + 2 * y][a[x] + 2 * b[y]] for x, y in product(range(2), repeat=2)) / 4
    for a in product(range(2), repeat=2)
    for b in product(range(2), repeat=2)
]
# At y=1 return different bits. At y=0 both return 1. A' always returns 1.
printed = Q(ref["mismatch"], ref["scale"])
witness = (f[0][3] + f[1][3] + 2 * printed) / 4
safe = min(
    sum(min(f[x + 2 * y][a] + f[x + 2 * y][a + 2] for a in range(2)) for x in range(2))
    / 4
    for y in range(2)
)
if __name__ == "__main__":
    if not (
        witness == Q("1.000000005525")
        and max(scores) == 1
        and min(scores) == Q("0.921040382025")
        and safe == Q("0.91184090835")
        and (f[0][3] + f[1][3] + 2 * safe) / 4 == 1
    ):
        raise SystemExit("published-table control failed")
    print(
        "Local deterministic witness",
        witness,
        "safe constant",
        safe,
        "local range",
        min(scores),
        max(scores),
    )
    print(
        "loss penalty",
        1 - sum(min(row) for row in f) / 4,
        "range penalty",
        max(scores) - min(scores),
    )
    print("calibration counts", sum(map(sum, ref["counts"])))
