#!/usr/bin/env python3
"""Independent integer reader for the paired-visibility calibration theorem and log."""

import argparse
import hashlib
import math
import sys
from fractions import Fraction as F
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import channel_check as base
import check
import port_check
from advance_check import DECODE, gated
from check import UNIT, canonical, ensure
from scripts.memory_independent import log_bounds, root_upper

ROOT = Path(__file__).resolve().parent
SCALE = 10**10
GRID = 10**18
PILOT = 12500
HIGH = 600000
LOW = 16700000
JOBS = (
    ("normal", "D", -1),
    ("faint", "F", -1),
    ("faint", "D", 1),
    ("normal", "P", 1),
    ("normal", "F", 1),
)
ENVELOPE = (
    "independent links, h=63/64 l=1173/2048 rho=9/16 t=1/5, fixed V=63/64 or 15/16"
)
CLASS = "one D, P or F selected before scoring, pilot restricted to challenges and receiver outputs"


def tail(n, k, p, length=1):
    """Tail at or above k. Exact terms followed by a geometric upper remainder."""
    a, b = p.numerator, p.denominator - p.numerator
    den = (a + b) ** n
    add = math.comb(n, k) * a**k * b ** (n - k)
    running = 0
    for j in range(k, k + length - 1):
        running += add
        top = add * (n - j) * a
        bottom = (j + 1) * b
        add, left = divmod(top, bottom)
        ensure(not left, "integer binomial")
    last = k + length - 1
    x, y = (n - last) * a, (last + 1) * b
    ensure(x < y, "descending tail")
    return F(running * (y - x) + add * y, den * (y - x))


def error_controls():
    stronger, weaker = F(63, 64), F(1173, 2048)
    seen = stronger + weaker - stronger * weaker
    good = (1 - F(63, 64) * F(12, 13) * seen) / 2
    dim = (1 - F(15, 16) * F(12, 13) * seen) / 2
    # An iid y tape can be drawn before the errors. Only the pilot is thinned.
    miss = tail(12500, 6601, F(1, 2))
    fail_high = miss + tail(5900, 341, good, 16)
    fail_low = tail(5900, 5900 - 340, 1 - dim, 16)
    mismatch = (stronger + weaker - 2 * stronger * weaker) / 2
    old = tail(12500, 2907, mismatch, 80)
    ensure(old < F(8307, 10**10), "legacy pilot")
    ensure(fail_high < F(1, 1000) and fail_low < F(7, 10**5), "pilot errors")
    return fail_high, fail_low, old


