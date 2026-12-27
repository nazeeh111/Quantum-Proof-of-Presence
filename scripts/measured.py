"""Replay the registered timing decisions. No service is launched or enrolled.

Integer nanoseconds throughout. None is positive infinity for a missing time
and an unidentified bound for a contrast. Timeout costs remain in service
summaries. Timeout acceptance is always at infinity.
"""

import argparse
import collections
import csv
import gzip
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require, wire
from scripts import (
    beacon_clock,
    cold_audit,
    cold_stats,
    family,
    fixed_audit,
    fixed_stats,
    grouped,
    ingest_clock,
    ingest_stats,
    lost_pipe,
    paired_audit,
    paired_stats,
    recorded_replay,
    serial_clock,
    serial_stats,
    service_stats,
    service_study,
)
from scripts import (
    grouped_stats as queue_stats,
)

TARGET = paired_stats.Q
ARM = paired_stats.CANDIDATE
MIDDLE = Fraction(1, 2)
FIXED = "fixed-requests.json.gz"
PACKED = "packed-study.json.gz"
COLD = cold_audit.STORE.name
REQUESTS = "paired-requests.json.gz"
BEACON = "beacon-clock.json.gz"
EVIDENCE = (
    BEACON,
    PACKED,
    REQUESTS,
    FIXED,
    COLD,
    ingest_clock.ARCHIVE.name,
    ingest_clock.SUMMARY.name,
    serial_clock.ARCHIVE.name,
    serial_clock.RESULT.name,
    "clock-plans.json.gz",
)
PINS = ROOT / "data/measurements.sha256"
SUMMARY = ROOT / "results/measured.json"
CLOCK = paired_stats.NS


def pins(path=PINS, base=ROOT):
    """Refuse byte changes even if a summary or timestamp still looks plausible."""
    frozen = {}
    allowed = {"results/" + name for name in EVIDENCE}
    for line in path.read_text(encoding="ascii").splitlines():
        sha, name = line.split("  ")
        require(name in allowed and name not in frozen, "unexpected evidence")
        expected = hashlib.sha256((base / name).read_bytes()).hexdigest()
        require(expected == sha, "different archive " + name)
        frozen[name] = expected
    require(set(frozen) == allowed, "incomplete measurements")
    return frozen


def rank(n, q=TARGET):
    require(n > 0 and 0 < q <= 1, "positive quantile")
    return (n * q.numerator + q.denominator - 1) // q.denominator


def value(xs, q=TARGET):
    """Generalized inverse of an empirical CDF. Missing times are infinite."""
    k = rank(len(xs), q)
    t = sorted(x for x in xs if x is not None)
    return t[k - 1] if len(t) >= k else None


def envelope(times, q=TARGET):
    return [value([w[j] for w in times], q) for j in (0, 1)]


def difference(a, b):
    if a is None or b is None:
        return None
    return a - b


def subtract(original, modified):
    return [difference(original[j], modified[1 - j]) for j in (0, 1)]


def curve(times):
    """Right-continuous inclusive CDF counts [t, certain, possible]."""
    jumps = collections.defaultdict(lambda: [0, 0])
    jumps[0]
    for lo, hi in times:
        require(hi is None or lo is not None and lo <= hi, "inconsistent interval")
        for j, t in enumerate((hi, lo)):
            if t is not None:
                paired_audit.natural(t)
                jumps[t][j] += 1
    c, p = 0, 0
    out = []
    for t, (a, b) in sorted(jumps.items()):
        c += a
        p += b
        require(0 <= c <= p <= len(times), "CDF totals")
        out.append([t, c, p])
    # Independently invert the two step functions and compare to sorting.
    k = rank(len(times))
    inverted = [next((r[0] for r in out if r[j] >= k), None) for j in (2, 1)]
    require(inverted == envelope(times), "CDF inversion")
    return out


def successive(names, ends):
    """Partition elapsed wall time into consecutive, disjoint intervals."""
    paired_audit.ordered(0, *ends)
    parts = dict(
        zip(
            names.split(),
            (t - s for s, t in zip([0, *ends[:-1]], ends, strict=True)),
            strict=True,
        )
    )
    require(sum(parts.values()) == ends[-1], "partition failed")
    return parts


