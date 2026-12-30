#!/usr/bin/env python3
"""Read-only checker for broadcast designs and synthetic prefix certificates.

No fitting or search implementation is imported. Python 3.10+ is sufficient.
"""

import argparse
import hashlib
import math
import sys
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check
import port_check
from advance_check import DECODE, gated
from check import UNIT, canonical, ensure
from scripts.memory_independent import log_bounds

SCALE = 10**10
GRID = 10**18
LIMIT = 60_000_000
BUDGET = 480
TARGET = F(3909, 4000)
GATE = 64 * check.ln_bounds(F(2))[1]
MISSES = log_bounds(1 - TARGET)[0]
KEYS = ("high", "low", "visibility", "rho")
BITS = (0, 1)
CELLS = tuple(tuple((j >> k) & 1 for k in range(5)) for j in range(32))
SCOPE = "synthetic broadcast only; physical premises and clocks unverified"


def whole(n, a, b):
    ensure(type(n) is int and a <= n <= b, "integer range")
    return n


def fraction(s, bits=80):
    ensure(
        type(s) is str and len(s) <= 2 * bits and all(x in "0123456789-/" for x in s),
        "rational text",
    )
    x = F(s)
    ensure(
        str(x) == s and max(abs(x.numerator), x.denominator).bit_length() <= bits,
        "reduced rational",
    )
    return x


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fields(x, expected):
    ensure(type(x) is dict and set(x) == set(expected.split()), "fields " + expected)


def inputs(p):
    extra = " coupling" if "coupling" in p else ""
    fields(p, "high low visibility rho tangent lag packet horizon" + extra)
    ensure(not extra or p["coupling"] == "all", "coupling model")
    bounds = []
    for k in KEYS:
        pair = p[k]
        ensure(type(pair) is list and len(pair) == 2, "interval")
        lo, hi = map(fraction, pair)
        ensure((-1 if k == "rho" else 0) <= lo <= hi <= 1, "parameter bounds")
        bounds.append((lo, hi))
    ensure(bounds[0][0] >= bounds[1][1], "link roles overlap")
    t = fraction(p["tangent"])
    ensure(0 <= t <= 1, "analyzer")
    axes = ((1 - t * t) / (1 + t * t), 2 * t / (1 + t * t))
    d = whole(p["lag"], 1, 8)
    block = whole(p["packet"], 1, 250000)
    n = whole(p["horizon"], block, LIMIT)
    ensure(n % block == 0, "partial packet")
    return bounds, axes, d


def stationary(ex, bounds):
    ensure(type(ex) is list and len(ex) == 4, "stationary example")
    values = tuple(map(fraction, ex))
    ensure(
        all(a <= u <= b for (a, b), u in zip(bounds, values, strict=True)),
        "outside parameter box",
    )
    return values


def no_power(theta, axis, d, horizon):
    """The best possible binary-label filter, not a finite simulation."""
    h, l, v, r = theta
    r = abs(r)
    mu = v * (h + l) * sum(axis) / 2
    advantage = v * (h - l) * abs(axis[0] - axis[1]) / 2
    ceiling = 1 + F(2 * BUDGET, horizon)
    if mu > ceiling:
        return False
    if not advantage or not r or h == l:
        return True
    delta = (h - l) / (h + l - 2 * h * l)
    cap = (ceiling - mu) / (advantage * r ** (d - 1))
    return delta * cap**2 + (1 - r) * cap >= r * delta


