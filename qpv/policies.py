"""Causal policy construction. Fit only from preceding detector-clean records."""

from dataclasses import dataclass
from functools import lru_cache
from math import sqrt
from statistics import NormalDist

import numpy as np

from .calibration import RISK_LOG, SUCCESS, estimate, fit, quantize
from .core import SCALE, UNIT, Stream, digest, require, table, wire
from .design import DIAG, REF, law, mix, plan


@dataclass(frozen=True)
class Prior:
    diagonal: tuple
    probabilities: tuple
    sha: str
    fallback: bool
    weight: int


def calibrate(counts, history_sha=None):
    """The output may be arbitrary under the null. Scoreability is checked separately."""
    counts = [int(x) for x in counts]
    require(len(counts) == 32 and min(counts) >= 0, "calibration bins")
    fallback = False
    try:
        pred, ratio = fit(estimate(counts))
        diagonal = quantize(ratio)
        probs = law(pred)
    except (ArithmeticError, ValueError, np.linalg.LinAlgError):
        diagonal, probs, fallback = DIAG, law(), True
    return Prior(
        tuple(diagonal),
        tuple(probs),
        history_sha or digest(wire(counts)),
        fallback,
        sum(counts),
    )


def reference_prior():
    return Prior(tuple(DIAG), tuple(law()), digest(wire(REF)), False, 75080425)


def paper_scale(training):
    """Minimize the paper's Gaussian planning length for a fixed *rate*.
    This heuristic never sets the prefix allowance in the actual test.
    """
    phi = np.asarray(training.probabilities)
    logs, c = table(list(training.diagonal), "constant")
    diff = np.expm1(np.asarray(logs) / UNIT)
    penalty = c / UNIT * 8e-6
    quantile = NormalDist().inv_cdf(SUCCESS)

    def length(lam):
        z = np.log1p(lam * diff)
        g = z @ phi
        a = quantile * sqrt((z - g) ** 2 @ phi)
        h = g - lam * penalty
        return (
            ((a + sqrt(a * a + 4 * h * RISK_LOG)) / (2 * h)) ** 2
            if h > 0
            else float("inf")
        )

    upper = min(
        3.0, 0.49999999 / max(1e-9, max(abs(w / SCALE - 1) for w in training.diagonal))
    )
    # Coarse bracketing avoids a flat infinite objective in weak calibrations.
    grid = np.linspace(upper / 100, upper, 100)
    k = min(range(len(grid)), key=lambda j: length(grid[j]))
    if not np.isfinite(length(grid[k])):
        return min(500, int(1000 * upper))
    lo, hi = (k * upper / 100, min(upper, (k + 2) * upper / 100))
    for _ in range(20):
        a, b = (2 * lo + hi) / 3, (lo + 2 * hi) / 3
        if length(a) < length(b):
            hi = b
        else:
            lo = a
    return max(1, min(round(500 * (lo + hi)), int(1000 * upper)))


def candidates(training, strengths):
    menu = []
    for k in strengths:
        require(type(k) is int and 0 < k <= 3000, "bet scale")
        f = mix(training.diagonal, k)
        if min(f) >= SCALE // 2 and max(f) <= 3 * SCALE // 2 and f not in menu:
            menu.append(f)
    return menu or [list(training.diagonal)]


def prepare(arm, training, mode, schedule, strengths, prior_size, **kw):
    return plan(
        arm=arm,
        extension=mode,
        schedule=schedule,
        candidates=candidates(training, strengths),
        prior=[int(round(t * prior_size)) for t in training.probabilities],
        source_hash=training.sha,
        **kw,
    )