def paced(row, mode, releases):
    """Disjoint stages on the final release path, not a sum of CPU durations."""
    origin = row["origin_ns"]
    due = beacon_clock.due(mode, origin, row["frames"], releases)
    asked, sent, _ = row["service_ns"][-1]
    read = row["pull_ns"][-1][1]
    require(asked >= origin and sent >= due, "last packet chronology")
    return successive(
        "imports_and_launch prior_read fit register origin_ack remaining_release late_request send_lag transfer finish_to_publication return",
        [
            *row["startup_ns"],
            origin,
            max(origin, due),
            max(due, asked),
            sent,
            read,
            row["published_ns"],
            row["receipt_ns"],
        ],
    )


def stored(row):
    return successive(
        "launch input fit_plan issue_and_check return_and_exit",
        [*row["milestones_ns"], row["receipt_ns"]],
    )


def descriptive(values):
    if not values:
        return None
    return {
        "sum": sum(values),
        "minimum": min(values),
        "median": value(values, MIDDLE),
        "target": value(values),
        "maximum": max(values),
    }


def cost_summary(rows, timing, cpu):
    """Service costs over complete pairs including negative controls."""
    if not rows:
        return {}
    parts = [timing(row) for row in rows]
    sums = {k: sum(p[k] for p in parts) for k in parts[0]}
    elapsed = [r["receipt_ns"] for r in rows]
    require(sum(sums.values()) == sum(elapsed), "elapsed cost mismatch")
    return {
        "stage_totals_ns": sums,
        "elapsed_ns": descriptive(elapsed),
        "cpu_ns": descriptive([cpu(r) for r in rows]),
        "frames": descriptive([r["frames"] for r in rows]),
        "max_clock_difference_ns": max(
            abs(r["receipt_ns"] - r["utc_elapsed_ns"]) for r in rows
        ),
    }


def summarize(rows, names, contrasts, channels, interval, costs, stages):
    """All assigned pairs contribute to acceptance. Only complete pairs to costs."""
    n = len(rows)
    complete = [p[channels] for p in rows if not p.get("interrupted")]
    response, plots = {}, {}
    for name in names:
        windows = [interval(p, name) for p in rows]
        plots[name] = curve(windows)
        completed = [r[name] for r in complete]
        statuses = collections.Counter(x["status"] for x in completed)
        require(statuses["CROSSING"] + statuses["TIMEOUT"] == len(complete), "status")
        response[name] = {
            "crossings": statuses["CROSSING"],
            "timeouts": statuses["TIMEOUT"],
            "unresolved": n - len(complete),
            "median_acceptance_ns": envelope(windows, MIDDLE),
            "target_acceptance_ns": envelope(windows),
            "complete_pair_costs": costs(completed),
        }
        if channels == "arms":
            response[name]["calibration_fallbacks"] = sum(
                x["fallback"] for x in completed
            )
    differences = {}
    for left, right in contrasts:
        a, b = response[left], response[right]
        savings = [
            subtract(paired_stats.bracket(p[left]), paired_stats.bracket(p[right]))
            for p in complete
        ]
        differences[left + " minus " + right] = {
            "target_acceptance_ns": subtract(
                a["target_acceptance_ns"], b["target_acceptance_ns"]
            ),
            "median_pair_service_saving_ns": envelope(savings, MIDDLE)
            if savings
            else None,
            "strictly_faster_complete_pairs": sum(d[0] > 0 for d in savings),
            "strictly_slower_complete_pairs": sum(d[1] < 0 for d in savings),
            "same_stop_and_result": sum(
                (p[left]["status"], p[left]["frames"])
                == (p[right]["status"], p[right]["frames"])
                for p in complete
            ),
        }
    return {
        "n": n,
        "rank": rank(n),
        "complete_pairs": len(complete),
        "stages": stages,
        "arms": response,
        "contrasts": differences,
    }, plots


