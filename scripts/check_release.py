"""Offline release checks. Validation of file contents does not attest the laboratory."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.js = False
        self.script = ""
        self.scripts = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "id" in attributes:
            key = attributes["id"]
            require(key not in self.ids, "duplicate id")
            self.ids.add(key)
        require(tag not in ("iframe", "object", "embed", "base"), "external content")
        for k in attributes:
            require(
                k not in ("src", "href", "srcset", "action") and not k.startswith("on"),
                "active attribute",
            )
        if tag == "script":
            self.js = True
            self.scripts += 1

    def handle_data(self, data):
        if self.js:
            self.script += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.js = False


def paper(src=Path("paper"), name_prefix="bell-position"):
    archive = Path("output") / (name_prefix + "-source.zip")
    with zipfile.ZipFile(archive) as z:
        expected = {"main.tex"} | {p.name for p in src.glob("*.tex")}
        require(
            len(z.namelist()) == len(expected) and set(z.namelist()) == expected,
            "wrong bundle",
        )
        used = {"main.tex"}
        alltex = ""
        for name in expected:
            raw = (src / name).read_bytes()
            require(z.read(name) == raw, "different LaTeX source " + name)
            tex = raw.decode()
            alltex += tex
            used.update(b + ".tex" for b in re.findall(r"\\input\{([^}]+)\}", tex))
        require(used == expected, "unused or missing TeX")
        keys = set(re.findall(r"\\bibitem\{([^}]+)\}", alltex))
        cited = {
            item
            for group in re.findall(r"\\cite(?:\[[^\]]+\])?\{([^}]+)\}", alltex)
            for item in group.split(",")
        }
        require(keys == cited, "citation coverage")
        require(
            set(re.findall(r"\\(?:eq)?ref\{([^}]+)\}", alltex)).issubset(
                set(re.findall(r"\\label\{([^}]+)\}", alltex))
            ),
            "LaTeX references",
        )
    pdf = (Path("output/pdf") / (name_prefix + ".pdf")).read_bytes()
    require(
        pdf.startswith(b"%PDF-") and pdf.strip().endswith(b"%%EOF"), "PDF container"
    )
    print(
        name_prefix,
        "bundle matches",
        len(expected),
        "sources and",
        len(keys),
        "references. PDF SHA-256",
        sha(pdf),
    )


def report(tmp):
    target = Path("output/report.html")
    fresh = tmp / "report.html"
    subprocess.run(
        [sys.executable, "scripts/report.py", "--out", str(fresh)], check=True
    )
    require(target.read_bytes() == fresh.read_bytes(), "stale report")
    parser = Markup()
    parser.feed(target.read_text())
    parser.close()
    js = parser.script
    require(parser.scripts == 1 and not parser.js, "script tags")
    require(
        set(re.findall(r'\$\("(\w+)"\)', js)).issubset(parser.ids), "missing controls"
    )
    require(
        not re.search(r"fetch\(|XMLHttpRequest|WebSocket|import\(", js),
        "network dependency",
    )
    study = json.loads(js.split("const study=", 1)[1].split(";\n", 1)[0])
    names = set(re.findall(r'^\s+([a-z_]+):\["', js, re.MULTILINE))
    require(len(study) == 6 and len(names) == 12, "study controls")
    points = 0
    for group in study.values():
        require(
            group["n"] == 2048 and set(group["profiles"]) == names | {"range_adapt"},
            "profiles",
        )
        for table in group["profiles"].values():
            require(set(table) == {"warm", "cold", "shared32", "pipeline"}, "clocks")
            for row in table.values():
                prev = [-1, 0, 0, 0]
                for p in row["points"]:
                    require(
                        p[0] >= prev[0]
                        and all(0 <= prev[i] <= p[i] <= 2048 for i in (1, 2, 3))
                        and p[2] <= p[3],
                        "CDF",
                    )
                    points += 1
                    prev = p
    node = shutil.which("node")
    if node:
        script = tmp / "report.js"
        script.write_text(js)
        subprocess.run([node, "--check", str(script)], check=True)
        print("JavaScript syntax checked")
        subprocess.run([node, "scripts/check_lookup.cjs", str(script)], check=True)
    print("Report data and controls checked across", points, "displayed steps")


def inspector():
    subprocess.run(
        [sys.executable, "-I", "scripts/inspector.py", "--check"], check=True
    )
    node = shutil.which("node")
    if node:
        subprocess.run([node, "scripts/prefix_figure.cjs", "--check"], check=True)
        subprocess.run([node, "scripts/check_controls.cjs"], check=True)
        print("README figure and offline controls checked")
    else:
        print("No Node runtime. Skipped JavaScript controls and SVG regeneration.")


def references():
    for file in [
        Path("README.md"),
        Path("formal/README.md"),
        *Path("docs").glob("*.md"),
    ]:
        for dst in re.findall(r"\]\(([^)\s]+)\)", file.read_text()):
            if "://" not in dst and not dst.startswith("#"):
                target = (file.parent / dst.split("#")[0]).resolve()
                require(
                    ROOT in target.parents and target.exists(),
                    f"missing {file} link {dst}",
                )
    print("Local documentation links checked")


if __name__ == "__main__":
    os.chdir(ROOT)
    Path("build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as d:
        report(Path(d))
    inspector()
    subprocess.run(
        [
            sys.executable,
            "-I",
            "scripts/region.py",
            "--demo",
            "--check",
            "results/region.json",
        ],
        stdout=subprocess.DEVNULL,
        check=True,
    )
    print("Two-party crossing and joint cone projection checked")
    subprocess.run(
        [sys.executable, "-I", "scripts/launch_order.py", "--check"], check=True
    )
    subprocess.run(
        [sys.executable, "-I", "scripts/region_figure.py", "--check"], check=True
    )
    subprocess.run([sys.executable, "-I", "formal/check.py", "--inventory"], check=True)
    subprocess.run(
        [sys.executable, "-I", "scripts/host_tables.py", "--check"], check=True
    )
    subprocess.run(
        [sys.executable, "-I", "scripts/host_limit.py", "--check"], check=True
    )
    subprocess.run(
        [sys.executable, "-I", "scripts/startup_report.py", "--check"], check=True
    )
    subprocess.run([sys.executable, "-I", "scripts/interruption.py"], check=True)
    subprocess.run(
        [sys.executable, "-I", "scripts/look_figure.py", "--check"], check=True
    )
    subprocess.run(
        [sys.executable, "-I", "scripts/bin_bounds.py", "--check"], check=True
    )
    subprocess.run([sys.executable, "-I", "scripts/honest.py", "--check"], check=True)
    if os.name == "posix":
        subprocess.run(
            [sys.executable, "-I", "scripts/decoder_tables.py", "--check"], check=True
        )
    else:
        print("POSIX is required for the supplementary decoder study.")
    paper()
    paper(Path("paper/tasks"), "shared-settings")
    paper(Path("paper/calendar"), "finite-delivery")
    paper(Path("paper/ports"), "ordered-ports")
    paper(Path("paper/memory"), "broadcast-memory")
    paper(Path("paper/access"), "pilot-access")
    for args in (
        ["scripts/broadcast_paper.py"],
        ["scripts/broadcast_explorer.py", "--check"],
    ):
        subprocess.run([sys.executable, "-IBS", *args], check=True)
    references()
