"""Pinned publication inputs. No outcome data are used to select the evaluation rule."""

import base64
import io
import json
import math
import xml.etree.ElementTree as ET
import zlib
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np

from .core import digest, require, verify, wire
from .design import RATE, ROOT
from .policies import calibrate, policies

WORKBOOK = "https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-026-11247-3/MediaObjects/41586_2026_11247_MOESM3_ESM.xlsx"
FIG_HASH = "2cb29773af2ad3b39530e79cbd84d4be80879c3a5a6d98c7aec2eafdba294e26"
CURBY = json.loads((ROOT / "data/curby.json").read_text())["records"]


def pinned(path, sha, url, fetch=False):
    if not path.exists() and fetch:
        with urlopen(url, timeout=120) as res:
            block = res.read(20_000_001)
        require(
            len(block) <= 20_000_000 and digest(block) == sha, "source checksum " + url
        )
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(block)
    data = path.read_bytes()
    require(digest(data) == sha, "source checksum " + str(path))
    return data


def sheet(source, index):
    """Decode cell values including shared strings. Only pinned workbook members."""
    with ZipFile(io.BytesIO(source)) as z:
        require(sum(e.file_size for e in z.infolist()) < 5_000_000, "workbook size")
        string_path = "xl/sharedStrings.xml"
        library = []
        if string_path in z.namelist():
            library = [
                "".join(t.itertext()) for t in ET.fromstring(z.read(string_path))
            ]
        tree = ET.fromstring(z.read(f"xl/worksheets/sheet{index}.xml"))
        for line in tree.findall(".//{*}sheetData/{*}row"):
            data = {}
            for cell in line.findall("{*}c"):
                kind = cell.get("t", "n")
                k = cell.get("r").rstrip("0123456789")
                if kind == "inlineStr":
                    val = "".join(cell.find("{*}is").itertext())
                else:
                    val = cell.findtext("{*}v")
                    if val is None:
                        continue
                    if kind == "s":
                        val = library[int(val)]
                    elif kind == "n":
                        val = float(val)
                data[k] = val
            yield data


def summarize_endpoints(rows, arm):
    """No first-passage information. Retain failures in chronological order."""
    head = next(rows)
    require(
        "instance" in str(head["A"]).lower() and "log" in str(head["B"]).lower(),
        "headers",
    )
    points = []
    mismatched = []
    indexes = []
    for i, line in enumerate(rows):
        point = float(line["B"])
        ensure_id = float(line["A"])
        require(math.isfinite(point) and ensure_id.is_integer(), "bad endpoint")
        indexes.append(int(ensure_id))
        label = str(line.get("C", "")).lower().strip()
        expected = "pass" if point >= 64 else "fail"
        if label not in (
            expected,
            expected + "ed",
            str(float(point >= 64)),
            str(int(point >= 64)),
            str(point >= 64).lower(),
            "success" if point >= 64 else "failure",
        ):
            mismatched.append(i + 1)
        points.append(point)
    n = len(points)
    require(
        n == (232 if arm == "basic" else 103)
        and indexes == list(range(indexes[0], indexes[0] + n)),
        "unexpected run order or size",
    )
    return {
        "n": n,
        "first_id": indexes[0],
        "accepted": sum(x >= 64 for x in points),
        "failure_ordinals_1based": [i + 1 for i, x in enumerate(points) if x < 64],
        "unmatched_result_cells_1based": mismatched,
        "minimum_bits": round(min(points), 6),
        "maximum_bits": round(max(points), 6),
        "median_bits": round(float(np.median(points)), 6),
        "min_distance_to_threshold_bits": round(min(abs(t - 64) for t in points), 8),
    }


def endpoints(path, fetch=False):
    raw = pinned(path, FIG_HASH, WORKBOOK, fetch)
    return {
        "source": WORKBOOK,
        "sha256": FIG_HASH,
        "scope": "64-bit endpoint threshold audit only",
        "basic": summarize_endpoints(sheet(raw, 1), "basic"),
        "bounded": summarize_endpoints(sheet(raw, 2), "bounded"),
    }


