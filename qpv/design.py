"""Design-side reference data and policies. These imports are unnecessary for checking."""

import json
from pathlib import Path

from .core import ASSUMPTIONS, CLAIM, SCALE, digest, validate, wire

ROOT = Path(__file__).resolve().parents[1]
DATA = (ROOT / "data" / "reference.json").read_bytes()
REF = json.loads(DATA)
DIAG = sum(REF["diagonal"], [])
RATE = 250000
GATES = dict(
    d_mm=[194200, 196000],
    aprime_min_mm=191300,
    gates_ps=[1289500, 1427300, 2341800, 2209500, 1737600, 1875400],
    epoch="example-divider",
    t0_ps=0,
    period_ps=4000000,
    offset_ps=1000,
    drift_ppb=1,
    target_mm=[76000, 159000, 100000],
    window_ps=[0, 240000000000000],
)


def law(estimate=None, d=2e-6):
    """Conditional regularization from supplement VI Eq. 4. Return the joint law."""
    rows = estimate if estimate is not None else REF["estimate"]
    out = []
    for j in range(32):
        x_y, a, b, c = j % 4, j // 4 % 2, j // 8 % 2, j // 16
        row = rows[x_y]
        prob = (1 - d) * row[a + 2 * b] / sum(row) if b == c else d / 4
        out.append(prob / 4)
    return out


def mix(diagonal, permille):
    """Interpolate towards the neutral bet, using only integer operations."""
    return [SCALE + ((w - SCALE) * permille + 500) // 1000 for w in diagonal]


def plan(
    arm="bounded",
    schedule="adaptive",
    extension="range",
    candidates=None,
    prior=None,
    evidence="simulation",
    block=RATE,
    expected_slots=None,
    job="demo",
    source="Kavuri-v2-V-to-VII",
    source_hash=None,
    geometry=None,
    slots=1,
    attempt=1,
):
    if candidates is None:
        scales = [600, 700, 800] if arm == "bounded" else [800, 900, 1000]
        if schedule != "adaptive":
            scales = [scales[-2 if arm == "bounded" else -1]]
        candidates = [mix(DIAG, v) for v in scales]
    if prior is None:
        prior = [round(5_000_000 * q) for q in law()]
    p = dict(
        version="bell-xor/2",
        arm=arm,
        source=source,
        source_sha256=source_hash or digest(DATA),
        geometry=geometry or dict(GATES),
        extension=extension,
        job=job,
        evidence=evidence,
        schedule=schedule,
        candidates=candidates,
        prior=prior,
        attempt=attempt,
        slots=slots,
        block=block,
        expected_slots=(60000000 if arm == "bounded" else 30000000)
        if expected_slots is None
        else expected_slots,
        assumptions=ASSUMPTIONS.copy(),
        claim=CLAIM,
    )
    validate(p)
    return p


def make_fixture(folder):
    """Development seed only. Included files make offline replay standard-library only."""
    import numpy as np

    rng = np.random.Generator(np.random.PCG64(160919))
    p = plan()
    bins = rng.multinomial(p["block"], law(), size=240)
    (folder / "demo.plan").write_bytes(wire(p))
    (folder / "demo.jsonl").write_bytes(b"".join(wire(row.tolist()) for row in bins))


if __name__ == "__main__":
    make_fixture(ROOT / "data")