def packet_group(rows, mode="seconds", releases=(), fixed=False):
    names = paired_stats.ARMS
    contrasts = [(a, ARM) for a in names if a != ARM] + [
        (paired_stats.END, paired_stats.STOP)
    ]

    if fixed:
        names = fixed_stats.ARMS
        contrasts = [
            ("reference", "average"),
            ("same_score", "coupled"),
            ("coupled", "average"),
            ("reference", "same_score"),
        ]

    def costs(v):
        report = cost_summary(
            v, lambda row: paced(row, mode, releases), lambda r: sum(r["cpu_ns"])
        )
        if v:
            stages = report["stage_totals_ns"]
            if fixed:
                stages["prepare_score"] = stages.pop("fit")
                stages["read_pin"] = stages.pop("prior_read")
            if mode == "seconds":
                scheduled = report["frames"]["sum"] * CLOCK
                delay = len(v) * 27_000_000
                require(
                    stages["remaining_release"] == scheduled + delay,
                    "clock decomposition",
                )
                report["release_split_ns"] = {
                    "scheduled": scheduled,
                    "imposed_link": delay,
                }
            report["exit_after_receipt_ns"] = descriptive(
                [r["exited_ns"] - r["receipt_ns"] for r in v]
            )
            report["max_excess_read_ns"] = descriptive(
                [
                    max(
                        read - beacon_clock.due(mode, r["origin_ns"], j, releases)
                        for j, (_, read) in enumerate(r["pull_ns"], 1)
                    )
                    for r in v
                ]
            )
        return report

    return summarize(
        rows, names, contrasts, "arms", paired_stats.acceptance, costs, "paced_" + mode
    )


def stored_group(rows):
    def costs(v):
        return cost_summary(v, stored, lambda row: row["child_cpu_ns"])

    return summarize(
        rows,
        service_stats.CHANNELS,
        [service_stats.CHANNELS],
        "services",
        service_stats.arrival,
        costs,
        "stored",
    )


def setup(profile, n):
    verify, decode, prepare, design = profile["preparation_ns"]
    basic = verify + decode + prepare
    return {
        "verify_ns": verify,
        "convert_ns": decode,
        "store_ns": prepare,
        "research_controls_only_ns": design,
        "candidate_build_ns": profile["compile_ns"],
        "amortized_over_endpoint_pairs": n,
        "per_request_extra_ns_ceiling": {
            "reference": (basic + n - 1) // n,
            "projected": (basic + profile["compile_ns"] + n - 1) // n,
        },
    }


def check_packed_study(records):
    """Check extra public invariants in addition to the original stop audit."""
    profile, data = records["profile"], records["data"]
    expected = profile["expected"]
    require(expected["endpoint"]["raw_sha256"] == service_study.TAPE, "tape")
    for case, row in expected.items():
        require(row["frames"] == (23 if case == "stopped" else 240), "workload length")
        require(
            row["status"] == ("TIMEOUT" if case == "timeout" else "CROSSING"),
            "workload outcome",
        )
    require(profile["version"] == 1, "profile")
    n = len(data["endpoint"])
    require(
        sum(p["order"][0] == "projected" for p in data["endpoint"]) * 2 == n,
        "launch balance",
    )
    return setup(profile, n)


def prior_sensitivity(rows, delay=600 * CLOCK):
    """Two additional history-readiness scenarios, not measured acquisitions.

    Preserve each synthetic history, the fit and all downstream durations.
    A serial delay precedes launch. In the overlap case history starts at the
    original request and import may overlap. The single monotone timestamp
    of completed imports is assigned the same nominal error formula.
    """
    paired_audit.natural(delay)
    result = {}
    for name in paired_stats.ARMS:
        full = []
        overlap = []
        for row in rows:
            lo, hi = paired_stats.acceptance(row, name)
            if row.get("interrupted") or lo is None:
                full.append((lo, hi))
                overlap.append((lo, hi))
                continue
            imported = row["arms"][name]["startup_ns"][0]
            paired_audit.natural(imported)
            l, r = paired_stats.bracket(
                {"receipt_ns": imported, "utc_elapsed_ns": imported}
            )
            full.append((lo + delay, hi + delay))
            overlap.append((lo + max(0, delay - r), hi + max(0, delay - l)))
        result[name] = {
            "serial_target_ns": envelope(full),
            "overlapping_target_ns": envelope(overlap),
        }
    return {
        "scope": "Projection only. Serial or overlapped preparation of the identical supplied history. No additional outages or changed downstream loads.",
        "history_ns": delay,
        "arms": result,
    }


def prefix_savings(rows, original, candidate):
    """Descriptive paired margins with two crossings required, without selection."""
    available = [r["arms"] for r in rows if not r.get("interrupted")]
    both = [
        v
        for v in available
        if v[candidate]["status"] == v[original]["status"] == "CROSSING"
    ]
    unknown = len(rows) - len(available)
    cases = {}
    for k in (0, 1, 6, 25, 26, 27, 32, 42):
        nominal = sum(v[original]["frames"] - v[candidate]["frames"] >= k for v in both)
        elapsed = [
            subtract(
                paired_stats.bracket(v[original]), paired_stats.bracket(v[candidate])
            )
            for v in both
        ]
        cases[str(k)] = {
            "both_with_packet_lead": [nominal, nominal + unknown],
            "both_with_receipt_lead": [
                sum(x >= k * CLOCK for x, _ in elapsed),
                sum(y >= k * CLOCK for _, y in elapsed) + unknown,
            ],
        }
    return {
        "enrolled": len(rows),
        "both": len(both),
        "unknown": unknown,
        "original": original,
        "candidate": candidate,
        "at_least_s": cases,
    }


