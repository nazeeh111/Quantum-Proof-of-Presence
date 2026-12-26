"""Run deterministic engineering controls or an ordered replay of the old March tape."""

import argparse
import hashlib
import json
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import port_check
from qpv import core, lab
from qpv.core import digest, require, wire
from scripts import advance, ports

OUT = ROOT / "results/ordered-controls.json"
SEED = 202612260733
BOUNDARY = "constructed"
MODEL = "static"
MARCH = "march"


def setup(mode):
    p = core.parse((ROOT / "math/matched-reference.plan").read_bytes())
    require(p["slots"] == 1 and p["arm"] == "bounded", "attempt")
    if mode == MARCH:
        p = core.parse((ROOT / "data/march2017-prefit.json").read_bytes())["plans"][
            "paper_stop"
        ]
        require(
            len(p["candidates"]) == 1 and p["block"] == 250_000, "fixed March reference"
        )
        logs, charge, info = advance.complete(p["candidates"][0], p["extension"])
        data = info["weights"]
        require(
            ports.table(data) == port_check.factors(data) == (logs, charge),
            "completion identity",
        )
        p.update(candidates=[data], job="ordered-march", evidence="packed-replay")
    else:
        require(mode in (BOUNDARY, MODEL), "example name")
        raw = mode == MODEL
        p.update(
            candidates=[ports.win(334_000_000 if raw else 1_550_000_000)],
            block=1000 if raw else 1,
            expected_slots=100_000 if raw else 5459,
            job="ordered-" + mode,
            evidence="timed-replay",
            source="simulation-static" if raw else "boundary-losses-first",
            source_sha256=digest(wire([mode, SEED] if raw else [mode, 851, 4608])),
        )
    p.update(version=ports.VERSION, extension=ports.EXTENSION)
    ports.validate(p)
    port_check.policy(p)
    return p


def tagged(mode, p):
    """An exact-decision boundary and a separate pseudo-random engineering trace."""
    s, t, r, u, lo, hi = p["geometry"]["gates_ps"]
    rng = random.Random(SEED)
    for i in range(p["expected_slots"]):
        if mode == BOUNDARY:
            x, l, h, a = (i % 2, i // 2 % 2, i // 4 % 2, i // 8 % 2)
            y = l ^ h
            z = a ^ (x * y) ^ int(i < 851)
            b, c = z, z
            # The unused port is late or absent, including when z=1.
            ra, rb = (r, -1) if y == 0 else (r + 1, u)
        else:
            x, l, h, a = (rng.randrange(2) for _ in range(4))
            y = l ^ h
            # cos=12/13 and sin=5/13. Conditional equality (after
            # correcting the sign) has probability 25/26 or 18/26.
            loss = int(rng.randrange(26) >= (18 if y else 25))
            z = a ^ (x * y) ^ loss
            b, c = z, z
            ra = r if rng.randrange(100) < 99 else -1
            rb = u if rng.randrange(100) < 41 else -1
        yield lab.TAG.pack(i, x, l, h, a, b, c, s, t, lo, hi, ra, rb)


def packed_identity(path):
    data = json.loads((ROOT / "results/march2017.json").read_bytes())
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for counts, pin in data["frames"]:
            chunk = stream.read(sum(counts))
            require(
                digest(chunk) == pin and core.histogram(chunk) == counts, "March packet"
            )
            h.update(chunk)
        require(
            not stream.read(1) and h.hexdigest() == data["tape_sha256"], "March tape"
        )


def replay(mode, root, tape=None):
    home = root / mode
    home.mkdir()
    p = setup(mode)
    plan = home / "input.plan"
    plan.write_bytes(wire(p))
    pin = digest(wire(p))
    if mode == MARCH:
        packed_identity(tape)
    else:
        tape = home / "simulated.tags"
        with tape.open("xb") as f:
            for record in tagged(mode, p):
                f.write(record)
    dest = home / "checked"
    v = ports.run(plan, tape, dest, home / "registry.sqlite", pin)
    checked = port_check.verify(
        dest / "plan",
        dest / "choices.bin",
        dest / "certificate.json",
        dest / "prefix.bin",
        pin,
    )
    require(wire(v) == wire(checked), "reader disagreement")
    if mode == BOUNDARY:
        require(
            v["consumed"] == 5459 and v["status"] == "CROSSING" and v["frames"] == 5459,
            "boundary stop",
        )
    if mode == MARCH:
        require(
            v["consumed"] == 29_500_000 and v["status"] == "CROSSING",
            "whole packet stop",
        )
    result = {
        k: v[k]
        for k in (
            "status",
            "frames",
            "consumed",
            "max_slope_ticks",
            "debit_upper_ticks",
            "log_lower_ticks",
            "choices_sha256",
            "prefix_sha256",
            "plan_sha256",
            "binding_sha256",
        )
    }
    result["certificate_sha256"] = digest(wire(v))
    print(mode, v["status"], v["consumed"], "pin", pin, flush=True)
    return result


def verify(root, tape, write=None):
    names = [BOUNDARY, MODEL]
    if tape:
        names.append(MARCH)
    table = {name: replay(name, root, tape) for name in names}
    if write:
        require(tape is not None, "recording needed")
        with write.open("xb") as f:
            f.write(wire(table))
    else:
        stored = core.parse(OUT.read_bytes())
        require(
            set(stored) == {BOUNDARY, MODEL, MARCH}
            and all(wire(table[k]) == wire(stored[k]) for k in names),
            "ordered control drift",
        )
        if not tape:
            print(
                "No March tape provided. Only the two synthetic controls were regenerated."
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--export", type=Path, help="new directory to keep raw controls and decisions"
    )
    parser.add_argument(
        "--march", type=Path, help="previously generated March test tape"
    )
    parser.add_argument("--write", type=Path, help="write commitments to a fresh file")
    args = parser.parse_args()
    if args.export:
        args.export.mkdir(parents=True)
        verify(args.export, args.march, args.write)
    else:
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as d:
            verify(Path(d), args.march, args.write)


if __name__ == "__main__":
    main()
