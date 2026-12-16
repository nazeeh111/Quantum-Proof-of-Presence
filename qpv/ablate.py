"""Predeclared endpoint sensitivities to the law of disagreements. No replay."""

import math

from .calibration import moments, optimize, required
from .design import DIAG, REF, law


def mismatch_laws():
    yield "reference_uniform", law()
    no = law(d=0.0)
    yield "none", no
    rates = [r[4] / sum(r) for r in REF["counts"]]
    uniform = law(d=1.0)
    yield (
        "observed_frequency_only",
        [(1 - rates[i % 4]) * p + rates[i % 4] * uniform[i] for i, p in enumerate(no)],
    )
    for name, d in [("one_flip", 2e-6), ("one_flip_high", 10e-6)]:
        yield name, [(1 - d) * p + d * no[i ^ 16] for i, p in enumerate(no)]


def sensitivity():
    results = {}
    for name, p in mismatch_laws():
        methods = {}
        for mode in ("constant", "constant_ns", "floor", "range"):
            g, v, c = moments(p, DIAG, mode)
            methods[mode] = {
                "gain_bits": g / math.log(2),
                "variance_bits2": v / math.log(2) ** 2,
                "slope": c,
                "basic_unscaled_n": math.ceil(required(g, v)),
                "basic_planned": optimize(p, DIAG, mode),
                "bounded_planned": optimize(p, DIAG, mode, budget=480),
            }
        results[name] = methods
    return results


if __name__ == "__main__":
    import json

    print(json.dumps(sensitivity(), indent=2, allow_nan=False))