def grouped_cost(r):
    """Disjoint service intervals. Do not add the whole imposed wait again."""
    timed = r["mode"] == "paced"
    eligible = 0
    wake = 0
    for k, (start, end) in enumerate(r["release"], 1):
        due = (
            r["registration_ns"] + queue_stats.LINK + queue_stats.CADENCE * k
            if timed
            else start
        )
        eligible += max(0, due - start)
        wake += end - max(start, due)
    scheduled = (
        queue_stats.LINK + len(r["release"]) * queue_stats.CADENCE if timed else 0
    )
    require(0 <= eligible <= scheduled, "negative packet overlap")
    work = r["stream_ns"] - r["registration_ns"] - eligible - wake
    before = r["inner_start"] - r["start"]
    load = r.get("load_ns", 0)
    parts = {
        "launch": before - load,
        "load": load,
        "plan_and_register": r["registration_ns"],
        "wait_for_release": eligible,
        "wake_delay": wake,
        "active_stream": work,
        "publish": r["published_ns"] - r["stream_ns"],
        "check_and_readback": r["inner_end"] - r["published_ns"],
        "return_and_exit": r["receipt_ns"] - before - r["inner_end"],
    }
    require(
        min(parts.values()) >= 0 and sum(parts.values()) == r["receipt_ns"],
        "queue elapsed partition",
    )
    return parts, scheduled - eligible


def grouped_panel(rows, mode, registered, steps):
    """Compare the original grid and every step with a second aggregation."""
    from itertools import combinations

    pairs = []
    for item in rows:
        row = item["row"]
        if "retired" in row:
            pairs.append({"interrupted": True})
            continue
        values = {}
        for name, r in row["arms"][mode].items():
            v = {
                **r,
                **r.get("cold", {}),
                "mode": mode,
                "frames": len(r["release"]),
                "inner_start": r["start"],
                "inner_end": r["receipt_ns"],
            }
            values[name] = v
        pairs.append({"transactions": values})
    names = grouped.ARMS

    def timing(pair, arm):
        if pair.get("interrupted"):
            return [0, None]
        r = pair["transactions"][arm]
        return [None, None] if r["status"] == "TIMEOUT" else paired_stats.bracket(r)

    def costs(rows):
        info = cost_summary(rows, lambda r: grouped_cost(r)[0], lambda r: r["cpu_ns"])
        if rows:
            info["overlap_with_release_ns"] = descriptive(
                [grouped_cost(r)[1] for r in rows]
            )
            info["prefix_slots"] = descriptive([r["consumed"] for r in rows])
        return info

    stats, curves = summarize(
        pairs,
        names,
        [(b, a) for a, b in combinations(names, 2)],
        "transactions",
        timing,
        costs,
        "One local service. CPU covers the inner service. The cold wall clock includes process startup and return.",
    )
    for a, entry in stats["arms"].items():
        ref = registered["arms"][a]
        require(
            entry["target_acceptance_ns"] == ref["empirical_quantile_ns"]
            and entry["crossings"] == ref["crossings"]
            and entry["timeouts"] == ref["timeouts"]
            and entry["unresolved"] == ref["missing"],
            "queue marginals",
        )
        require(curves[a] == [list(v[:3]) for v in steps[a]], "different steps")
        if "conditional_ms_open_left" in ref:
            entry["conditional_ms_open_left"] = ref["conditional_ms_open_left"]
            for t, n, m in ref["grid_ms_certain_possible"]:
                latest = next(v for v in reversed(curves[a]) if v[0] <= t * 10**6)
                require(latest[1:] == [n, m], "off-grid count")
    for key, v in stats["contrasts"].items():
        ref = registered["comparisons"][key]
        if "qualifies" in ref:
            v["qualifies"] = ref["qualifies"]
            v["strict_lower_difference_ms"] = ref["strict_lower_difference_ms"]
        v["finite_pairs"] = ref["finite_pairs"]
        v["certainly_earlier_acceptance"] = ref["certainly_earlier"]
    return stats, curves


