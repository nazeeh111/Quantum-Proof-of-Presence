"""Read-only ordered Bell checker. Imports no issuer or fitting code."""

import argparse
import hashlib
import math
import re
import sys
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check
from advance_check import DECODE, gated
from check import UNIT, canonical, ensure, vector

BITS = (0, 1)


def factors(data):
    """Recover two contrasts, then check all 64 deterministic assignments."""
    vector(data, 32, 1, 10**13)

    def value(x, y, a, d, e):
        lo, hi = (d, e) if y == 0 else (e, d)
        return data[x + 2 * y + 4 * a + 8 * lo + 16 * hi]

    first = {}
    second = {}
    for x, y in product(BITS, repeat=2):
        first[x, y] = sum(
            (-1) ** (a + d) * value(x, y, a, d, 0) for a, d in product(BITS, repeat=2)
        )
        second[x, y] = sum(
            (-1) ** (a + e) * value(x, y, a, 0, e) for a, e in product(BITS, repeat=2)
        )
    for line in (first, second):
        ensure(
            len({abs(q) for q in line.values()}) == 1
            and (
                all(q == 0 for q in line.values())
                or sum(q < 0 for q in line.values()) % 2 == 1
            ),
            "four contrasts",
        )
    total = abs(first[0, 0]) + abs(second[0, 0])
    for y in BITS:
        ensure(
            (first[0, y] * second[0, y] >= 0) == (first[1, y] * second[1, y] >= 0),
            "column alignment",
        )
    bounds = []
    corrections = []
    for a0, a1, d0, d1, e0, e1 in product(BITS, repeat=6):
        observed = correction = 0
        for x, y in product(BITS, repeat=2):
            a, d, e = (a0, a1)[x], (d0, d1)[y], (e0, e1)[y]
            observed += value(x, y, a, d, e)
            correction += first[x, y] * (-1) ** (a + d) + second[x, y] * (-1) ** (a + e)
        # Equality on all assignments eliminates every residual except affine
        # identities. It is not enough to check just their largest mean.
        corrections.append(correction)
        bounds.append(observed)
    norm = max(bounds)
    ensure(
        all(
            4 * (r - norm) == v - 2 * total
            for r, v in zip(bounds, corrections, strict=True)
        ),
        "unmatched affine terms",
    )
    ensure(
        min(bounds) == norm - total
        and all(norm <= 8 * item <= 3 * norm for item in data),
        "local extrema or factor range",
    )
    debit = math.ceil(Q(UNIT * (max(bounds) - min(bounds)), max(bounds)))
    return [check.ln_bounds(Q(4 * v, norm))[0] for v in data], debit


def policy(plan):
    ensure(
        type(plan) is dict
        and set(plan)
        == {
            "version",
            "job",
            "source",
            "source_sha256",
            "evidence",
            "arm",
            "schedule",
            "extension",
            "candidates",
            "prior",
            "block",
            "expected_slots",
            "attempt",
            "slots",
            "geometry",
            "assumptions",
            "claim",
        },
        "schema",
    )
    ensure(
        plan["version"] == "bell-ports/1"
        and plan["extension"] == "ordered"
        and plan["assumptions"] == check.TRUST
        and plan["claim"]
        == "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions",
        "statement",
    )
    for field in ("source", "job"):
        ensure(re.fullmatch("[A-Za-z0-9._:-]{1,128}", plan[field]), field)
    ensure(re.fullmatch("[0-9a-f]{64}", plan["source_sha256"]), "source pin")
    ensure(
        plan["evidence"] in ("packed-replay", "timed-replay", "timed-lab", "laboratory")
        and plan["schedule"] in ("adaptive", "anytime", "endpoint")
        and plan["arm"] in ("basic", "bounded"),
        "experiment",
    )
    nominal, budget = (60_000_000, 480) if plan["arm"] == "bounded" else (30_000_000, 0)
    vector([plan["block"]], 1, 1, 15_000_000)
    vector([plan["expected_slots"]], 1, 1, nominal)
    slots, attempt = vector([plan["slots"], plan["attempt"]], 2, 1, 64)
    ensure(slots in (1, 2, 4, 8, 16, 32, 64) and attempt <= slots, "attempt")
    vector(plan["prior"], 32, 0, 10**11)
    check.enclosure(plan["geometry"], nominal)
    menu = plan["candidates"]
    ensure(
        type(menu) is list
        and 1 <= len(menu) <= 12
        and (plan["schedule"] == "adaptive" or len(menu) == 1),
        "menu",
    )
    return nominal, budget, [factors(r) for r in menu]


