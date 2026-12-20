"""Optional floating-point proposal search. No floating-point optimizer certifies a deadline.

Reproduce the coupled witness proposal on the design model alone. Small BLAS
differences can move integer entries. Use matched_power.py to certify the
frozen witness, independently of this search.
"""

import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import UNIT, table
from qpv.design import DIAG, mix
from qpv.policies import paper_scale, reference_prior
from scripts.law_link import laws

B = (0, 1)
N = 170 * 250000
Z = 2.003
PRICES = (
    1,
    0.3,
    0.1,
    0.03,
    0.01,
    0.003,
    0.001,
    0.0003,
    0.0001,
    3e-5,
    1e-5,
    3e-6,
    1e-6,
    3e-7,
    1e-7,
    3e-8,
    1e-8,
)


def constraints():
    """A @ [16 agreement factors, common mismatch value, slope] <= b."""
    eye = np.eye(18)
    rows = []

    def cell(x, y, a, s):
        return eye[16 if s == 2 else 4 * (x + 2 * y) + a + 2 * s]

    def at(y, i, j, s):
        return cell(0, y, i, s) + cell(1, y, j, s)

    for i, j, u, v in itertools.product(B, repeat=4):
        rows.append(((at(0, i, j, u) + at(1, i, j, v)) / 4, 1.0))
    for y, i, j in itertools.product(B, repeat=3):
        rows.append((eye[16] - (at(y, i, j, 0) + at(y, i, j, 1)) / 4, 0.0))
    labels = (0, 1, 2)
    for i, j in itertools.product(B, repeat=2):
        for z, v in itertools.product(labels, repeat=2):
            rows.append((-(at(0, i, j, z) + at(1, i, j, v)) / 4 - eye[17], -1.0))

    def mixed(y):
        return [
            (at(y, 0, i, z) + at(y, 1, 1 - i, w)) / 4
            for i in B
            for z in labels
            for w in labels
        ]

    for z, v in itertools.product(mixed(0), mixed(1)):
        rows.append((-(z + v) / 2 - eye[17], -1.0))
    for h in eye[:17]:
        rows.extend(((h, 1.495), (-h, -0.505)))
    rows.extend(((eye[17], 1.0), (-eye[17], 0.0)))
    mat = np.unique(
        np.column_stack(
            [np.vstack([x for x, _ in rows]), np.array([y for _, y in rows])]
        ),
        axis=0,
    )
    return mat[:, :18], mat[:, 18]


def objective(x, p):
    y = np.log(x[:17])
    drift = p @ y
    sigma = math.sqrt(p @ ((y - drift) ** 2))
    return -N * drift + Z * math.sqrt(N) * sigma + 480 * x[-1]


def solve(p):
    a, b = constraints()
    cov = np.diag(p) - np.outer(p, p)
    x = np.array([*(np.array(mix(DIAG, 600)) / 1e10), 0.8, 0.4])
    x[:16] *= 0.998
    if (b - a @ x).min() <= 0:
        raise ValueError("initial point")

    def penalty(v, t):
        slack = b - a @ v
        if np.min(slack) <= 0:
            return float("inf")
        return objective(v, p) - t * np.log(slack).sum()

    for t in PRICES:
        for _ in range(65):
            g = x[:17]
            logs = np.log(g)
            u = logs - p @ logs
            var = p @ (u * u)
            sig = math.sqrt(var)
            u = p * u
            grad = -N * p + Z * math.sqrt(N) * u / sig
            hess = Z * math.sqrt(N) * (cov - np.outer(u, u) / var) / sig
            h = np.zeros((18, 18))
            h[:17, :17] = (hess - np.diag(grad)) / np.outer(g, g)
            v = np.array([*(grad / g), 480])
            scaled = a / (b - a @ x)[:, None]
            v += t * scaled.sum(axis=0)
            h += t * scaled.T @ scaled
            step = np.linalg.solve(h, -v)
            m = 1
            current = penalty(x, t)
            while m > 2**-35 and penalty(x + m * step, t) > current + 0.02 * m * (
                step @ v
            ):
                m *= 0.5
            if np.linalg.norm(m * step) < 1e-12 or -(step @ v) < 1e-10:
                break
            x = x + m * step
        yield np.rint(x[:16] * 1e10).astype("int64").tolist()


def design_time(d, probs):
    ticks, c = table(d, "constant_ns")
    y = np.array(ticks) / UNIT
    m = probs @ y
    sigma = math.sqrt(probs @ ((y - m) ** 2))
    w = Z * sigma
    return (
        (w + math.sqrt(w * w + 4 * m * (64 * math.log(2) + 480 * c / UNIT))) / (2 * m)
    ) ** 2 / 250000


def main():
    p0 = laws()[0]
    p = np.array(
        [float(p0[t + 4 * a + 24 * b]) for t in range(4) for b in B for a in B] + [2e-6]
    )
    probs = np.asarray(p0, dtype=float)
    candidate = min(solve(p), key=lambda z: design_time(z, probs))
    frozen = json.loads((ROOT / "math/coupled.proposal.json").read_bytes())
    result = {
        "printed_permille": paper_scale(reference_prior()),
        "optimized_diagonal": candidate,
    }
    print(json.dumps(result, indent=2))
    print(
        "frozen proposal reproduced"
        if result == frozen
        else "floating proposal differs. Keep the original integer witness for certification."
    )


if __name__ == "__main__":
    main()