def queue_strata(items):
    """Descriptive warm diagnostics, fixed session boundaries and dispatch order.

    Keep interruptions in every applicable denominator. The relative order
    of a retired pair follows from its enrollment, not a partial receipt.
    """
    from itertools import combinations

    require(items and items[0]["enrollment"]["ready"] is not None, "missing session")
    sessions = []
    for item in items:
        e, r = item["enrollment"], item["row"]
        if e["ready"] is not None:
            sessions.append([])
        roles = queue_stats.order(e["series"], e["index"])
        if "retired" not in r:
            require(r["order"] == roles, "dispatch order")
        sessions[-1].append((r, roles))
    records = [item for batch in sessions for item in batch]

    def group(sample, mode, arms):
        n = len(sample)
        q = {}
        for a in arms:
            times = [queue_stats.timing(r, mode, a) for r, _ in sample]
            q[a] = envelope(times) if times else [None, None]
        return {
            "n": n,
            "unresolved": sum("retired" in r for r, _ in sample),
            "rank": rank(n) if n else None,
            "target_ns": q,
        }

    result = {}
    for m in queue_stats.MODES:
        orders = {}
        for a, b in combinations(grouped.ARMS, 2):
            samples = [[], []]
            for r, order in records:
                samples[int(order.index([m, a]) > order.index([m, b]))].append(
                    (r, order)
                )
            orders[b + " minus " + a] = {
                first: group(sample, m, (a, b))
                for first, sample in zip((a, b), samples, strict=True)
            }
        result[m] = {
            "session": [group(v, m, grouped.ARMS) for v in sessions],
            "dispatched_first": orders,
        }
    return result


def queue_panels(raw, stats, steps, control=False):
    n = 4 if control else queue_stats.N
    obs = raw["records"]
    studies = {}
    curves = {}
    for phase, rows in (("warm", obs[:n]), ("cold", obs[n:])):
        for mode in queue_stats.MODES:
            code = "queues_" + phase + "_" + mode
            studies[code], curves[code] = grouped_panel(
                rows,
                mode,
                stats["panels"][phase][mode],
                {a: steps[(phase, mode, a)] for a in grouped.ARMS},
            )
    preloads = sum(v["ready_ns"] for j, v in stats["sessions"] if j < n)
    return (
        studies,
        curves,
        {
            "sessions": stats["sessions"],
            "warm_sensitivity": queue_strata(obs[:n]),
            "n": n,
            "total_ready_ns": preloads,
            "charge_per_warm_request_ns_up": (preloads + n - 1) // n,
            "warm_gates": stats["warm_gates"],
            "alpha_each": stats["alpha_each"],
        },
    )


def cold_time(r):
    """Disjoint stages. Calibration and imports run concurrently for some time."""
    regular = paced(r, "seconds", ())
    opened, loaded, *_ = r["startup_ns"]
    end = r["cal_end_ns"]
    ready = r["handoff_ns"]
    schedule = r["cal_packets"] * CLOCK
    start = successive(
        "calibration calibration_link calibration_lag serialize import_after_history prior_read",
        [schedule, schedule + cold_stats.LINK, end, ready, max(ready, opened), loaded],
    )
    for k in ("imports_and_launch", "prior_read"):
        regular.pop(k)
    return {**start, **regular}


