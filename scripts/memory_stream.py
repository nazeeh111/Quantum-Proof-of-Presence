"""One-pass order-sensitive verifier for synthetic packed or timed records."""

import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv import core, lab
from qpv.core import digest, require, wire
from qpv.design import GATES
from scripts import memory_math as law
from scripts import ports
from scripts.advance import receive

RULES = (
    "predict",
    "delayed",
    "symmetric",
    "locked",
    "untuned",
    "always_directed",
    "cover",
)
SIGNAL = bytes(32 if i // 8 == 1 else 64 if i // 8 == 2 else 0 for i in range(256))
VERSION = "bell-broadcast/1"


def plan(rule, source, *, timed=False, cap=law.HORIZON):
    require(
        rule in RULES
        and isinstance(source, str)
        and source.startswith("SIMULATED.")
        and len(source) <= 160
        and type(cap) is int
        and law.PILOT < cap <= law.HORIZON
        and cap % law.LOOK == 0,
        "plan",
    )
    return {
        "version": VERSION,
        "scope": "synthetic-broadcast-only",
        "format": "tagged38" if timed else "six-bit",
        "source": source,
        "rule": rule,
        "tables": {k: law.scores(k) for k in law.STAKES},
        "geometry": dict(GATES),
        "assumptions": list(core.ASSUMPTIONS),
        "nominal": law.HORIZON,
        "cap": cap,
        "block": law.LOOK,
        "pilot": law.PILOT,
        "calibration_cut": [93, 400],
        "attempt": 1,
        "attempts": 1,
        "risk_bits": 64,
        "budget": law.BOUND,
    }


def update(data, memory, lag):
    """Previous symbol determines a current table, including across packets."""
    if not lag:
        return [data.count(j) for j in range(32)], b""
    history = memory + data.translate(SIGNAL)
    # No carries. Each byte is the current five-bit symbol and two history bits.
    raw = int.from_bytes(data, "little") | int.from_bytes(history[:-lag], "little")
    codes = raw.to_bytes(len(data), "little")
    return [
        codes.count(j + 32) + codes.count(64 + law.swap(j)) for j in range(32)
    ], history[-lag:]


def consume(spec, source, spool=None):
    """Consume only complete packets up to and including the first eligible hit."""
    require(
        wire(spec)
        == wire(
            plan(
                spec["rule"],
                spec["source"],
                timed=spec["format"] == "tagged38",
                cap=spec["cap"],
            )
        ),
        "plan changed",
    )
    core.geometry(spec, spec["nominal"])
    tagged = spec["format"] == "tagged38"
    step = spec["block"]
    raw = sha256()
    trace = sha256(b"broadcast-trace/1\x00" + wire(spec))
    method = spec["rule"]
    lag = 0 if method in ("symmetric", "locked") else 2 if method == "delayed" else 1
    memory = bytes(lag)
    seen = active = 0
    covered = method == "cover"
    scores = [0] * (4 if covered else 1)
    cutoff = (66 if covered else 64) * core.log_tick(2, 1, True)
    while seen < spec["cap"]:
        data = receive(source, step * (38 if tagged else 1))
        symbols = (
            lab.convert(data, seen, spec["geometry"]) if tagged else data
        ).translate(core.INDEX)
        require(len(symbols) == step and 255 not in symbols, "encoding")
        if spool is not None:
            require(spool.write(data) == len(data), "short storage")
        raw.update(data)
        if seen == 0:
            count = [symbols.count(j) for j in range(32)]
            pilot = sum(count[8:24])
            table = {
                "symmetric": "average",
                "untuned": "plain",
                "always_directed": "directed",
            }.get(method, law.fit(pilot))
            labels = (
                ["plain", "directed", "directed", "directed"] if covered else [table]
            )
            bets = [ports.table(spec["tables"][k]) for k in labels]
            debits = [s * spec["budget"] for _, s in bets]
        else:
            count, memory = update(symbols, memory, lag)
            active += sum(count)
            groups = [count]
            if covered:
                cells, _ = update(symbols, b"", 0)
                groups = [count, count, cells, [cells[law.swap(j)] for j in range(32)]]
                count = [count, cells]
            for j, (logs, _) in enumerate(bets):
                scores[j] += core.dot(groups[j], logs)
        trace.update(wire([seen, count]))
        seen += step
        winners = [i for i, r in enumerate(scores) if r >= cutoff + debits[i]]
        if winners:
            break
    return {
        "version": VERSION,
        "plan": spec,
        "pin": digest(wire(spec)),
        "raw_sha256": raw.hexdigest(),
        "chain_sha256": trace.hexdigest(),
        "pilot_mismatches": pilot,
        "selected": "cover" if covered else table,
        "consumed": seen,
        "active_slots": [active, active, seen - step, seen - step]
        if covered
        else [active],
        "winner": winners[0] if winners else None,
        "lower_log_ticks": scores,
        "unit": core.UNIT,
        "threshold_upper_ticks": cutoff,
        "debit_upper_ticks": debits,
        "risk_denominator": 1 << 64,
        "physical_verified": False,
        "status": "CROSSING" if winners else "TIMEOUT",
        "enclosure": core.geometry(spec, seen),
    }