def moment(visibility, ticks, positive):
    """Physical probabilities by summing z and matching the two gated replies."""
    h, l = F(63, 64), F(1173, 2048)
    signs = (0, 1, -1)
    roots = []
    for w in ticks:
        if positive:
            top = w * GRID**2
            t = math.isqrt(top // SCALE)
            t += int(SCALE * t * t < top)
            ensure(SCALE * (t - 1) ** 2 < top <= SCALE * t * t, "positive root")
            roots.append(F(t, GRID))
        else:
            roots.append(root_upper(w, 3))
    mat = [[F()] * 3 for _ in signs]
    for x, y, z, a, b, c in product((0, 1), repeat=6):
        corr = visibility * F(12 if not y else 5, 13)
        prob = (1 + (-1) ** (a ^ z ^ (x * y)) * corr) / 16
        prob *= h * z if b else 1 - h * z
        prob *= l * z if c else 1 - l * z
        j = x + 2 * y + 4 * a + 8 * b + 16 * c
        column = signs.index(b - c)
        mat[0][column] += prob
        for i in (1, 2):
            same = F(16 + 9 * signs[i], 32)
            mat[i][column] += prob * (
                same * roots[j] + (1 - same) * roots[base.flip(j)]
            )
    ensure(sum(mat[0]) == 1, "probability law")
    return mat


def exponent(w, coeff, table, law, positive, n):
    base.fields(w, "v r bound_ticks")
    vec = check.vector(w["v"], 3, 1, 2 * GRID)
    rate = F(base.whole(w["r"], 1, 2 * GRID), GRID)
    mat = moment(F(63 if law == "normal" else 60, 64), table, positive)
    for i, row in enumerate(mat):
        ensure(
            sum(x * y for x, y in zip(row, vec, strict=True)) <= rate * vec[i],
            "row inequality",
        )
    cap = F(vec[0], min(vec)) - 1
    threshold = base.GATE + 480 * coeff
    if positive:
        if law == "faint":
            ensure(rate <= 1, "arbitrary horizon")
        return cap + n * max(rate - 1, F(0)) - F(threshold, 2 * UNIT)
    ensure(rate < 1, "negative tilt")
    return cap + n * (rate - 1) + F(threshold + n, 3 * UNIT)


def verify(p, pin=None):
    if pin is not None:
        ensure(base.sha(canonical(p)) == pin, "changed plan")
    base.fields(
        p,
        "schema model comparison_class geometry assumptions budget risk_bits selector deadlines tables witnesses",
    )
    ensure(
        p["schema"] == "visibility-contrast/1"
        and p["model"] == ENVELOPE
        and p["comparison_class"] == CLASS
        and p["assumptions"] == check.TRUST,
        "premises",
    )
    ensure(
        canonical([p["budget"], p["risk_bits"], p["selector"], p["deadlines"]])
        == canonical([480, 64, [PILOT, 5900, 341], [HIGH, LOW]]),
        "schedule",
    )
    check.enclosure(p["geometry"], 60000000)
    ensure(p["geometry"]["period_ps"] == 4000000, "clock")
    base.fields(p["tables"], "D P F")
    # Bind the two original choices independently of any producer.
    historical, original = check.single(ROOT / "results/memory-math.json")
    ensure(
        base.sha(original)
        == "5736cc14cfd4214d260d4ebf4b1dbbc4568fec3ad3b3b7b0c153e444184e8fd6",
        "historical reference",
    )
    ensure(
        historical["factors"]["directed"] == p["tables"]["D"]
        and historical["factors"]["plain"] == p["tables"]["P"],
        "historical menu",
    )
    reader = {}
    for name, t in p["tables"].items():
        check.vector(t, 32, SCALE // 2, 3 * SCALE // 2)
        values, price = port_check.factors(t)
        ensure(values == [check.ln_bounds(F(v, SCALE))[0] for v in t], "normalization")
        reader[name] = values, price
    ensure(
        type(p["witnesses"]) is list and len(p["witnesses"]) == 5, "five obligations"
    )
    powers = []
    for (law, name, sign), w in zip(JOBS, p["witnesses"], strict=True):
        slots = (HIGH if law == "normal" else LOW) - PILOT
        args = (w, reader[name][1], p["tables"][name], law, sign > 0)
        log = exponent(*args, slots)
        claimed = F(base.whole(w["bound_ticks"], 1, UNIT - 1), UNIT)
        ensure(log <= log_bounds(claimed)[0], "exponential tail")
        powers.append(claimed)
        if sign < 0:
            ensure(
                exponent(*args, slots - PILOT) > log_bounds(F(91, 4000))[1],
                "not the first sufficient standalone packet for this witness",
            )
    h, l, old = error_controls()
    eh, el, d, p0, f = powers
    ensure(eh + h < F(91, 4000) and el + l < F(91, 4000), "joint errors")
    ensure(d < F(1, 10**13) and d + old < F(831, 10**9), "low-visibility failure")
    a = max(p0, f)
    ensure(
        a < F(55, 1000) and (1 - a * d) / (2 - a - d) < F(515, 1000), "blinded bound"
    )
    return reader


def pilot(cells):
    errors = used = 0
    for symbol in cells:
        if not (symbol & 2) and used < 5900:
            errors += int(bool(symbol & 4) != bool(symbol & 24))
            used += 1
    return ["D" if used == 5900 and errors < 341 else "F", used, errors]


def evidence(p, pin, stream, timed=False):
    tables = verify(p, pin)
    rawhash = hashlib.sha256()
    chain = hashlib.sha256()
    seen = score = active = last = 0
    result = "TIMEOUT"
    size = PILOT * (38 if timed else 1)
    while seen < 60000000:
        buf = bytearray()
        while len(buf) < size:
            part = stream.read(size - len(buf))
            ensure(part and len(part) <= size - len(buf), "short input")
            buf.extend(part)
        data = bytes(buf)
        rawhash.update(data)
        cells = (
            bytes(gated(data, seen, p["geometry"]["gates_ps"]))
            if timed
            else data.translate(DECODE)
        )
        ensure(len(cells) == PILOT and max(cells) < 32, "malformed record")
        if not seen:
            selection = pilot(cells)
            points, fee = tables[selection[0]]
        else:
            for j in cells:
                if last:
                    score += points[j if last == 1 else base.flip(j)]
                    active += 1
                last = (0, 1, -1, 0)[j // 8]
        seen += PILOT
        chain.update(canonical([seen, score, active]))
        if score >= base.GATE + 480 * fee:
            result = "CROSSING"
            break
    ensure(stream.read(1) == b"", "extra bytes after prefix")
    return {
        "schema": "visibility-prefix/1",
        "plan": p,
        "pin": pin,
        "timed": timed,
        "selection": selection,
        "consumed": seen,
        "active": active,
        "status": result,
        "raw_sha256": rawhash.hexdigest(),
        "trace_sha256": chain.hexdigest(),
        "lower_log_ticks": score,
        "debit_upper_ticks": 480 * fee,
        "threshold_upper_ticks": base.GATE,
        "unit": UNIT,
        "budget": 480,
        "risk_denominator": 1 << 64,
        "enclosure": check.enclosure(p["geometry"], seen),
        "physical_verified": False,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument(
        "plan", type=Path, nargs="?", default=ROOT / "data/visibility.json"
    )
    cli.add_argument("--prefix", type=Path)
    cli.add_argument("--certificate", type=Path)
    cli.add_argument("--pin")
    cli.add_argument("--require-crossing", action="store_true")
    opt = cli.parse_args()
    p, buf = check.single(opt.plan)
    if opt.prefix or opt.certificate or opt.require_crossing:
        ensure(
            opt.pin and opt.prefix and opt.certificate,
            "supply --pin, --prefix, --certificate",
        )
        receipt, raw = check.single(opt.certificate)
        ensure(type(receipt) is dict and type(receipt["timed"]) is bool, "format")
        with opt.prefix.open("rb") as f:
            out = evidence(p, opt.pin, f, receipt["timed"])
        ensure(canonical(out) == raw, "different receipt")
        ensure(not opt.require_crossing or out["status"] == "CROSSING", "no crossing")
        print("CHECKED", out["status"], out["consumed"], "ordered slots")
    else:
        verify(p, opt.pin)
        print("CHECKED conditional 97.725% deadlines at 600000 and 16700000 slots.")
        print("Original pilot success below 8.31e-7 under low visibility.")
        print(
            "Any receiver-only pilot choice from D, P and F has worst success below 51.5% at those two deadlines."
        )
        print("Plan SHA-256", base.sha(buf))
    print("No physical premises or clock truth verified.")


if __name__ == "__main__":
    try:
        main()
    except (
        ArithmeticError,
        OSError,
        TypeError,
        KeyError,
        ValueError,
        IndexError,
        RecursionError,
    ) as e:
        sys.exit("REJECTED " + str(e))