def decode_pulse(binary, need=15_000_000, rate=RATE):
    """Base64/zlib aggregate SA,SB,OA,OB records. No QPV challenges or reply pairs."""
    raw = zlib.decompressobj()
    payload = raw.decompress(
        base64.b64decode(b"".join(binary.split()), validate=True), 100_000_000
    )
    require(raw.eof and not raw.unused_data and len(payload) % 4 == 0, "pulse encoding")
    rows = np.frombuffer(payload, dtype=np.uint8).reshape(-1, 4)
    require(len(rows) >= need and need % rate == 0, "pulse length")
    out = []
    for i in range(0, need, rate):
        x, y, a, b = rows[i : i + rate].T
        require(
            min(x.min(), y.min()) >= 1 and max(x.max(), y.max()) <= 2,
            "setting alphabet",
        )
        # Hypothetical identical dual return, never an observed second reply.
        code = (x - 1) + 2 * (y - 1) + 4 * (a > 0) + 24 * (b > 0)
        out.append(np.bincount(code, minlength=32).tolist())
    return out, len(rows)


def collect_pulses(folder, fetch=False):
    data = []
    for item in CURBY:
        src = pinned(
            folder / (str(item["round"]) + ".bin"), item["sha256"], item["url"], fetch
        )
        require(len(src) == item["bytes"], "size")
        bins, n = decode_pulse(src)
        data.append({"round": item["round"], "available": n, "seconds": bins})
    require([d["round"] for d in data] == list(range(28293, 28298)), "wrong pulses")
    return data


def save_trace(p, frames, folder):
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "trace.jsonl").open("wb") as out:
        certificate = verify(p, ((x, None) for x in frames), out)
    (folder / "plan.json").write_bytes(wire(p))
    (folder / "certificate.json").write_bytes(wire(certificate))
    from check import check

    check(
        folder / "plan.json",
        folder / "trace.jsonl",
        folder / "certificate.json",
        pin=digest(wire(p)),
    )
    return certificate


def surrogate(data, design, out):
    """No reported physical claims. Continuous trial-clock projection only."""
    from datetime import datetime

    records = [d["seconds"] for d in data]
    dates = [
        datetime.fromisoformat(r["requested_utc"].replace("Z", "+00:00")) for r in CURBY
    ]
    result = {
        "scope": "unmatched CURBy single-return replay with hypothetical perfect fanout",
        "pulse_order": [d["round"] for d in data],
        "available_per_pulse": [d["available"] for d in data],
        "request_gaps_s": [(b - a).total_seconds() for a, b in zip(dates, dates[1:])],
        "consumed_per_pulse": 15000000,
        "groups": [],
    }
    for arm, width in [("basic", 2), ("bounded", 4)]:
        for start in range(1, len(data), width):
            # Pulse 28293 alone calibrates each group, as reserved.
            indices = [item["round"] for item in data[start : start + width]]
            preceding = records[:1]
            counts = np.sum(np.asarray(preceding), axis=(0, 1))
            prior = calibrate(counts, digest(wire([r["sha256"] for r in CURBY[:1]])))
            run = {
                "arm": arm,
                "rounds": indices,
                "calibration_rounds": [d["round"] for d in data[:1]],
                "fallback": prior.fallback,
                "methods": {},
            }
            name = arm + "-" + str(indices[0])
            for method, p in policies(
                arm,
                prior,
                design,
                job=name,
                evidence="two-party-surrogate",
                source="CURBy-prior-pulses",
            ).items():
                bins = (x for minute in records[start : start + width] for x in minute)
                cert = save_trace(p, bins, out / name / method)
                run["methods"][method] = {
                    "status": cert["status"],
                    "prefix": cert["consumed"],
                    "trace": cert["chain_sha256"],
                    "net_bits_lower": (
                        cert["log_lower_ticks"] - cert["debit_upper_ticks"]
                    )
                    / (cert["unit"] * math.log(2)),
                }
            result["groups"].append(run)
    return result
