"""Choose a score before validation. Use only past ordered outcomes, no channel fit."""

import argparse
import hashlib
import io
import math
import sys
from contextlib import ExitStack
from fractions import Fraction as F
from pathlib import Path

from qpv import core, lab
from qpv.core import require, wire
from qpv.design import GATES
from scripts import memory_math as law
from scripts import memory_stream, ports
from scripts.advance import receive

GRID = 10**18
Q = 10**6
UNIT = core.UNIT
EXAMPLE = 900000


def terms(directed, mask):
    """Residual in units 1/64 and twice each affine control."""
    values = []
    columns = []
    for j in range(32):
        direct, controls, folded, even = law.features(j)
        sign = (-1) ** (((mask >> (j & 3)) & 1) ^ ((j & 3) == 3))
        contrast = (direct if directed else folded) + F(1, 2)
        values.append(int(64 * sign * contrast - 32))
        columns.append([int(2 * c) for c in (controls if directed else even)])
    return values, tuple(zip(*columns, strict=True))


def proposal(counts, age):
    # The first mask wins ties. Face signs must multiply to minus one.
    options = []
    for mask in range(16):
        if mask.bit_count() % 2:
            r, columns = terms(bool(age), mask)
            options.append((law.dot(counts, r), -mask, r, columns))
    _, neg, r, columns = max(options)
    weights = [n + 8 for n in counts]
    for _ in range(2):
        for col in columns:
            num = -sum(w * z * s for w, z, s in zip(weights, r, col, strict=True))
            den = sum(w * s * s for w, s in zip(weights, col, strict=True))
            step = max(-32, min(32, round(F(num, den))))
            r = [a + step * s for a, s in zip(r, col, strict=True)]
    return -neg, r


