"""Independent replay-input reconciliation. No import of the producer, analysis or checker."""

import argparse
import base64
import hashlib
import json
import zlib
from pathlib import Path
from statistics import median

import numpy as np


def audit_pulses(folder, summary):
    manifest = json.loads(Path("data/curby.json").read_text())
    totals = []
    for source, obs in zip(manifest["records"], summary, strict=True):
        item = (folder / "curby" / (str(source["round"]) + ".bin")).read_bytes()
        if hashlib.sha256(item).hexdigest() != source["sha256"]:
            raise ValueError("changed pulse")
        stream = zlib.decompress(base64.b64decode(item))
        x = np.frombuffer(stream, dtype="<u4")
        if len(x) != obs["available"] or obs["round"] != source["round"]:
            raise ValueError("header error")
        # Independent 16-symbol representation in order x,y,z,a. Retain all zeros.
        if len(obs["seconds"]) != 60:
            raise ValueError("missing seconds")
        for sec, counts in enumerate(obs["seconds"]):
            chunk = x[sec * 250000 : (sec + 1) * 250000]
            first = chunk & 255
            second = chunk >> 8 & 255
            if not np.all(
                ((first == 1) | (first == 2)) & ((second == 1) | (second == 2))
            ):
                raise ValueError("invalid setting")
            key = (
                8 * (first - 1)
                + 4 * (second - 1)
                + 2 * (chunk >> 24 > 0)
                + ((chunk >> 16 & 255) > 0)
            )
            joint = np.bincount(key, minlength=16)
            rebuilt = [0] * 32
            for k, n in enumerate(joint):
                rebuilt[
                    (k // 8) + 2 * ((k // 4) % 2) + 24 * ((k // 2) % 2) + 4 * (k % 2)
                ] = int(n)
            if counts != rebuilt:
                raise ValueError((source["round"], sec, "discrepancy"))
        totals.append(sum(map(sum, obs["seconds"])))
    print(
        "Reconciled", sum(totals), "ordered two-station slots in", len(totals), "pulses"
    )


def audit_workbook(folder, summary):
    import openpyxl

    p = folder / "fig4.xlsx"
    if hashlib.sha256(p.read_bytes()).hexdigest() != summary["sha256"]:
        raise ValueError("workbook hash")
    book = openpyxl.load_workbook(p, read_only=True, data_only=True)
    for label, key in [("Fig 4a", "basic"), ("Fig 4b", "bounded")]:
        d = summary[key]
        entries = list(book[label].values)[1:]
        points = [float(v[1]) for v in entries]
        fails = [int(k) for k, b, result in entries if result == "Fail"]
        if (
            fails != [i for i, x in enumerate(points, 1) if x < 64]
            or fails != d["failure_ordinals_1based"]
            or round(median(points), 6) != d["median_bits"]
            or len(entries) != d["n"]
            or len(entries) - len(fails) != d["accepted"]
        ):
            raise ValueError(label)
        print(label, len(entries) - len(fails), "of", len(entries), "pass")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--workbook", action="store_true")
    args = ap.parse_args()
    if args.workbook:
        audit_workbook(
            args.source, json.loads(Path("results/endpoints.json").read_text())
        )
    else:
        audit_pulses(args.source, json.loads(Path("data/curby-bins.json").read_text()))
