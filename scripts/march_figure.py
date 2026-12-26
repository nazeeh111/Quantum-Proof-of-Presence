"""Small independent audit of all March receipt times, stages and the primary gate."""

import argparse
import gzip
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "results/march-arrival.json.gz"
OUT = ROOT / "output/march-delivery.svg"
PINS = {
    "results/march-arrival.json.gz": "a7e4c0a9c26dd75dd9ab564687a715d55a45a38d46516644f46bce4e746d960a",
    "results/march-arrival.json": "07b9d1f98fc4426eed3ef0b9f8009f321ff831ae42473495b0b01507aac09fde",
    "results/advance-archive.json": "5c46d54e0ea92d48e350265dfa19254d9ed646f4edc60168c8001e7a6c37806a",
}
ARMS = [
    "paper_endpoint",
    "paper_stop",
    "constant_ns_tuned",
    "range_adapt",
    "range_fixed",
]
MODES = ["cold", "ready", "disk"]
UNIT = 1_000_000_000


def verify(ok, reason):
    if not ok:
        raise ValueError(reason)


def limits(v):
    earliest, latest = sorted([v["utc_elapsed_ns"], v["receipt_ns"]])
    extra = 1_000_000 - (-latest // 10000)
    return max(0, earliest - extra), latest + extra


def check_stream(mode, v, pin):
    verify(all(pin[k] == x for k, x in v["identity"].items()), "changed response")
    verify(
        pin["consumed"] == v["identity"]["consumed"]
        and v["identity"]["status"] == "CROSSING",
        "unexpected verdict",
    )
    count = 0
    ts = v["release"]
    stages = Counter()
    for name in ("calibration", "test"):
        rows = v[name]
        n = 5_000_000 if name == "calibration" else pin["consumed"]
        verify(len(rows) == (n + 249_999) // 250_000, "frame count")
        if name == "calibration":
            stages["startup"] = rows[0][0]
        else:
            ts = v["registered"]
        for i, (ask, read, valid, done) in enumerate(rows, 1):
            verify(ts <= ask <= read <= valid <= done, "frame order")
            needed = min(n, 250_000 * i)
            elapsed = (
                0
                if mode == "disk" or (mode == "ready" and name == "calibration")
                else 4000 * (count + needed)
            )
            verify(read >= elapsed, "future recording read")
            stages[name + "_hold"] += read - ask
            stages[name + "_io"] += valid - read
            stages[name + "_decode"] += done - valid
            ts = done
        if mode == "cold":
            count += n
        if name == "calibration":
            verify(ts <= v["calibrated"] <= v["fitted"] <= v["registered"], "fit order")
    verify(ts <= v["published"] <= v["receipt_ns"] <= 1500 * UNIT, "delivery order")
    stages.update(
        fit=v["fitted"] - v["calibrated"],
        registration=v["registered"] - v["fitted"],
        receipt=v["receipt_ns"] - v["published"],
    )
    stages["other_stream_work"] = v["receipt_ns"] - sum(stages.values())
    verify(min(stages.values()) >= 0, "negative cost")
    return stages


def crosscheck():
    for path, h in PINS.items():
        verify(
            sha256((ROOT / path).read_bytes()).hexdigest() == h, "release hash " + path
        )
    data = json.loads(gzip.decompress(LOG.read_bytes()))
    report = json.loads((ROOT / "results/march-arrival.json").read_bytes())
    expected = json.loads((ROOT / "results/march2017.json").read_bytes())["decisions"]
    verify(
        data["registration"]["manifest"]
        == sha256((ROOT / "data/march-arrival.sha256").read_bytes()).hexdigest(),
        "experiment revision",
    )
    records = data["records"]
    verify(len(records) == 30, "calendar length")
    total = Counter()
    intervals = {}
    last = 0
    launch_counts = Counter()
    for j, r in enumerate(records):
        index, sub = divmod(j, 3)
        mode = MODES[(index + sub) % 3]
        seq = ARMS if index < 5 else ARMS[::-1]
        order = [seq[(index + i) % 5] for i in range(5)]
        verify(
            (r["index"], r["mode"], r["order"]) == (j, mode, order)
            and last <= r["enrolled"] <= r["settled"],
            "calendar",
        )
        last = r["settled"]
        verify(
            r["interrupted"] == (j == 12) and (not r["interrupted"] or mode == "ready"),
            "interruption",
        )
        for i, name in enumerate(order):
            launch_counts[mode, name, i] += 1
            if name not in r["arms"]:
                verify(j == 12 and name == "paper_endpoint", "missing worker")
                continue
            v = r["arms"][name]
            pieces = check_stream(mode, v, expected[name])
            if not r["interrupted"]:
                intervals[j, name] = limits(v)
                for k, x in pieces.items():
                    total[mode, name, k] += x
    verify(
        len(launch_counts) == 75 and set(launch_counts.values()) == {2},
        "unbalanced order",
    )
    for mode in MODES:
        indexes = [r["index"] for r in records if r["mode"] == mode]
        verify(report[mode]["ordinal"] == indexes, "calendar ordinals")
        for name in ARMS:
            arm = report[mode]["arms"][name]
            verify(
                {k: x for (p, m, k), x in total.items() if p == mode and m == name}
                == arm["total_parts_ns"],
                "stage drift",
            )
            bounds = [intervals[j, name] for j in indexes if (j, name) in intervals]
            times = {x for pair in bounds for x in pair}
            missing = 10 - len(bounds)
            if missing:
                times.add(0)
            rows = [
                [
                    x,
                    sum(b <= x for _, b in bounds),
                    missing + sum(a <= x for a, _ in bounds),
                    10,
                ]
                for x in sorted(times)
            ]
            rank = [
                max(a for a, b in bounds),
                None if missing else max(b for a, b in bounds),
            ]
            verify(
                arm["empirical_cdf"] == rows
                and rank == arm["target_ns"]
                and (arm["unknown"], arm["crossings"], arm["timeouts"])
                == (missing, len(bounds), 0),
                "rank, curve or missingness drift",
            )
        for c in report[mode]["comparisons"]:
            name = c["compared_to"]
            nominal = 4000 * (
                expected[name]["consumed"] + (5_000_000 if mode == "cold" else 0)
            )
            floor = 0 if mode == "disk" else nominal - 1_000_000 + (-nominal // 10000)
            leads = []
            for j in indexes:
                if j == 12:
                    leads.append(None)
                    continue
                x, y = intervals[j, "range_adapt"]
                l, h = intervals[j, name]
                leads.append([l - y, h - x, floor - y])
            verify(
                leads == c["lead_low_high_and_floor_margin_ns"]
                and floor == c["other_floor_low_ns"]
                and c["target_first"] == sum(bool(t) and t[0] > 0 for t in leads)
                and c["other_first"] == sum(bool(t) and t[1] < 0 for t in leads),
                "paired contrast",
            )
    cold = [intervals[j, "range_adapt"][1] for j in report["cold"]["ordinal"]]
    primary = sum(
        t + 5 * UNIT <= min(167_982_200_000, intervals[j, "paper_stop"][0])
        for t, j in zip(cold, report["cold"]["ordinal"], strict=True)
    )
    verify(
        primary == report["primary_successes"] == 10
        and report["all_ten_lower_mean_exceeds_half"] is True,
        "primary result",
    )
    return report


def render(r):
    ink, muted, grid, green, red = "#112f3b", "#415f6a", "#c9dada", "#00685e", "#a33d13"
    rows = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="526" viewBox="0 0 1160 526" role="img" aria-labelledby="title desc">',
        '<title id="title">Measured March replay on a shared host</title>',
        '<desc id="desc">Each of ten paced cold starts delivered the averaged result before the stopped reference could read its last packet. In ten separate unrestricted disk groups it arrived first eight times. The data are one two-party recording with an imposed replay clock.</desc>',
        '<rect width="1160" height="526" fill="#fafbf8"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]
    add = rows.append

    def label(x, y, t, size=16, c=ink, w=400, anchor="start"):
        add(
            f'<text x="{x:.2f}" y="{y:.2f}" fill="{c}" font-size="{size}" font-weight="{w}" text-anchor="{anchor}">{t}</text>'
        )

    def line(x, y, a, b, c=grid, width=1, dashed=False):
        extra = ' stroke-dasharray="5,4"' if dashed else ""
        add(
            f'<path d="M{x:.2f} {y:.2f}L{a:.2f} {b:.2f}" stroke="{c}" stroke-width="{width}"{extra}/>'
        )

    label(36, 36, "NIST BELL RECORDING    /    8 MARCH 2017", 14, green, 700)
    label(36, 80, "When did the checked result arrive?", 33, ink, 700)
    label(
        1124,
        76,
        "One recording   ·   Independent software checks",
        17,
        muted,
        400,
        "end",
    )
    line(36, 104, 1124, 104)
    line(622, 124, 622, 460)
    label(36, 141, "Cold start, paced at 250,000 slots per second", 21, ink, 700)
    label(
        36,
        170,
        "All 10 averaged results arrived before the reference release.",
        16,
        muted,
    )

    def x(t):
        return 75 + (t - 135) * 11

    def y(c):
        return 405 - 19 * c

    for c in (0, 2, 4, 6, 8, 10):
        line(x(135), y(c), x(181), y(c))
        label(58, y(c) + 5, c, 15, muted, 400, "end")
    for t in range(140, 181, 10):
        line(x(t), y(0), x(t), y(10))
        label(x(t), 430, t, 15, muted, 400, "middle")
    line(x(168), y(0), x(168), y(10), ink, 1.3, True)
    label(x(168), 202, "168 s", 15, ink, 700, "middle")
    for name, c in (("paper_stop", red), ("range_adapt", green)):
        a, b = x(135), y(0)
        for ns, k, _, _ in r["cold"]["arms"][name]["empirical_cdf"]:
            t = ns / UNIT
            if b != y(k):
                line(a, b, x(t), b, c, 3)
                line(x(t), b, x(t), y(k), c, 3)
                a, b = x(t), y(k)
        line(a, b, x(181), b, c, 3)
    label(38, 202, "Pairs", 14, muted)
    label(x(150), 250, "Averaged", 17, green, 700)
    label(x(166), 337, "Stopped reference", 16, red, 700, "end")
    label(325, 458, "Seconds from the common request", 16, muted, 400, "middle")

    label(656, 141, "Seconds saved in each pair", 21, ink, 700)
    label(656, 170, "Without pacing, the averaged rule was slower twice.", 16, muted)

    def u(t):
        return 729 + (t + 5) * 9.45

    for t in (-5, 0, 10, 20, 30):
        line(u(t), 201, u(t), 411, ink if t == 0 else grid)
        label(u(t), 432, str(t).replace("-", "−"), 15, muted, 400, "middle")
    for mode, dy, c in (("cold", -3.5, green), ("disk", 3.5, red)):
        item = next(
            v for v in r[mode]["comparisons"] if v["compared_to"] == "paper_stop"
        )
        for j, pair in enumerate(item["lead_low_high_and_floor_margin_ns"]):
            level = 210 + 21 * j
            if mode == "cold":
                label(703, level + 5, j + 1, 14, muted, 400, "end")
            line(u(0), level + dy, u(pair[0] / UNIT), level + dy, c, 5)
    label(702, 194, "Run", 14, muted, 400, "end")
    for start, title, c in ((764, "Paced cold", green), (942, "Disk only", red)):
        line(start, 454, start + 20, 454, c, 5)
        label(start + 28, 459, title, 16, c, 700)
    line(36, 476, 1124, 476)
    label(
        36,
        506,
        "Later clock limits for delivery counts. Lower clock limits for paired leads. Each schedule has its own ten starts.",
        16,
        muted,
    )
    rows.extend(["</g>", "</svg>"])
    return ("\n".join(rows) + "\n").encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    r = crosscheck()
    svg = render(r)
    if args.write:
        OUT.write_bytes(svg)
    else:
        verify(OUT.read_bytes() == svg, "different plot")
    print(
        "Matched 149 receipt timelines, 15 empirical curves, 12 paired contrasts and 10 primary gates."
    )


if __name__ == "__main__":
    main()
