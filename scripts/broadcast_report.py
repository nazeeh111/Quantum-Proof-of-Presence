"""Recover every acceptance step and the single registered host decision offline."""

import argparse
import gzip
import hashlib
import math
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import memory_records as rec
from scripts.memory_records import coded, need

DAYS = ROOT / "results/memory-days.json.gz"
HOST = ROOT / "results/memory-host.json.gz"
STATES = ROOT / "data/broadcast-states.json.gz"
ARCHIVES = (
    "e2f48bdd262223151e542371eae96194b6713d8fafdb13b48abf8df1e0064026",
    "926a92406a9c40c8d47451313e6a0518fa169a11a04f70ea034b0164b7b03555",
    "71312bba47a5b542c24ed95c6e0cd3c8e5ff339fc959cde8bea1dc5e33be5943",
)
PPM = 10**6
SEC = 10**9
PERIOD = 4000
LINK = 27000000
STAGES = ("ready", "wait", "decode", "pilot", "score", "check", "return")


def verify_archive(path, expected, cap):
    with gzip.open(path, "rb") as f:
        b = f.read(cap + 1)
    need(
        len(b) <= cap and hashlib.sha256(b).hexdigest() == expected,
        "different archive " + path.name,
    )


def inputs():
    for path, h, n in zip(
        (DAYS, HOST, STATES), ARCHIVES, (3_000_000, 110_000_000, 30000), strict=True
    ):
        verify_archive(path, h, n)
    cases = rec.histories(DAYS)
    rows, (misses, bounds) = rec.calendar(HOST, cases["finite"])
    states = rec.archive(STATES, 30000)
    need(
        len(states) == len(rows) and all(rec.stamp(x) for x in states), "initial states"
    )
    return cases, rows, misses, bounds, states


def rank(n):
    return (3909 * n + 3999) // 4000


def cp_lower(k, n):
    """Floor the probability at which the upper binomial tail reaches 1/40."""
    need(type(k) is int and type(n) is int and 0 <= k <= n and n > 0, "count")
    if not k:
        return 0
    a, b = 0, PPM
    scale = PPM**n
    while a + 1 < b:
        u = (a + b) // 2
        v = PPM - u
        if 2 * k > n:
            tail = sum(math.comb(n, j) * u**j * v ** (n - j) for j in range(k, n + 1))
        else:
            tail = scale - sum(math.comb(n, j) * u**j * v ** (n - j) for j in range(k))
        if tail * 40 <= scale:
            a = u
        else:
            b = u
    return a


def interval(k, n):
    return [cp_lower(k, n), PPM - cp_lower(n - k, n)]


