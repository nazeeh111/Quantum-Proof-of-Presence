"""Search for short, certifiable broadcast decisions. Floats propose, integers decide."""

import argparse
import json
import math
import sys
from fractions import Fraction as F
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import channel_check as reader
from qpv import core
from qpv.core import require, wire
from qpv.design import GATES
from scripts import memory_math as base
from scripts import ports

KEYS = ("high", "low", "visibility", "rho")
DEMO = {
    "finite": ("63/64", "1173/2048", "63/64", "9/16", "1/5", 1),
    "cutoff": ("63/64", "1/2", "63/64", "9/16", "1/5", 1),
    "stale": ("63/64", "1/2", "63/64", "9/16", "1/5", 2),
    "drift": ("0.98:0.995", "0.54:0.56", "0.98:0.99", "0.65:0.85", "1/5", 1),
    "reverse": ("0.99", "0.5", "0.995", "-0.92:-0.85", "1/4", 1),
    "symmetric": ("0.94", "0.94", "0.95", "0", "2/5", 1),
    "fog": (".95:.99", ".4:.55", ".91:.98", ".1:.6", "1/5", 1),
}
VUNIT = 10**17
ROOT_GRID = 10**18
DEC = 10**10
UNIT = 10**15
TARGET = F(3909, 4000)
HIT = 64 * core.log_tick(2, 1, True)
SWAPPED = [base.swap(j) for j in range(32)]
LABELS = [(j // 8 % 2) - (j // 16) for j in range(32)]


def arg(value):
    text = str(value)
    require(
        0 < len(text) <= 35 and all(c in "0123456789./-+" for c in text),
        "use decimals or fractions",
    )
    return F(text)


def interval(value):
    pair = list(map(arg, str(value).split(":")))
    require(1 <= len(pair) <= 2, "use lower:upper")
    return [str(pair[0]), str(pair[-1])]


def model(case="finite", **settings):
    high, low, visibility, rho, tangent, lag = DEMO[case]
    spec = {
        k: interval(settings.get(k, v))
        for k, v in zip(KEYS, (high, low, visibility, rho), strict=True)
    }
    spec.update(
        tangent=str(arg(settings.get("tangent", tangent))),
        lag=settings.get("lag", lag),
        packet=settings.get("packet", 12500),
        horizon=settings.get("horizon", 60_000_000),
    )
    if settings.get("coupled", False):
        spec["coupling"] = "all"
    reader.inputs(spec)
    return spec


def corners(spec):
    return list(product(*(sorted({F(x) for x in spec[k]}) for k in KEYS)))


def axes(spec):
    t = F(spec["tangent"])
    return (1 - t * t) / (1 + t * t), 2 * t / (1 + t * t)


def distribution(h, l, v, axis, both=None):
    p = [F()] * 32
    for x, y, z, a, b, c in product((0, 1), repeat=6):
        strength = v * axis[y]
        penalty = (-1) ** (a ^ z ^ (x * y))
        prob = (1 + penalty * strength) / 16
        prob *= (h * z if b else 1 - h * z) * (l * z if c else 1 - l * z)
        if both is not None and z:
            prob += (1 + penalty * strength) / 16 * (both - h * l) * (-1) ** (b + c)
        p[base.index(x, y, a, b, c)] += prob
    require(sum(p) == 1 and min(p) >= 0, "source normalization")
    return p


def mix(p, bias):
    return [(p[j] * (1 + bias) + p[SWAPPED[j]] * (1 - bias)) / 2 for j in range(32)]


def upper(point, axis, d, n):
    """Signed CHSH half-sum at the bias required to pay the complete budget."""
    h, l, v, r = point
    mu = v * sum(axis) * (h + l) / 2
    c = v * abs(axis[0] - axis[1]) * (h - l) / 2
    r = abs(r)
    limit = 1 + F(960, n)
    if mu > limit:
        return False
    if not c or not r:
        return True
    delta = (h - l) / (h + l - 2 * h * l)
    x = (limit - mu) / (c * r ** (d - 1))
    return r * (x + delta) <= x * (1 + x * delta)


def nuisance(p, average, ridge=F()):
    """Residual on the orthogonal complement of the affine equalities."""
    f = [base.features(j)[2 if average else 0] for j in range(32)]
    basis = [[1, *base.features(j)[3 if average else 1]] for j in range(32)]
    cols = list(zip(*basis, strict=True))

    def inner(x, y):
        return sum(q * a * b for q, a, b in zip(p, x, y, strict=True))

    beta = base.solve(
        [
            [inner(x, y) + ridge * (i == j) for j, y in enumerate(cols)] + [inner(x, f)]
            for i, x in enumerate(cols)
        ]
    )
    residual = [z - base.dot(beta, row) for z, row in zip(f, basis, strict=True)]
    return f, basis, beta, residual


def sym_bound(spec, axis):
    h, l, v, r = (F(spec[k][0]) for k in KEYS)
    member = list(map(str, (h, l, v, r)))
    n = spec["horizon"]
    main = v * (h + l) * sum(axis) / 2
    if main <= 1 + F(960, n):
        return {"point": member, "through": n, "q": None}
    p = mix(distribution(h, l, v, axis), F())
    choices = [mix(distribution(h, l, v / main, axis), F())]
    if min(p) > 0:
        f, _, _, res = nuisance(p, True)
        scale = base.dot(p, f) / sum(pi * u * u for pi, u in zip(p, res, strict=True))
        q = [pi * (1 - scale * u) for pi, u in zip(p, res, strict=True)]
        if (
            min(q) > 0
            and max(
                max(row.values()) for row in base.port_geometry.chsh([4 * x for x in q])
            )
            <= 2
        ):
            choices.append(q)
    candidate = None
    for q in choices:
        if any(
            max(x.denominator.bit_length(), x.numerator.bit_length()) > 2048 for x in q
        ):
            continue
        # Round each KL contribution outward in the proposal as well.
        d = sum(
            math.ceil(10**22 * a * reader.log_bounds(a / b)[1])
            for a, b in zip(p, q, strict=True)
            if a
        )
        if d > 0:
            end = min(n, 43_240 * 10**19 // d)
            if not candidate or end > candidate["through"]:
                candidate = {"point": member, "q": list(map(str, q)), "through": end}
    return candidate


def model_guess(point, axis, d, k):
    h, l, v, r = point
    delta = (h - l) / (h + l - 2 * h * l) if h != l else F()
    size = F()
    for _ in range(k):
        size = abs(r) ** d * (size + delta) / (1 + size * delta)
    bias = size if axis[0] >= axis[1] else -size
    return mix(distribution(h, l, v, axis), bias)


def propose(points, axis, d, k):
    """Choose candidate shapes on design laws only. Integer offsets preserve the face."""
    laws = [model_guess(t, axis, d, k) for t in points]
    direction = [base.features(j)[2 if k == 0 else 0] for j in range(32)]
    weights = min(laws, key=lambda p: base.dot(p, direction))
    edge = base.dot(weights, direction)
    if edge <= 0:
        return
    f, basis, beta, _ = nuisance(weights, k == 0, F(1, 10**10))
    for include in (True, False):
        rounded = [0] + [round(b * 10000) if include else 0 for b in beta[1:]]
        values = [
            int(20000 * z - 2 * base.dot(row, rounded))
            for row, z in zip(basis, f, strict=True)
        ]
        second = sum(
            float(p) * (v / 20000) ** 2 for p, v in zip(weights, values, strict=True)
        )
        max_c = DEC // (2 * max(map(abs, values)))
        rate = min(max_c, float(edge) / max(second, 1e-12) * 500000)
        for c in sorted(
            {
                min(max_c, max(1, round(rate * j / 16)))
                for j in (6, 8, 10, 12, 14, 16, 20)
            }
        ):
            table = tuple(DEC + c * v for v in values)
            if min(table) >= DEC // 2 and max(table) <= 3 * DEC // 2 and c:
                yield table, c


def correlation(spec, d):
    lo, hi = map(F, spec["rho"])
    center = (hi + lo) / 2
    radius = (hi - lo) / 2 * sum(abs(center) ** i for i in range(d))
    return (center**d - radius, center**d + radius)


def process(points, axis, age, spec):
    laws = []
    if spec.get("coupling") == "all":
        high, low, visibility = [tuple(map(F, spec[k])) for k in KEYS[:3]]
        pairs = set(product(high, low))
        for h in high:
            if low[0] <= 1 - h <= low[1]:
                pairs.add((h, 1 - h))
        for l in low:
            if high[0] <= 1 - l <= high[1]:
                pairs.add((1 - l, l))
        # Only the lower face has a bend along h+l=1. The upper face
        # p11=l is flat since the intervals ensure h>=l everywhere.
        support = {(h, l, max(F(), h + l - 1)) for h, l in pairs}
        support.update((h, l, l) for h, l in product(high, low))
        for (h, l, joint), v in sorted(product(support, set(visibility))):
            laws.append(distribution(h, l, v, axis, joint))
    else:
        for h, l, v in sorted({p[:3] for p in points}):
            laws.append(distribution(h, l, v, axis))
    return laws, correlation(spec, age)


def weighted(sources, values, exact):
    # For each corner sum over emissions having the same next observation.
    out = []
    for p in sources:
        masses = [[0] * 3 for _ in range(3)]
        for j in range(32):
            w = p[j] if exact else float(p[j])
            idx = 1 + LABELS[j]
            masses[0][idx] += w
            masses[1][idx] += w * values[j]
            masses[2][idx] += w * values[SWAPPED[j]]
        out.append(masses)
    return out


def maps(k, polarity, order):
    paths = []
    for last in range(-k, k + 1):
        entries = []
        for sign in (1, -1):
            predicted = last * sign * polarity
            code = (
                1
                if k == 0
                else 0
                if abs(last) < k
                else 1
                if predicted * order > 0
                else 2
            )
            run = min(abs(last) + 1, k)
            left = run if predicted < 0 else min(1, k)
            right = run if predicted > 0 else min(1, k)
            entries.append((code, k - left, k, k + right))
        paths.append(entries)
    return paths


def image(vector, masses, interval, paths):
    new = []
    for row in paths:
        terms = []
        for code, left, middle, right in row:
            a, b, c = vector[left], vector[middle], vector[right]
            terms.append(
                max(
                    x * a + y * b + z * c for x, y, z in (item[code] for item in masses)
                )
            )
        s, t = terms
        new.append((s + t + (s - t) * (interval[1] if s >= t else interval[0])) / 2)
    return new


def ranking(spec):
    """Approximation orders the search only. No floating estimate is exported."""
    axis = axes(spec)
    d = spec["lag"]
    points = corners(spec)
    offers = []
    for k in range(5):
        lanes = d if k else 1
        src, lag = process(points, axis, lanes, spec)
        polarity = -1 if k and sum(lag) < 0 else 1
        order = 1 if not k or axis[0] >= axis[1] else -1
        paths = maps(k, polarity, order)
        lagf = tuple(map(float, lag))
        for table, c in propose(points, axis, lanes, k):
            for degree in (1, 2, 3, 4, 6, 8, 12):
                tilted = [(DEC / x) ** (1 / degree) for x in table]
                rows = weighted(src, tilted, False)
                vector = [1.0] * (2 * k + 1)
                for _ in range(13):
                    it = image(vector, rows, lagf, paths)
                    vector = [w / it[k] for w in it]
                rate = max(
                    a / b
                    for a, b in zip(
                        image(vector, rows, lagf, paths), vector, strict=True
                    )
                )
                if rate >= 1 or min(vector) <= 0 or max(vector) > 1000:
                    continue
                est = (
                    (64 * math.log(2) + 480 * c / 500000) / degree
                    + lanes * (1 / min(vector) - 1 - math.log(0.02275))
                ) / (1 - rate)
                if est <= 1.05 * spec["horizon"]:
                    offers.append(
                        (
                            est,
                            (
                                k,
                                polarity,
                                order,
                                table,
                                degree,
                                tuple(round(x * VUNIT) for x in vector),
                            ),
                        )
                    )
    return sorted(offers)


def certify(spec, item):
    k, polarity, order, table, m, vec = item
    lanes = spec["lag"] if k else 1
    _, slope = ports.table(list(table))
    laws, intervals = process(corners(spec), axes(spec), lanes, spec)
    roots = [base.inv_root(F(w, DEC), m) for w in table]
    values = image(
        vec, weighted(laws, roots, True), intervals, maps(k, polarity, order)
    )
    factor = max(u / v for u, v in zip(values, vec, strict=True))
    r = math.ceil(factor * ROOT_GRID)
    progress = F(ROOT_GRID - r, ROOT_GRID) - F(1, UNIT * m)
    if progress <= 0:
        return None
    # A rational lower bound on log(0.02275), intentionally rounded down.
    overhead = F(HIT + 480 * slope, UNIT * m) + lanes * (
        F(vec[k], min(vec)) - 1 + F(37833, 10000)
    )
    n = math.ceil(overhead / (spec["packet"] * progress)) * spec["packet"]
    if n > spec["horizon"]:
        return None
    return {
        "streak": k,
        "polarity": polarity,
        "order": order,
        "table": list(table),
        "degree": m,
        "vector": list(vec),
        "rate": r,
        "slots": n,
    }


def propose_design(spec):
    bounds, axis, d = reader.inputs(spec)
    points = corners(spec)
    if bounds[3][0] < 0 < bounds[3][1]:
        points.extend([(*a[:3], F()) for a in corners(spec)])
    example = next((t for t in points if upper(t, axis, d, spec["horizon"])), None)
    plan = {
        "schema": "broadcast-design/1",
        "scope": reader.SCOPE,
        "risk_bits": 64,
        "budget": 480,
        "honest_ppm": 977250,
        "model": spec,
        "geometry": dict(GATES),
        "assumptions": list(core.ASSUMPTIONS),
        "exclusion": list(map(str, example)) if example else None,
        "symmetric": sym_bound(spec, axis),
        "policy": None,
    }
    if not example:
        for _, item in ranking(spec):
            policy = certify(spec, item)
            if policy:
                plan["policy"] = policy
                break
    reader.verify(plan)
    return plan


class Simulator:
    """Generate a member of the proposed interval box using discrete exact ratios.

    This is a reproducible scenario, conditional on pseudorandom bits. It is
    neither calibration nor an assumption for soundness.
    """

    def __init__(self, spec, seed):
        import random

        self.random = random.Random(seed)
        self.state = self.random.getrandbits(1)
        self.position = 0
        h, l, v, r = (sum(map(F, spec[k])) / 2 for k in KEYS)
        self.flip = self.coin((1 - r) / 2)
        self.error = [self.coin((1 - v * t) / 2) for t in axes(spec)]
        self.drop = [self.coin(h), self.coin(l)]

    def coin(self, p):
        n, d = p.numerator, p.denominator
        rng = self.random.randrange
        return lambda: rng(d) < n

    def read(self, n):
        out = bytearray(n)
        for i in range(n):
            if self.position and self.flip():
                self.state ^= 1
            code = self.random.getrandbits(4)
            z = code >> 3
            y = ((code >> 1) ^ (code >> 2)) & 1
            a = z ^ (code & y) ^ self.error[y]()
            b = z and self.drop[self.state]()
            c = z and self.drop[1 - self.state]()
            out[i] = (code & 7) + 8 * a + 16 * b + 32 * c
            self.position += 1
        return bytes(out)


def issue(p, source, spool, *, timed=False):
    """Issuer uses bounded signed run lengths. The checker uses explicit history."""
    import hashlib

    from qpv import lab
    from scripts.advance import receive

    reader.verify(p)
    spec = p["model"]
    w = p["policy"]
    require(w is not None, "no certified policy")
    logs, charge = ports.table(w["table"])
    lag = spec["lag"]
    block = spec["packet"]
    depth = w["streak"]
    sign = w["polarity"]
    last = [0] * lag
    stream = hashlib.sha256()
    actions = hashlib.sha256()
    seen = score = active = 0
    hit = False
    compiled = {}
    for m in range(-depth, depth + 1):
        flag = (
            0
            if abs(m) < depth
            else 1
            if not depth
            else (1 if m > 0 else -1) * sign * w["order"]
        )
        a = []
        for j in range(32):
            obs = LABELS[j]
            streak = min(depth, 1 + abs(m)) if sign * obs * m > 0 else min(1, depth)
            a.append(
                (
                    obs * streak,
                    flag + 1,
                    logs[SWAPPED[j] if flag < 0 else j] if flag else 0,
                )
            )
        compiled[m] = a
    while seen < spec["horizon"]:
        raw = receive(source, block * (38 if timed else 1))
        cells = (lab.convert(raw, seen, p["geometry"]) if timed else raw).translate(
            core.INDEX
        )
        require(len(cells) == block and 255 not in cells, "packet format")
        require(spool.write(raw) == len(raw), "incomplete spool")
        stream.update(raw)
        codes = bytearray()
        for j in cells:
            lane = seen % lag
            last[lane], code, tick = compiled[last[lane]][j]
            codes.append(code)
            score += tick
            active += code != 1
            seen += 1
        actions.update(codes)
        hit = score >= HIT + 480 * charge
        if hit:
            break
    return {
        "schema": "broadcast-prefix/1",
        "kind": "timed-replay" if timed else "packed-replay",
        "pin": core.digest(wire(p)),
        "plan": p,
        "raw_sha256": stream.hexdigest(),
        "actions_sha256": actions.hexdigest(),
        "consumed": seen,
        "active": active,
        "status": "CROSSING" if hit else "TIMEOUT",
        "unit": UNIT,
        "debit_upper_ticks": 480 * charge,
        "lower_log_ticks": score,
        "threshold_upper_ticks": HIT,
        "budget": 480,
        "risk_denominator": 1 << 64,
        "physical_verified": False,
        "enclosure": core.geometry(p, seen),
    }


def seconds(slots):
    """Represent every 4 microsecond multiple exactly in decimal."""
    whole, rest = divmod(4 * slots, 1_000_000)
    return f"{whole}.{rest:06d}".rstrip("0").rstrip(".")


def why(p):
    if p["schema"] == "ordered-pilot/1":
        from scripts.pilot_plan import description

        return description(p)
    m = p["model"]
    label = " ".join(f"{key}=" + ":".join(dict.fromkeys(m[key])) for key in KEYS)
    out = [f"{label}   lag={m['lag']}   tangent={m['tangent']}"]
    out.append(
        "Allows every joint loss law consistent with the given marginals."
        if m.get("coupling")
        else "The two links have independent reception coins given the state and parameters."
    )
    w = p["policy"]
    if w:
        out.append(
            f"CERTIFIED   97.725% by {seconds(w['slots'])} s ({w['slots']:,} slots) under the specified law."
        )
        k = w["streak"]
        if k:
            s = "same" if w["polarity"] == 1 else "opposite"
            direction = (
                "the same port" if w["order"] * w["polarity"] == 1 else "the other port"
            )
            if k == 1:
                out.append(
                    f"Look back {m['lag']} slot"
                    + ("s." if m["lag"] != 1 else ".")
                    + " If just one port clicked, use it as a predictor."
                )
            else:
                pattern = "same" if w["polarity"] == 1 else "alternating"
                out.append(
                    f"Use the last {k} observations, spaced {m['lag']} slots apart, requiring single clicks on {pattern} ports."
                )
            out.append(
                "Predict that the last single click identifies the stronger port."
                if s == "same"
                else "Predict that the stronger port is opposite the last single click."
            )
            out.append(
                f"For parity zero use {direction} relative to the last single click. Keep every slot."
            )
        else:
            out.append(
                "Use the exchange-symmetric score on every slot. Memory is unnecessary for this bound."
            )
    elif p["exclusion"]:
        out.append(
            "RULED OUT   A uniform 97.725% guarantee is impossible for these delayed calibrated products."
        )
        out.append(
            "An admissible stationary counterexample has h, l, V and rho equal to "
            + ", ".join(p["exclusion"])
            + "."
        )
    else:
        out.append(
            "INCONCLUSIVE   No certified deadline within this horizon. No impossibility statement."
        )
    if p["symmetric"]:
        q = p["symmetric"]["through"]
        out.append(
            f"Current-symmetric calibrated products cannot guarantee this target by {seconds(q)} s ({q:,} slots)."
        )
        if w and w["slots"] < q < m["horizon"]:
            out.append(
                f"Any uniform symmetric deadline requires over {(100 * q // w['slots']) / 100:.2f}x the certified acquisition time."
            )
    out.append(
        "Conditional model only. 480 total robustness units, 2^-64 risk, 250 kHz, one attempt."
    )
    out.append("Design SHA-256  " + core.digest(wire(p)))
    return "\n".join(out)


def save(path, data):
    with path.open("xb") as f:
        f.write(data)


class Rewind:
    """Re-read only the issued prefix of a seekable source without a second copy."""

    def __init__(self, f):
        self.f = f
        self.length = 0

    def write(self, chunk):
        self.length += len(chunk)
        return len(chunk)

    def seek(self, position):
        require(position == 0, "rewind only")
        self.f.seek(0)
        self.left = self.length

    def read(self, n):
        data = self.f.read(min(self.left, n))
        self.left -= len(data)
        return data


def main():
    if sys.argv[1:2] == ["contrast"]:
        from scripts.visibility import start

        return start(sys.argv[2:])
    if sys.argv[1:2] == ["portfolio"]:
        from scripts.portfolio import start

        return start(sys.argv[2:])
    if sys.argv[1:2] == ["learn"]:
        from scripts.pilot_plan import start

        return start(sys.argv[2:])
    cli = argparse.ArgumentParser(
        prog="./channel",
        description="Design and verify a model-conditional Bell deadline. Use one value or a lower:upper interval.",
        allow_abbrev=False,
        epilog="Compare two visibility levels with ./channel contrast. For several possible models, try ./channel portfolio --demo. For an ordered pilot, run ./channel learn --demo. Example: ./channel --high 0.99 --low 0.50:0.53 --visibility 0.995 --rho=-0.95:-0.85 --lag 1",
    )
    choices = cli.add_mutually_exclusive_group()
    choices.add_argument(
        "--case", choices=DEMO, help="starting configuration (default finite)"
    )
    choices.add_argument(
        "--profile", type=Path, help="JSON model, using canonical fraction strings"
    )
    choices.add_argument(
        "--use", type=Path, help="check and use an existing design, with --pin"
    )
    for k, helptext in (
        ("high", "strong reception"),
        ("low", "weak reception"),
        ("visibility", "visibility"),
        ("rho", "signed one-slot persistence"),
    ):
        cli.add_argument("--" + k, help=helptext)
    cli.add_argument(
        "--tangent", help="tan of half the analyzer angle, between 0 and 1"
    )
    cli.add_argument(
        "--lag", type=int, help="accessible history delay in slots, 1 to 8"
    )
    cli.add_argument("--packet", type=int, help="slots per stopping look")
    cli.add_argument("--horizon", type=int, help="whole-packet horizon up to 60000000")
    cli.add_argument("--save", type=Path, help="write a verified design to a new path")
    cli.add_argument("--pin", help="expected SHA-256 from an independent registration")
    action = cli.add_mutually_exclusive_group()
    action.add_argument(
        "--simulate",
        action="store_true",
        help="stream one synthetic midpoint scenario and check its result",
    )
    action.add_argument(
        "--replay", type=Path, help="packed offline input, requires --use and --pin"
    )
    cli.add_argument(
        "--timed", action="store_true", help="38-byte input in replay mode"
    )
    cli.add_argument("--seed", type=int, default=2701)
    cli.add_argument(
        "--export",
        type=Path,
        help="new directory for the consumed prefix and certificate",
    )
    cli.add_argument(
        "--json", action="store_true", help="only print a canonical design"
    )
    cli.add_argument(
        "--coupled",
        action="store_true",
        help="require one guarantee over all joint erasure laws",
    )
    opt = cli.parse_args()
    settings = {
        k: getattr(opt, k)
        for k in (*KEYS, "tangent", "lag", "packet", "horizon")
        if getattr(opt, k) is not None
    }
    if opt.coupled:
        settings["coupled"] = True
    require(not (opt.use or opt.profile) or not settings, "overrides require a preset")
    require(bool(opt.use) == bool(opt.pin), "use --use with --pin")
    require(not opt.replay or opt.use, "replay needs a pinned design")
    require(not opt.timed or opt.replay, "timed input needs --replay")
    require(
        not opt.export or opt.simulate or opt.replay,
        "export needs a simulation or replay",
    )
    require(
        not opt.json or not (opt.simulate or opt.replay), "JSON output is for designs"
    )
    if opt.use:
        import check

        p = check.single(opt.use)[0]
        reader.verify(p, opt.pin)
        require(
            not opt.simulate or p["schema"] == "broadcast-design/1",
            "a learned plan has no generative model, supply --replay",
        )
    else:
        if opt.profile:
            spec = json.loads(opt.profile.read_bytes(), object_pairs_hook=unique)
        else:
            spec = model(opt.case or "finite", **settings)
        p = propose_design(spec)
    pin = core.digest(wire(p))
    if opt.save:
        save(opt.save, wire(p))
    if opt.json:
        sys.stdout.buffer.write(wire(p))
        return
    print(why(p), flush=True)
    if opt.simulate or opt.replay:
        import io
        from contextlib import ExitStack

        require(p["policy"], "no executable policy for these parameters")
        with ExitStack() as stack:
            src = (
                Simulator(p["model"], opt.seed)
                if opt.simulate
                else stack.enter_context(opt.replay.open("rb"))
            )
            if opt.export:
                opt.export.mkdir(mode=0o700)
                save(opt.export / "design.json", wire(p))
                spool = stack.enter_context((opt.export / "prefix.bin").open("x+b"))
            else:
                spool = io.BytesIO() if opt.simulate else Rewind(src)
            receipt = issue(p, src, spool, timed=opt.timed)
            spool.seek(0)
            expected = reader.evidence(p, pin, spool, timed=opt.timed)
            require(wire(receipt) == wire(expected), "independent reader disagrees")
            if opt.export:
                save(opt.export / "certificate.json", wire(expected))
            print(
                "CHECKED",
                "simulation" if opt.simulate else "replay",
                expected["status"],
                expected["consumed"],
                "slots",
            )
            print("Physical premises and input provenance require external evidence.")


def unique(pairs):
    out = dict(pairs)
    require(len(pairs) == len(out), "duplicate model field")
    return out


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        ArithmeticError,
        IndexError,
        RecursionError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
