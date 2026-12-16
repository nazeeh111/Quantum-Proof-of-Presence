"""Numeric audit of the public arXiv v2 vector plots, not a trial replay.

Only parse the four pinned inputs. Do not run scripts or render SVG. The
experiment, predictors, data split and certificate checker do not use these files.
"""

import argparse
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from itertools import pairwise
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://arxiv.org/html/2601.16892v2/"
HASH = {
    "tradeoff_basic.svg": "a79f7add994283930a93007a9547378b68c69205ff9123e28019afb9a4f7d5cb",
    "tradeoff_ent.svg": "bb9769d896ddc077afd920ff4e86650495d09a136a6aba7ac211a454b51ed30d",
    "histogram_final.svg": "f96cc2fb45ba278315b666f9c58785616dbe04a8541533731d6007068de83ac2",
    "histogram_reversed.svg": "d8bede091adb5a994e4b630c05d88e946655c34f973398da18383d402b77af50",
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def get(source, file, fetch):
    path = source / file
    retrieve = not path.exists() and fetch
    if retrieve:
        with urlopen(URL + file, timeout=90) as res:
            raw = res.read(200_001)
    else:
        raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == HASH[file], "source hash " + file)
    if retrieve:
        source.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(raw)
    root = ET.fromstring(raw)
    return [a for a in root if a.tag.endswith("}path")], "".join(
        a.get("data-text", "") for a in root
    )


def height(pixel, top):
    count = (733 - pixel) * top / 671
    require(
        0 <= round(count) <= top and abs(count - round(count)) < 0.00001,
        "ambiguous bar height",
    )
    return round(count)


def panels(paths, text, reversed_dates):
    """Decode horizontal bin edges and, separately, colored rectangles."""
    top = 12 if reversed_dates else 14
    require(
        text.count("Number of instances" + "".join(map(str, range(0, top + 1, 2))))
        == 2,
        "vertical ticks",
    )
    require(
        "50100150200" in text
        and "0.511.52" in text
        and "threshold = 64" in text
        and "threshold = 8e-6" in text,
        "horizontal ticks",
    )
    require(
        (text.index("Oct. 7") < text.index("Sept. 20")) == reversed_dates, "date labels"
    )
    outline = [a for a in paths if a.get("stroke") == "#212121"]
    require(
        all(a.get("transform") == "matrix(.5,0,0,.5,-102.3,-23.5)" for a in outline),
        "frame transform",
    )
    cutlines = [a for a in paths if a.get("fill") == "#ff0000"]
    require(len(cutlines) == 2, "threshold markers")
    result = {}
    for i, (name, nbins, left, width, cut) in enumerate(
        (
            ("basic", 80, 323.95457, 8.48863636, 12),
            ("bounded", 33, 1306.9546, 20.57851, 8),
        )
    ):
        marker = cutlines[i]
        require(
            marker.get("transform") == "matrix(.75,0,0,.75,0,0)", "threshold transform"
        )
        edges = marker.get("d").split("Z")[0]
        x1 = float(edges.split(" ")[0][1:])
        x2 = float(edges.split("H")[1].split("V")[0])
        threshold = 0.75 * (x1 + x2) + 204.6
        require(abs((threshold - left) / width - cut) < 0.00005, "marker off bin edge")
        # Each bin has a horizontal top segment even if its count is zero.
        freq = [None] * nbins
        for a in outline:
            m = re.fullmatch(
                r"M([\d.]+) ([\d.]+)(?:V([\d.]+))?H([\d.]+)(?:V[\d.]+)?", a.get("d")
            )
            if not m:
                continue
            begin, y, y1, end = m.groups()
            if abs(float(end) - float(begin) - width) > 0.001:
                continue
            position = (float(begin) - left) / width
            j = round(position)
            require(
                0 <= j < nbins and abs(j - position) < 0.00005 and freq[j] is None,
                "bar index",
            )
            freq[j] = height(float(y1 or y), top)
        require(None not in freq, "missing column")
        # Fills can span consecutive bins with identical heights. An independent
        # tally at the bin centers checks gaps, merged runs and zero-height bins.
        fill = [0] * nbins
        for a in paths:
            if a.get("fill") not in ("#d95319", "#1171be"):
                continue
            require(a.get("transform") == "matrix(.75,0,0,.75,0,0)", "fill transform")
            coords = re.split("[MVHZ]", a.get("d"))
            x, y = map(float, coords[1].split())
            bottom = float(coords[2])
            if abs(bottom - 457.3333) > 0.0001:
                continue  # legend
            last = max(map(float, coords[3].split()))
            for j in range(nbins):
                u = (left + (j + 0.5) * width - 204.6) / 1.5
                if x < u < last:
                    require(fill[j] == 0, "overlapping bars")
                    fill[j] = round((bottom - y) * top / (671 / 1.5))
        require(fill == freq, "fill and stroke counts disagree")
        result[name] = {
            "total": sum(freq),
            "right_of_cut": sum(freq[cut:]),
            "left_of_cut": sum(freq[:cut]),
            "adjacent": [freq[cut - 1], freq[cut]],
            "columns": nbins,
            "edge_index": cut,
        }
        if name == "basic":
            result["basic_bins"] = freq
    return result


