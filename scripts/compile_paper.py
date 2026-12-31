"""Build the PDF from the bytes of an explicit, reproducible submission bundle."""

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check_release import paper, require

PAPERS = {
    "pilot-access": (
        Path("paper/access"),
        1798588800,
        "main laws lower upper access batches survival costs workload reading",
    ),
    "broadcast-memory": (
        Path("paper/memory"),
        1798588800,
        "main security enclosure ordered law filter power comparison intervals sharing allocation tables witness pilot blind experiment host clockplot inference visibility tilts pairs queries attainment context references",
    ),
    "bell-position": (
        Path("paper"),
        1797379200,
        (
            "main theory diagonal extrema budget power deadline variation passage sparse "
            "feedback delivery matched outage honest systems clocked launches startup_table joint formal experiment "
            "evaluation results paced replication reference drift curves "
            "conditional thresholds pairing lead_plots setting rank late archives "
            "measurement queues arrival advancement blind eth timed_results timed_counts pairs native_rate triples transfer references"
        ),
    ),
    "shared-settings": (
        Path("paper/tasks"),
        1798070400,
        "main behavior position deadlines limits construction comparison experiment finite columns numerics references",
    ),
    "finite-delivery": (
        Path("paper/calendar"),
        1798329600,
        "main boundary recursion coefficient barriers example grid lengths delivery references",
    ),
    "ordered-ports": (
        Path("paper/ports"),
        1798243200,
        "main model projection maximal radius loss channel ordered fixed all switch grid marks suffix implementation references",
    ),
}
ISSUES = re.compile(
    r"undefined (references|citations)|LaTeX Warning: (Citation|Reference)|overfull .[hv]box|"
    r"LaTeX Font Warning|missing character|multiply defined|Rerun to get",
    re.IGNORECASE,
)


