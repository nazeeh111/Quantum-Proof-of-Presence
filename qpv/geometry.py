"""Spatial projections for nominal reconstruction. The certificate uses integer enclosures."""

import itertools
import math
import random
from statistics import stdev

C = 0.299792458  # metres per ns
MEAN = (1291.0, 1429.1, 2340.3, 2207.7, 195.1)
SIGMA = (0.5, 0.6, 0.5, 0.6, 0.3)


def measures(parameters=MEAN):
    """Exact antiderivatives of circular sections, with floating-point breakpoints."""
    s, t, r, u, d = parameters
    R, T = (r - s) * C / 2, (u - t) * C / 2
    xA, xB = (r - t) * C, (u - s) * C
    if min(xA, xB, R + T) < d:
        raise ValueError("no interior")
    # Radial square for each body is k*(a^2-(x-center)^2).
    shapes = [
        (0.0, R, 1.0),
        (d, T, 1.0),
        (d / 2, xA / 2, 1 - (d / xA) ** 2),
        (d / 2, xB / 2, 1 - (d / xB) ** 2),
    ]
    cuts = {p + t * a for p, a, _ in shapes for t in (-1.0, 1.0)}
    for (x, a, k), (y, b, h) in itertools.combinations(shapes, 2):
        A = h - k
        B = 2 * (k * x - h * y)
        D = k * (a * a - x * x) - h * (b * b - y * y)
        if A == 0 and B != 0:
            cuts.add(-D / B)
        elif A != 0 and (disc := B * B - 4 * A * D) >= 0:
            cuts.update([(-B + v * math.sqrt(disc)) / (2 * A) for v in (-1, 1)])
    totals = [[0.0] * 3 for _ in range(4)]
    ordered = sorted(cuts)
    for l, r in zip(ordered, ordered[1:]):
        m = (l + r) / 2
        vals = [(k * (a * a - (m - x) ** 2), i) for i, (x, a, k) in enumerate(shapes)]
        # The A answer must be in A's inbound sphere AND the B->A ellipsoid, and conversely.
        left = min(vals[0], vals[2])
        right = min(vals[1], vals[3])
        for dst, (v, i) in zip(
            totals, [min(left, right), max(left, right), left, right]
        ):
            if v <= 0:
                continue
            x, a, k = shapes[i]

            def integrate(t):
                z = min(a, max(-a, t - x))
                area = math.sqrt(k) * (
                    z * math.sqrt(max(0, a * a - z * z)) + a * a * math.asin(z / a)
                )
                volume = math.pi * k * (a * a * z - z**3 / 3)
                return t, area, volume

            for j, (p, q) in enumerate(zip(integrate(l), integrate(r))):
                dst[j] += q - p
    both, union, left, right = totals
    return {
        "quantum_m_m2_m3": both,
        "classical_union_m_m2_m3": union,
        "ratios": [d / both[0]] + [b / a for b, a in zip(union, both)],
        "separate_lengths_ratio": (left[0] + right[0]) / both[0],
        "radii_m": [R, T],
        "cross_major_axes_m": [xA, xB],
    }


def compare(samples=4096):
    """Sensitivity only. Source-level survey covariances are unavailable."""
    generator = random.Random(1951)
    replicates = [
        measures([generator.gauss(m, s) for m, s in zip(MEAN, SIGMA)])["ratios"]
        for _ in range(samples)
    ]
    return {
        "nominal": measures(),
        "table_iv": [2.47, 4.48, 4.02, 4.53],
        "independent_gaussian_sd": [stdev(v) for v in zip(*replicates)],
        "mc_n": samples,
        "seed": 1951,
        "sd_order": "ideal 1D, union 1D, union 2D, union 3D",
    }


if __name__ == "__main__":
    import json

    print(json.dumps(compare(), indent=2))