def comparison(w, bounds, axis, horizon):
    """Refute overly early uniform claims via one admitted stationary law."""
    fields(w, "point through q")
    h, l, v, _ = stationary(w["point"], bounds)
    n = whole(w["through"], 0, horizon)
    if w["q"] is None:
        ensure(
            v * (h + l) * sum(axis) <= 2 + F(4 * BUDGET, horizon) and n == horizon,
            "symmetric comparison",
        )
        return
    mass = []
    for x, y, a, b, c in CELLS:
        # Unordered count, split uniformly between the two orders.
        if b == c == 1:
            u = h * l
        elif b == c == 0:
            u = (1 - h) * (1 - l)
        else:
            u = (h * (1 - l) + l * (1 - h)) / 2
        r = v * axis[y] * (-1) ** (x * y + a)
        mass.append((int(b + c == 0) * (1 + r) + u * (1 - r)) / 16)
    ensure(type(w["q"]) is list and len(w["q"]) == 32, "comparison shape")
    q = [fraction(s, 2048) for s in w["q"]]
    ensure(min(q) >= 0 and sum(q) == 1, "comparison positivity")
    for x, y in product(BITS, repeat=2):
        ensure(sum(q[x + 2 * y :: 4]) == F(1, 4), "settings")
        ensure(
            sum(
                q[j] * (-1) ** yy
                for j, (xx, yy, a, _, _) in enumerate(CELLS)
                if xx == x and a
            )
            == 0,
            "A marginal",
        )
        for b, c in product(BITS, repeat=2):
            ensure(
                sum(
                    q[j] * (-1) ** xx
                    for j, (xx, yy, _, bb, cc) in enumerate(CELLS)
                    if (yy, bb, cc) == (y, b, c)
                )
                == 0,
                "end marginals",
            )
    for j, (x, y, a, b, c) in enumerate(CELLS):
        ensure(q[j] == q[x + 2 * y + 4 * a + 8 * c + 16 * b], "comparison order")
    # By symmetry, either crossed marginal suffices.
    corr = [
        sum(
            4 * q[j] * (-1) ** (a + (c if y else b))
            for j, (x, y, a, b, c) in enumerate(CELLS)
            if x + 2 * y == k
        )
        for k in range(4)
    ]
    ensure(
        max(
            sum(a * b for a, b in zip(corr, s, strict=True))
            for s in product((-1, 1), repeat=4)
            if math.prod(s) < 0
        )
        <= 2,
        "comparison CHSH",
    )
    # Dyadic rounding after each contribution avoids large common denominators.
    scale = 10**23
    cost = 0
    for p, t in zip(mass, q, strict=True):
        if p:
            ensure(t > 0, "zero comparison support")
            cost += math.ceil(scale * p * log_bounds(p / t)[1])
    objective = (
        TARGET * (log_bounds(TARGET)[0] + 64 * log_bounds(F(2))[0])
        + (1 - TARGET) * log_bounds(1 - TARGET)[0]
    )
    ensure(cost >= 0 and F(n * cost, scale) < objective, "insufficient divergence gap")


