"""Reconstruct both deadline witnesses solely from deterministic local responses."""

import itertools
import json
import sys
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import power as pw
from scripts import power_limits as limits


def reconstruct(rows):
    """Build a joint distribution on (a0, a1, z0, z1) for the positive full witness.

    Each z is the merged answer symbol for the corresponding remote setting.
    Resolve mismatch orientations by fair coins drawn with the assignment.
    """
    mass = {}
    for y, z in itertools.product(range(2), range(3)):
        u, v = rows[2 * y], rows[2 * y + 1]
        w = u[z] + u[3 + z]
        pw.require(w == v[z] + v[3 + z], "end marginal")
        p, q = u[3 + z], v[3 + z]
        t = max(Q(0), p + q - w) if y == 0 else min(p, q)
        values = [w - p - q + t, q - t, p - t, t]
        pw.require(min(values) >= 0 and sum(values) == w, "invalid coupling")
        for (i, j), weight in zip(
            itertools.product(range(2), repeat=2), values, strict=True
        ):
            mass[y, z, i, j] = weight
    joint = []
    for i, j in itertools.product(range(2), repeat=2):
        joint_mass = [sum(mass[y, z, i, j] for z in range(3)) for y in range(2)]
        pw.require(joint_mass[0] == joint_mass[1], "inconsistent common overlap")
        if not joint_mass[0]:
            continue
        for u, v in itertools.product(range(3), repeat=2):
            m = mass[0, u, i, j] * mass[1, v, i, j] / joint_mass[0]
            if m:
                joint.append((i, j, u, v, m))
    return joint


def recover(assignments):
    pw.require(
        all(t[4] > 0 for t in assignments) and sum(t[4] for t in assignments) == 1,
        "mixture",
    )
    return [
        [
            sum((v[-1] for v in assignments if v[x] == a and v[2 + y] == z), Q(0))
            for a, z in pw.CELLS
        ]
        for x, y in pw.SETTINGS
    ]


def prove():
    witness, positive, negative, _ = limits.general_law()
    joint = reconstruct(positive)
    pw.require(recover(joint) == positive, "positive law")
    pw.require(recover([(0, 0, 1, 2, Q(1))]) == negative, "negative law")
    r = Q(480, limits.N2)
    for row, v, w in zip(witness, positive, negative, strict=True):
        pw.require(
            all(q == (1 + r) * a - r * b for q, a, b in zip(row, v, w, strict=True)),
            "signed identity",
        )
    original, _ = limits.local_laws()
    den = limits.INPUTS["denominator"]
    local = [(*t[:4], Q(t[-1], den)) for t in limits.INPUTS["local_plus"]]
    pw.require(recover(local) == original, "constant witness")
    return {
        "scope": "Both comparisons require two-sided calibration only on deterministic local assignments.",
        "order": ["a0", "a1", "z0", "z1", "weight"],
        "general_positive": [[*t[:4], str(t[-1])] for t in joint],
        "general_overlap": str(sum(t[4] for t in joint if t[:2] == (1, 1))),
    }


if __name__ == "__main__":
    print(json.dumps(prove(), indent=2))