def timing_rows(data):
    """Print inclusive rank enclosures in seconds, rounded away from the interior."""
    labels = (
        (
            "paired",
            "Ready history",
            (
                ("range_adapt", "Tuned"),
                ("range_fixed", "Locked"),
                ("constant_ns_tuned", "Common"),
                ("paper_stop", "Stopped"),
                ("paper_endpoint", "Endpoint"),
            ),
        ),
        (
            "fixed",
            "Fixed plans",
            (
                ("average", "Average"),
                ("coupled", "Coupled"),
                ("same_score", "Setting price"),
                ("reference", "Reference"),
            ),
        ),
        (
            "service_endpoint",
            "Packed input",
            (
                ("projected", "One pass"),
                ("reference", "Original"),
            ),
        ),
        (
            "cold",
            "New history",
            (
                ("range_adapt", "Tuned"),
                ("paper_stop", "Stopped"),
                ("paper_endpoint", "Endpoint"),
            ),
        ),
        (
            "signed",
            "Concurrent",
            (
                ("streamed", "On demand"),
                ("staged", "Staged"),
                ("stopped", "Stopped"),
                ("endpoint", "Endpoint"),
            ),
        ),
        (
            "serial",
            "Sequential",
            (
                ("overlap", "Overlap"),
                ("wait", "Wait"),
                ("reference", "Stopped"),
            ),
        ),
    )

    def limit(ns, upward):
        if ns is None:
            return r"\infty"
        ms = (ns + 999999 * upward) // 1000000
        return f"{ms // 1000}.{ms % 1000:03d}"

    lines = []
    for key, group, arms in labels:
        panel = data["panels"][key]
        require(
            panel["arms"].keys() == {a for a, _ in arms}, "incomplete receipt table"
        )
        if lines:
            lines.append(r"\addlinespace[3pt]")
        for j, (arm, label) in enumerate(arms):
            a = panel["arms"][arm]
            lo, hi = a["target_acceptance_ns"]
            count = panel["n"]
            rank = count - (count * 91 // 4000)
            require(
                rank == panel["rank"]
                and a["crossings"] + a["timeouts"] + a["unresolved"] == count,
                "timed trial balance",
            )
            fields = [
                group if not j else "",
                label,
                f"{rank}/{count}" if not j else "",
                str(a["crossings"]),
                str(a["timeouts"]),
                str(a["unresolved"]),
                f"$[{limit(lo, False)}, {limit(hi, True)}]$",
            ]
            lines.append(" & ".join(fields) + r"\\")
    return (r"\newcommand{\timedrows}{%" + "\n" + "\n".join(lines) + "\n}\n").encode(
        "ascii"
    )


def sources(name):
    directory, _, names = PAPERS[name]
    files = {n + ".tex": (directory / (n + ".tex")).read_bytes() for n in names.split()}
    require(set(files) == {p.name for p in directory.glob("*.tex")}, "source inventory")
    if name == "bell-position":
        observed = json.loads((ROOT / "results/measured.json").read_bytes())
        require(
            timing_rows(observed) == files["timed_counts.tex"], "measured timing rows"
        )
    if name == "finite-delivery":
        risks = json.loads((ROOT / "results/calendar-risk.json").read_bytes())
        require(len(risks["least_lengths"]) == 5, "least lengths")
        for row in risks["least_lengths"]:
            line = (
                f"{row['misses']}&{row['first']}&0.{row['earlier_lower_ppt']:012d}"
                f"&0.{row['upper_ppt']:012d}" + r"\\"
            )
            require(line.encode("ascii") in files["lengths.tex"], "calendar minima")
        for row in risks["examples"]:
            if row["n"] in (180, 348):
                continue
            line = (
                f"{row['n']}&{row['misses']}&0.{row['iid_ppt'][1]:012d}"
                f"&0.{row['lower_ppt']:012d}&0.{row['grid_upper_ppt']:012d}" + r"\\"
            )
            require(line.encode("ascii") in files["delivery.tex"], "calendar examples")
    if name == "broadcast-memory":
        from scripts.broadcast_paper import verify

        verify()
    if name == "ordered-ports":
        statement = json.loads((ROOT / "results/peak-tail.json").read_bytes())
        for row in statement["bounds"]:
            cells = [
                str(row["slots"]),
                f"0.{row['overlap_ppt_down']:012d}",
                f"0.{row['upper_ppt']:012d}",
            ]
            require(
                ("&".join(cells) + r"\\").encode("ascii") in files["suffix.tex"],
                "peak-tail table",
            )
    if name == "shared-settings":
        data = json.loads(Path("data/shared-bases.json").read_bytes())
        rows = "".join(
            str(m) + " & " + r"\texttt{" + v + r"}\\" + "\n" for m, v in data.items()
        )
        cols = r"\newcommand{\basisrows}{%" + "\n" + rows + "}\n"
        require(cols.encode("ascii") == files["columns.tex"], "support table")
    return files


def extract(files, bundle, folder):
    with zipfile.ZipFile(bundle) as z:
        require(z.namelist() == list(files), "bundle inventory")
        for name, source in files.items():
            with z.open(name) as f:
                raw = f.read(len(source) + 1)
            require(raw == source, "different bundled file " + name)
            (folder / name).write_bytes(raw)


def compose(folder, epoch):
    env = dict(os.environ, SOURCE_DATE_EPOCH=str(epoch), FORCE_SOURCE_DATE="1")
    binary = shutil.which("pdflatex")
    if binary is None:
        local = ROOT / ".local/tex/TinyTeX/bin/universal-darwin"
        require((local / "pdflatex").is_file(), "install pdfLaTeX and Latin Modern")
        binary = local / "pdflatex"
        env["PATH"] = str(local) + os.pathsep + env.get("PATH", "")
        env.update(
            TEXMFVAR=str(ROOT / ".local/texvar"),
            TEXMFCONFIG=str(ROOT / ".local/texconfig"),
            TEXMFHOME=str(ROOT / ".local/texhome"),
        )
    for count in range(1, 4):
        log = folder / f"pass-{count}.log"
        with log.open("wb") as out:
            run = subprocess.run(
                [
                    binary,
                    "-no-shell-escape",
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    "main.tex",
                ],
                cwd=folder,
                env=env,
                stdout=out,
                check=False,
            )
        if run.returncode:
            print(log.read_text(errors="replace")[-1600:])
            raise SystemExit("pdfLaTeX failed")
    problems = [
        s
        for s in (folder / "main.log").read_text(errors="replace").splitlines()
        if ISSUES.search(s)
    ]
    require(not problems, "\n".join(problems))
    return folder / "main.pdf"


def build(name, verify):
    os.chdir(ROOT)
    src, epoch, _ = PAPERS[name]
    files = sources(name)
    pdf = Path("output/pdf") / (name + ".pdf")
    bundle = Path("output") / (name + "-source.zip")
    Path("build").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=name + "-", dir=ROOT / "build"))
    print("Bundle compilation directory", work, flush=True)
    temp = work / bundle.name
    if verify:
        extract(files, bundle, work)
    else:
        dt = datetime.datetime.fromtimestamp(
            epoch, tz=datetime.timezone.utc
        ).timetuple()[:6]
        with zipfile.ZipFile(temp, "x") as z:
            for key, data in files.items():
                entry = zipfile.ZipInfo(key, date_time=dt)
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
        extract(files, temp, work)
    rendered = compose(work, epoch)
    if verify:
        require(
            rendered.read_bytes() == pdf.read_bytes(),
            "different PDF bytes, check TeX version and rendering",
        )
        print("Recompiled the distributed sources byte for byte.")
    else:
        pdf.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(temp, bundle)
        shutil.copyfile(rendered, pdf)
    paper(src, name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("name", choices=PAPERS)
    parser.add_argument("--verify", action="store_true")
    a = parser.parse_args()
    build(a.name, a.verify)