def fit(histograms, total):
    """Deterministic ranking. Only the training histograms enter this step."""
    first = total // 3
    candidates = []
    for lag in range(9):
        for direction in (1, -1) if lag else (1,):
            counts = histograms[lag]
            if direction == -1:
                counts = [counts[law.swap(j)] for j in range(32)]
            mask, residual = proposal(counts, lag)
            a = law.dot(counts, residual)
            b = law.dot(counts, [r * r for r in residual])
            train = first - lag
            size = total - first - lag
            groups = lag + 1
            a -= math.isqrt(10 * groups * b * train // size)
            stake = min(
                2000,
                320000 // max(map(abs, residual)),
                max(1, 480000 * a // max(1, b)),
            )
            cost = (45 + 13 * groups) * 10000 + 480 * stake
            utility = F(stake * (3 * 640000 * a - 2 * stake * b), train * cost)
            table = [core.SCALE + 15625 * stake * z for z in residual]
            candidates.append((utility, lag, direction, mask, stake, table, counts))
    _, d, turn, mask, stake, table, counts = max(candidates, key=lambda x: x[0])
    z = [int(law.inv_root(F(w, core.SCALE), 3) * GRID) - GRID for w in table]
    spread = law.dot(counts, [e * e for e in z])
    q = Q * GRID // (2 * max(map(abs, z)))
    if spread:
        num = 9 * (d + 1) * (first - d) * (GRID * Q) ** 2
        q = min(q, math.isqrt(num // ((total - first - d) * spread)))
    require(q > 0, "invalid validation bet")
    chosen = {
        "streak": int(d != 0),
        "polarity": turn,
        "order": 1,
        "degree": 3,
        "mask": mask,
        "stake": stake,
        "table": table,
    }
    return d, chosen, q, z


def forecast(total, lag, table, q, dev, counts, drift):
    """Fixed validation endpoint via one affine bet in each overlapping lane."""
    logs = [core.log_tick(GRID * Q - q * w, GRID * Q) for w in dev]
    evidence = law.dot(counts, logs)
    g = lag + 1
    size = total - total // 3 - lag
    upper = F((4606 * g * (UNIT // 1000) - evidence) * Q, UNIT * q * size)
    width = F(max(dev) - min(dev), GRID)
    edge = upper + width * F(drift, Q)
    _, debit = ports.table(table)
    fixed = F(law.TICKS + 480 * debit, 3 * UNIT) + F(4363 * g, 1000)

    def allowed(n):
        return -(fixed + F(n, 3 * UNIT)) / (n - lag)

    tolerance = min(Q, math.floor((allowed(law.HORIZON) - upper) * Q / width))
    n = 0
    if edge <= allowed(law.HORIZON):
        earliest = (fixed - lag * edge) / (-edge - F(1, 3 * UNIT))
        n = law.LOOK * math.ceil(earliest / law.LOOK)
        require(n > lag and edge <= allowed(n), "forecast arithmetic")
    return {
        "slots": n,
        "max_drift_ppm": max(-1, tolerance),
        "upper_excess": str(upper),
        "validation_ticks": evidence,
    }


def aggregate(stream, offset, size, labels, timed, commit):
    histories = {d: bytes(d) for d in labels}
    data = {d: [0] * 32 for d in labels}
    remaining = size
    while remaining:
        length = min(25000, remaining)
        raw = receive(stream, (38 if timed else 1) * length)
        commit.update(raw)
        packed = lab.convert(raw, offset, GATES) if timed else raw
        cells = packed.translate(core.INDEX)
        require(255 not in cells, "invalid pilot symbol")
        for d, prior in histories.items():
            values, histories[d] = memory_stream.update(cells, prior, d)
            for j, n in enumerate(values):
                data[d][j] += n
        remaining -= length
        offset += length
    return list(data.values())


def learn(stream, total, *, timed=False, drift=0):
    """Do not even request the first validation byte before the rule is fixed."""
    require(type(total) is int and 300 <= total <= law.HORIZON, "pilot length")
    require(type(drift) is int and 0 <= drift <= Q, "drift in ppm")
    first = total // 3
    commit = hashlib.sha256()
    training = aggregate(stream, 0, first, range(9), timed, commit)
    d, policy, q, dev = fit(training, total)
    prefix = commit.hexdigest()
    lock = core.digest(wire([prefix, d, policy, q]))
    validation = aggregate(stream, first, total - first, [d], timed, commit)[0]
    require(stream.read(1) == b"", "unexpected pilot suffix")
    if policy["polarity"] < 0:
        validation = [validation[law.swap(j)] for j in range(32)]
    result = forecast(total, d, policy["table"], q, dev, validation, drift)
    return {
        "schema": "ordered-pilot/1",
        "scope": "simulation or offline replay only",
        "transfer": "pathwise bound on future mean lagged inverse moment excess, plus range times drift_ppm/1000000",
        "assumptions": list(core.ASSUMPTIONS),
        "risk_bits": 64,
        "budget": 480,
        "calibration_error_ppm": 10000,
        "future_error_ppm": 12750,
        "geometry": dict(GATES),
        "model": {"lag": max(d, 1), "horizon": law.HORIZON, "packet": law.LOOK},
        "policy": policy,
        "pilot": {
            "timed": timed,
            "length": total,
            "sha256": commit.hexdigest(),
            "training": training,
            "training_sha256": prefix,
            "freeze": lock,
            "validation": validation,
            "lambda_ticks": q,
            "drift_ppm": drift,
        },
        "forecast": result,
    }


def description(p):
    from scripts.channel import seconds

    tag = p["pilot"]
    rule = p["policy"]
    f = p["forecast"]
    n = tag["length"]
    action = "current-symmetric"
    if rule["streak"]:
        turn = "same" if rule["polarity"] == 1 else "other"
        action = "lag {}, {} port at parity zero after a single click".format(
            p["model"]["lag"], turn
        )
    lines = [
        f"Pilot   {n // 3:,} training and {n - n // 3:,} held-out slots. {seconds(n)} s at 250 kHz.",
        f"Rule    {action}. CHSH sign mask {rule['mask']}, slope {rule['stake']}/10000.",
        f"Assumed change   {tag['drift_ppm']:,} ppm of the inverse-moment range.",
    ]
    limit = f["max_drift_ppm"]
    if f["slots"]:
        m = f["slots"]
        lines.append(
            f"CONDITIONAL   {m:,} test slots ({seconds(m)} s). Including pilot acquisition, {seconds(m + n)} s."
        )
        lines.append(
            "99% calibration confidence for at most 1.275% future miss risk under transfer."
        )
    else:
        lines.append(
            "INCONCLUSIVE   No deadline in 60 million test slots under this bound."
        )
    if limit >= 0:
        lines.append(
            f"Maximum change for a 240 s deadline under this bound   {limit:,} ppm."
        )
    else:
        lines.append(
            "Even zero drift gives no deadline. Keep the failure in the study."
        )
    lines.extend(
        [
            "One attempt, 480 units, 2^-64 statistical risk. Transfer and physical premises are unverified.",
            "Design SHA-256  " + core.digest(wire(p)),
        ]
    )
    return "\n".join(lines)


class Unusual:
    """Three interleaved links with negative persistence and a local relabeling."""

    def __init__(self, seed):
        from scripts.channel import Simulator, model

        spec = model("cutoff", rho="-15/16")
        self.sources = [Simulator(spec, 3 * seed + k) for k in range(3)]
        self.offset = 0
        self.relabel = bytes(j if j & 1 else j ^ 8 for j in range(256))

    def read(self, n):
        output = bytearray(n)
        for k in range(3):
            raw = self.sources[(self.offset + k) % 3].read((n + 2 - k) // 3)
            output[k::3] = raw.translate(self.relabel)
        self.offset = (self.offset + n) % 3
        return bytes(output)


def start(argv):
    from scripts import channel, pilot_reader

    ap = argparse.ArgumentParser(
        prog="./channel learn", description=__doc__, allow_abbrev=False
    )
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--demo",
        action="store_true",
        help="synthetic, reversed order and unfamiliar lag",
    )
    group.add_argument(
        "--pilot", type=Path, help="complete chronological pilot recording"
    )
    ap.add_argument("--slots", type=int, help="predetermined number of pilot slots")
    ap.add_argument(
        "--timed", action="store_true", help="pilot uses 38-byte tagged inputs"
    )
    ap.add_argument(
        "--drift-ppm",
        type=int,
        default=0,
        help="assumed change in the mean inverse moment relative to its range",
    )
    ap.add_argument("--save", type=Path, help="write the checked plan to a new file")
    ap.add_argument(
        "--export",
        type=Path,
        help="demo only, save all inputs and receipts in a new directory",
    )
    ap.add_argument("--json", action="store_true", help="print only the plan")
    opt = ap.parse_args(argv)
    require(
        not opt.demo or (opt.slots is None and not opt.timed),
        "demo uses a fixed packed pilot",
    )
    require(
        opt.demo or opt.slots is not None, "--pilot needs a predetermined --slots count"
    )
    require(not opt.export or opt.demo, "export is for demo only")
    with ExitStack() as stack:
        if opt.demo:
            raw = Unusual(7187).read(EXAMPLE)
            stream = io.BytesIO(raw)
            size = EXAMPLE
        else:
            stream = stack.enter_context(opt.pilot.open("rb", buffering=0))
            size = opt.slots
        p = learn(stream, size, timed=opt.timed, drift=opt.drift_ppm)
        stream.seek(0)
        pilot_reader.verify(p, stream)
    pin = core.digest(wire(p))
    if opt.save:
        channel.save(opt.save, wire(p))
    if not opt.json:
        print(
            "CHECKED", "synthetic example" if opt.demo else "offline pilot", flush=True
        )
        print(description(p), flush=True)
    if opt.demo and (opt.export or not opt.json):
        src = Unusual(7188)
        spool = io.BytesIO()
        issued = channel.issue(p, src, spool)
        spool.seek(0)
        expected = channel.reader.evidence(p, pin, spool)
        require(wire(issued) == wire(expected), "independent prefix mismatch")
        if opt.export:
            opt.export.mkdir(mode=0o700)
            for name, data in [
                ("pilot.bin", raw),
                ("design.json", wire(p)),
                ("prefix.bin", spool.getvalue()),
                ("certificate.json", wire(issued)),
            ]:
                channel.save(opt.export / name, data)
        if not opt.json:
            print(
                "CHECKED fresh synthetic prefix",
                expected["status"],
                expected["consumed"],
                "slots",
            )
    if opt.json:
        sys.stdout.buffer.write(wire(p))
