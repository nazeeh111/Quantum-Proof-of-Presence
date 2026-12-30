"""Build a standalone reader for the two sealed broadcast experiments."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import broadcast_audit as audit
from scripts import broadcast_report as report
from scripts.memory_records import METHODS, coded, need
from scripts.study_report import Structure, pin

OUT = ROOT / "output/broadcast.html"
STUDY = ROOT / "study"
PACKET = 12500
CLOCKS = ("hi", "oracle_lo", "cold", "lo", "warm", "share20")


def packets(values):
    need(all(0 <= v <= 60000000 and v % PACKET == 0 for v in values), "slot")
    return [v // PACKET for v in values]  # zero denotes no hit, never time zero


def payload():
    data = report.inputs()
    saved = report.summary(data)
    cases = {}
    for name, days in data[0].items():
        rows = [packets(d["slots"]) for d in days]
        case = saved["cases"][name]
        for j, arm in enumerate(METHODS):
            steps = report.steps([r[j] * PACKET or None for r in rows])
            expected = case["arms"][arm]
            need(all(steps[k] == expected[k] for k in steps), "acquisition " + arm)
        cases[name] = {"rows": rows, "band": case["simultaneous_dkw_ppm"]}
    host = []
    for i, (day, job) in enumerate(
        zip(data[0]["finite"], saved["host"]["pairs_ns"], strict=True)
    ):
        need(day["id"] == job["id"] == 10000 + i, "assignment")
        times = [job[k] for k in CLOCKS]
        parts = [job["stages"][k] for k in report.STAGES]
        need(
            all(type(t) is int and 0 < t <= 240 * report.SEC for t in times)
            and sum(parts) == job["cold"]
            and job["hi"] <= 64 * report.SEC
            and job["oracle_lo"] >= 80 * report.SEC,
            "released clock profile",
        )
        host.append([times, parts, day["fast_identity"]])
    paired, roster = audit.paired()
    pilots = {}
    for index, name in enumerate(("finite", "fog")):
        rows = []
        stats = paired[name]
        for pair in roster:
            member = pair["pair"][index]
            hits = member["hits"]
            new = hits["DPF".index(member["selection"][0])]
            old = hits[int(member["disagreements"] >= 2907)]
            rows.append(packets([new, old, *hits]))
        for j, rule in enumerate(("contrast", "original", "D", "P", "F")):
            v = stats["arms"][rule]
            curve = report.steps([r[j] * PACKET or None for r in rows])
            need(
                curve["misses"] == v["timeouts"]
                and curve["target"] == v["rank63"]
                and report.by(stats["deadline"], curve) == v["in_time"],
                "paired result " + rule,
            )
        pilots[name] = {"rows": rows, "deadline": stats["deadline"] // PACKET}
    return {
        "sha": [*report.ARCHIVES, audit.PAIR_HASH],
        "cases": cases,
        "pilots": pilots,
        "host": host,
        "clocks": CLOCKS,
        "stages": report.STAGES,
        "methods": METHODS,
    }


def build():
    html, css, js = [
        (STUDY / ("broadcast." + suffix)).read_text(encoding="utf8")
        for suffix in ("html", "css", "js")
    ]
    data = coded(payload()).decode("ascii").strip().replace("<", "\\u003c")
    script = '"use strict";\nconst DATA=' + data + ";\n" + js
    need("</script" not in script.lower() and "</style" not in css.lower(), "markup")
    for tag, value in (
        ("STYLEDIGEST", pin(css)),
        ("SCRIPTDIGEST", pin(script)),
        ("STYLEBODY", css),
        ("SCRIPTBODY", script),
    ):
        need(html.count(tag) == 1, "template " + tag)
        html = html.replace(tag, value)
    page = Structure()
    page.feed(html)
    page.close()
    need(
        page.tags["script"] == page.tags["style"] == 1
        and {"mode", "case", "graph", "seconds", "job", "command"} <= page.ids,
        "page structure",
    )
    return html.encode("utf8")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--check", action="store_true", help="read-only byte comparison")
    cli.add_argument("--node", action="store_true", help="require control tests")
    args = cli.parse_args()
    data = build()
    if args.check:
        need(OUT.read_bytes() == data, "broadcast explorer differs")
    else:
        OUT.write_bytes(data)
    binary = shutil.which("node")
    if binary:
        subprocess.run([binary, ROOT / "scripts/check_broadcast.cjs", OUT], check=True)
    else:
        need(not args.node, "Node required to test the explorer")
        print("No Node. Skipped explorer control tests.")
    print("Verified broadcast explorer from pinned inputs,", len(data), "bytes.")


if __name__ == "__main__":
    main()
