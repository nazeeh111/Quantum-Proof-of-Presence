"""Two visibility levels, one pilot and the same fixed entanglement allowance."""

import argparse
import hashlib
import io
import math
from contextlib import ExitStack
from fractions import Fraction as F
from pathlib import Path

import check
import visibility_check as reader
from qpv import core, lab
from qpv.core import require, wire
from qpv.design import GATES
from scripts import channel, memory_stream, ports
from scripts import memory_math as model
from scripts.advance import receive

PLAN = channel.ROOT / "data/visibility.json"
GRID = 10**18
P = 12500


def positive_matrix(values, v):
    """Upper square roots for the maximum over stopping events."""
    ell = channel.distribution(model.H, model.NEAR, v, (F(12, 13), F(5, 13)))
    rows = [[F(0) for _ in range(3)] for _ in range(3)]
    roots = []
    for w in values:
        target = int(w) * 10**26
        a, b = 0, 2 * GRID
        while a + 1 < b:
            t = (a + b) // 2
            if t * t < target:
                a = t
            else:
                b = t
        require(a * a < target <= b * b, "root")
        roots.append(F(b, GRID))
    for j, q in enumerate(ell):
        k = model.sole(j)
        rows[0][k] += q
        for flip in (0, 1):
            weight = F(7 if flip else 25, 32)
            rows[1][k] += q * weight * roots[model.swap(j) if flip else j]
            rows[2][k] += q * weight * roots[j if flip else model.swap(j)]
    u = [GRID] * 3
    for _ in range(8):
        u = [math.ceil(model.dot(col, u)) for col in rows]
    r = math.ceil(
        GRID * max(model.dot(col, u) / b for col, b in zip(rows, u, strict=True))
    )
    return u, r


def witness(table, slots, positive, v, u=None, r=None):
    if positive:
        u, r = positive_matrix(table, v)
    trials = slots - P
    cost = channel.HIT + 480 * ports.table(table)[1]
    if positive:
        log = F(max(r - GRID, 0) * trials, GRID) - F(cost, 2 * core.UNIT)
    else:
        log = F((r - GRID) * trials, GRID) + F(cost + trials, 3 * core.UNIT)
    bound = log + F(u[0], min(u)) - 1
    return {
        "v": u,
        "r": r,
        "bound_ticks": math.ceil(core.UNIT * model.exp_inverse(-bound)),
    }


def design():
    high, low = F(63, 64), F(15, 16)
    g = channel.propose_design(channel.model(visibility="15/16"))["policy"]
    require(
        g and (g["degree"], g["order"], g["polarity"], g["streak"]) == (3, 1, 1, 1),
        "low table",
    )
    d, p, f = model.scores("directed"), model.scores("plain"), g["table"]
    h = model.endpoint("directed", model.NEAR, 600000, 3)
    minus, zero, plus = g["vector"]
    out = {
        "schema": "visibility-contrast/1",
        "model": reader.ENVELOPE,
        "comparison_class": reader.CLASS,
        "geometry": dict(GATES),
        "assumptions": list(core.ASSUMPTIONS),
        "budget": 480,
        "risk_bits": 64,
        "selector": [P, 5900, 341],
        "deadlines": [600000, 16700000],
        "tables": {"D": d, "P": p, "F": f},
        "witnesses": [
            witness(d, 600000, False, high, h["vector_1e18"], h["contraction_1e18_up"]),
            witness(f, 16700000, False, low, [zero, plus, minus], g["rate"]),
            witness(d, 16700000, True, low),
            witness(p, 600000, True, high),
            witness(f, 600000, True, high),
        ],
    }
    reader.verify(out)
    return out