def cold_panel(records):
    """Observed collector delays and CPU costs stay separate from the critical path."""
    rows = []
    for r in records:
        if r.get("interrupted"):
            rows.append({"interrupted": True})
            continue
        cal = r["ticks_ns"]
        active = sum(t - y for x, y, t in cal)
        wait = sum(
            max(0, k * CLOCK + cold_stats.LINK - x)
            for k, (x, y, t) in enumerate(cal, 1)
        )
        require(wait <= len(cal) * CLOCK + cold_stats.LINK, "double counted waits")
        common = {
            "cal_packets": len(cal),
            "cal_end_ns": cal[-1][2],
            "handoff_ns": r["handoff_ns"],
            "cal_active_ns": active,
            "cal_wait_ns": wait,
            "cal_cpu_ns": r["calibration_cpu_ns"],
        }
        rows.append(
            {"arms": {name: {**arm, **common} for name, arm in r["arms"].items()}}
        )

    def costs(x):
        data = cost_summary(x, cold_time, lambda r: sum(r["cpu_ns"]) + r["cal_cpu_ns"])
        if x:
            data["calibration_active_ns"] = descriptive([r["cal_active_ns"] for r in x])
            data["calibration_cpu_ns"] = descriptive([r["cal_cpu_ns"] for r in x])
            data["calibration_wait_ns"] = descriptive([r["cal_wait_ns"] for r in x])
            data["launch_overlap_ns"] = descriptive(
                [
                    max(0, min(r["startup_ns"][0], r["cal_end_ns"]) - r["spawned_ns"])
                    for r in x
                ]
            )
            data["exit_after_receipt_ns"] = descriptive(
                [r["exited_ns"] - r["receipt_ns"] for r in x]
            )
            data["test_release_ns"] = data["frames"]["sum"] * CLOCK
            data["test_link_ns"] = len(x) * cold_stats.LINK
            require(
                data["stage_totals_ns"]["remaining_release"]
                == data["test_release_ns"] + data["test_link_ns"],
                "test release split",
            )
        return data

    panel, curves = summarize(
        rows,
        cold_stats.ARMS,
        [
            (cold_stats.STOP, ARM),
            (cold_stats.END, ARM),
            (cold_stats.END, cold_stats.STOP),
        ],
        "arms",
        paired_stats.acceptance,
        costs,
        "cold history from 600 scheduled packets",
    )
    panel["simulator_only_ns"] = descriptive(
        [r["generated_ns"] for r in records if not r.get("interrupted")]
    )
    return panel, curves


def cold_archive(regenerate=False):
    data = cold_audit.read()
    claims = cold_audit.inspect(data, "study")
    panel, curves = cold_panel(data["records"])
    require(
        claims["target_ns"]
        == {name: info["target_acceptance_ns"] for name, info in panel["arms"].items()},
        "cold deadline disagreement",
    )
    if regenerate:
        cold_audit.verify_all(data, 2, True)
    panel["compiler_once_ns"] = data["profile"]["build_ns"]
    panel["compiler_per_request_ns_up"] = (
        panel["compiler_once_ns"] + panel["n"] - 1
    ) // panel["n"]
    return panel, curves, claims, data["profile"]["host"]


def queue_archive():
    from scripts import group_check
    from scripts import grouped_audit as qa
    from scripts import grouped_bounds as qb

    links = group_check.pins()
    qb.audit(json.loads(qb.PATH.read_bytes()))
    data = qa.RAW.read_bytes()
    raw = qa.unpack(data)
    stats, steps = qa.summary(raw, False)
    stats["archive_sha256"] = hashlib.sha256(data).hexdigest()
    require(qa.encode(stats) == qa.SUMMARY.read_bytes(), "grouped receipt summary")
    return links, queue_panels(raw, stats, steps), stats["panels"]["warm"]


def signed_group(records):
    """Rebuild empirical curves and disjoint costs via the common reader."""
    rows = []
    for x in records:
        if x.get("interrupted"):
            rows.append({"interrupted": True})
        else:
            rows.append(
                {
                    "arms": {
                        name: {
                            **v,
                            "frames": v["identity"]["frames"],
                            "status": v["identity"]["status"],
                        }
                        for name, v in x["services"].items()
                    }
                }
            )

    def costs(obs):
        data = cost_summary(
            obs, lambda r: ingest_stats.parts(r)[0], lambda r: r["cpu_ns"]
        )
        if obs:
            data["overlap_ns"] = descriptive([ingest_stats.parts(r)[1] for r in obs])
            for key in ("libraries", "authentication", "build"):
                data[key + "_ns"] = descriptive(
                    [r["stamps"][key][1] - r["stamps"][key][0] for r in obs]
                )
        return data

    return summarize(
        rows,
        ingest_stats.ARMS,
        [(b, a) for a, b in ingest_stats.PAIRS],
        "arms",
        paired_stats.acceptance,
        costs,
        "cold compressed archive with four concurrent starts",
    )


def signed_archive(source=None):
    report = ingest_clock.audit(ingest_clock.ARCHIVE)
    require(
        wire(report) == ingest_clock.SUMMARY.read_bytes(), "signed study analysis drift"
    )
    if source is not None:
        require(
            wire(ingest_clock.app.pinned(source)) == wire(ingest_clock.app.targets()),
            "different signed path",
        )
    raw = json.loads(gzip.decompress(ingest_clock.ARCHIVE.read_bytes()))
    panel, series = signed_group(raw["records"])
    for arm, info in report["arms"].items():
        summary = panel["arms"][arm]
        costs = summary["complete_pair_costs"]
        require(
            info["steps"] == series[arm]
            and info["target_ns"] == summary["target_acceptance_ns"]
            and info["crossing"] == summary["crossings"]
            and info["timeout"] == summary["timeouts"]
            and info["cost_totals_ns"] == costs.get("stage_totals_ns", {})
            and info["startup_overlap_total_ns"]
            == costs.get("overlap_ns", {}).get("sum", 0),
            "different signed empirical clock",
        )
    return panel, series, report


