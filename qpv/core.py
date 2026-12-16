"""Integer scoring for binary Bell traces. Only the predictor is trained."""

import json
import re
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, localcontext
from functools import lru_cache
from hashlib import sha256
from itertools import product

UNIT = 10**15  # natural-log ticks
SCALE = 10**10  # integer diagonal factors
C = 299792458  # picometres per picosecond
ASSUMPTIONS = [
    "Kavuri-v2-II-VB-VE-finite-dimensional-relativistic-circuit",
    "stationary-frame-survey-clock-envelopes-local-gates-and-trial-order",
    "isolated-verifiers-including-Aprime-and-authenticated-records",
    "fresh-mutually-independent-uniform-X-U-V-independent-of-state-and-history",
    "source-and-memory-in-standard-robustness-cut-QAprime-JA-vs-JB-at-M_in",
    "pathwise-conditional-sum-per-attempt-including-all-scored-trials",
    "precommitted-policy-calibration-and-nonrollback-attempt-allocation",
    "complete-ordered-slots-no-postselection-late-absent-invalid-reply-to-zero",
    "direct-target-inputs-routed-consistently-before-cut-and-removal",
]
CLAIM = "reject-all-scored-diamonds-removable-Eq21-conditional-on-assumptions"
# Dense index order x + 2*y + 4*a + 8*zA + 16*zB, with y=u xor v.
INDEX = bytes(
    (b & 1) | ((b ^ (b >> 1)) & 2) | ((b >> 1) & 28) if b < 64 else 255
    for b in range(256)
)


def require(test, message):
    if not test:
        raise ValueError(message)