def band(n):
    # 2 * 72 * exp(-7.967) < .05. Round half-width upward to one ppm.
    a = 7967 * PPM**2
    b = 2000 * n
    k = 1 + math.isqrt((a - 1) // b)
    need((k - 1) ** 2 * b < a <= k * k * b, "DKW rounding")
    return k


def exp_lower(x):
    return sum(x**i / math.factorial(i) for i in range(60))


def host_risk():
    # Predictable failure probabilities, arbitrary dependence between launches.
    q = F(320 * 91, 4000)
    risk = (3 + 2 * q + q * q / 2) / exp_lower(q)
    need(risk < F(31, 1000), "host test threshold")
    return math.ceil(risk * SEC)


def steps(times):
    """Include every assignment. None is failure, the final look is eligible."""
    counts = Counter(t for t in times if t is not None)
    curve = []
    total = 0
    target = rank(len(times))
    when = None
    for at, k in sorted(counts.items()):
        total += k
        if when is None and total >= target:
            when = at
        curve.append([at, total])
    return {"steps": curve, "hits": total, "misses": len(times) - total, "target": when}


def acquisition(case):
    n = len(case)
    arms = {}
    for j, name in enumerate(rec.METHODS):
        values = [row["slots"][j] or None for row in case]
        arms[name] = steps(values)
        arms[name]["restricted_mean_slots"] = str(
            F(sum(t or rec.LAST for t in values), n)
        )
        if j >= 7:
            arms[name]["switches"] = sum(row["changes"][j - 7] for row in case)
    return {
        "assigned": n,
        "rank": rank(n),
        "simultaneous_dkw_ppm": band(n),
        "selection": dict(Counter(x["selected"] for x in case)),
        "fallback": sum(x["fallback"] for x in case),
        "arms": arms,
        "disagreements": sum(x["source"]["disagreement"] for x in case),
        "late": [sum(x["source"]["late"][i] for x in case) for i in (0, 1)],
        "absent": [sum(x["source"]["absent"][i] for x in case) for i in (0, 1)],
    }


def primary(case, j=0):
    def hit(x):
        s = x["slots"]
        return 0 < s[j] <= 637500 and 12_000_000 < s[2] <= rec.LAST

    return sum(map(hit, case))


def breakdown(row):
    s = row["service"]
    # The interval between the first return and the second request contains
    # pilot fitting, packet checks, bookkeeping and tracing.
    pilot = s["packets"][1][0] - s["packets"][0][2]
    score = s["emitted"] - s["ready"] - s["wait"] - s["decode"] - pilot
    sums = (
        s["ready"],
        s["wait"],
        s["decode"],
        pilot,
        score,
        s["checked"] - s["emitted"],
        row["elapsed_ns"] - s["checked"],
    )
    need(min(sums) >= 0 and sum(sums) == row["elapsed_ns"], "clock decomposition")
    return dict(zip(STAGES, sums, strict=True))


def timing(days, rows, misses, bounds):
    n = len(rows)
    totals = dict.fromkeys(STAGES, 0)
    paired = []
    sent = 0
    for day, r, bracket in zip(days, rows, bounds, strict=True):
        release = day["slots"][2] * PERIOD
        earliest = rec.span(release, release)[0] if release else None
        item = {
            "id": day["id"],
            "cold": None,
            "lo": None,
            "hi": None,
            "oracle": release or None,
            "oracle_lo": earliest,
            "gap_lower": None,
            "share20": None,
            "warm": None,
            "qualifies": day["id"] not in misses,
        }
        if "reason" in r:
            item["failure"] = r["reason"]
        else:
            sent += 1
            parts = breakdown(r)
            item["stages"] = parts
            for k, v in parts.items():
                totals[k] += v
            if bracket[0] is not None:
                a, b = bracket
                release_floor = r["service"]["consumed"] * PERIOD + LINK
                elapsed = r["elapsed_ns"]
                item.update(
                    cold=elapsed,
                    lo=a,
                    hi=b,
                    gap_lower=None if earliest is None else earliest - b,
                    share20=max(release_floor, elapsed - 19 * parts["ready"] // 20),
                    warm=max(release_floor, elapsed - parts["ready"]),
                )
            else:
                item["failure"] = "statistical timeout"
        paired.append(item)
    curves = {
        k: steps([x[k] for x in paired])
        for k in (
            "cold",
            "lo",
            "hi",
            "oracle",
            "oracle_lo",
            "share20",
            "warm",
            "gap_lower",
        )
    }
    return {
        "assigned": n,
        "rank": rank(n),
        "returned": sent,
        "joint_misses": misses,
        "qualified": len(misses) <= 2,
        "risk_upper_ppb": host_risk(),
        "sum_stage_ns": totals,
        "curves_ns": curves,
        "pairs_ns": paired,
    }


def summary(data):
    cases, rows, misses, bounds, _ = data
    need(exp_lower(F(7967, 1000)) > 2880, "simultaneous band")
    f = cases["finite"]
    hits = primary(f)
    return {
        "schema": "ordered-service/1",
        "scope": "simulated inputs, real local cold times, ideal symmetric acquisition, projected startup sensitivities",
        "uncompressed_sha256": list(ARCHIVES),
        "primary_hits": hits,
        "binomial_interval_ppm": interval(hits, len(f)),
        "cover_hits": primary(f, 6),
        "cases": {key: acquisition(cases[key]) for key in rec.CASES},
        "host": timing(f, rows, misses, bounds),
    }


def display(t, scale):
    return "unreached" if t is None else f"{t / scale:.6f}".rstrip("0").rstrip(".")


def by(cut, curve):
    return max((k for v, k in curve["steps"] if v <= cut), default=0)


def show(result, name, at):
    case = result["cases"][name]
    host = result["host"]
    n = case["assigned"]
    lo, hi = result["binomial_interval_ppm"]
    print("Simulation only. 576 histories, 60 million slots each, 12 protocols.")
    print(
        f"Primary paired deliveries on the slot clock   {result['primary_hits']}/320   exact 95% interval [{lo / PPM:.6f}, {hi / PPM:.6f}]."
    )
    print(
        f"\n{name}   {n} assigned   target rank {case['rank']}   simultaneous band +/-{case['simultaneous_dkw_ppm'] / PPM:.6f}"
    )
    print(
        f"{'acquisition':20} {'by ' + str(float(at)) + ' s':>13} {'by 240 s':>10} {'timeouts':>10} {'target s':>12} {'mean* s':>11}"
    )
    for key, r in case["arms"].items():
        t = display(r["target"], 250000)
        mean = float(F(r["restricted_mean_slots"]) / 250000)
        print(
            f"{key:20} {by(at * 250000, r):13} {r['hits']:10} {r['misses']:10} {t:>12} {mean:11.4f}"
        )
    print("* Restricted mean through 240 s with all timeouts. Curves are descriptive.")
    print(
        "\nCold service on synthetic finite inputs, one measured arm, widened clocks."
    )
    print(
        f"Joint criterion   {320 - len(host['joint_misses'])}/320   {'PASS' if host['qualified'] else 'FAIL'}   test size <= {host['risk_upper_ppb'] / SEC:.9f}"
    )
    for key, label in (
        ("hi", "Measured adaptive upper"),
        ("oracle_lo", "Ideal symmetric lower"),
        ("share20", "Startup shared over 20"),
        ("warm", "Startup removed"),
    ):
        r = host["curves_ns"][key]
        print(
            f"{label:29} {by(at * SEC, r):>3} by {float(at)} s    target rank at {display(r['target'], SEC)} s"
        )
    print("Last two rows are optimistic projections. No optical timing claim.")


def report_main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--case",
        choices=rec.CASES,
        default="finite",
        help="simulation scenario for the table",
    )
    parser.add_argument(
        "--at", type=F, default=F(64), help="time in seconds for the cumulative counts"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="all curves, paired brackets, stage sums and exact endpoints",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--all-prefixes",
        action="store_true",
        help="regenerate and independently check all 320 primary prefixes in memory",
    )
    mode.add_argument(
        "--replay",
        type=int,
        metavar="ID",
        help="reconstruct one finite prefix from the archived generator state, 10000 to 10319",
    )
    parser.add_argument(
        "--export",
        type=Path,
        help="with --replay, save the prefix and certificate in a new directory",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="also regenerate 34.56 billion slots, needs NumPy 2.3.5, a C compiler and hours",
    )
    opt = parser.parse_args()
    need(0 <= opt.at <= 240, "time outside [0,240]")
    need(not opt.export or opt.replay is not None, "export needs --replay ID")
    need(
        not opt.json or (opt.replay is None and not opt.full and not opt.all_prefixes),
        "JSON mode is for results",
    )
    need(
        not opt.all_prefixes or opt.case == "finite",
        "the prefix register is for the finite case",
    )
    if opt.replay is not None:
        need(
            opt.case == "finite" and rec.FIRST <= opt.replay < rec.FIRST + 320,
            "replay requires a finite ID",
        )
    data = inputs()
    report = summary(data)
    if opt.json:
        sys.stdout.buffer.write(coded(report))
        return
    from scripts import memory_independent

    proved = memory_independent.check_release(memory_independent.RECEIPT.read_bytes())
    print(
        "Checked analytical joint lower bound",
        str(proved) + "/1000000000 under the registered law.",
    )
    show(report, opt.case, opt.at)
    from scripts import broadcast_replay

    if opt.replay is not None:
        k = opt.replay - rec.FIRST
        answer = broadcast_replay.replay(data[0]["finite"][k], data[-1][k], opt.export)
        print(
            f"CHECKED synthetic ID {opt.replay}   {answer['status']}   {answer['consumed']} slots"
        )
        print("Plan SHA-256", answer["pin"])
        print("Evidence and assumptions remain conditional.")
    if opt.all_prefixes:
        days = data[0]["finite"]
        for i, (row, state) in enumerate(zip(days, data[-1], strict=True), 1):
            result = broadcast_replay.replay(row, state)
            need(
                result["consumed"] == (row["slots"][0] or rec.LAST), "terminal mismatch"
            )
            if i % 20 == 0 or i == len(days):
                print(
                    "Replayed and independently checked",
                    i,
                    "of",
                    len(days),
                    "primary prefixes.",
                    flush=True,
                )
    if opt.full:
        import subprocess

        broadcast_replay.check_states(data[-1])
        subprocess.run(
            [
                sys.executable,
                "-IB",
                str(ROOT / "scripts/memory_study.py"),
                "--verify",
                str(DAYS),
                "--workers",
                "2",
            ],
            check=True,
        )


if __name__ == "__main__":
    try:
        report_main()
    except (
        ValueError,
        ArithmeticError,
        TypeError,
        OSError,
        KeyError,
        IndexError,
        ImportError,
    ) as e:
        sys.exit("REJECTED " + str(e))
