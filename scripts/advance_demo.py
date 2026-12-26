"""Exact controls for the completed-score stream. No measured observations."""

import argparse
import hashlib
import io
import json
import sys
import tempfile
from fractions import Fraction as Q
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import advance_check as audit
import check
from qpv import core, design
from qpv.core import digest, parse, require, wire
from scripts import advance as engine
from scripts import vertices

FIXED = ROOT / "math/matched-reference.plan"
OUT = ROOT / "results/advance-bounds.json"
WITNESSES = {
    ("printed", "constant"): (13158, 90110, 146732),
    ("printed", "constant_ns"): (6235, 97093, 146672),
    ("reference", "constant"): (86, 105564, 144350),
    ("reference", "constant_ns"): (172, 105641, 144187),
}


def example(which="reference", mode="constant"):
    d = parse(FIXED.read_bytes())
    if which == "printed":
        d["candidates"] = [list(design.DIAG)]
    counts = WITNESSES[which, mode]
    # Cells 1,2,7 in row-major agreement order. The synthetic split uses U=0.
    block = b"".join(bytes([b]) * n for b, n in zip((8, 48, 57), counts, strict=True))
    require(len(block) == d["block"] == 250_000, "control size")
    d.update(
        evidence="packed-replay",
        version=engine.VERSION,
        job=f"sharp-{which}-{mode}",
        source="constructed-agreements",
        source_sha256=digest(wire(counts)),
        extension=mode,
    )
    return d, block


def check_vertices(boxes, info):
    upper = info["upper"]
    weights = info["weights"]
    v = []
    for x, y, a, b in vertices.COLS:
        i = x + 2 * y + 4 * a + (24 * b if b < 2 else 8)
        v.append(weights[i])
    values = [Q(sum(c * f for c, f in zip(z, v, strict=True)), 4 * n) for n, z in boxes]
    require(
        min(values) == info["minimum"] and max(values) == upper, "projected vertices"
    )


def coverage(info):
    t = info["completed"]
    active = [v for v in engine.ASSIGNMENTS if sum(t[k] for k in v) == info["upper"]]
    require(len(active) in (8, 16), "active count")
    cells = [sum(int(i in v) for v in active) for i in range(16)]
    require(
        sorted(cells) == ([1] * 8 + [3] * 8 if len(active) == 8 else [4] * 16),
        "tight weights",
    )
    # At equal end inputs h=1/8 per Alice outcome in the nonconstant case.
    # D=p-h/2. Every listed cell is in the order x+2y+4a+8b+16c.
    masses = []
    atom = Q(1, 2 * len(active)) if len(active) == 8 else Q(1, 8)
    for j in range(32):
        b, c = (j >> 3) & 1, j >> 4
        p = Q(cells[4 * (j % 4) + ((j >> 2) & 1) + 2 * b], len(active))
        masses.append(p - atom if b == c else atom)
    require(
        min(masses) == atom and all(sum(masses[i::4]) == 1 for i in range(4)),
        "full support",
    )
    require(
        sum(p * t for p, t in zip(masses, info["weights"], strict=True))
        == 4 * info["upper"],
        "attainment",
    )
    return {"tight_deterministic": len(active), "minimum_ordered_atom": str(atom)}


def sharp(which, mode, boxes):
    plan, raw = example(which, mode)
    f = plan["candidates"][0]
    old, rate = check.factors(f, mode)
    better, c, info = engine.complete(f, mode)
    require((better, c) == audit.normal_form(f, mode), "normal form")
    check_vertices(boxes, info)
    d = 480 * (rate - c) // max(old)
    expect = plan["block"] - d
    threshold = 64 * check.ln_bounds(Q(2))[1]

    def margin(n, terms, r):
        return core.dot(core.histogram(raw[:n]), terms) - 480 * r - threshold

    margins = [
        margin(len(raw), old, rate),
        margin(expect, better, c),
        margin(expect - 1, better, c),
    ]
    # The two first runs have nonpositive increments. The last one is positive.
    require(
        better[4] <= 0
        and better[24] <= 0 < better[29]
        and margins[2] < 0 <= min(margins[:2]),
        "sharp witness",
    )
    source, trace, spool = io.BytesIO(raw), io.BytesIO(), io.BytesIO()
    cert = engine.consume(plan, source, trace, spool)
    require(
        source.tell() == cert["consumed"] == expect
        and spool.getvalue() == raw[:expect]
        and cert["reference_not_before"] == len(raw)
        and cert["status"] == "CROSSING",
        "earliest look",
    )
    return {
        "diagonal": which,
        "reference_extension": mode,
        "advance_slots": d,
        "control_run_lengths": list(WITNESSES[which, mode]),
        "control_plan_sha256": digest(wire(plan)),
        "certificate_sha256": digest(wire(cert)),
        "original_rate_ticks": rate,
        "completed_rate_ticks": c,
        "largest_original_tick": max(old),
        "witness_margin_ticks_old_new_one_earlier": margins,
        "minimum_gain_ticks": min(x - y for x, y in zip(better, old, strict=True)),
        "completed_table": info,
        "coverage": coverage(info),
    }


