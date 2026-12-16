"""Synthetic chronological days. This is an honest-performance model only."""

from hashlib import sha256

import numpy as np

from .design import RATE, law
from .policies import calibrate


def damaged(distribution, loss=0.0, flip=0.0, outage=False):
    """Additional independent local loss, plus one return-link flip. All slots remain."""
    p = np.zeros(32)
    for j, q in enumerate(distribution):
        xy, a, b, c = j % 4, j // 4 % 2, j // 8 % 2, j // 16
        for lose_a, pa in enumerate((1 - loss, loss)):
            for lose_b, pb in enumerate((1 - loss, loss)):
                for noise, pz in enumerate((1 - flip, flip)):
                    u = a if not (outage or lose_a) else 0
                    v, w = (b, c) if not (outage or lose_b) else (0, 0)
                    p[xy + 4 * u + 8 * v + 16 * (w ^ noise)] += q * pa * pb * pz
    return p / p.sum()


def day(seed, day_id, arm, regime, groups):
    """Generate one independent cluster. Reuse previous test minutes for calibration."""
    width = 2 if arm == "basic" else 4
    rng = np.random.Generator(
        np.random.PCG64(
            np.random.SeedSequence(
                [seed, day_id, width, {"reference": 0, "drift": 1, "stress": 2}[regime]]
            )
        )
    )
    p = law()
    bad = damaged(p, 0.012, 1.5e-6)
    severe = damaged(p, 0.055, 5e-6)
    off = damaged(p, outage=True)
    state = False
    history = []
    errors = []
    clean_at = []

    def minute():
        nonlocal state
        if regime == "reference":
            err = False
            prob = p
        else:
            if state:
                state = bool(rng.random() < (0.80 if regime == "drift" else 0.88))
            else:
                state = bool(rng.random() < (0.045 if regime == "drift" else 0.085))
            err = bool(rng.random() < (0.002 if regime == "drift" else 0.02))
            prob = (
                off if err else (bad if regime == "drift" else severe) if state else p
            )
        return rng.multinomial(RATE, prob, size=60), err

    while len(history) < 10:
        block, err = minute()
        errors.append(err)
        if not err:
            history.append(block.sum(axis=0))
            clean_at.append(len(errors) - 1)
    for i in range(groups):
        calibration = np.sum(history[-10:], axis=0)
        training = calibrate(
            calibration, sha256(calibration.astype("<i8").tobytes()).hexdigest()
        )
        span = len(errors) - clean_at[-10] if i else len(errors)
        blocks = []
        faults = 0
        for j in range(width):
            record, err = minute()
            blocks.append(record)
            errors.append(err)
            if not err:
                history.append(record.sum(axis=0))
                clean_at.append(len(errors) - 1)
            faults += int(err)
        yield training, np.concatenate(blocks), faults, 60 * span
