"""Independent reconstruction of the three March delivery calendars.

Read closed releases only. This file deliberately uses no verifier,
experiment driver, statistical helper, or other project module.
"""

import argparse
import csv
import gzip
import hashlib
import json
from bisect import bisect_right
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import permutations
from math import ceil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
REF = "paper_stop"
ADAPT = "range_adapt"
LOCK = "range_fixed"
PART = "completed"
NS = 10**9
PPM = 10**6
TARGET = Fraction(3909, 4000)
INVERSE = 20 * 4 * (3 * 2 * 301 + 2 * 601 + 3 * 301)
RATIOS = ((1, 16), (1, 3), (3, 1), (16, 1))
FAMILIES = {
    "paired-delivery": (PART, REF),
    "native-rate": (ADAPT, REF),
    "triples": (REF, ADAPT, LOCK),
}
MANIFEST = {
    "paired-delivery": "0cf63324cc21604dfea8ba8219b09ee0c95f577b69cf8a2b0c5154766dbb1fff",
    "native-rate": "c466d4a83e20b86144620f666aa5468989a0b44abb9f2af0767cf68951a0fe77",
    "triples": "99184677d7a62da3a7e8213a3b2897e3394c7bdb35c13d2beffa20adee27d4d0",
}
INDEX = "d752cd0150924b5314d1a87be191d6fc2e3509743cadcbb006723f17bf9f56ce"
NATIVE = "native-rate"
PAIR = "paired-delivery"
TRIPLE = "triples"
FIELDS = {
    "plan_sha256",
    "trace_sha256",
    "certificate_sha256",
    "consumed",
    "packets",
    "status",
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode(
        "ascii"
    )


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inputs(path, expected):
    raw = (ROOT / path).read_bytes()
    need(sha(raw) == expected, "changed input " + path)
    return json.loads(raw)


def decisions(name):
    if name == NATIVE:
        v = inputs(
            "data/native-plans.json",
            "8d76fbb5ffbb2f443ab9a9e43db6023888db4c9d3ee9388a8eb9531fdd061c97",
        )
        return {k: v[k]["identity"] for k in FAMILIES[name]}
    tape = inputs(
        "results/march2017.json",
        "21b976ef751705fc35ac5f859167df6eb7849fbb5930ae28224f498b63afa295",
    )
    base = {
        k: {field: tape["decisions"][k][field] for field in FIELDS}
        for k in FAMILIES[name]
        if k != PART
    }
    if name == PAIR:
        v = inputs(
            "results/advance-archive.json",
            "5c46d54e0ea92d48e350265dfa19254d9ed646f4edc60168c8001e7a6c37806a",
        )
        z = v["tapes"]["march"]["decisions"][REF]
        x = z["observed"]
        base[PART] = {
            "status": "CROSSING",
            "consumed": x["slots"],
            "packets": 118,
            "plan_sha256": z["plan_sha256"],
            "trace_sha256": x["trace_sha256"],
            "certificate_sha256": x["certificate_sha256"],
        }
    return base


def order(name, i):
    labels = FAMILIES[name]
    choices = list(permutations(labels))
    return list(choices[i % len(choices)])


def chain(*xs):
    need(
        all(type(x) is int and 0 <= x < 2**63 for x in xs) and list(xs) == sorted(xs),
        "clock order",
    )


def bracket(a, b):
    chain(0, a)
    chain(1, b)
    hi = max(a, b)
    pad = PPM + ceil(Fraction(hi, 10_000))
    return max(0, min(a, b) - pad), hi + pad


def stages(v, identity, arm, native):
    want = {
        "release",
        "arrival",
        "spawn",
        "test",
        "calibration",
        "fitted",
        "calibrated",
        "registered",
        "published",
        "identity",
        "receipt_ns",
        "utc_elapsed_ns",
    }
    if arm != PART:
        want.add("build")
    need(
        set(v) == want and encode(v["identity"]) == encode(identity), "changed decision"
    )
    n = identity["consumed"]
    need(
        n == {REF: 37000000, PART: 29499402, ADAPT: 29750000, LOCK: 29750000}[arm]
        and identity["status"] == "CROSSING",
        "unexpected crossing",
    )
    chain(v["spawn"], v["arrival"], v["release"])
    totals = Counter()
    totals["startup"] = v["calibration"][0][0]
    totals["fit"] = v["fitted"] - v["calibrated"]
    totals["registration"] = v["registered"] - v["fitted"]
    totals["receipt"] = v["receipt_ns"] - v["published"]
    gates = (2_500_000_000, 27_000_000) if native else (NS, 0)
    for phase, count, off, before, after in (
        ("calibration", 20, 0, v["release"], v["calibrated"]),
        ("test", (n + 249999) // 250000, 20, v["registered"], v["published"]),
    ):
        frames = v[phase]
        need(len(frames) == count, "packet count")
        for j, frame in enumerate(frames, 1):
            request, read, end, decoded = frame
            chain(before, request, read, end, decoded, after)
            need(read >= gates[0] * (off + j) + gates[1], "premature packet")
            if j > 1 or off:
                totals["other_stream_work"] += request - before
            totals[phase + "_hold"] += read - request
            totals[phase + "_io"] += end - read
            totals[phase + "_decode"] += decoded - end
            before = decoded
        totals["other_stream_work"] += after - before
    chain(
        v["calibrated"],
        v["fitted"],
        v["registered"],
        v["published"],
        v["receipt_ns"],
        1500 * NS,
    )
    need(sum(totals.values()) == v["receipt_ns"], "stage accounting")
    a, b = v.get("build", [v["release"]] * 2)
    chain(v["release"], a, b, v["registered"])
    overlap = max(0, min(b, v["calibrated"]) - max(a, totals["startup"]))
    return totals, b - a, overlap


@cache
def limit(n, k, a, b):
    """Outward endpoint in millionths, using integer powers exclusively."""
    need(
        type(n) is int
        and type(k) is int
        and 0 <= k <= n
        and n > 0
        and (a, b) in RATIOS,
        "count or odds",
    )
    rhs = a**k * b ** (n - k) * PPM**n

    def safe(z):
        return INVERSE * (PPM * b + (a - b) * z) ** n >= rhs

    left, right = 0, PPM
    # On the high-odds side take the floor of the root, on the other its ceiling.
    if a > b and safe(0):
        return 0
    if a < b and safe(PPM):
        return PPM
    while right - left > 1:
        t = (left + right) // 2
        if safe(t) == (a > b):
            right = t
        else:
            left = t
    return left if a > b else right


def band(n, low, high):
    need(0 <= low <= high <= n, "reversed counts")
    l = max(limit(n, low, a, b) for a, b in RATIOS if a > b)
    h = min(limit(n, high, a, b) for a, b in RATIOS if a < b)
    need(0 <= l <= h <= PPM, "probability interval")
    return l, h


def panel(periods, seconds):
    n = len(periods)
    rank = ceil(TARGET * n)
    lo = sorted(a for a, _ in periods if a is not None)
    hi = sorted(a for _, a in periods if a is not None)

    def at(t):
        return [bisect_right(hi, t), bisect_right(lo, t)]

    def row(t):
        low, high = at(t * NS)
        return [t, low, high, *band(n, low, high)]

    return {
        "target_ns": [s[rank - 1] if len(s) >= rank else None for s in (lo, hi)],
        "empirical_cdf": [[t, *at(t), n] for t in sorted(set(lo + hi))],
        "seconds": [row(t) for t in range(seconds + 1)],
    }


def poisson_ppt(n, k):
    """Upper bound via successive positive terms to order 90."""
    q = n * (1 - TARGET)
    t = Fraction(1)
    den = t
    num = k + 1
    for i in range(1, 91):
        t *= q / i
        den += t
        num += max(0, k + 1 - i) * t
    return ceil(10**12 * num / den)


def outcome(name, misses, n):
    if name == TRIPLE:
        need(n == 396, "triple extent")
        return len(misses) <= 3, [poisson_ppt(n, 3)], [[n, len(misses)]]
    if name == NATIVE:
        need(n == 140, "native extent")
        return not misses, [ceil(10**12 * TARGET**n)], [[n, len(misses)]]
    looks = (180, 280, 348)
    risk = [poisson_ppt(x, k) for k, x in enumerate(looks)]
    checked = []
    for k, x in enumerate(looks):
        need(n >= x, "unresolved pair calendar")
        failures = sum(i < x for i in misses)
        checked.append([x, failures])
        if failures <= k or failures >= 3:
            need(n == x, "continued after stop")
            return failures <= k, risk, checked
    raise ValueError("no registered decision")


def inspect(name, archive, summary):
    native = name == NATIVE
    key = "rows" if native else "records"
    need(set(archive) == {key, "registration"}, "archive fields")
    reg = archive["registration"]
    flag = "mode" if native else "control"
    extra = {NATIVE: "preparation", TRIPLE: "preparation_ns"}.get(name)
    need(
        set(reg)
        == ({"manifest", "index", "host", flag} | ({extra} if extra else set()))
        and reg[flag] is (False if name == TRIPLE else None),
        "registration",
    )
    need(
        reg["index"] == INDEX
        and reg["manifest"] == MANIFEST[name]
        and sha((ROOT / "data" / (name + ".sha256")).read_bytes()) == MANIFEST[name],
        "frozen inputs",
    )
    need(
        type(reg["host"]) is list
        and len(reg["host"]) == 4
        and all(type(s) is str and s for s in reg["host"]),
        "host",
    )
    if extra:
        need(
            len(reg[extra]) == 2
            and all(type(x) is int and 0 < x < 2**63 for x in reg[extra]),
            "invalid preparation",
        )
    rows = archive[key]
    n = len(rows)
    arms = FAMILIES[name]
    truth = decisions(name)
    wall = 1
    times = {a: [] for a in arms}
    stages_all = {a: Counter() for a in arms}
    amount = Counter()
    overlap = Counter()
    possible = []
    misses = []
    order_hits = Counter()
    floor, deadline = (419950000000, 390) if native else (167980000000, 160)
    seconds = 600 if native else 300
    for i, g in enumerate(rows):
        sequence = order(name, i)
        need(
            set(g)
            == {"order", "mode", "index", "enrolled", "settled", "interrupted", "arms"}
            and type(g["index"]) is int
            and g["index"] == i
            and g["order"] == sequence
            and g["mode"] == "cold"
            and type(g["interrupted"]) is bool,
            "wrong group or order",
        )
        lost = g["interrupted"]
        receipts = g["arms"]
        need(
            isinstance(receipts, dict)
            and set(receipts) <= set(arms)
            and (lost or len(receipts) == len(arms)),
            "missing receipt",
        )
        chain(wall, g["enrolled"], g["settled"])
        wall = g["settled"]
        chain(
            *(
                receipts[a][f]
                for f in ("spawn", "arrival", "release")
                for a in sequence
                if a in receipts
            )
        )
        for a in arms:
            cell = (0, None)
            if a in receipts:
                v = receipts[a]
                parts, compiler, inter = stages(v, truth[a], a, native)
                cell = bracket(v["receipt_ns"], v["utc_elapsed_ns"])
                need(v["utc_elapsed_ns"] <= wall - g["enrolled"], "late UTC receipt")
                if not lost:
                    stages_all[a].update(parts)
                    amount[a] += compiler
                    overlap[a] += inter
            times[a].append((0, None) if lost else cell)
        if lost:
            possible.append(i)
        if (
            lost
            or times[REF][i][0] < floor
            or times[REF][i][1] > seconds * NS
            or any(times[a][i][1] > deadline * NS for a in arms if a != REF)
        ):
            misses.append(i)
        else:
            order_hits[tuple(sequence)] += 1
    passed, risks, looks = outcome(name, misses, n)
    need(
        summary.get("n" if native else "enrolled") == n
        and summary["qualified"] is passed,
        "enrollment or test",
    )
    rank = ceil(n * TARGET)
    if name != PAIR:
        need(summary["rank"] == rank, "wrong rank")
    need(
        summary["interrupted" if native else "unknown"] == possible,
        "unreported interruption",
    )
    if native:
        need(
            summary["successful_pairs"] == n - len(misses)
            and risks == [summary["standalone_error_ppt"]],
            "native count or risk",
        )
    else:
        need(misses == summary["misses"], "misses")
        if name == PAIR:
            need(
                looks == summary["looks_and_misses"]
                and risks == summary["risk_upper_per_trillion"],
                "paired decision",
            )
            need(
                summary["successes_by_first_launch"]
                == {a: order_hits[tuple(order(name, i))] for i, a in enumerate(arms)},
                "order effect",
            )
        else:
            need(
                [order_hits[t] for t in permutations(arms)] == summary["hits_by_order"]
                and risks == [summary["error_upper_ppt"]],
                "order effect",
            )
    result = {
        "enrolled": n,
        "unknown": possible,
        "misses": misses,
        "qualified": passed,
        "looks_and_misses": looks,
        "risk_upper_ppt": sum(risks),
        "rank": rank,
        "preparation_ns": reg.get(extra),
        "methods": {},
        "comparisons": {},
    }
    for a in arms:
        pane = summary["panels" if native else "arms"][a]
        points = panel(times[a], seconds)
        cols = {
            "crossings": n - len(possible),
            "unknown": len(possible),
            "timeouts": 0,
            "target_ns": points["target_ns"],
            "total_parts_ns": dict(stages_all[a]),
            "compiler_ns": amount[a],
            (
                "compile_overlaps_calibration_ns"
                if name == PAIR
                else "compiler_intersects_calibration_ns"
            ): overlap[a],
            "empirical_cdf": points["empirical_cdf"],
        }
        if native:
            cols["steps"] = points["empirical_cdf"]
        need(encode(cols) == encode(pane), "different panel " + a)
        result["methods"][a] = {
            "rank_ns": points["target_ns"],
            "seconds": points["seconds"],
            "monotone_sum_ns": sum(stages_all[a].values()),
            "compiler_ns": amount[a],
            "compiler_overlapping_ns": overlap[a],
        }
    # A separate lower bound for any causal implementation of this
    # reference. At the native rate even waive the imposed 27 ms link.
    ideal = bracket(*([420 * NS if native else 168 * NS] * 2))[0]
    edges = [(a, REF) for a in arms if a != REF]
    if name == TRIPLE:
        edges.append((ADAPT, LOCK))
    for a, b in edges:
        low, high = [], []
        source = []
        for i, (x, y) in enumerate(zip(times[a], times[b], strict=True)):
            if i in possible:
                source.append(None)
                continue
            low.append(y[0] - x[1])
            high.append(y[1] - x[0])
            source.append([low[-1], high[-1], ideal - x[1]])
        gain, r = result["methods"][a]["rank_ns"], result["methods"][b]["rank_ns"]
        lead = [
            (r[0] - gain[1] if gain[1] is not None else None),
            (r[1] - gain[0] if r[1] is not None else None),
        ]
        result["comparisons"][a + " vs " + b] = {
            "certain_leads": sum(v > 0 for v in low),
            "certain_losses": sum(v < 0 for v in high),
            "overlap": sum(x <= 0 <= y for x, y in zip(low, high, strict=True)),
            "unknown": len(possible),
            "empirical_rank_gain_ns": lead,
            "paired_gain_lower_ns": min(low, default=None),
            "paired_gain_upper_ns": max(high, default=None),
        }
        if b == REF:
            result["comparisons"][a + " vs " + b].update(
                ideal_reference_floor_ns=ideal,
                certain_before_reference_release=sum(
                    v is not None and v[2] > 0 for v in source
                ),
                empirical_rank_lead_over_floor_ns=ideal - gain[1]
                if gain[1] is not None
                else None,
            )
        if name != TRIPLE:
            need(
                encode(source)
                == encode(
                    summary[
                        "margins_ns" if native else "lead_low_high_and_floor_margin_ns"
                    ]
                ),
                "margins",
            )
            if name == PAIR:
                need(
                    summary["pairs_with_faster_candidate"] == sum(x > 0 for x in low)
                    and summary["worst_observed_lead_ns"] == min(low)
                    and summary["worst_observed_floor_ns"]
                    == min(v[-1] for v in source if v),
                    "paired leads",
                )
    return result


def check_incident(book, name, commitment):
    """Pin the whole interrupted row, including uncredited partial receipts."""
    rows = book["rows" if name == NATIVE else "records"]
    i = commitment["index"]
    need(type(i) is int and 0 <= i < len(rows), "absent interrupted assignment")
    record = rows[i]
    need(
        record.get("interrupted") is True
        and record.get("index") == i
        and sorted(record["arms"]) == commitment["retained"]
        and sha(encode(record)) == commitment["row_sha256"],
        "interrupted assignment changed",
    )


def audit(name, folder=OUT):
    with gzip.open(folder / (name + ".json.gz"), "rb") as f:
        raw = f.read(40_000_001)
    need(len(raw) <= 40_000_000, "large archive")
    book = json.loads(raw)
    need(encode(book) == raw, "ambiguous encoding")
    published = (folder / (name + ".json")).read_bytes()
    values = json.loads(published)
    need(encode(values) == published, "ambiguous summary")
    if name in (NATIVE, TRIPLE):
        locks = inputs(
            "data/march-interrupted.json",
            "f46e7f352b36ec5e4505ef9960fff29ad93fbba6ec75be41883f15e05e3c6dba",
        )
        check_incident(book, name, locks[name])
    answer = inspect(name, book, values)
    answer.update(archive_content_sha256=sha(raw), summary_sha256=sha(published))
    return answer


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    choice = cli.add_mutually_exclusive_group()
    choice.add_argument(
        "--study",
        choices=FAMILIES,
        default=PAIR,
        help="audit a single closed calendar (default paired-delivery)",
    )
    choice.add_argument(
        "--all",
        action="store_true",
        help="require all three calendars and check the combined allocation",
    )
    cli.add_argument("--csv", type=Path, help="new one-second curve file")
    opt = cli.parse_args()
    names = list(FAMILIES) if opt.all else [opt.study]
    all_data = {name: audit(name) for name in names}
    if opt.csv:
        with opt.csv.open("x", newline="", encoding="ascii") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "calendar",
                    "arm",
                    "n",
                    "second",
                    "certain",
                    "possible",
                    "lower_ppm",
                    "upper_ppm",
                ]
            )
            for name, report in all_data.items():
                for arm, v in report["methods"].items():
                    w.writerows(
                        (name, arm, report["enrolled"], *z) for z in v["seconds"]
                    )
    for name, report in all_data.items():
        print(
            name,
            "checked",
            report["enrolled"],
            "joint misses",
            len(report["misses"]),
            "qualified",
            report["qualified"],
        )
        for k, v in report["comparisons"].items():
            print(k, v)
    if opt.all:
        risk = sum(v["risk_upper_ppt"] for v in all_data.values())
        need(risk == 117783870328, "joint error allocation")
        print("Three primary tests, sum of error bounds in trillionths", risk)
    print("Secondary host analysis only. No optical evidence.")


if __name__ == "__main__":
    main()
