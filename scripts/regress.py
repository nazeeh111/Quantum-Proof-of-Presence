"""Compare regenerated evidence with the published snapshots, allowing small fit drift."""

import gzip
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])


def compare(a, b, path):
    if isinstance(a, float):
        if not isinstance(b, (int, float)) or not math.isclose(
            a, b, abs_tol=2e-9, rel_tol=2e-8
        ):
            raise ValueError((path, a, b))
    elif isinstance(a, list):
        if not isinstance(b, list) or len(a) != len(b):
            raise ValueError(path)
        for j, (x, y) in enumerate(zip(a, b, strict=True)):
            compare(x, y, f"{path}[{j}]")
    elif isinstance(a, dict):
        if not isinstance(b, dict) or set(a) != set(b):
            raise ValueError(path)
        for key in a:
            compare(a[key], b[key], path + "." + key)
    elif a != b:
        raise ValueError((path, a, b))


for name in (
    "calibration",
    "geometry",
    "sensitivities",
    "endpoint_uncertainty",
    "surrogate",
    "simulation",
    "tuning",
    "endpoints",
    "curby-bins",
):
    path = OUT / (name + ".json")
    stored = ROOT / ("data" if name == "curby-bins" else "results") / path.name
    if name in ("tuning", "endpoints", "curby-bins") and not path.exists():
        continue
    compare(json.loads(stored.read_text()), json.loads(path.read_text()), name)
    print("matched", name)
if (OUT / "simulation.csv.gz").exists():
    for name in ("simulation.csv.gz",):
        if gzip.decompress((OUT / name).read_bytes()) != gzip.decompress(
            (ROOT / "results" / name).read_bytes()
        ):
            raise ValueError("regenerated trial decisions differ")
    print("matched all method stopping times and timeouts")

for name in ("elapsed.csv.gz", "curves.csv.gz"):
    if gzip.decompress((OUT / name).read_bytes()) != gzip.decompress(
        (ROOT / "results" / name).read_bytes()
    ):
        raise ValueError("curve reproduction mismatch: " + name)
    print("matched", name)
