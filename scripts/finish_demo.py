"""Constructed, fully tagged neighboring leaves and an ordinary crossing."""

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import finish_check
from qpv import lab
from qpv.core import digest, require, wire
from scripts import finish

RESULT = ROOT / "results/finish-controls.json"
KINDS = ("switch", "neighbor", "fixed", "ordinary", "timeout")


def plan(kind):
    label = "manufactured-finish-" + kind
    return finish.template(
        "fixed" if kind == "fixed" else "adaptive",
        label,
        "synthetic-routing",
        digest(wire([label, "losses-first", 1])),
    )


def construct(kind):
    """A public software test. No challenge or result here is an observation."""
    p = plan(kind)
    n = p["expected_slots"]
    rules = p["terminal"]["rules"]
    if kind in ("switch", "neighbor", "fixed"):
        d, j, k = max(rules, key=lambda r: (r[0], r[2]))
        rank = k - int(kind != "neighbor")
    else:
        d, j, k = 0, (n if kind == "timeout" else 0), None
        rank = 0
    s, t, r, u, lo, hi = p["geometry"]["gates_ps"]
    data = bytearray()
    for i in range(n):
        q = i % 8 if i < n - d else (rank >> (3 * (n - i - 1))) & 7
        x, y, z = q & 1, q >> 1 & 1, q >> 2
        a = (i >> 3) & 1
        bit = a ^ (x * (y ^ z)) ^ int(i < j)
        ra, rb = (-1, u) if y ^ z else (r, u + 1)
        data.extend(lab.TAG.pack(i, x, y, z, a, bit, bit, s, t, lo, hi, ra, rb))
    return p, bytes(data), d, k, rank


def demo(folder, kind):
    job = folder / kind
    job.mkdir(parents=True)
    p, data, d, k, r = construct(kind)
    spec = job / "input.plan"
    spec.write_bytes(wire(p))
    pin = digest(wire(p))
    tape = job / "stream.tags"
    tape.write_bytes(data)
    home = job / "issued"
    v = finish.run(spec, tape, home, job / "ledger.sqlite", pin)
    copy = finish_check.verify(
        home / "plan",
        home / "trace.bin",
        home / "certificate.json",
        home / "prefix.bin",
        pin,
    )
    require(
        wire(copy) == wire(v)
        and (home / "prefix.bin").read_bytes() == data[: 38 * v["consumed"]],
        "independent bytes",
    )
    require(
        (v["status"] == "CROSSING") == (kind not in ("timeout", "neighbor")), "decision"
    )
    if k is not None:
        require(
            (v["setting_slots"], v["favorable_leaves"], v["setting_rank"]) == (d, k, r),
            "constructed switch",
        )
    require(
        (kind == "ordinary") == (v["consumed"] < p["expected_slots"]),
        "first eligible crossing",
    )
    result = {
        k: v[k]
        for k in (
            "plan_sha256",
            "consumed",
            "bell_slots",
            "status",
            "favorable_leaves",
            "setting_rank",
            "prefix_sha256",
            "binding_sha256",
        )
    }
    result["certificate_sha256"] = digest(wire(v))
    print(kind, v["status"], v["consumed"], pin, flush=True)
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--export", type=Path)
    cli.add_argument("--write", type=Path)
    a = cli.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as t:
        folder = a.export or Path(t) / "new"
        folder.mkdir(mode=0o700, parents=True)
        data = wire({k: demo(folder, k) for k in KINDS})
        if a.write:
            with a.write.open("xb") as f:
                f.write(data)
        else:
            require(data == RESULT.read_bytes(), "control drift")
    print("Constructed leaves only. No laboratory evidence.")


if __name__ == "__main__":
    main()
