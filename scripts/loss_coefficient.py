"""Directed integer integration for one fixed-exposure example.

This example concerns the asymptotic coefficient alone. It does not
set the error budget for any finite calendar.
"""

from fractions import Fraction
from math import ceil, factorial, floor, isqrt

TICKS = 10**24


def upward(a, b):
    return -(-a // b)


def inverse_e(scale):
    # Odd/even truncations of the alternating series at -1.
    bottom = sum(Fraction((-1) ** j, factorial(j)) for j in range(30))
    top = bottom + Fraction(1, factorial(30))
    return floor(scale * bottom), ceil(scale * top)


def interval(steps=65536, scale=TICKS):
    # Y(x) = exp(x) G_0(x), x in [0,1], satisfies Y' = A + sqrt(BY).
    # All nonnegative factors increase. Use the left and right extremes.
    e_lo, e_hi = inverse_e(scale)
    a = b = 0
    for i in range(steps):
        low_a = (steps + i) ** 2 * e_lo // (2 * steps**2)
        low_b = 2 * scale - upward(2 * e_hi * (2 * steps - i), steps)
        a += (low_a + isqrt(low_b * a)) // steps
        high_a = upward((steps + i + 1) ** 2 * e_hi, 2 * steps**2)
        high_b = 2 * scale - 2 * e_lo * (2 * steps - i - 1) // steps
        # z <= w + sqrt(v*z) implies z <= w+(v+sqrt(v*v+4*v*w))/2.
        w = b + upward(high_a, steps)
        v = upward(high_b, steps**2)
        root = isqrt(v * v + 4 * w * v) + 1
        b = w + upward(v + root, 2)
    return a * e_lo // scale, upward(b * e_hi, scale)


def verify():
    left, right = interval()
    unit = 10**6
    l = left * unit // TICKS
    h = upward(right * unit, TICKS)
    if not (350300 <= l <= h <= 350500 and right < inverse_e(TICKS)[0]):
        raise ArithmeticError("coefficient interval")
    print("Coefficient at m=1, q=2 in millionths", l, h)
    return l, h


if __name__ == "__main__":
    verify()