def select(cells):
    require(len(cells) == P and max(cells) < 32, "incomplete calibration")
    zeroparity = [j for j in cells if (j // 2) % 2 == 0][:5900]
    errors = sum((j // 4 % 2) ^ (j >= 8) for j in zeroparity)
    return [
        "F" if errors >= 341 or len(zeroparity) != 5900 else "D",
        len(zeroparity),
        errors,
    ]


def issue(p, src, sink, *, timed=False):
    reader.verify(p)
    sha = hashlib.sha256()
    trace = hashlib.sha256()
    previous = bytes(1)
    seen = lower = active = 0
    crossed = False
    while seen < 60000000 and not crossed:
        data = receive(src, P * (38 if timed else 1))
        cells = (lab.convert(data, seen, p["geometry"]) if timed else data).translate(
            core.INDEX
        )
        require(len(cells) == P and 255 not in cells, "slot format")
        sha.update(data)
        require(sink.write(data) == len(data), "short write")
        if not seen:
            selected = select(cells)
            prices, charge = ports.table(p["tables"][selected[0]])
        else:
            hist, previous = memory_stream.update(cells, previous, 1)
            lower += core.dot(hist, prices)
            active += sum(hist)
        seen += P
        trace.update(wire([seen, lower, active]))
        crossed = lower >= channel.HIT + 480 * charge
    return {
        "schema": "visibility-prefix/1",
        "plan": p,
        "pin": core.digest(wire(p)),
        "timed": timed,
        "status": "CROSSING" if crossed else "TIMEOUT",
        "consumed": seen,
        "active": active,
        "selection": selected,
        "raw_sha256": sha.hexdigest(),
        "trace_sha256": trace.hexdigest(),
        "debit_upper_ticks": 480 * charge,
        "lower_log_ticks": lower,
        "threshold_upper_ticks": channel.HIT,
        "unit": core.UNIT,
        "budget": 480,
        "risk_denominator": 2**64,
        "enclosure": core.geometry(p, seen),
        "physical_verified": False,
    }


def start(argv):
    cli = argparse.ArgumentParser(
        prog="./channel contrast", description=__doc__, allow_abbrev=False
    )
    cfg = cli.add_mutually_exclusive_group()
    cfg.add_argument(
        "--rebuild", action="store_true", help="recompute tables and witnesses"
    )
    cfg.add_argument(
        "--use", type=Path, help="check and replay a pinned visibility plan"
    )
    cli.add_argument("--save", type=Path, help="write a new plan file")
    cli.add_argument("--pin", help="independently registered SHA-256")
    act = cli.add_mutually_exclusive_group()
    act.add_argument(
        "--simulate",
        choices=["normal", "faint"],
        help="one synthetic run, faint can take longer",
    )
    act.add_argument("--replay", type=Path, help="recording, requires --use and --pin")
    cli.add_argument("--timed", action="store_true", help="38-byte replay records")
    cli.add_argument(
        "--export", type=Path, help="save the checked prefix in a new directory"
    )
    opt = cli.parse_args(argv)
    require(bool(opt.use) == bool(opt.pin), "use --use with --pin")
    require(not opt.replay or opt.use, "replay requires a pinned plan")
    require(not opt.timed or opt.replay, "timed replay only")
    require(not opt.export or opt.simulate or opt.replay, "no data to export")
    p = design() if opt.rebuild else check.single(opt.use or PLAN)[0]
    reader.verify(p, opt.pin)
    if opt.save:
        channel.save(opt.save, wire(p))
    pin = core.digest(wire(p))
    print(
        "CHECKED two fixed visibility levels. 12,500 pilot slots, both returns retained."
    )
    print("97.725% acquisition guarantee   V=63/64 by 2.4 s   V=15/16 by 66.8 s.")
    print(
        "One attempt, 480 units, 2^-64 risk. Requires the specified stationary model for power."
    )
    print("Plan SHA-256", pin, flush=True)
    if opt.simulate or opt.replay:
        with ExitStack() as ctx:
            if opt.replay:
                src = ctx.enter_context(opt.replay.open("rb"))
            else:
                src = channel.Simulator(
                    channel.model(
                        visibility="15/16" if opt.simulate == "faint" else "63/64"
                    ),
                    6541,
                )
            if opt.export:
                opt.export.mkdir(mode=0o700)
                channel.save(opt.export / "plan.json", wire(p))
                sink = ctx.enter_context((opt.export / "prefix.bin").open("x+b"))
            else:
                sink = io.BytesIO() if opt.simulate else channel.Rewind(src)
            actual = issue(p, src, sink, timed=opt.timed)
            sink.seek(0)
            expected = reader.evidence(p, pin, sink, opt.timed)
            require(wire(actual) == wire(expected), "independent replay differs")
            if opt.export:
                channel.save(opt.export / "certificate.json", wire(actual))
            print(
                "Selected",
                expected["selection"][0],
                "with",
                expected["selection"][2],
                "pilot errors in",
                expected["selection"][1],
                "parity-zero observations.",
            )
            print(
                "CHECKED",
                "simulation" if opt.simulate else "replay",
                expected["status"],
                expected["consumed"],
                "slots",
            )
            print("No physical premises or timing facts verified.")