def verify(plan, trace, certificate, raw, pin, ready=None, *, exact=True):
    ensure(ready is None or exact, "following requires an exact prefix")
    p, blob = check.single(plan)
    ensure(hashlib.sha256(blob).hexdigest() == pin, "registration")
    n, b, bets = policy(p)
    timed = p["evidence"] in ("timed-lab", "timed-replay")
    cut = (64 + p["slots"].bit_length() - 1) * check.ln_bounds(Q(2))[1]
    first = score = frames = peak = 0
    passed = False
    hist = p["prior"][:]
    rh = hashlib.sha256()
    th = hashlib.sha256()
    with open(raw, "rb", buffering=0) as source, open(trace, "rb", buffering=0) as log:
        while first < p["expected_slots"] and not passed:
            values = [
                sum(
                    c * (n * t - b * max(h, peak))
                    for c, t in zip(hist, ticks, strict=True)
                )
                for ticks, h in bets
            ]
            i = values.index(max(values))
            ticks, h = bets[i]
            peak = max(peak, h)
            count = min(p["expected_slots"] - first, p["block"])
            if ready is not None:
                ensure(ready.read(1) == b"\1", "missing update")
            flag = log.read(1)
            ensure(flag == bytes([i]), "unpredictable selection")
            size = count * (38 if timed else 1)
            data = source.read(size)
            ensure(len(data) == size, "short source")
            symbols = (
                bytes(gated(data, first, p["geometry"]["gates_ps"]))
                if timed
                else data.translate(DECODE)
            )
            ensure(255 not in symbols and len(symbols) == count, "setting or response")
            rh.update(data)
            th.update(flag)
            for j in range(32):
                freq = symbols.count(j)
                hist[j] += freq
                score += ticks[j] * freq
            first += count
            frames += 1
            if first == p["expected_slots"] or p["schedule"] != "endpoint":
                passed = score - b * peak >= cut
        if ready is not None:
            ensure(ready.read(1) == b"", "extra update")
        ensure(
            log.read(1) == b"" and (not exact or source.read(1) == b""),
            "data after decision",
        )
    combined = hashlib.sha256()
    for part in (b"bell-ports/1\0", blob, rh.digest(), th.digest()):
        combined.update(part)
    expected = {
        "plan": p,
        "plan_sha256": pin,
        "prefix_sha256": rh.hexdigest(),
        "choices_sha256": th.hexdigest(),
        "binding_sha256": combined.hexdigest(),
        "frames": frames,
        "consumed": first,
        "nominal_n": n,
        "status": "CROSSING" if passed else "TIMEOUT",
        "risk_denominator": p["slots"] * (1 << 64),
        "max_total_standard_robustness": b,
        "unit": UNIT,
        "threshold_upper_ticks": cut,
        "max_slope_ticks": peak,
        "debit_upper_ticks": b * peak,
        "log_lower_ticks": score,
        "enclosure": check.enclosure(p["geometry"], first),
    }
    ensure(check.single(certificate)[1] == canonical(expected), "certificate")
    return expected


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for label in ("plan", "trace", "certificate"):
        cli.add_argument(label, type=Path)
    cli.add_argument("--raw", required=True, type=Path, help="exact consumed prefix")
    cli.add_argument("--pin", required=True)
    cli.add_argument("--require-crossing", action="store_true")
    cli.add_argument("--follow", action="store_true")
    a = cli.parse_args()
    v = verify(
        a.plan,
        a.trace,
        a.certificate,
        a.raw,
        a.pin,
        sys.stdin.buffer if a.follow else None,
    )
    ensure(not a.require_crossing or v["status"] == "CROSSING", "no crossing")
    print(
        "CHECKED",
        v["plan"]["evidence"],
        v["status"],
        v["consumed"],
        "slots. External premises remain unverified.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        TypeError,
        ValueError,
        KeyError,
        OSError,
        ArithmeticError,
        RecursionError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
