"""Rigorous Fourier propagation for the paired whole-second crossing problem.

All polynomial products have integral coefficients. Decimal is only a fast
implementation of multiplication of nonnegative integers, with exactness
traps, guarded coefficient widths and no floating-point evaluation of a CDF.
See docs/paired-lead.md for bounds on the analytic and arithmetic errors.
"""

import decimal
import math
import sys
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import first_passage as fp
from scripts.edgeworth import TICK, exponential, req

RATE = 250_000
PERIOD = 192
LOW = -32
HIGH = 101
TERMS = 640
LARGEST = 10**12
WIDTH = Q(1, 10**8)
ORDER = 32
PI = 3141592653589793238462643383279
V = 10**30
U = 10**21
DEN = PERIOD * TICK
STEP = Q(4, 10**14)
PAD = Q(3, 10**9)
CUTOFF = 62
BASE = 10_000


def verify_constants(width=WIDTH):
    def arc(a):
        v = sum(Q((-1) ** k, (2 * k + 1) * a ** (2 * k + 1)) for k in range(24))
        return v, v + Q(1, 49 * a**49)

    a, b = arc(5)
    c, d = arc(239)
    req(PI < V * (16 * a - 4 * d) <= V * (16 * b - 4 * c) < PI + 1, "Machin interval")
    req(
        PI * 1000 > 3141 * V and V == fp.U and V < 2**33 * math.factorial(33),
        "constants",
    )
    req((128 * RATE) ** 2 < V, "fixed product tree")
    max_freq = Q(2 * (PI + 1) * TERMS, PERIOD * V)
    req(max_freq < 21, "frequency range")
    # After phase reduction, powering, averaging, smoothing and conversion.
    eps = Q(128 * RATE, V) + (max_freq * width) ** 4 / 24 + Q(2, V)
    req(eps * U < Q(1, 4) and 200 * U < V // 4, "coefficient error")


@lru_cache(maxsize=60000)
def cosine_loss(z):
    # Lower bound on (1-cos(z/BASE))*40320*BASE**8.
    t = z * z
    b = BASE**2
    return t * (20160 * b**3 - t * (1680 * b**2 - t * (56 * b - t)))


def band(p, ticks, largest=LARGEST):
    """Entire integer spectrum TERMS < j <= largest. No skipped frequencies."""
    req(len(p) == len(ticks) and min(p) > 0 and sum(p) == 1, "positive law")
    den = math.lcm(*(a.denominator for a in p))
    pairs = sorted(
        [
            (RATE * int(a * den) * int(b * den), abs(x - y))
            for (a, x), (b, y) in combinations(zip(p, ticks, strict=True), 2)
        ],
        reverse=True,
    )
    goal = CUTOFF * (40320 * BASE**8 * den**2)

    def valid(i, j):
        lower = 0
        for weight, b in pairs:
            left = (i * b) % DEN
            z = min(left, DEN - left - (j - i) * b)
            if z > 0:
                lower += weight * cosine_loss(z * 6282 * BASE // (1000 * DEN))
                if lower >= goal:
                    return True
        return False

    cursor = TERMS
    stack = [(TERMS + 1, largest)]
    intervals = 0
    while stack:
        i, j = stack.pop()
        if valid(i, j):
            req(i == cursor + 1 and i <= j, "frequency gap")
            cursor = j
            intervals += 1
        else:
            req(i < j, "unresolved frequency " + str(i))
            mid = (i + j) // 2
            stack.extend(((mid + 1, j), (i, mid)))
    req(cursor == largest, "end of band")
    return intervals


def budgets(p, ticks, *, width=WIDTH, largest=LARGEST):
    """Conservative inequalities in docs/paired-lead.md with exact rationals."""
    req(
        isinstance(width, Q) and width > 0 and type(largest) is int and largest > TERMS,
        "proof domain",
    )
    verify_constants(width)
    count = band(p, ticks, largest)
    ratio = Q(ORDER * PERIOD * V, 2 * PI * largest) / width
    # e^-62 with a positive Taylor lower bound on e.
    e = sum(Q(1, math.factorial(k)) for k in range(13))
    alias = 2 * largest * (e ** (-CUTOFF) + ratio**ORDER / (ORDER - 1))
    req(alias < Q(1, 10**14), "Fourier tail")
    for direction in (-1, 1):
        mgf = sum(
            a * exponential(Q(direction * t, TICK))[1]
            for a, t in zip(p, ticks, strict=True)
        )
        # One block of R iid increments and one smoothing variable.
        upper = (mgf - 1) * RATE + width
        req(upper < 1 and (direction == 1 or upper < 0), "exponential envelope")
    far = 2 / e ** (PERIOD - (HIGH - LOW) - 1)
    req(far < Q(1, 10**23) and e**LOW < Q(1, 10**13), "spatial tail")
    n = 2 * TERMS + 1
    rounding = Q(n * (5 * n + 8), U)
    req(rounding + 2 * (alias + far) < STEP, "one-step budget")
    # Average of <=240 pre-crossing laws, one injection and <=26 more steps.
    req((2 * 241 + 240 * (240 + 1 + 26 + 2)) * STEP + 3 * e**LOW < PAD, "total error")
    return {
        "intervals": count,
        "mode_limit": TERMS,
        "last_checked": largest,
        "tail_l1_upper_1e18": math.ceil(alias * 10**18),
        "step_upper_1e18": math.ceil(STEP * 10**18),
        "absolute_pad_ppb": int(10**9 * PAD),
    }


def phase(num, den):
    """exp(-2*pi*i*num/den), fixed point at V. Reduce modulo a full turn."""
    num %= den
    if 2 * num > den:
        num -= den
    a, b = -2 * PI * num, 8 * V * den
    req(2 * abs(a) <= b, "Taylor range")
    x, y = V, 0
    for j in range(32, 0, -1):
        x, y = V + (-a * y) // (b * j), (a * x) // (b * j)
    return fp.power((x, y), 8)


def kernel(p, ticks, k=TERMS, *, width=WIDTH):
    """Fourier probabilities including the quadratic smoothing correction."""
    den = math.lcm(*(a.denominator for a in p))
    atoms = [(int(m * den), t) for m, t in zip(p, ticks, strict=True)]
    out = []
    for j in range(k + 1):
        a = b = 0
        for mass, t in atoms:
            x, y = phase(j * t, DEN)
            a += mass * x
            b += mass * y
        pair = fp.power((a // den, b // den), RATE)
        adjust = 1 - (Q(2 * j * PI, PERIOD * V) * width) ** 2 / (6 * ORDER)
        scale = adjust * U / V
        out.append(tuple((x * scale.numerator) // scale.denominator for x in pair))
    req(out[0] == (U, 0), "transition mass")
    return out


def arc_mask(a, b, k):
    """Coefficients for restricting to [a,b), normalized by the period."""
    req(LOW <= a < b <= HIGH and k >= 0, "integration interval")
    if k == 0:
        return (math.floor(Q(b - a) * U / PERIOD), 0)
    a, b = Q(a), Q(b)
    x, y = phase(k * a.numerator, PERIOD * a.denominator)
    z, t = phase(k * b.numerator, PERIOD * b.denominator)
    return ((y - t) * U // (2 * k * PI), (z - x) * U // (2 * k * PI))


def reflect(z, k):
    return [(a, -b) for a, b in z[k:0:-1]] + list(z)


class Toeplitz:
    """Exact middle product. No carry reaches an adjacent decimal field.

    x and y are shifted by B so no input digits are negative. For the
    requested coefficients, every x occurs once. A rolling sum of the
    weights corrects the shift exactly.
    """

    FIELD = 48
    B = 5 * U

    def __init__(self, weights, order):
        k = order
        self.k = k
        n = 2 * k + 1
        req(
            len(weights) == 3 * k + 1
            and 4 * U < self.B
            and n * (self.B + 4 * U) ** 2 < 10**self.FIELD,
            "coefficient width",
        )
        self.mask = self.pack(weights)
        self.ctx = decimal.Context(
            prec=(5 * k + 1) * self.FIELD,
            traps=[
                decimal.Inexact,
                decimal.Rounded,
                decimal.InvalidOperation,
                decimal.Overflow,
                decimal.Underflow,
                decimal.Clamped,
            ],
        )
        total = sum(weights[:n]) + n * self.B
        self.bias = []
        for j in range(k + 1):
            if j:
                total += weights[n + j - 1] - weights[j - 1]
            self.bias.append(self.B * total)

    def pack(self, x):
        req(max(map(abs, x)) <= 4 * U, "outer coefficient")
        return decimal.Decimal(
            "".join(str(v + self.B).zfill(self.FIELD) for v in reversed(x))
        )

    def apply(self, values):
        k = self.k
        w = self.FIELD
        req(len(values) == 2 * k + 1, "convolution length")
        fixed = sum(values) * self.B
        z = self.ctx.multiply(self.mask, self.pack(values))
        data = format(z, "f").zfill(w * (5 * k + 1))
        req(len(data) == w * (5 * k + 1), "product width")
        return [
            int(data[(3 * k - i) * w : (3 * k - i + 1) * w]) - self.bias[i] - fixed
            for i in range(k + 1)
        ]


class Step:
    def __init__(self, transition, a, b):
        self.f = transition
        self.k = k = len(transition) - 1
        z = [arc_mask(a, b, j) for j in range(2 * k + 1)]
        mask = reflect(z, k)
        self.re = Toeplitz([x for x, y in mask], k)
        self.im = Toeplitz([y for x, y in mask], k)
        self.plus = Toeplitz([x + y for x, y in mask], k)

    def apply(self, measure):
        """One independent packet, followed by restriction to the selected arc."""
        x = []
        y = []
        for (u, v), (s, t) in zip(self.f, measure, strict=True):
            req(s * s + t * t <= 4 * U**2, "measure norm")
            x.append((u * s - v * t) // U)
            y.append((u * t + v * s) // U)
        req(
            y[0] == 0
            and all(a * a + b * b <= 4 * U**2 for a, b in zip(x, y, strict=True)),
            "density coefficient",
        )
        x = x[:0:-1] + x
        y = [-a for a in y[:0:-1]] + y
        a = self.re.apply(x)
        b = self.im.apply(y)
        c = self.plus.apply([u + v for u, v in zip(x, y, strict=True)])
        out = [
            ((u - v) // U, (w - u - v) // U) for u, v, w in zip(a, b, c, strict=True)
        ]
        req(out[0][1] == 0 and -U <= out[0][0] <= 2 * U, "mass")
        return out


def atom(k=TERMS):
    return [(U, 0)] * (k + 1)


def zero(k=TERMS):
    return [(0, 0)] * (k + 1)


def add(x, y):
    return [(a + c, b + d) for (a, b), (c, d) in zip(x, y, strict=True)]


def mean(x, n):
    return [(a // n, b // n) for a, b in x]


def mass(x):
    return Q(x[0][0], U)
