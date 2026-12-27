"""Compile two predictable stake policies in a moving lattice of lower scores.

The table commits only the actions. Prefixes outside its range still have
a legal action. Their mass is discarded in the power calculation.
"""

import argparse
import gzip
import struct
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import UNIT, ceiling, digest, log_tick, require, wire
from scripts import finish_math as fm
from scripts import ordered_power as op

# total slots, final decision window, subdivisions of one loss,
# width in losses, decreasing stakes in millionths
DESIGNS = {
    "peak": (5431, 400, 160, 80, (152800, 117153, 86445, 34837)),
    "joint": (
        5409,
        400,
        512,
        80,
        (
            153840,
            143956,
            122926,
            113183,
            106251,
            92455,
            73293,
            61067,
            57008,
            40851,
            19505,
        ),
    ),
}
FILE = "stake-policy.json"


def design(name):
    n, window, mesh, width, stakes = DESIGNS[name]
    ticks = []
    for s in stakes:
        ticks.append([log_tick(2_000_000 + k * s, 2_000_000) for k in (1, -3)])
    win, loss = ticks[0]
    moves = [[ceiling(mesh * (win - v), win - loss) for v in pair] for pair in ticks]
    require(
        moves[0] == [0, mesh] and all(0 <= i < j <= mesh for i, j in moves),
        "integer steps",
    )
    charge = 480 * stakes[0] * 10**9
    if name == "joint":
        num = n * UNIT + charge
        price = log_tick(num, n * UNIT, True)
        require(price == check.ln_bounds(F(num, n * UNIT))[1], "charge rounding")
        charge = n * price
    return {
        "horizon": n,
        "window": window,
        "mesh": mesh,
        "width": width * mesh,
        "stakes_ppm": list(stakes),
        "log_ticks": ticks,
        "moves": moves,
        "debit_ticks": charge,
        "cut_ticks": fm.GATE,
    }


def head(b, t):
    win, loss = b["log_ticks"][0]
    return (t * win - b["debit_ticks"] - b["cut_ticks"]) * b["mesh"] // (win - loss)


def reward(b, t, h):
    """One available switch. Code menu size plus k commits to the first k setting strings."""
    d = b["horizon"] - t
    if not 1 <= d <= 6:
        return 0
    win, loss = b["log_ticks"][0]
    loss_index = head(b, t) + h
    v = (
        t * win
        - ceiling(loss_index * (win - loss), b["mesh"])
        - b["debit_ticks"]
        - b["cut_ticks"]
    )
    require(v < 0, "already eligible")
    # A small additional rounding buffer lets a separate log checker
    # validate a chosen action using a different range reduction.
    if v - 40 <= -fm.CUT * UNIT:
        return 0
    return fm.terminal(v - 40, d, False)[1]


def start_mass(b, values):
    """Back through the exact full-stake prefix, always stopping on a hit."""
    n = b["horizon"] - b["window"]
    mesh = b["mesh"]
    limit = (head(b, n) + b["width"]) // mesh + 1
    p = op.LOW
    q = op.SCALE - p
    table = [0] * (limit + 1)
    for j in range(limit):
        i = mesh * j - head(b, n)
        table[j] = fm.M if i <= 0 else values[i]
    for t in range(n - 1, -1, -1):
        first = max(0, head(b, t) // mesh + 1)
        table[:first] = [fm.M] * first
        for j in range(first, min(t + 1, limit)):
            table[j] = (p * table[j] + q * table[j + 1]) >> op.GRID
    return table[0]


def compile_policy(name):
    b = design(name)
    n, dmax, mesh, w = (b[f] for f in ("horizon", "window", "mesh", "width"))
    op.law()
    p = op.LOW
    q = op.SCALE - p
    # Right padding covers both successors. Nonpositive indices all pay one.
    values = [0] * (w + mesh + 2)
    stream = bytearray()
    totals = Counter()
    for d in range(1, dmax + 1):
        t = n - d
        offset = head(b, t) - head(b, t + 1)
        require(-mesh <= offset <= 0, "lattice shift")
        next_row = [0] * len(values)
        codes = []
        moves = [(u + offset, v + offset) for u, v in b["moves"]]
        for i in range(1, w + 1):
            price = -1
            pick = 0
            for index, (x, y) in enumerate(moves):
                a = fm.M if i + x <= 0 else values[i + x]
                z = fm.M if i + y <= 0 else values[i + y]
                trial = (p * a + q * z) >> op.GRID
                if trial > price:
                    pick, price = index, trial
            if d <= 6:
                leaves = reward(b, t, i)
                wager = leaves << (fm.B - 3 * d)
                if wager > price:
                    pick, price = len(moves) + leaves, wager
            next_row[i] = price
            codes.append(pick)
        totals.update(min(i, len(moves)) for i in codes)
        if d <= 6:
            stream.extend(struct.pack(f"<{w}I", *codes))
        else:
            stream.extend(bytes(codes))
        values = next_row
    initial = start_mass(b, values)
    lower = (initial - ceiling(n * fm.M, op.SCALE)) * fm.SCALE // fm.M
    require(lower >= fm.TARGET, "lower not established")
    b.update(
        table_sha256=digest(stream),
        table_size=len(stream),
        action_counts=[totals[i] for i in range(len(b["moves"]) + 1)],
        probability_lower_ppt=lower,
    )
    print(name, lower, b["action_counts"], b["table_sha256"], flush=True)
    return b, bytes(stream)


def run(folder, write):
    if write:
        folder.mkdir(parents=True)
    result = {}
    for name in DESIGNS:
        data, raw = compile_policy(name)
        file = folder / ("stake-" + name + ".bin.gz")
        if write:
            with file.open("xb") as f:
                f.write(gzip.compress(raw, mtime=0))
        with gzip.open(file, "rb") as f:
            require(f.read(len(raw) + 1) == raw, "action table changed")
        result[name] = data
    cert = wire(result)
    if write:
        with (folder / FILE).open("xb") as f:
            f.write(cert)
    else:
        require((folder / FILE).read_bytes() == cert, "policy report changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--write", type=Path)
    a = parser.parse_args()
    run(a.write or ROOT / "results", a.write is not None)
