"""Independent PBR reconstruction for the binary two-setting case. Predictions only."""

import math
from itertools import product
from statistics import NormalDist

import numpy as np

from .core import SCALE, UNIT, require, table
from .design import DIAG, REF, law, mix

# Four rows of probabilities (00,10,01,11) with shared marginals A_x and Z_y.
BASE = np.tile([1.0, 0.0, 0.0, 0.0], 4)
JAC = np.zeros((16, 8))
for row in range(4):
    i = 4 * row
    JAC[i : i + 4, row % 2] = [-1, 1, 0, 0]
    JAC[i : i + 4, 2 + row // 2] = [-1, 0, 1, 0]
    JAC[i : i + 4, 4 + row] = [1, -1, -1, 1]
FACETS = np.kron(
    np.array([v for v in product((-1, 1), repeat=4) if math.prod(v) == -1]),
    [1.0, -1.0, -1.0, 1.0],
)
CENTER = np.array([0.5] * 4 + [0.25] * 4)
SUCCESS = 0.97725
RISK_LOG = 64 * math.log(2)


def _newton(w, theta, h=None, rhs=None):
    """Strict concavity on the positive NS chart. Optional active linear facet."""
    for _ in range(100):
        p = BASE + JAC @ theta
        require(p.min() > 0, "infeasible initial point")
        gradient = JAC.T @ (w / p)
        information = (JAC.T * (w / p**2)) @ JAC
        step = np.linalg.solve(information, gradient)
        if h is not None:
            normal = np.linalg.solve(information, h)
            step -= normal * ((h @ step + h @ theta - rhs) / (h @ normal))
        move = JAC @ step
        if max(abs(move / p)) < 2e-11:
            return theta
        # Use log1p of relative changes to avoid subtracting nearly equal objectives.
        fraction = min(1.0, 0.995 / max(1e-300, float(max(-move / p))))
        for _ in range(60):
            if (
                w @ np.log1p(fraction * move / p)
                >= 0.01 * fraction * (gradient @ step) - 1e-18
            ):
                break
            fraction *= 0.5
        else:
            raise ArithmeticError("line search failed")
        theta = theta + fraction * step
    raise ArithmeticError("MLE did not converge")


def projection(counts, bound, initial=None):
    """Optimize the likelihood subject to normalization, NS and all eight CHSH upper bounds."""
    w = np.array(counts, dtype=float).reshape(16)
    require(
        np.all(np.isfinite(w)) and min(w) > 0, "positive calibration cells required"
    )
    w /= w.sum()
    if initial is None:
        theta = _newton(w, CENTER.copy())
    else:
        theta = initial.copy()
    corr = FACETS @ (BASE + JAC @ theta)
    if max(corr) > bound:
        face = FACETS[int(np.argmax(corr))]
        guess = CENTER + (theta - CENTER) * (bound / max(corr))
        theta = _newton(w, guess, face @ JAC, bound - face @ BASE)
    p = BASE + JAC @ theta
    require(min(p) > 0 and max(FACETS @ p) <= bound + 1.0e-9, "CHSH feasibility")
    return p, theta


def fit(counts):
    """Table V compatible positive counts. Ignore the fifth column in fitting only."""
    matches = np.asarray(counts, dtype=float)[:, :4]
    pred, theta = projection(matches, math.sqrt(8))
    local, _ = projection(pred, 2.0, theta)  # uniform setting distribution
    ratio = pred / local
    return pred.reshape(4, 4), ratio


def quantize(ratio):
    """Return ordinary integers. Reject unsupported fits before scoring."""
    f = np.rint(np.asarray(ratio) * SCALE)
    require(
        len(f) == 16 and f.min() >= SCALE // 2 and f.max() <= 3 * SCALE // 2,
        "fit outside verifier range",
    )
    return [int(t) for t in f]


def estimate(joint):
    """Extract agreement counts and a single disagreement count per setting from 32 categories."""
    v = np.asarray(joint).reshape(2, 2, 2, 4)
    return np.column_stack((v[0, 0].T, v[1, 1].T, (v[1, 0] + v[0, 1]).sum(axis=0)))


def moments(prob, diag, mode):
    logticks, c = table(diag, mode)
    weights = np.array(logticks) / UNIT
    g = float(weights @ prob)
    return g, float((weights - g) ** 2 @ prob), c / UNIT


def required(g, v, c=0.0, budget=0.0, rate=0.0, success=SUCCESS):
    """CLT endpoint planning only. Positive root in sqrt(n)."""
    growth = g - rate * c
    if growth <= 0:
        return math.inf
    a = NormalDist().inv_cdf(success) * math.sqrt(v)
    return (
        (a + math.sqrt(a * a + 4 * growth * (RISK_LOG + budget * c))) / (2 * growth)
    ) ** 2


def optimize(prob, diag, mode, budget=0.0, rate=0.0, success=SUCCESS):
    """Planning heuristic. Choose a continuous shrinkage on the normalized base score."""
    logs, c = table(diag, mode)
    base = np.expm1(np.asarray(logs) / UNIT)
    # Restrict to the implementable interior, then check the chosen table independently.
    scale = max((abs(w - SCALE) / SCALE for w in diag), default=0.0)
    hi = min(3.0, 0.499999999 / max(1e-9, scale))
    lo = 1e-4

    def objective(lam):
        logs = np.log1p(lam * base)
        gain = logs @ prob
        var = (logs - gain) ** 2 @ prob
        return required(gain, var, lam * c / UNIT, budget, rate, success)

    for _ in range(55):
        a, b = (2 * lo + hi) / 3, (lo + 2 * hi) / 3
        if objective(a) <= objective(b):
            hi = b
        else:
            lo = a
    k = max(1, int(round(500 * (lo + hi))))
    while k > 1 and max(abs(w - SCALE) for w in mix(diag, k)) > SCALE // 2:
        k -= 1
    candidates = [
        (required(*moments(prob, mix(diag, v), mode), budget, rate, success), v)
        for v in range(max(k - 2, 1), k + 3)
        if max(abs(w - SCALE) for w in mix(diag, v)) <= SCALE // 2
    ]
    n, permille = min(candidates)
    return {
        "lambda_permille": permille,
        "trials": math.ceil(n) if math.isfinite(n) else None,
    }


def reference():
    fitted, ratio = fit(REF["counts"])
    pred = np.asarray(REF["estimate"]) / SCALE
    printed = np.asarray(DIAG) / SCALE
    q = law()
    w = np.array(
        [
            printed[4 * (i % 4) + (i // 4) % 2 + 2 * ((i // 8) % 2)]
            if i // 16 == i // 8 % 2
            else REF["mismatch"] / SCALE
            for i in range(32)
        ]
    )
    logs = np.log2(w)
    m = logs @ q
    results = {
        "calibration_trials": sum(map(sum, REF["counts"])),
        "model": "Tables V-VII. Planning only, independent of endpoint workbook.",
        "mle": fitted.tolist(),
        "pbr": ratio.reshape(4, 4).tolist(),
        "tsirelson_lhs": float(max(FACETS @ fitted.flatten())),
        "mle_max_absolute_difference": float(abs(fitted - pred).max()),
        "pbr_max_absolute_difference": float(abs(ratio - printed).max()),
        "printed_unsafe_gain_bits": float(m),
        "printed_unsafe_variance_bits2": float((logs - m) ** 2 @ q),
    }
    for mode in ["constant", "constant_ns", "floor", "range"]:
        g, v, c = moments(q, DIAG, mode)
        results[mode] = {
            "c": c,
            "gain_bits": g / math.log(2),
            "variance_bits2": v / math.log(2) ** 2,
            "basic_clt_n": math.ceil(required(g, v)),
            "bounded_rate_clt": optimize(q, DIAG, mode, rate=8e-6),
            "bounded_budget_clt": optimize(q, DIAG, mode, budget=480),
        }
    return results


if __name__ == "__main__":
    import json

    print(json.dumps(reference(), indent=2, allow_nan=False))
