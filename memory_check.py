#!/usr/bin/env python3
"""Independent reader for synthetic broadcast certificates. No issuer imports."""

import argparse
import sys
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check
import port_check
from advance_check import DECODE, gated
from check import canonical, ensure


def validate(p, pin):
    ensure(sha256(canonical(p)).hexdigest() == pin, "external pin")
    ensure(
        set(p)
        == {
            "version",
            "scope",
            "format",
            "source",
            "rule",
            "tables",
            "geometry",
            "assumptions",
            "nominal",
            "cap",
            "block",
            "pilot",
            "calibration_cut",
            "attempt",
            "attempts",
            "risk_bits",
            "budget",
        },
        "schema",
    )
    ensure(
        p["version"] == "bell-broadcast/1"
        and p["scope"] == "synthetic-broadcast-only"
        and p["format"] in ("six-bit", "tagged38")
        and p["assumptions"] == check.TRUST
        and p["rule"]
        in (
            "predict",
            "delayed",
            "locked",
            "symmetric",
            "untuned",
            "always_directed",
            "cover",
        ),
        "statement",
    )
    ensure(
        type(p["source"]) is str
        and p["source"].startswith("SIMULATED.")
        and len(p["source"]) <= 160,
        "source",
    )
    ensure(
        canonical(
            [
                p[k]
                for k in (
                    "nominal",
                    "block",
                    "pilot",
                    "calibration_cut",
                    "attempt",
                    "attempts",
                    "risk_bits",
                    "budget",
                )
            ]
        )
        == canonical([60000000, 12500, 12500, [93, 400], 1, 1, 64, 480]),
        "constants",
    )
    ensure(
        type(p["cap"]) is int
        and 25000 <= p["cap"] <= 60000000
        and not p["cap"] % 12500,
        "horizon",
    )
    check.enclosure(p["geometry"], 60000000)
    tables = p["tables"]
    ensure(
        type(tables) is dict and set(tables) == {"plain", "directed", "average"}, "menu"
    )
    compiled = {}
    for name, values in tables.items():
        ticks, price = port_check.factors(values)
        other = [values[j % 8 + (j // 8 % 2) * 16 + (j // 16) * 8] for j in range(32)]
        rotated, alt = port_check.factors(other)
        ensure(alt == price and (name != "average" or other == values), "orientation")
        compiled[name] = (ticks, rotated, price)
    return compiled


def exact(handle, n):
    arr = bytearray()
    while len(arr) < n:
        b = handle.read(n - len(arr))
        ensure(b, "short input")
        arr.extend(b)
    return bytes(arr)


def reconstruct(p, pin, handle):
    menu = validate(p, pin)
    raw = sha256()
    trace = sha256(b"broadcast-trace/1\x00" + canonical(p))
    covered = p["rule"] == "cover"
    cutoff = check.ln_bounds(check.F(2))[1] * (64 + 2 * int(covered))
    n = active = score = prev = older = 0
    rule = p["rule"]
    passed = False
    winner = None
    totals = [0, 0, 0, 0]
    tagged = p["format"] == "tagged38"
    while n < p["cap"] and not passed:
        data = exact(handle, 475000 if tagged else 12500)
        raw.update(data)
        sample = (
            bytes(gated(data, n, p["geometry"]["gates_ps"]))
            if tagged
            else data.translate(DECODE)
        )
        ensure(len(sample) == 12500 and 255 not in sample, "invalid symbol")
        bins = [0] * 32
        if not n:
            for j in sample:
                bins[j] += 1
            pilot = sum(bins[j] for j in range(32) if (j >> 3) in (1, 2))
            if rule == "symmetric":
                label = "average"
            elif rule == "untuned":
                label = "plain"
            elif rule == "always_directed":
                label = "directed"
            else:
                label = "plain" if pilot >= 2907 else "directed"
            normal, reverse, debit = menu[label]
            debts = [480 * debit]
            if covered:
                label = "cover"
                fixed, opposite, cost = menu["directed"]
                mild, turned, lower = menu["plain"]
                debts = [480 * lower, 480 * cost, 480 * cost, 480 * cost]
        else:
            counts = [0] * 32
            for j in sample:
                if covered:
                    totals[2] += fixed[j]
                    totals[3] += opposite[j]
                    counts[j] += 1
                    if prev == 1:
                        totals[0] += mild[j]
                        totals[1] += fixed[j]
                    elif prev == 2:
                        totals[0] += turned[j]
                        totals[1] += opposite[j]
                orientation = older if rule == "delayed" else prev
                if rule in ("locked", "symmetric"):
                    orientation = 1
                if orientation in (1, 2):
                    active += 1
                    if orientation == 1:
                        score += normal[j]
                        bins[j] += 1
                    else:
                        score += reverse[j]
                        bins[(j & 7) + ((j & 8) << 1) + ((j & 16) >> 1)] += 1
                older, prev = prev, j >> 3
            if covered:
                bins = [bins, counts]
        trace.update(canonical([n, bins]))
        n += 12500
        if not covered:
            totals = [score]
        for trial, (value, bound) in enumerate(zip(totals, debts, strict=True)):
            if value - bound >= cutoff:
                winner = trial
                passed = True
                break
    ensure(handle.read(1) == b"", "bytes after stop")
    return {
        "version": "bell-broadcast/1",
        "plan": p,
        "pin": pin,
        "raw_sha256": raw.hexdigest(),
        "chain_sha256": trace.hexdigest(),
        "pilot_mismatches": pilot,
        "selected": label,
        "consumed": n,
        "active_slots": [active, active, n - 12500, n - 12500] if covered else [active],
        "winner": winner,
        "lower_log_ticks": totals,
        "unit": check.UNIT,
        "threshold_upper_ticks": cutoff,
        "debit_upper_ticks": debts,
        "risk_denominator": 2**64,
        "physical_verified": False,
        "status": "CROSSING" if passed else "TIMEOUT",
        "enclosure": check.enclosure(p["geometry"], n),
    }


def verify(p, pin, stream, certificate, required=False):
    answer = reconstruct(p, pin, stream)
    ensure(canonical(answer) == certificate, "certificate mismatch")
    ensure(not required or answer["status"] == "CROSSING", "no crossing")
    return answer


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("plan", type=Path)
    cli.add_argument("prefix", type=Path)
    cli.add_argument("certificate", type=Path)
    cli.add_argument("--pin", required=True)
    cli.add_argument("--require-crossing", action="store_true")
    a = cli.parse_args()
    p = check.single(a.plan)[0]
    with a.prefix.open("rb") as source:
        result = verify(
            p, a.pin, source, check.single(a.certificate)[1], a.require_crossing
        )
    print(
        "CHECKED simulation",
        result["status"],
        result["consumed"],
        "slots. Physical premises unverified.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        TypeError,
        ArithmeticError,
        KeyError,
        IndexError,
        RecursionError,
    ) as e:
        sys.exit("REJECTED " + str(e))