def serial_panel(records, report):
    """Reconcile a non-overlapping deployment with the common empirical reader."""
    rows = []
    for r in records:
        if r["interrupted"]:
            rows.append({"interrupted": True})
            continue
        arms = {}
        for name, v in r["services"].items():
            pieces, overlap = serial_stats.parts(name, v)
            arms[name] = {
                **v,
                "frames": v["identity"]["frames"],
                "status": v["identity"]["status"],
                "pieces": pieces,
                "overlap": overlap,
            }
        rows.append({"arms": arms})

    def costs(obs):
        info = cost_summary(obs, lambda v: v["pieces"], lambda v: v["cpu_ns"])
        if obs:
            info["overlap_ns"] = descriptive([v["overlap"] for v in obs])
        return info

    panel, curves = summarize(
        rows,
        serial_stats.ARMS,
        [("wait", "overlap"), ("reference", "overlap")],
        "arms",
        paired_stats.acceptance,
        costs,
        "serial cold services, one process at a time",
    )
    for k, u in report["arms"].items():
        arm = panel["arms"][k]
        cost = arm["complete_pair_costs"]
        require(
            arm["target_acceptance_ns"] == u["target_ns"]
            and curves[k] == u["steps"]
            and arm["crossings"] == u["crossings"]
            and arm["timeouts"] == u["timeouts"]
            and u["stage_totals_ns"] == cost.get("stage_totals_ns", {})
            and u["concurrent_prior_ns"] == cost.get("overlap_ns", {}).get("sum", 0),
            "serial empirical discrepancy",
        )
        arm["cost_medians_by_order_ns"] = u["ordered_medians_ns"]
    return panel, curves