def naive():
    p = parse(FIXED.read_bytes())
    f = p["candidates"][0]
    g = [f[i ^ 4] for i in range(16)]
    p.update(schedule="adaptive", expected_slots=250_000, candidates=[f, g])
    p["prior"][10] = 1
    source = core.Stream(p)
    other = core.Stream(p)
    other.menu = [engine.complete(d, p["extension"])[:2] for d in (f, g)]
    i, j = source.next_choice(), other.next_choice()
    counts = [0] * 32
    counts[30] = 250_000
    source.take(counts, None, i)
    other.take(counts, None, j)
    correct = dict(p, version=engine.VERSION, evidence="packed-replay")
    # X=0, U=0, V=1, A=1 and both replies 1.
    response = engine.consume(
        correct, io.BytesIO(b"\x3c" * 250_000), io.BytesIO(), io.BytesIO()
    )
    require(
        i == 0
        and j == 1
        and source.accepted
        and not other.accepted
        and response["status"] == "CROSSING",
        "selection counterexample",
    )
    return {
        "prior_symbol": 10,
        "test_symbol": 30,
        "original_choice": i,
        "reselected_choice": j,
        "reselected_margin_ticks": other.score - other.budget * other.slope - other.cut,
        "original_margin_ticks": source.score
        - source.budget * source.slope
        - source.cut,
        "shadow_stop": response["consumed"],
    }


def prove():
    boxes = vertices.vertices()
    require(len(boxes) == 180, "merged boxes")
    repeated = [sharp(k, v, boxes) for k, v in WITNESSES]
    printed = list(design.DIAG)
    constant = core.table(printed, "constant")[0]
    simple = core.table(printed, "range")[0]
    require(min(simple[8:24]) < min(constant[8:24]), "need the shift")
    return {
        "scope": "Mathematical and constructed controls only. No measurement of time or location.",
        "merged_vertices": len(boxes),
        "tables": repeated,
        "selection": naive(),
        "mismatch_min_ticks": {
            "plain_average": min(simple[8:24]),
            "constant": constant[8],
        },
    }


def exercise(wd):
    p, raw = example()
    file = wd / "plan"
    file.write_bytes(wire(p))
    path = wd / "ordered.slots"
    path.write_bytes(raw)
    pin = hashlib.sha256(file.read_bytes()).hexdigest()
    out = wd / "checked"
    cert = engine.run(file, path, out, wd / "attempts.sqlite", pin)
    again = audit.verify(
        out / "plan",
        out / "trace.jsonl",
        out / "certificate.json",
        out / "prefix.slots",
        pin,
        True,
    )
    require(again == cert and cert["consumed"] == 249386, "unexpected example")
    print(
        "Constructed control. Checked at",
        cert["consumed"],
        "slots. Reference not before",
        cert["reference_not_before"],
    )
    print("Plan pin", pin)
    print("No optical data or measured times.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument(
        "--export", type=Path, help="fresh directory for a constructed decision"
    )
    ap.add_argument(
        "--write", type=Path, help="save mathematical controls to a new file"
    )
    a = ap.parse_args()
    result = prove()
    payload = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    if a.write:
        with a.write.open("xb") as save:
            save.write(payload)
    else:
        require(OUT.read_bytes() == payload, "changed controls")
    for key in result["tables"]:
        print(
            key["diagonal"], key["reference_extension"], key["advance_slots"], "slots"
        )
    if a.export:
        a.export.mkdir(parents=True, mode=0o700)
        exercise(a.export)
    else:
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(
            dir=ROOT / "build", ignore_cleanup_errors=True
        ) as wd:
            exercise(Path(wd))


if __name__ == "__main__":
    main()