def flip(j):
    return (j % 8) + 16 * ((j // 8) % 2) + 8 * (j // 16)


def ceiling_root(w, m):
    # Use integer bisection, with no floating-point root call.
    x, y = 0, 2 * GRID
    target = SCALE * GRID**m
    while y > x + 1:
        z = (x + y) // 2
        if w * z**m >= target:
            y = z
        else:
            x = z
    ensure(w * y**m >= target, "root upper")
    return y


def lag_interval(pair, d):
    # Propagate the extreme probability of retaining the initial orientation.
    left = right = F(1)
    for _ in range(d):
        l, h = pair
        left, right = (
            min(t * (1 + l) / 2 + (1 - t) * (1 - h) / 2 for t in (left, right)),
            max(t * (1 + h) / 2 + (1 - t) * (1 - l) / 2 for t in (left, right)),
        )
    return left, right


def determinant(a, b, c):
    return (
        a[0] * (b[1] * c[2] - c[1] * b[2])
        - a[1] * (b[0] * c[2] - c[0] * b[2])
        + a[2] * (b[0] * c[1] - c[0] * b[1])
    )


def vertices(box):
    """All feasible intersections in (h, l, joint) by Cramer's rule."""
    (a, b), (c, d) = box[:2]
    planes = [
        (1, 0, 0, a),
        (1, 0, 0, b),
        (0, 1, 0, c),
        (0, 1, 0, d),
        (0, 0, 1, F(0)),
        (1, 0, -1, F(0)),
        (0, 1, -1, F(0)),
        (1, 1, -1, F(1)),
    ]
    out = set()
    for rows in combinations(planes, 3):
        x, y, z, t = zip(*rows, strict=True)
        div = determinant(x, y, z)
        if div:
            h = determinant(t, y, z) / div
            l = determinant(x, t, z) / div
            p = determinant(x, y, t) / div
            if a <= h <= b and c <= l <= d and min(p, h - p, l - p, 1 - h - l + p) >= 0:
                out.add((h, l, p))
    ensure(out, "empty corner set")
    return out


def bound_rows(w, box, axis, lag, coupled=False):
    """Direct expectation on the latent high/low and the two fresh outputs."""
    k = w["streak"]
    m = w["degree"]
    u = w["vector"]
    r = w["rate"]
    normal = [ceiling_root(t, m) for t in w["table"]]
    exchanged = [normal[flip(i)] for i in range(32)]
    pairs = vertices(box) if coupled else {(h, l, h * l) for h, l in product(*box[:2])}
    # corner -> mass by solo-click class for no bet, ordinary and swapped bet
    support = []
    for (h, l, p11), v in product(pairs, set(box[2])):
        joint = {(0, 0): 1 - h - l + p11, (0, 1): l - p11, (1, 0): h - p11, (1, 1): p11}
        probabilities = []
        for j, (x, y, a, b, c) in enumerate(CELLS):
            p = F()
            for z in BITS:
                amplitude = 1 + (-1) ** (a + z + x * y) * v * axis[y]
                p += amplitude * (joint[b, c] if z else int(b == c == 0)) / 16
            probabilities.append(p)
        ensure(min(probabilities) >= 0 and sum(probabilities) == 1, "emission law")
        totals = []
        for weights in ([GRID] * 32, normal, exchanged):
            mass = [F()] * 3
            for j, (_, _, _, b, c) in enumerate(CELLS):
                mass[b - c + 1] += probabilities[j] * weights[j]
            totals.append(mass)
        support.append(totals)
    lagged = lag_interval(box[3], lag)
    for i in range(-k, k + 1):
        vals = []
        for turn in (1, -1):
            # A positive sign is relative to the actual strong port at this draw.
            old = i * turn * w["polarity"]
            if not k:
                action = 1
            elif abs(i) < k:
                action = 0
            else:
                action = 1 if old * w["order"] > 0 else 2
            next_v = []
            for signal in (-1, 0, 1):
                length = min(k, 1 + abs(i)) if old * signal > 0 else min(k, 1)
                next_v.append(u[k + signal * length])
            vals.append(
                max(
                    sum(
                        mass * z for mass, z in zip(corner[action], next_v, strict=True)
                    )
                    for corner in support
                )
            )
        ensure(
            max(t * vals[0] + (1 - t) * vals[1] for t in lagged) <= r * u[k + i],
            "moment contraction",
        )


def power(w, box, axis, d, model):
    fields(w, "streak polarity order table degree vector rate slots")
    k = whole(w["streak"], 0, 4)
    ensure(type(w["table"]) is list and len(w["table"]) == 32, "score shape")
    m = whole(w["degree"], 1, 16)
    for field in ("order", "polarity"):
        ensure(whole(w[field], -1, 1) != 0, "rotation")
    if not k:
        ensure(
            w["polarity"] == w["order"] == 1
            and all(w["table"][j] == w["table"][flip(j)] for j in range(32)),
            "symmetric score",
        )
    else:
        ensure(w["order"] == (1 if axis[0] >= axis[1] else -1), "analyzer order")
    table = check.vector(w["table"], 32, SCALE // 2, 3 * SCALE // 2)
    ticks, price = port_check.factors(table)
    # The integer score vector must already be normalized at the maximum.
    ensure(
        all(
            t == check.ln_bounds(F(v, SCALE))[0]
            for t, v in zip(ticks, table, strict=True)
        ),
        "normalization",
    )
    ensure(
        max(
            sum(
                table[x + 2 * y + 4 * a[x] + 8 * b[y] + 16 * c[y]]
                for x, y in product(BITS, repeat=2)
            )
            for a, b, c in product(product(BITS, repeat=2), repeat=3)
        )
        == 4 * SCALE,
        "scale",
    )
    check.vector(w["vector"], 2 * k + 1, 1, 10**21)
    r = whole(w["rate"], 1, GRID - 1)
    lanes = d if k else 1
    bound_rows(w, box, axis, lanes, model.get("coupling") == "all")
    n = whole(w["slots"], model["packet"], model["horizon"])
    ensure(n % model["packet"] == 0, "off grid")
    u = w["vector"]
    bound = (
        F(GATE + BUDGET * price + n, UNIT * m * lanes)
        + F((r - GRID) * n, GRID * lanes)
        + F(u[k], min(u))
        - 1
    )
    ensure(bound <= MISSES, "deadline not certified")
    return ticks, price


def verify(p, pin=None):
    if pin is not None:
        ensure(sha(canonical(p)) == pin, "different design pin")
    if type(p) is dict and p.get("schema") == "ordered-pilot/1":
        from scripts.pilot_reader import verify as check_pilot

        return check_pilot(p)
    fields(
        p,
        "schema scope model geometry assumptions risk_bits budget honest_ppm policy symmetric exclusion",
    )
    ensure(
        p["schema"] == "broadcast-design/1"
        and p["scope"] == SCOPE
        and p["assumptions"] == check.TRUST,
        "premises",
    )
    ensure(
        canonical([p["risk_bits"], p["budget"], p["honest_ppm"]])
        == canonical([64, 480, 977250]),
        "fixed risks",
    )
    check.enclosure(p["geometry"], LIMIT)
    ensure(p["geometry"]["period_ps"] == 4000000, "slot period")
    box, axis, age = inputs(p["model"])
    if p["symmetric"] is not None:
        comparison(p["symmetric"], box, axis, p["model"]["horizon"])
    if p["exclusion"] is not None:
        point = stationary(p["exclusion"], box)
        ensure(
            no_power(point, axis, age, p["model"]["horizon"]) and p["policy"] is None,
            "exclusion failed",
        )
    if p["policy"] is not None:
        return power(p["policy"], box, axis, age, p["model"])
    return None


def evidence(p, pin, source, *, timed=False):
    """Reconstruct the first eligible crossing on an exact ordered prefix.

    The design proof is checked too. The binary observations do not establish
    the honest law, its transfer to a device, or a physical security premise.
    """
    menu = verify(p, pin)
    ensure(menu is not None, "no executable policy")
    ticks, price = menu
    model = p["model"]
    block = model["packet"]
    depth = p["policy"]["streak"]
    lanes = model["lag"] if depth else 1
    polarity = p["policy"]["polarity"]
    orient = polarity * p["policy"]["order"]
    remember = [[] for _ in range(lanes)]
    full = hashlib.sha256()
    choices = hashlib.sha256()
    count = score = active = 0
    hit = False
    taken = block * (38 if timed else 1)
    while count < model["horizon"] and not hit:
        data = bytearray()
        while len(data) < taken:
            chunk = source.read(taken - len(data))
            ensure(chunk and len(chunk) <= taken - len(data), "truncated input")
            data.extend(chunk)
        raw = bytes(data)
        full.update(raw)
        cells = (
            gated(raw, count, p["geometry"]["gates_ps"])
            if timed
            else raw.translate(DECODE)
        )
        actions = bytearray()
        for j in cells:
            ensure(0 <= j < 32, "invalid cell")
            lane = remember[count % lanes]
            bet = 1 if not depth else 0
            if depth and len(lane) == depth:
                forecast = lane[-1]
                if forecast and all(
                    earlier == forecast * polarity**offset
                    for offset, earlier in enumerate(reversed(lane))
                ):
                    bet = orient * forecast
            actions.append(bet + 1)
            if bet:
                active += 1
                score += ticks[j if bet > 0 else flip(j)]
            # Update only after using the table for the current slot.
            if depth:
                if len(lane) == depth:
                    lane.pop(0)
                lane.append((0, 1, -1, 0)[j // 8])
            count += 1
        ensure(len(actions) == block, "packet size")
        choices.update(actions)
        hit = score - BUDGET * price >= GATE
    ensure(source.read(1) == b"", "additional bytes after terminal prefix")
    return {
        "schema": "broadcast-prefix/1",
        "kind": "timed-replay" if timed else "packed-replay",
        "pin": pin,
        "raw_sha256": full.hexdigest(),
        "actions_sha256": choices.hexdigest(),
        "status": "CROSSING" if hit else "TIMEOUT",
        "active": active,
        "consumed": count,
        "unit": UNIT,
        "lower_log_ticks": score,
        "debit_upper_ticks": BUDGET * price,
        "threshold_upper_ticks": GATE,
        "risk_denominator": 2**64,
        "budget": BUDGET,
        "plan": p,
        "physical_verified": False,
        "enclosure": check.enclosure(p["geometry"], count),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("design", type=Path)
    cli.add_argument("--pin", help="expected digest from an independent source")
    cli.add_argument(
        "--pilot", type=Path, help="complete original pilot for an ordered-pilot design"
    )
    cli.add_argument("--prefix", type=Path, help="exact consumed prefix for a decision")
    cli.add_argument("--certificate", type=Path)
    cli.add_argument("--require-crossing", action="store_true")
    opt = cli.parse_args()
    p, raw = check.single(opt.design)
    learned = type(p) is dict and p.get("schema") == "ordered-pilot/1"
    if opt.pilot:
        from scripts.pilot_reader import verify as check_pilot

        ensure(learned, "no learned policy")
        with opt.pilot.open("rb") as f:
            check_pilot(p, f)
        print("CHECKED full chronological pilot and selection")
    elif learned:
        print("Compact statistics only. Add --pilot FILE to check raw selection.")
    if opt.prefix or opt.certificate or opt.require_crossing:
        ensure(
            opt.prefix and opt.certificate and opt.pin,
            "supply --pin, --prefix and --certificate",
        )
        value, receipt = check.single(opt.certificate)
        with opt.prefix.open("rb") as f:
            expected = evidence(p, opt.pin, f, timed=value["kind"] == "timed-replay")
        ensure(canonical(expected) == receipt, "decision differs")
        ensure(
            not opt.require_crossing or expected["status"] == "CROSSING", "no crossing"
        )
        print("CHECKED replay", expected["status"], expected["consumed"], "slots")
    else:
        verify(p, opt.pin)
        if learned:
            if p["forecast"]["slots"]:
                print(
                    "CHECKED conditional forecast",
                    p["forecast"]["slots"],
                    "slots. Requires transfer. Calibration risk 1%, future miss risk 1.275%.",
                )
            else:
                print("INCONCLUSIVE. No supported acquisition deadline.")
        elif p["policy"]:
            print("CHECKED conditional 97.725% deadline", p["policy"]["slots"], "slots")
        elif p["exclusion"]:
            print(
                "CHECKED obstruction to a uniform guarantee for delayed calibrated products"
            )
        else:
            print(
                "INCONCLUSIVE. This search returned no certified deadline or obstruction."
            )
        if not learned and p["symmetric"]:
            print(
                "Current-symmetric calibrated products cannot guarantee the target through",
                p["symmetric"]["through"],
                "slots.",
            )
        print("Design SHA-256", sha(raw))
    print("Physical premises, input custody and the model remain unverified.")


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        IndexError,
        ArithmeticError,
        RecursionError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
