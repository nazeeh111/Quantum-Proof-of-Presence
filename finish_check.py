"""Read-only checker for a Bell prefix with one predictable final setting bet.

No scoring, fitting or stopping code from the producer is imported.
"""

import argparse
import hashlib
import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check
import port_check
from advance_check import DECODE, gated
from check import UNIT, canonical, ensure, vector


def multiplier_floor(k, d):
    """Rational interval for log(8^d/k) by range reduction at powers of two."""
    shift = 3 * d - k.bit_length() + (k.bit_count() == 1)
    frac = F(8**d, k << shift)
    ensure(1 <= frac < 2, "multiplier normalization")
    return shift * check.ln_bounds(F(2))[0] + check.ln_bounds(frac)[0]


def schedule(spec):
    ensure(spec["version"] == "bell-finish/1", "version")
    base = spec.copy()
    del base["terminal"]
    base["version"] = "bell-ports/1"
    _, b, values = port_check.policy(base)
    ensure(
        b == 480
        and spec["schedule"] == "anytime"
        and spec["slots"] == spec["block"] == 1,
        "single bounded attempt",
    )
    final = spec["terminal"]
    ensure(
        set(final) == {"type", "rules"} and final["type"] in ("adaptive", "fixed"),
        "terminal mode",
    )
    n = spec["expected_slots"]
    fixed = final["type"] == "fixed"
    ensure(n == (5434 if fixed else 5433) and not any(spec["prior"]), "horizon")
    # Independently confirm the routed score, with input y selecting the column.
    win = check.ln_bounds(F(2691, 2500))[0]
    loss = check.ln_bounds(F(1927, 2500))[0]
    ticks, price = values[0]
    ensure(price == 152800000000000, "charged peak")
    for i, tick in enumerate(ticks):
        x, y, a, r, s = [(i >> j) & 1 for j in range(5)]
        matched = (a ^ (r, s)[y]) == x * y
        ensure(
            spec["candidates"][0][i] == (10_764_000_000 if matched else 7_708_000_000),
            "noncanonical score table",
        )
        ensure(tick == (win if matched else loss), "unexpected score")
    cut = 64 * check.ln_bounds(F(2))[1]
    rules = final["rules"]
    ensure(type(rules) is list and len(rules) <= 600, "terminal size")
    choices = {}
    for row in rules:
        d, j, k = vector(row, 3, 0, 262144)
        ensure(
            1 <= d <= 6
            and (not fixed or d == 2)
            and 0 <= j <= n - d
            and 1 <= k < 8**d
            and (d, j) not in choices,
            "invalid state",
        )
        paid = (n - d - j) * win + j * loss - b * price
        ensure(paid < cut <= paid + multiplier_floor(k, d), "insufficient multiplier")
        choices[d, j] = k
    return ticks, price, cut, choices, fixed


def verify(plan, trace, receipt, raw, pin):
    p, blob = check.single(plan)
    ensure(hashlib.sha256(blob).hexdigest() == pin, "expected registration")
    ticks, price, cut, table, fixed = schedule(p)
    size = p["expected_slots"]
    timed = p["evidence"].startswith("timed-")
    width = 38 if timed else 1
    target = cut + 480 * price
    seen = misses = score = 0
    suffix = 0
    rank = leaves = None
    events = bytearray()
    with Path(raw).open("rb") as handle:
        tape = handle.read(size * width + 1)
    ensure(0 < len(tape) <= size * width and len(tape) % width == 0, "extent")
    if timed:
        labels = bytes(gated(tape, 0, p["geometry"]["gates_ps"]))
        digits = [
            tape[i + 8] + 2 * tape[i + 9] + 4 * tape[i + 10]
            for i in range(0, len(tape), 38)
        ]
    else:
        labels = tape.translate(DECODE)
        ensure(255 not in labels, "bad packed byte")
        digits = [x % 8 for x in tape]
    for sym in labels:
        events.append(int(ticks[sym] > 0))
        score += ticks[sym]
        misses += ticks[sym] < 0
        seen += 1
        if score >= target:
            break
        d = size - seen
        if (d, misses) in table or (fixed and d == 2):
            suffix = d
            leaves = table.get((d, misses), 0)
            rank = sum(
                digit * 8 ** (size - i - 1)
                for i, digit in enumerate(digits[seen:], seen)
            )
            events.extend(8 + i for i in digits[seen:])
            break
    ensure(
        len(labels) == seen + suffix and (score >= target or seen + suffix == size),
        "wrong first stop",
    )
    with Path(trace).open("rb") as handle:
        ensure(handle.read(size + 1) == events, "trace disagreement")
    ok = score >= target or (suffix > 0 and rank < leaves)
    rh = hashlib.sha256(tape)
    th = hashlib.sha256(events)
    token = hashlib.sha256(
        b"bell-finish/1\0" + blob + rh.digest() + th.digest()
    ).hexdigest()
    result = {
        "plan": p,
        "plan_sha256": pin,
        "prefix_sha256": rh.hexdigest(),
        "trace_sha256": th.hexdigest(),
        "binding_sha256": token,
        "consumed": len(labels),
        "bell_slots": seen,
        "setting_slots": suffix,
        "setting_rank": rank,
        "favorable_leaves": leaves,
        "status": "CROSSING" if ok else "TIMEOUT",
        "risk_denominator": 2**64,
        "max_total_standard_robustness": 480,
        "unit": UNIT,
        "threshold_upper_ticks": cut,
        "debit_upper_ticks": 480 * price,
        "bell_log_lower_ticks": score,
        "enclosure": check.enclosure(p["geometry"], seen),
        "observed_enclosure": check.enclosure(p["geometry"], len(labels)),
    }
    ensure(check.single(receipt)[1] == canonical(result), "certificate differs")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for field in ("plan", "transcript", "certificate"):
        cli.add_argument(field, type=Path)
    cli.add_argument("--raw", type=Path, required=True)
    cli.add_argument("--pin", required=True)
    cli.add_argument("--require-crossing", action="store_true")
    a = cli.parse_args()
    r = verify(a.plan, a.transcript, a.certificate, a.raw, a.pin)
    ensure(not a.require_crossing or r["status"] == "CROSSING", "not a crossing")
    print(
        "Checked",
        r["status"],
        r["bell_slots"],
        "Bell slots and",
        r["setting_slots"],
        "final settings. Only the Bell prefix is scored for the position claim.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        KeyError,
        OSError,
        TypeError,
        ValueError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise SystemExit("Refused. " + str(exc)) from exc
