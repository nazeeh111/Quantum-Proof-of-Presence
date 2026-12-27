"""Build or check the standalone study explorer entirely from audited artifacts."""

import argparse
import base64
import collections
import hashlib
import json
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require, wire
from scripts import lead_curve, measured

SOURCE = ROOT / "study"
OUT = ROOT / "output/delivery.html"
# Include only summaries, verified counts and rigorous bands. No raw recordings.
FIELDS = ("T", "R", "both", "credit")


def model(data):
    ref = lead_curve.base.OUT.read_bytes()
    require(
        hashlib.sha256(ref).hexdigest() == data["direct_proof_sha256"],
        "paired lead source",
    )
    rows = data["points"]
    require([r["s"] for r in rows] == list(range(1, 241)), "second index")
    require(
        lead_curve.summarize(rows) == data["largest_seconds_with_law_budget"],
        "model summary",
    )
    tables = {"base": [], "shift": []}
    start = {
        "s": 0,
        "T": [0, 0],
        "R": [0, 0],
        "both": rows[-1]["R"],
        "credit": rows[-1]["T"],
    }
    for row in [start, *rows]:
        require(set(row) == {"s", *FIELDS}, "curve schema")
        for name in FIELDS:
            a, b = row[name]
            require(
                type(a) is int and type(b) is int and 0 <= a <= b <= 10**9,
                "probability interval",
            )
        tables["base"].append(row)
        tables["shift"].append(
            {"s": row["s"], **{k: lead_curve.transport_band(row[k]) for k in FIELDS}}
        )
    for table in tables.values():
        for field, t in (("T", 173), ("R", 215)):
            require(
                table[t - 1][field][1] < lead_curve.GOAL <= table[t][field][0],
                "deadline bracket",
            )
        for field, t in (("both", 25), ("credit", 26)):
            require(
                table[t + 1][field][1] < lead_curve.GOAL <= table[t][field][0],
                "lead bracket",
            )
    return tables


def queue_model():
    from scripts import grouped_bounds as bound
    from scripts import grouped_independent as independent
    from scripts import grouped_pair as joint

    published = joint.registered()
    bound.audit(published)
    second = json.loads(independent.TARGET.read_bytes())
    require(
        second["source_sha256"] == joint.PIN
        and second["tube"] == independent.surface_once(),
        "count-process refinement",
    )
    pair = json.loads(joint.OUTPUT.read_bytes())
    require(
        wire(pair) == wire(joint.join(published, pair["partition_lower_units"])),
        "joint probability refinement",
    )
    batches = []
    for entry in published["batches"]:
        result = entry["result"]
        batches.append(
            {"arms": result["arms"], "lead": result["lead"]["paired_lead_slots"]}
        )
    return {
        "batches": batches,
        "failure": published["failure_ppb"],
        "refined": {
            "failure": 10**9 - second["tube"]["all_four_stay_lower_ppb"],
            "quantile": pair["quantile_slots"],
            "cdf": pair["first_by_16000_ppb"],
        },
    }


def payload(body, curves, law):
    require(
        body["cdf_sha256"] == hashlib.sha256(wire(curves)).hexdigest(), "plotted data"
    )
    return {
        "panels": body["panels"],
        "curves": curves,
        "tests": {
            tag: body[tag + "_inference"]
            for tag in ("paired", "fixed", "service", "cold", "signed", "serial")
        },
        "five": body["simultaneous_inference"],
        "six": body["six_inference"],
        "seven": body["seven_inference"],
        "stamp": body["cdf_sha256"][:16],
        "model": model(law),
        "queues": queue_model(),
    }


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.tags = collections.Counter()

    def handle_starttag(self, tag, attrs):
        self.tags[tag] += 1
        require(tag not in ("iframe", "object", "embed", "base"), "external tag")
        for key, v in attrs:
            require(
                not key.startswith("on")
                and key
                not in ("href", "src", "srcset", "style", "action", "formaction"),
                "active attribute",
            )
            if key == "id":
                require(v not in self.ids, "duplicate element")
                self.ids.add(v)


def pin(s):
    return base64.b64encode(hashlib.sha256(s.encode("utf8")).digest()).decode("ascii")


def build(data):
    css = (SOURCE / "style.css").read_text(encoding="utf8")
    html = (SOURCE / "page.html").read_text(encoding="utf8")
    code = (SOURCE / "curves.js").read_text(encoding="utf8")
    literal = wire(data).decode("ascii").strip().replace("<", "\\u003c")
    script = '"use strict";\nconst DATA=' + literal + ";\n" + code
    require(
        "</script" not in script.lower() and "</style" not in css.lower(),
        "embedded markup",
    )
    for k, v in [
        ("STYLEDIGEST", pin(css)),
        ("SCRIPTDIGEST", pin(script)),
        ("STYLEBODY", css),
        ("SCRIPTBODY", script),
    ]:
        require(html.count(k) == 1, "template mismatch")
        html = html.replace(k, v)
    validate = Structure()
    validate.feed(html)
    validate.close()
    require(
        validate.tags["script"] == 1
        and validate.tags["style"] == 1
        and {
            "panel",
            "pair",
            "cursor",
            "graph",
            "time",
            "sample",
            "refinement",
            "coverage",
            "timingRows",
        }
        <= validate.ids,
        "page controls",
    )
    return html.encode("utf8")


def reproduce():
    body, curves = measured.replay()
    measured.match(body)
    law = json.loads(lead_curve.OUT.read_bytes())
    return build(payload(body, curves, law))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data = reproduce()
    if args.check:
        require(OUT.read_bytes() == data, "offline explorer drift")
    else:
        OUT.write_bytes(data)
    if node := shutil.which("node"):
        subprocess.run([node, ROOT / "scripts/check_study.cjs", OUT], check=True)
    else:
        print("No Node. Skipped control checks.")
    print(
        "Rebuilt measured and analytical curves from pinned inputs", len(data), "bytes"
    )


if __name__ == "__main__":
    main()