def policies(arm, training, design, **kw):
    cfg = design[arm]
    scalar = paper_scale(training) if arm == "bounded" else 1000

    def one(t, mode, schedule, scales, size):
        return prepare(arm, t, mode, schedule, scales, size, **kw)

    def adapted(mode, which):
        c = cfg[which]
        return one(training, mode, "adaptive", c["steps"], c["pseudo"])

    result = {
        "paper_endpoint": one(training, "constant", "endpoint", [scalar], 0),
        "paper_stop": one(training, "constant", "anytime", [scalar], 0),
        "constant_adapt": adapted("constant", "constant"),
        "constant_ns": adapted("constant_ns", "constant"),
        "constant_ns_tuned": adapted("constant_ns", "constant_ns"),
        "constant_ns_stop": one(training, "constant_ns", "anytime", [scalar], 0),
        "mean_floor": adapted("floor", "constant"),
        "range_same_menu": adapted("range", "constant"),
        "range_adapt": adapted("range", "range"),
    }
    # Isolate within-instance updates by replaying the initial choice throughout.
    p = result["range_adapt"]
    first = Stream(p).next_choice()
    result["range_fixed"] = {
        **p,
        "candidates": [p["candidates"][first]],
        "schedule": "anytime",
    }
    result["range_endpoint"] = {
        **p,
        "candidates": [p["candidates"][first]],
        "schedule": "endpoint",
    }
    prior = reference_prior()
    cf = cfg["range"]
    result["no_recent_cal"] = one(prior, "range", "adaptive", cf["steps"], cf["pseudo"])
    result["no_recent_cal"]["source"] = "Kavuri-v2-reference-only"
    return result


@lru_cache(16384)
def cached(f, mode):
    return table(list(f), mode)


def simulate_score(p, bins):
    """Fast exact-integer model evaluation. Only simulation calls this batch routine.
    Per-bin potential scores are cached. The decision loop sees no future rows.
    """
    n, budget = (60000000, 480) if p["arm"] == "bounded" else (30000000, 0)
    bound = (63 + p["slots"].bit_length()) * 693147180559946
    menu = [cached(tuple(d), p["extension"]) for d in p["candidates"]]
    logs = np.array([e for e, _ in menu], dtype=object)
    slopes = [s for _, s in menu]
    # No signed int64 products. Even a valid input can overflow a 64-bit dot product.
    # A checked fast path for sparse clicks. Otherwise use arbitrary precision.
    arr = np.asarray(bins)
    require(
        arr.ndim == 2
        and arr.shape[1] == 32
        and len(arr) > 0
        and arr.dtype.kind in "iu"
        and arr.min() >= 0
        and arr.max() <= p["block"]
        and np.all(arr.sum(axis=1) == p["block"])
        and len(arr) * p["block"] <= n,
        "invalid simulated bins",
    )
    range_bound = p["block"] * max(abs(int(w)) for w in logs[:, :4].flat) + int(
        arr[:, 4:].sum(axis=1).max()
    ) * max(abs(int(w)) for w in logs[:, 4:].flat)
    if range_bound < 2**63:
        potential = arr.astype(np.int64, copy=False) @ logs.astype(np.int64).T
    else:
        potential = arr.astype(object) @ logs.T
    prior = (logs @ np.array(p["prior"], dtype=object)).tolist()
    total = sum(p["prior"])
    gains = potential.tolist()
    score = slope = switches = 0
    last = -1
    for i, row in enumerate(gains, 1):
        choice = 0
        if len(menu) > 1:
            net = [
                n * w - total * budget * max(slope, c) for w, c in zip(prior, slopes)
            ]
            choice = net.index(max(net))
            prior = [a + b for a, b in zip(prior, row)]
            total += p["block"]
        if last != -1 and choice != last:
            switches += 1
        last = choice
        score += row[choice]
        slope = max(slope, slopes[choice])
        if p["schedule"] != "endpoint" and score >= bound + budget * slope:
            return i, switches, score - budget * slope
    return (
        (len(gains) if score >= bound + budget * slope else 0),
        switches,
        score - budget * slope,
    )


def groups(records, arm, initial=10):
    """Chronological protocol 2 grouping. Commit the history before requesting test files.

    Records have 'id', 'sha256', 'error', 'counts' and an opaque analysis payload.
    The iterator does not discard detector error files in the test stream.
    """
    from collections import deque
    from itertools import islice

    history = deque(maxlen=initial)
    stream = iter(records)
    while len(history) < initial:
        item = next(stream, None)
        if item is None:
            raise ValueError("insufficient clean calibration")
        if not item["error"]:
            history.append(item)
    while True:
        prior = list(history)
        files = list(islice(stream, 2 if arm == "basic" else 4))
        if not files:
            return
        yield prior, files
        for rec in files:
            if not rec["error"]:
                history.append(rec)