def wire(obj):
    return (
        json.dumps(
            obj,
            sort_keys=True,
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("ascii")
        + b"\n"
    )


def parse(line):
    require(0 < len(line) <= 65536, "missing/oversized record")
    obj = json.loads(line.decode("ascii"))
    require(wire(obj) == line, "expected canonical one-line JSON")
    return obj


def digest(data):
    return sha256(data).hexdigest()


def ints(xs, n, low, high):
    return (
        type(xs) is list
        and len(xs) == n
        and all(type(x) is int and low <= x <= high for x in xs)
    )


def ceiling(n, d):
    return -(-n // d)


@lru_cache(maxsize=16384)
def log_tick(n, d, up=False):
    """Enclose log(n/d) using correctly rounded Decimal.ln and adjacent floats."""
    if n == d:
        return 0
    with localcontext() as ctx:
        ctx.prec = 70
        adjacent = ctx.next_plus if up else ctx.next_minus
        q = adjacent(Decimal(n) / Decimal(d))
        y = adjacent(q.ln()) * UNIT
        return int(y.to_integral_value(rounding=ROUND_CEILING if up else ROUND_FLOOR))


def table(diag, extension):
    require(ints(diag, 16, SCALE // 2, SCALE * 3 // 2), "factor range")
    require(extension in ("range", "floor", "constant", "constant_ns"), "extension")
    logs, c = _compiled(tuple(diag), extension)
    return list(logs), c


@lru_cache(maxsize=8192)
def _compiled(values, extension):
    """F is row major with columns a+2*z. Returns log ticks and a slope ceiling."""
    diag = list(values)

    def f(row, a, z):
        return diag[4 * row + a + 2 * z]

    local = [
        sum(f(x + 2 * y, v[x], v[2 + y]) for x, y in product(range(2), repeat=2))
        for v in product(range(2), repeat=4)
    ]
    # Numerators below are in units of 1/(4*SCALE) until normalization.
    upper = max(local)
    k4 = min(
        sum(
            min(f(x + 2 * y, a, 0) + f(x + 2 * y, a, 1) for a in range(2))
            for x in range(2)
        )
        for y in range(2)
    )
    weights = []
    for j in range(32):
        row, a, u, v = j % 4, (j >> 2) & 1, (j >> 3) & 1, j >> 4
        w = 2 * (f(row, a, u) + f(row, a, v))
        weights.append(k4 if extension in ("constant", "constant_ns") and u != v else w)
    lower4 = (
        4 * min(local)
        if extension == "range"
        else sum(min(weights[r::4]) for r in range(4))
    )
    low8 = 2 * lower4
    if extension == "constant_ns":
        # Couple hypothetical A' outputs for x=0,1 at a fixed y given the reply pair.
        # Minimize over the common A' marginals. See docs/soundness.md.
        cost = [
            [
                min(
                    weights[2 * y + 4 * i + 8 * v] + weights[2 * y + 1 + 4 * j + 8 * v]
                    for v in range(4)
                )
                for i, j in product(range(2), repeat=2)
            ]
            for y in range(2)
        ]
        corners = [2 * (a + b) for a, b in zip(*cost, strict=True)]
        centre = sum(min(row[0] + row[3], row[1] + row[2]) for row in cost)
        low8 = min(centre, *corners)
    return (
        [log_tick(w, upper) for w in weights],
        ceiling((8 * upper - low8) * UNIT, 8 * upper),
    )


def histogram(data):
    collapsed = data.translate(INDEX)
    require(255 not in collapsed, "invalid packed slot")
    return [collapsed.count(i) for i in range(32)]


def geometry(p, n):
    """D is an axial range, each time is a conservative bound. Work in ps and pm."""
    g = p["geometry"]
    require(
        set(g)
        == {
            "d_mm",
            "aprime_min_mm",
            "gates_ps",
            "epoch",
            "t0_ps",
            "offset_ps",
            "drift_ppb",
            "period_ps",
            "target_mm",
            "window_ps",
        },
        "geometry schema",
    )
    require(
        ints(g["d_mm"], 2, 1, 10**9)
        and ints(g["gates_ps"], 6, 0, 10**12)
        and ints(g["target_mm"], 3, -(10**10), 10**10)
        and ints(g["window_ps"], 2, -(10**30), 10**30),
        "geometry units",
    )
    require(
        ints(
            [g[k] for k in ("aprime_min_mm", "period_ps", "offset_ps", "drift_ppb")],
            4,
            0,
            10**12,
        )
        and type(g["t0_ps"]) is int
        and abs(g["t0_ps"]) < 10**30
        and type(g["epoch"]) is str
        and re.fullmatch(r"[\w.:-]{1,80}", g["epoch"], re.ASCII),
        "clock schema",
    )
    a, b, A, B, x0, x1 = g["gates_ps"]
    d, e = (x * 10**9 for x in g["d_mm"])
    P = g["period_ps"]
    require(
        n > 0
        and 0 < d <= e
        and a < A
        and b < B
        and x0 <= x1
        and min(A - b, B - a) * C >= e
        and (A - a + B - b) * C >= 2 * e,
        "empty diamond or inconsistent station bounds",
    )
    require(
        g["aprime_min_mm"] * 10**9 > C * max(x1 - b, B - x0, 0),
        "Aprime interval lacks strict separation from B",
    )
    require(
        g["drift_ppb"] <= 10**6
        and P * (10**9 - g["drift_ppb"]) > (max(A, B, x1) - min(a, b, x0)) * 10**9,
        "trial overlap",
    )
    L = min(A - b, B - a) * C
    # Projection of cones in a frame based at A. B lies on the positive x-axis.
    from math import isqrt

    lo = max(-C * (A - a), 2 * d - C * (B - b), d - L) // (2 * 10**9)
    hi = ceiling(min(C * (A - a), 2 * e + C * (B - b), e + L), 2 * 10**9)
    minor = isqrt(L * L - d * d)
    radial = ceiling(
        min(C * (A - a), C * (B - b), minor + int(minor * minor != L * L - d * d)),
        2 * 10**9,
    )
    # Lower and upper times bracket the union over slots, including epoch drift.
    dt = (n - 1) * P
    pad = g["offset_ps"] + ceiling(dt * g["drift_ppb"], 10**9)
    first = g["t0_ps"] - pad + max(a, b, ((a + b) * C + d) // (2 * C))
    last = g["t0_ps"] + pad + dt + min(A, B, ceiling((A + B) * C - d, 2 * C))
    l, h, r = g["target_mm"]
    w, t = g["window_ps"]
    require(
        l <= lo <= hi <= h and r >= radial and w <= first <= last <= t,
        "outside precommitted target or window",
    )
    return {
        "axial_mm": [lo, hi],
        "radius_mm": radial,
        "window_ps": [first, last],
        "slot_count": n,
        "slot_stride_ps": P,
        "epoch_slack_ps": pad,
    }


def validate(plan):
    require(
        type(plan) is dict
        and set(plan)
        == set(
            "version job source source_sha256 evidence arm schedule extension candidates prior "
            "block expected_slots attempt slots geometry assumptions claim".split()
        ),
        "plan schema",
    )
    require(
        plan["version"] == "bell-xor/2"
        and plan["assumptions"] == ASSUMPTIONS
        and plan["claim"] == CLAIM,
        "unknown trust model",
    )
    for k in ("job", "source"):
        require(
            type(plan[k]) is str and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", plan[k]), k
        )
    require(
        type(plan["source_sha256"]) is str
        and re.fullmatch("[a-f0-9]{64}", plan["source_sha256"]),
        "source digest",
    )
    require(
        plan["evidence"]
        in (
            "simulation",
            "two-party-surrogate",
            "binned-replay",
            "packed-replay",
            "laboratory",
            "timed-lab",
        )
        and plan["arm"] in ("basic", "bounded"),
        "unsupported experiment",
    )
    require(plan["schedule"] in ("endpoint", "anytime", "adaptive"), "schedule")
    require(
        ints([plan["block"]], 1, 1, 15000000)
        and ints([plan["slots"]], 1, 1, 64)
        and ints([plan["attempt"]], 1, 1, plan["slots"])
        and plan["slots"].bit_count() == 1,
        "attempt or block",
    )
    require(
        type(plan["candidates"]) is list
        and 1 <= len(plan["candidates"]) <= 12
        and (plan["schedule"] == "adaptive" or len(plan["candidates"]) == 1)
        and ints(plan["prior"], 32, 0, 10**11),
        "calibration",
    )
    n = 30000000 if plan["arm"] == "basic" else 60000000
    require(ints([plan["expected_slots"]], 1, 1, n), "availability")
    geometry(plan, n)
    return n, [table(f, plan["extension"]) for f in plan["candidates"]]


def dot(a, b):
    return sum(i * j for i, j in zip(a, b))


class Stream:
    """Precommit each choice before requesting another frame. No end-of-file bet."""

    def __init__(self, p):
        self.limit, self.menu = validate(p)
        self.expected = p["expected_slots"]
        self.p = p
        self.budget = 480 if p["arm"] == "bounded" else 0
        self.cut = (63 + p["slots"].bit_length()) * log_tick(2, 1, True)
        self.history = p["prior"][:]
        self.score = self.slope = self.n = self.frames = 0
        self.chain = sha256(b"bell-xor/2\0" + wire(p))
        self.accepted = False
        self.short = False

    def next_choice(self):
        if len(self.menu) == 1:
            return 0
        # Penalize a steeper candidate on the remaining run. Entire past retained.
        total = sum(self.history)

        def utility(j):
            logs, c = self.menu[j]
            return dot(self.history, logs) * self.limit - total * self.budget * max(
                self.slope, c
            )

        return max(range(len(self.menu)), key=utility)

    def take(self, counts, raw_hash, choice):
        require(
            not self.accepted and not self.short and self.n < self.expected, "past stop"
        )
        require(
            ints(counts, 32, 0, self.p["block"]) and choice == self.next_choice(),
            "counts or choice",
        )
        m = sum(counts)
        want = min(self.p["block"], self.expected - self.n)
        require(0 < m <= want, "wrong frame size")
        packed = self.p["evidence"] in ("packed-replay", "laboratory", "timed-lab")
        require(
            (
                packed
                and type(raw_hash) is str
                and re.fullmatch("[0-9a-f]{64}", raw_hash)
            )
            or (not packed and raw_hash is None),
            "provenance",
        )
        record = {
            "first": self.n,
            "counts": counts,
            "choice": choice,
            "packed_sha256": raw_hash,
        }
        self.chain.update(wire(record))
        logs, c = self.menu[choice]
        self.score += dot(counts, logs)
        self.slope = max(self.slope, c)
        self.history = [u + v for u, v in zip(self.history, counts)]
        self.n += m
        self.frames += 1
        self.short = m < want
        look = self.p["schedule"] != "endpoint" or self.n == self.expected
        self.accepted = (
            not self.short
            and look
            and self.score - self.budget * self.slope >= self.cut
        )
        return record

    def finish(self):
        require(self.n > 0, "no data")
        accepted = self.accepted
        reason = (
            "threshold"
            if accepted
            else "scheduled-end"
            if self.n == self.expected
            else "premature-eof"
        )
        return {
            "reason": reason,
            "plan": self.p,
            "plan_sha256": digest(wire(self.p)),
            "chain_sha256": self.chain.hexdigest(),
            "frames": self.frames,
            "status": "CROSSING" if accepted else "TIMEOUT",
            "consumed": self.n,
            "nominal_n": self.limit,
            "max_total_standard_robustness": self.budget,
            "max_slope_ticks": self.slope,
            "log_lower_ticks": self.score,
            "debit_upper_ticks": self.slope * self.budget,
            "unit": UNIT,
            "risk_denominator": (1 << 64) * self.p["slots"],
            "threshold_upper_ticks": self.cut,
            "enclosure": geometry(self.p, self.n),
        }


def packed_frames(src, p):
    n = p["expected_slots"]
    while n:
        size = min(n, p["block"])
        buf = bytearray()
        while len(buf) < size:
            part = src.read(size - len(buf))
            if not part:
                break
            buf.extend(part)
        if not buf:
            return
        yield histogram(buf), digest(buf)
        n -= len(buf)
        if len(buf) < size:
            return


def verify(p, frames, sink):
    stream = Stream(p)
    it = iter(frames)
    while stream.n < stream.expected and not stream.accepted and not stream.short:
        choice = stream.next_choice()
        item = next(it, None)
        if item is None:
            break
        sink.write(wire(stream.take(*item, choice)))
    return stream.finish()