def probabilities():
    ref = json.loads((ROOT / "data/reference.json").read_bytes())
    weights = []
    prob = []
    for i in range(4):
        row = ref["estimate"][i]
        weights.extend(x / ref["scale"] for x in ref["diagonal"][i])
        prob.extend((1 - 2e-6) * x / sum(row) / 4 for x in row)
    weights.append(ref["mismatch"] / ref["scale"])
    prob.append(2e-6)
    require(abs(sum(prob) - 1) < 1e-14, "law")
    # The printed factor is used to reconstruct a planning graph only.
    c = 1 - sum(min(*weights[i : i + 4], weights[-1]) for i in range(0, 16, 4)) / 4
    return weights, prob, c


def estimates():
    w, p, c = probabilities()

    def moments(scale):
        g = [math.log1p(scale * (t - 1)) for t in w]
        mean = math.fsum(a * b for a, b in zip(p, g, strict=True))
        var = math.fsum(a * (b - mean) ** 2 for a, b in zip(p, g, strict=True))
        return mean, var

    m, v = moments(1)

    def basic(n, z):
        return (n * m - z * math.sqrt(n * v)) / math.log(2)

    hi = 1 / (1 - min(w))
    grid = [(hi * k / 128, moments(hi * k / 128)) for k in range(1, 128)]

    def bounded(n, z):
        def rate(t):
            lam, (mean, var) = t
            return (mean - z * math.sqrt(var / n) - 64 * math.log(2) / n) / (c * lam)

        best = max(grid, key=rate)[0]
        low, up = best - hi / 128, best + hi / 128
        for _ in range(48):
            a, b = (2 * low + up) / 3, (low + 2 * up) / 3
            if rate((a, moments(a))) >= rate((b, moments(b))):
                up = b
            else:
                low = a
        u = (low + up) / 2
        return rate((u, moments(u)))

    return basic, bounded


def planning(paths, labels, model, bounded):
    require(
        "Runtime" in labels and all(q in labels for q in ["84134", "97725", "99865"]),
        "axes",
    )
    colors = ("#1171be", "#dd5400", "#edb120" if bounded else "#77ac30")
    summaries = []
    for z, color in enumerate(colors, 1):
        [trace] = [
            a.get("d")
            for a in paths
            if a.get("stroke") == color and len(a.get("d")) > 100
        ]
        require(trace.startswith("M"), "line command")
        values = list(map(float, trace[1:].split()))
        xy = []
        for x, y in zip(values[::2], values[1::2], strict=True):
            if bounded:
                seconds = 60 * (2 + 5 * (x - 163) / 969)
                v = (846 - y) * 1.6e-5 / 775
            else:
                seconds = 60 * (1 + 4 * (x - 161) / 957)
                v = (821 - y) * 300 / 752
            xy.append((seconds, v))
        require(
            all(q[0] > p[0] and q[1] > p[1] for p, q in pairwise(xy)),
            "nonmonotone plot",
        )
        target = 8e-6 if bounded else 64
        [(t1, v1, t2, v2)] = [
            (t, v, u, w) for (t, v), (u, w) in pairwise(xy) if v <= target < w
        ]
        linear = t1 + (target - v1) * (t2 - t1) / (v2 - v1)
        diffs = [abs(model(t * 250000, z) - v) for t, v in xy]
        require(max(diffs) < (2e-9 if bounded else 0.001), "discrepant planning curve")
        summaries.append(
            {
                "sigma": z,
                "vertices": len(xy),
                "max_abs_error": float(f"{max(diffs):.6g}"),
                "graph_interpolated_seconds": round(linear, 5),
            }
        )
    return summaries


def compare_workbook(path, counts):
    from io import BytesIO

    ref = json.loads((ROOT / "results/endpoints.json").read_bytes())
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ref["sha256"], "wrong workbook")
    bins = [0] * 80
    with ZipFile(BytesIO(raw)) as book:
        tab = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
        for row in tab.findall(".//{*}sheetData/{*}row")[1:]:
            [score] = [
                float(c.findtext("{*}v"))
                for c in row.findall("{*}c")
                if c.get("r").startswith("B")
            ]
            x = (score - 40) / 2
            require(0 <= x < 80 and x != int(x), "edge ambiguity")
            bins[math.floor(x)] += 1
    require(counts == bins, "basic workbook vs plot")


def audit(source, fetch=False, workbook=None):
    basic, bounded = estimates()
    primary = panels(*get(source, "histogram_final.svg", fetch), False)
    secondary = panels(*get(source, "histogram_reversed.svg", fetch), True)
    if workbook:
        compare_workbook(workbook, primary["basic_bins"])
    for item in [primary, secondary]:
        del item["basic_bins"]
    return {
        "scope": "Retrospective audit of public arXiv v2 figures only. Plotted bins have no trial order.",
        "prefix": URL,
        "sources": HASH,
        "figure14_bits": planning(
            *get(source, "tradeoff_basic.svg", fetch), basic, False
        ),
        "figure15_rate": planning(
            *get(source, "tradeoff_ent.svg", fetch), bounded, True
        ),
        "figure16": primary,
        "figure17": secondary,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument(
        "--fetch",
        action="store_true",
        help="fetch missing plots, subject to hash verification",
    )
    ap.add_argument(
        "--workbook", type=Path, help="cross-check all 80 basic bars against Figure 4"
    )
    args = ap.parse_args()
    print(json.dumps(audit(args.source, args.fetch, args.workbook), indent=2))
