"""Rational checks for one finite-support Fourier bound.

Inputs are exact laws and directed log ticks. This is a finite-n certificate
with a verified frequency cover, not an asymptotic error estimate.
See paper/deadline.tex for the derivation and strict scope.
"""

import itertools
import math
from fractions import Fraction as Q
from functools import lru_cache

from scripts import power as pw

TICK = pw.TICK
req = pw.require
ERROR = Q(9, 10**6)
W = Q(1, 500)  # maximal smoothing displacement, nats
CUTOFF = 18_000
A_MAX = Q(8, 10**6)
G_MAX = Q(8, 1000)
D = 10**12


def floor_grid(q, scale=D):
    return Q(math.floor(q * scale), scale)


def ceil_grid(q, scale=D):
    return -floor_grid(-q, scale)


@lru_cache(maxsize=512)
def exponential(x):
    """Enclose exp(x) using positive terms and a geometric tail."""
    req(abs(x) <= 5, "exp domain")
    if x < 0:
        a, b = exponential(-x)
        return floor_grid(1 / b), ceil_grid(1 / a)
    v = t = Q(1)
    for k in range(1, 41):
        t *= x / k
        v += t
    return floor_grid(v), ceil_grid(v + t * x / 41 / (1 - x / 42))


def analytic_error():
    """Check the universal part of the Fourier-integral bound in the text."""
    req(Q(1, 2) - 100 * A_MAX >= Q(49, 100), "low frequency decay")
    small = A_MAX / (2 * Q(49, 100) ** 2) + G_MAX**2 / 9
    # e^20 > 4e8 and log(12*T/10) < 11, by positive Taylor sums.
    req(exponential(Q(5))[0] ** 4 > 400_000_000, "exponential tail")
    req(exponential(Q(11, 4))[0] ** 4 > Q(12 * CUTOFF, 10), "frequency ratio")
    middle = Q(11, 400_000_000)
    req(W * CUTOFF == 36, "smoothing cutoff")
    far = Q(1, 12 * 3**12)
    # Integral of exp(-t²/2)(1+|gamma| t³/6)/t above 10.
    gaussian = (Q(1, 100) + G_MAX * Q(101, 60)) / exponential(Q(5))[0] ** 10
    req((small + middle + far + gaussian) / 3 < ERROR, "smoothing error")


def cover(p, x, n):
    """On each printed interval use one pair of atoms to suppress aliases.

    theta in [d,6-d] gives 1-cos(theta) >= d²/5. All
    frequencies are in reciprocal nats. Endpoints are integers.
    """
    req(8 * (max(x) - min(x)) <= 3, "small frequency arc")
    pairs = []
    for i, j in itertools.combinations(range(len(p)), 2):
        step = abs(x[i] - x[j])
        if not step:
            continue
        # Ceiling square root on a 10^-6 grid for the minimal angle.
        lim = pw.sqrt_grid(Q(100, n) / (p[i] * p[j]))[1]
        if lim < 3:
            pairs.append((math.ceil(lim / step), math.floor((6 - lim) / step), i, j))
    start = 8
    proof = []
    while start < CUTOFF:
        spans = [v for v in pairs if v[0] <= start < v[1]]
        req(spans, "gap in frequency cover")
        _, end, i, j = max(spans, key=lambda v: v[1])
        end = min(end, CUTOFF)
        step = abs(x[i] - x[j])
        distance = min(start * step, 6 - end * step)
        req(
            distance > 0 and n * p[i] * p[j] * distance**2 >= 100,
            "unproved frequency interval",
        )
        proof.append([start, end, i, j])
        start = end
    return proof


class Bound:
    """CDF bounds at a threshold in nats, including the discrete smoothing shift."""

    def __init__(self, p, ticks, n):
        analytic_error()
        req(type(n) is int and n >= 30_000_000, "sample size")
        req(len(p) == len(ticks) and min(p) > 0 and sum(p) == 1, "probabilities")
        req(
            all(isinstance(v, Q) for v in p) and all(type(v) is int for v in ticks),
            "exact inputs",
        )
        x = [Q(v, TICK) for v in ticks]
        mu = sum(a * b for a, b in zip(p, x, strict=True))

        def m(k):
            return n * sum(a * (b - mu) ** k for a, b in zip(p, x, strict=True))

        self.mean = n * mu
        self.var = m(2)
        req(64 <= self.var <= 144, "scale")
        req(m(3) < 0, "skewness sign")
        self.gamma = pw.sqrt_grid(m(3) ** 2 / self.var**3)  # magnitude
        req(self.gamma[1] <= G_MAX, "third moment")
        rho = m(4) / self.var**2
        rem = rho / 24 + Q(1, 8 * (n - 50))
        req(rem <= A_MAX, "fourth moment")
        self.record = {
            "n": n,
            "mean_nats_floor_1e6": math.floor(self.mean * 10**6),
            "sd_nats_floor_1e6": int(pw.sqrt_grid(self.var)[0] * 10**6),
            "negative_skewness_magnitude_upper_1e6": int(self.gamma[1] * 10**6),
            "fourth_ratio_upper_1e9": math.ceil(rho * 10**9),
            "remainder_coefficient_upper_1e12": math.ceil(rem * D),
            "cover_start_end_i_j": cover(p, x, n),
        }

    def on_left(self, cut):
        req(
            self.mean > cut and (self.mean - cut) ** 2 <= 9 * self.var,
            "left-tail domain",
        )
        return pw.sqrt_grid((self.mean - cut) ** 2 / self.var)

    def cdf(self, cut, upper):
        """Return a rational one-sided CDF bound, including the full error."""
        # On [-3,0], H' > 0. Use the extreme argument of the compact kernel.
        self.on_left(cut - 2 * W)
        self.on_left(cut + 2 * W)
        shifted = cut + (2 * W if upper else -2 * W)
        z = self.on_left(shifted)[0 if upper else 1]
        # H(-z)=Phi(-z)+abs(gamma)*(z²-1)*phi(z)/6, gamma negative.
        hi = upper == (z >= 1)
        c = self.gamma[hi] * pw.pi_factor()[hi] * exponential(-z * z / 2)[hi]
        normal = pw.normal(z, upper)
        h = normal + c * (z * z - 1) / 6
        return ceil_grid(h + ERROR) if upper else floor_grid(h - ERROR)

    def miss(self, delta):
        """Lower bound E min(1,K exp(-L)) - K*alpha by conditional Jensen.

        Here K=2^57 exp(-delta), alpha=2^-64. Log likelihoods were
        rounded up before forming this Bound. The omitted exponential
        tail has nonnegative contribution.
        """
        h = Q(1, 8)
        start = 57 * Q(pw.log_ticks(Q(2))[0], TICK) - delta
        # H is increasing and convex for standardized arguments in [-3,-.1].
        self.on_left(start - 2 * W)
        req(self.on_left(start + 16 - 2 * W)[0] >= Q(1, 10), "Jensen curvature")
        r0, r1 = exponential(-h)
        mid = h / 2 - h * h / 12
        req((1 - mid) * (exponential(h)[0] - 1) >= h, "conditional mean lower bound")
        weight = 1 - r1
        total = Q(0)
        for k in range(128):
            c = self.cdf(start + k * h + mid, False)
            req(c >= 0, "negative integration weight")
            total += weight * c
            weight = floor_grid(weight * r0)
        return total - exponential(-delta)[1] / 128
