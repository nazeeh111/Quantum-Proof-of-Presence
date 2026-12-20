"""Typeset the measured startup comparison from complete per-block observations."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import readiness as r

ARCHIVE = ROOT / "results/readiness.json.gz"
NAMES = {"clean": "Active", "feedback": "Feedback", "timeout": "All zero"}
PIN = "be793c0458402ae175325842479c46bb7964b1c1"
UNIT = 10**6  # millisecond in ns


def fixed(value):
    """Format an integer millisecond count as seconds."""
    return f"{'-' if value < 0 else ''}{abs(value) // 1000}.{abs(value) % 1000:03d}"


def seconds(ns):
    v = (abs(ns) + UNIT // 2) // UNIT
    return fixed(v if ns >= 0 else -v)


def bracket(ends):
    a, b = ends
    r.need(a <= b, "crossed bounds")
    return f"[{fixed(a // UNIT)}, {fixed(-((-b) // UNIT))}]"


def sign(ends):
    a, b = ends
    return "Early" if a > 0 else "Deferred" if b < 0 else "Unresolved"


def calculate(row):
    """Reconstruct all reported times directly, in integer nanoseconds."""
    if row.get("incomplete") is True:
        return None
    m = row["marks"]
    n = row["slots"] // 5000
    first = m["origin"] + 47_000_000
    t = first
    lags = []
    for j, (_, access, _, _, sent, pos) in enumerate(row["frames"], 1):
        r.need(access >= t and pos == 190000 * j, "premature or excess access")
        lags.append(sent - t)
        t += 20_000_000
    r.need(n == len(lags) and n > 19, "short record")
    done = t - 20_000_000
    published = [m["before"], m["after"]]
    return {
        "first_flush": lags[0],
        "initial_peak": max(lags[:19]),
        "later_peak": max(lags[19:]),
        "publication": published,
        "exit": m["exit"],
        "tail": m["after"] - done,
        "imports_before_first_release": [m[k] <= first for k in ("p_load", "c_load")]
        if row["mode"] == "early"
        else None,
    }


def comparison(modes):
    if any(v is None for v in modes.values()):
        return None
    d, e = modes["deferred"], modes["early"]
    corners = [u - v for u in d["publication"] for v in e["publication"]]
    return {
        "publication_saving_ns": [min(corners), max(corners)],
        "exit_saving_ns": d["exit"] - e["exit"],
        "first_flush_saving_ns": d["first_flush"] - e["first_flush"],
        "tail_saving_ns": d["tail"] - e["tail"],
    }


def reconstruct(data):
    refs = r.references()
    r.check(data, refs)
    pairs = []
    rows = []
    marks = 0
    for case in data["conditions"]:
        name = case["name"]
        for i in (0, 2):
            group = {}
            for j in (i, i + 1):
                row = case["rows"][j]
                timings = calculate(row)
                r.need(
                    case["summary"]["runs"][j] == timings, "independent clock summary"
                )
                group[row["mode"]] = timings
                if timings:
                    marks += len(row["frames"])
                rows.append((NAMES[name], j // 2 + 1, row, timings))
            pair = comparison(group)
            r.need(case["summary"]["pairs"][i // 2] == pair, "publication interval")
            pairs.append((NAMES[name], i // 2 + 1, case["rows"][i]["mode"], pair))
    r.need(len(rows) == 12 and len(pairs) == 6, "launch count")
    return pairs, rows, marks


def table(pairs, tex):
    output = []
    for name, index, initial, values in pairs:
        fields = [name, str(index), initial.title()]
        if values:
            delta = values["publication_saving_ns"]
            fields.extend(
                [
                    seconds(values["first_flush_saving_ns"]),
                    bracket(delta),
                    seconds(values["exit_saving_ns"]),
                ]
            )
            if not tex:
                fields.extend([seconds(values["tail_saving_ns"]), sign(delta)])
        else:
            fields += ["n/a"] * (3 if tex else 5)
        if tex:
            for i in range(3, 6):
                if fields[i] != "n/a":
                    fields[i] = "$" + fields[i] + "$"
            output.append(" & ".join(fields) + r"\\")
        else:
            output.append("| " + " | ".join(fields) + " |")
    return output


def tex_rows(pairs):
    return "\n".join(
        [
            r"\begin{center}",
            r"\small",
            r"\begin{tabular}{@{}lrlrrr@{}}",
            r"\toprule",
            r"Tape & Pair & First & Initial flush & Publication & Exit\\",
            r"\midrule",
            *table(pairs, True),
            r"\bottomrule",
            r"\end{tabular}",
            r"\end{center}",
            "",
        ]
    )


def individual(rows):
    for name, index, row, v in rows:
        fields = [name, str(index), row["mode"].title()]
        if v is None:
            fields += ["n/a"] * 9
        else:
            m = row["marks"]
            fields.extend(
                [
                    seconds(m["origin"]),
                    seconds(row["slots"] * 4000),
                    seconds(v["first_flush"]),
                    seconds(v["initial_peak"]),
                    seconds(v["later_peak"]),
                    bracket(v["publication"]),
                    seconds(v["tail"]),
                    seconds(v["exit"]),
                    "—"
                    if row["mode"] == "deferred"
                    else " / ".join(
                        "yes" if flag else "no"
                        for flag in v["imports_before_first_release"]
                    ),
                ]
            )
        yield "| " + " | ".join(fields) + " |"


def markdown(pairs, rows, marks, digest):
    states = sum(v is not None for _, _, _, v in rows)
    complete = [pair for *_, pair in pairs if pair]
    r.need(states == 11 and len(complete) == 5 and marks == 101300, "archived launches")
    r.need(
        all(x["first_flush_saving_ns"] > 0 for x in complete), "first flush direction"
    )
    r.need(
        [sign(x["publication_saving_ns"]) for x in complete]
        == ["Early", "Deferred", "Early", "Deferred", "Early"],
        "publication direction",
    )
    r.need(complete[1]["exit_saving_ns"] > 0, "exit reversal")
    return "\n".join(
        [
            "# Can earlier library loading shorten delivery?",
            "",
            f"The [registered design](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/{PIN}) uses a fresh producer and independent checker for each launch. Each launch uses the same fixed 20 ms scoring schedule as the [earlier study](host-measurements.md). The two modes change only when NumPy loads. In early mode, each process imports NumPy before requesting its own first block. There is no barrier between the processes. In deferred mode the first block triggers loading.",
            "",
            f"Of 12 scheduled launches, {states} have complete records. The checks cover {marks:,} blocks. The three known synthetic tapes generated the same decisions as the original study in every complete launch. Read access was gated at the operating system file descriptor, with the position recorded at every read. This is a software experiment on a shared host.",
            "",
            "**Early loading reduced delay at the first flush in all five complete pairs.** Certificate publication was earlier in only two of the four crossing pairs. In active pair 2, the early process exited sooner even though its certificate appeared later. Measuring exit alone would reverse that result.",
            "",
            "The final all-zero pair was interrupted. The early launch left 10,543 complete trace frames and no certificate or timing row. The host had rebooted by the time of recovery. The original marker remains charged. The final deferred launch proceeded as scheduled and has no timed partner.",
            "",
            "![Paired time savings at first flush and certificate publication](../output/readiness.svg)",
            "",
            "## Paired savings",
            "",
            "All times are seconds. Subtract early from deferred, regardless of which launched first. Positive savings favor early loading. For each publication difference the lowest and highest possible values use opposite ends of the clock brackets. The last column identifies the earlier publication from the original nanosecond brackets. The available all-zero comparison measures the cost of a failed attempt. Acceptance time is infinite on timeout.",
            "",
            "| Tape | Pair | First mode | First flush | Publication interval | Exit | Tail | Earlier publication |",
            "|---|---:|---|---:|---:|---:|---:|---|",
            *table(pairs, False),
            "",
            "## Every launch",
            "",
            "Origin is the later of allocation and five seconds of modeled detector preparation from the request. Nominal counts acquisition time only. Each block has 27 ms of modeled transit. The first, peak through block 19 and later peak columns measure delays from scheduled release to flushing the trace and checker pipe. The split at 19 was fixed from an earlier study. A pipe flush is not a checker acknowledgment.",
            "",
            "| Tape | Pair | Mode | Origin | Nominal | First | Peak 1–19 | Peak after 19 | Publication interval | Tail | Exit | Loaded by first release, producer / checker |",
            "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
            *individual(rows),
            "",
            "Publication is the rename of a locally checked certificate. Times in brackets round outwards. Single times round to the nearest millisecond. Tail uses the upper publication mark minus the scheduled release of the final consumed block. Exit also includes writing the clock log and process teardown. The checker import mark precedes plan verification. No other readiness claim follows from it.",
            "",
            "The same recorded input, full 480-unit debit, one attempt, gate, pinned plan and first stop apply in each pair. Different modes are alternative executions. No additional attempts are authorized. The fixed factors do not require online calibration. Generation of the ordered tapes and a separate Node check against the original file are outside the timer.",
            "",
            "## Interrupted launch",
            "",
            "The surviving raw prefix contained 52,715,000 slots. The [partial record](../results/startup-interruption.json) binds the original marker, plan, raw bytes and ordered trace. The [interruption check](../scripts/interruption.py) reconciled the 2,003,170,000 saved bytes with the full source tape and every recorded frame. Run `python3 -I scripts/interruption.py --replay` to reproduce the prefix only. A reconstructed continuation cannot recover a publication time.",
            "",
            "## Audit",
            "",
            "Run `python3 -I scripts/readiness.py --check results/readiness.json.gz` to verify the archive. Add `--replay` to regenerate the tapes and recheck both modes without pacing. The report is reconstructed by [a separate timing calculation](../scripts/startup_report.py).",
            "",
            "The [recorded launch archive](../results/readiness.json.gz) has SHA-256 `"
            + digest
            + "`. Its records omit absolute system times and can establish internal consistency only. See the [design](readiness-design.md) for the assignment, failures and limitations.",
            "",
            "A process-start intervention can influence the delay at the first flush and have a different effect on later work. System load, storage and caches are uncontrolled. Repeats of these three tapes provide no independent experiment on honest success, no population confidence statement and no evidence of live position verification.",
            "",
        ]
    )


def span(values):
    """A symmetric axis with integer nanosecond endpoints."""
    radius = max((abs(t) for v in values if v for t in v), default=0)
    return next(
        v * 10 ** (i - 1)
        for i in range(6, 18)
        for v in (10, 15, 20, 25, 30, 40, 50, 75)
        if v * 10 ** (i - 1) >= radius
    )


def graph(pairs):
    a = [None if p is None else [p["first_flush_saving_ns"]] * 2 for *_, p in pairs]
    b = [p["publication_saving_ns"] if p else None for *_, p in pairs]
    ink = "#102e3b"
    soft = "#47616b"
    green = "#006e68"
    red = "#a94b23"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="680" viewBox="0 0 1200 680" role="img" aria-labelledby="ttl explanation">',
        '<title id="ttl">Time saved by loading NumPy before the first block</title>',
        '<desc id="explanation">Separate diverging axes show five complete differences across six scheduled pairs on three synthetic inputs. Negative differences mean deferred loading was faster. All-zero runs measure timeout cost only.</desc>',
        '<rect width="1200" height="680" fill="#fff"/>',
        '<g font-family="Helvetica Neue,Arial,sans-serif">',
    ]

    def label(x, y, s, size=16, colour=ink, weight=400, anchor="start"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{colour}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>'
        )

    def line(x, y, end, bottom, color, stroke=1):
        svg.append(
            f'<line x1="{x}" y1="{y}" x2="{end}" y2="{bottom}" stroke="{color}" stroke-width="{stroke}"/>'
        )

    label(36, 50, "Did earlier loading save time?", 33, ink, 700)
    label(
        36,
        84,
        "Seconds saved in five complete pairs. Positive values favor early loading. Each panel uses its own scale.",
        19,
        soft,
    )
    for row, (name, number, _, _) in enumerate(pairs):
        y = 220 + row * 61
        if number == 1:
            line(36, y - 31, 1164, y - 31, "#ccdadd")
        label(36, y + 5, "Timeout" if name == "All zero" else name, 17, ink, 600)
        label(165, y + 5, str(number), 16, soft, 500, "middle")
    label(36, 139, "Input", 18, ink, 700)
    label(165, 139, "Pair", 18, ink, 700, "middle")
    for points, x, title in (
        (a, 223, "First block flushed"),
        (b, 714, "Certificate published"),
    ):
        mid = x + 166
        radius = span(points)
        label(x, 139, title, 20, ink, 700)
        for direction in (-1, 0, 1):
            pos = mid + direction * 166
            val = f"{direction * radius / 1e9:g}"
            label(pos, 174, val, 15, soft, 500, "middle")
            line(
                pos,
                190,
                pos,
                554,
                "#8da7ae" if direction == 0 else "#deeaed",
                1.5 if direction == 0 else 1,
            )
        for j, v in enumerate(points):
            y = 220 + j * 61
            if v is None:
                label(mid + 274, y + 5, "n/a", 16, soft, 500, "end")
                continue
            lo, hi = v
            color = green if lo > 0 else red if hi < 0 else soft
            delta = (lo + hi) // 2
            end = mid + 166 * delta / radius
            line(mid, y, round(end, 3), y, color, 8)
            svg.append(
                f'<circle cx="{end:.3f}" cy="{y}" r="6.5" fill="{color}" stroke="white" stroke-width="1.6"/>'
            )
            value = seconds(delta)
            if value != "0.000" and delta > 0:
                value = "+" + value
            label(mid + 282, y + 6, value, 17, color, 600, "end")
    line(36, 555, 1164, 555, "#ccdadd")
    label(36, 598, "Deferred faster", 17, red, 700)
    label(220, 598, "Early faster", 17, green, 700)
    label(
        397,
        598,
        "Publication points show bracket midpoints. The table gives the full bounds.",
        16,
        soft,
    )
    label(
        36,
        638,
        "Shared host  /  Synthetic time tags  /  Timeout measures cost through failure. The last pair was interrupted.",
        17,
        ink,
        500,
    )
    svg.extend(["</g>", "</svg>", ""])
    return "\n".join(svg)


def render(data, digest):
    pairs, rows, marks = reconstruct(data)
    return {
        "docs/startup.md": markdown(pairs, rows, marks, digest),
        "paper/startup_table.tex": tex_rows(pairs),
        "output/readiness.svg": graph(pairs),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    r.need(
        r.c.digest(ARCHIVE.read_bytes())
        == "fa0b049156586d3a645c99eac7d38faf2f78249f46ae1c4a2757ecb6e361d1c6",
        "different clock records",
    )
    data = r.unpack(ARCHIVE)
    for name, text in render(data, r.c.digest(ARCHIVE.read_bytes())).items():
        path = ROOT / name
        if args.check:
            r.need(path.read_bytes() == text.encode(), "stale " + name)
        else:
            path.write_bytes(text.encode())


if __name__ == "__main__":
    main()