def replay(source=None, regenerate=False):
    """Verify archive identities, registered rules, order, receipts and CDFs."""
    hashes = pins()
    path = ROOT / "results"
    records = paired_audit.read_archive(path / REQUESTS)
    paired = paired_audit.analyze(records, regenerate=regenerate)
    fixed = fixed_audit.read(path / FIXED)
    checks_fixed = fixed_audit.inspect(fixed, regenerate=regenerate)
    measurement = recorded_replay.released_service(path / PACKED)
    service = service_study.inspect(measurement, source)
    prep = check_packed_study(measurement)
    archive = json.loads(gzip.decompress((path / BEACON).read_bytes()))
    restore = beacon_clock.material(source) if source else None
    results = {}
    plots = {}
    for event, mode in zip(archive, beacon_clock.MODES[:2], strict=True):
        beacon_clock.inspect(event, mode, restore)
        key = "archive_" + mode
        results[key], plots[key] = packet_group([event], mode, event["release_ns"])
        results[key]["preparation_ns"] = event["preparation_ns"]
        for arm, record in event["arms"].items():
            require(
                record["certificate_sha256"]
                == archive[0]["arms"][arm]["certificate_sha256"],
                "clock changed certificate",
            )
    for case, group in measurement["data"].items():
        name = "service_" + case
        results[name], plots[name] = stored_group(group)
    results["paired"], plots["paired"] = packet_group(records["records"])
    results["fixed"], plots["fixed"] = packet_group(fixed["rows"], fixed=True)
    for group, items in (("fixed", fixed["rows"]), ("paired", records["records"])):
        results[group]["simulator_only_ns"] = descriptive(
            [x["generation_ns"] for x in items if not x.get("interrupted")]
        )
    for panel, checks in (
        ("fixed", checks_fixed[-1]["target_ns"]),
        ("paired", paired["target_ns"]),
        ("service_endpoint", service["empirical_target_ns"]),
    ):
        require(
            checks
            == {
                a: s["target_acceptance_ns"] for a, s in results[panel]["arms"].items()
            },
            "quantile mismatch",
        )
    first = service_stats.FIRST
    step = service_stats.STEP
    inspections = [
        service_stats.gate(measurement["data"]["endpoint"][:j])
        for j in range(first, service["n"] + 1, step)
    ]
    group_files, (groups, group_steps, preload), warm = queue_archive()
    results["cold"], plots["cold"], cold_claims, cold_host = cold_archive(regenerate)
    results["signed"], plots["signed"], signed_claims = signed_archive(source)
    serial = serial_clock.read_archive()
    lost_pipe.validate("serial", serial)
    serial_report = json.loads(serial_clock.RESULT.read_bytes())
    require(
        serial_report.pop("host") == serial["profile"]["host"]
        and serial_report.pop("archive_sha256")
        == hashes["results/" + serial_clock.ARCHIVE.name],
        "serial receipt metadata",
    )
    joint = family.seven(
        paired,
        checks_fixed[-1],
        service,
        cold_claims,
        warm,
        signed_claims,
        serial["records"],
        serial_report,
    )
    results["serial"], plots["serial"] = serial_panel(serial["records"], serial_report)
    results.update(groups)
    plots.update(group_steps)
    hashes.update(group_files)
    body = {
        "signed_inference": family.signed_report(signed_claims, 1),
        "signed_host": signed_claims["host"],
        "serial_host": serial["profile"]["host"],
        "serial_inference": serial_report["registered"],
        "seven_inference": joint,
        "six_inference": family.six(
            paired, checks_fixed[-1], service, cold_claims, warm, signed_claims
        ),
        "simultaneous_inference": family.audit(
            paired, checks_fixed[-1], service, cold_claims, warm
        ),
        "queue_setup": preload,
        "cold_inference": cold_claims,
        "cold_host": cold_host,
        "interpretation": "Software delivery on one host. Includes simulated inputs, a signed two-party tape and grouped circuit shots. Both transfers copy one return. No live position evidence.",
        "archives": hashes,
        "cdf_sha256": hashlib.sha256(wire(plots)).hexdigest(),
        "target": str(TARGET),
        "paired_host": records["protocol"]["runtime"],
        "stored_host": measurement["profile"]["host"],
        "fixed_host": fixed["profile"]["host"],
        "fixed_kernel_build_ns": fixed["profile"]["compile_ns"],
        "fixed_inspections": checks_fixed,
        "fixed_inference": checks_fixed[-1],
        "service_preparation": prep,
        "calibration_sensitivity": prior_sensitivity(records["records"]),
        "common_trace_lead": prefix_savings(fixed["rows"], "same_score", "coupled"),
        "paired_receipt_lead": prefix_savings(
            records["records"], paired_stats.STOP, paired_stats.CANDIDATE
        ),
        "paired_inference": paired,
        "service_inference": service,
        "inspections": inspections,
        "panels": results,
    }
    return body, plots


def export_table(body, plots, path):
    with path.open("x", newline="", encoding="ascii") as dest:
        rows = csv.writer(dest, lineterminator="\n")
        rows.writerow(("panel", "arm", "elapsed_ns", "certain", "possible", "enrolled"))
        for panel, series in sorted(plots.items()):
            for arm, points in sorted(series.items()):
                for t, a, b in points:
                    rows.writerow((panel, arm, t, a, b, body["panels"][panel]["n"]))


def match(body, output=SUMMARY):
    fresh = (json.dumps(body, sort_keys=True, indent=2) + "\n").encode("ascii")
    require(fresh == output.read_bytes(), "different delivery summary")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", type=Path, help="new file for every empirical CDF jump")
    p.add_argument(
        "--source",
        type=Path,
        help="recheck original signed inputs under this directory",
    )
    p.add_argument(
        "--regenerate",
        action="store_true",
        help="regenerate all three synthetic cohorts, including all available decisions",
    )
    p.add_argument("--write", type=Path, help="new path for a derived summary")
    a = p.parse_args()
    body, plots = replay(a.source, a.regenerate)
    if a.write:
        with a.write.open("x", encoding="ascii") as f:
            json.dump(body, f, sort_keys=True, indent=2)
            f.write("\n")
    else:
        match(body)
    if a.csv:
        export_table(body, plots, a.csv)
    print(body["interpretation"])
    for study in ("paired", "fixed", "service", "cold"):
        row = body[study + "_inference"]
        print(
            study,
            row["n"],
            "pairs, registered test:",
            "passed" if row.get("qualifies", row.get("both")) else "inconclusive",
        )
        print(json.dumps(row, indent=2))
    print(
        "Cold signed archive comparisons",
        json.dumps(body["signed_inference"], indent=2),
    )


if __name__ == "__main__":
    main()
