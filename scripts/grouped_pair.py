"""Post-evaluation joint check for the unresolved fourth grouped quantile.

The saved inputs are explicit. --source rebuilds
all four win lists and three conditional partitions. This is an analytical
probability for a hypothetical setting schedule, never a service clock.
"""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
C_SOURCE = ROOT / "native/two_dates.c"
REGISTERED = ROOT / "results/grouped.json"
PIN = "b059853734776750ee7248b18c972685a3643ea5c7e3115ceb6fa48270e95a7c"
OUTPUT = ROOT / "results/grouped-joint.json"
LOOKS = (15_500, 16_000)
Q = 1 << 62
PPB = 10**9
TARGET = 977_250_000
SPLITS = ((0, 1, 2, 3), (0, 2, 1, 3), (0, 3, 1, 2))
WIN = 64_538_521_137_571
LOSS = -223_143_551_314_210
GATE = 64 * 693_147_180_559_946 + 480 * 200_000_000_000_000


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def cutoff(t):
    k = (GATE - LOSS * t + WIN - LOSS - 1) // (WIN - LOSS)
    v = (WIN - LOSS) * k + LOSS * t
    need(v - (WIN - LOSS) < GATE <= v, "cut")
    return k


def compile_program(folder):
    dst = folder / "two_dates"
    src = folder / "program.c"
    with src.open("xb") as temp:
        temp.write(C_SOURCE.read_bytes())
    subprocess.run(
        [
            "cc",
            "-O3",
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pedantic",
            src,
            "-o",
            dst,
        ],
        check=True,
    )
    return dst


def calculate(exe, n, d, k, h, observations):
    need(len(observations) == 4 and all(len(r) == n + d for r in observations), "lists")
    v = subprocess.check_output(
        [exe, *map(str, (n, d, k, h))], input=b"".join(observations)
    )
    p = list(map(int, v.split()))
    need(len(p) == 4 and min(p) >= 0 and sum(p) <= Q, "mass conservation")
    return p


def source(info, folder):
    """Second reader. Use parity of the ASCII digits without bit packing."""
    data = []
    for i, file in enumerate(info["files"]):
        expected = f"rigetti_a{i % 2}b{i // 2}_raw.txt"
        need(file["file"] == expected, "setting filename")
        raw = (folder / expected).read_bytes()
        need(
            len(raw) == 400_000 and hashlib.sha256(raw).hexdigest() == file["sha256"],
            "identity",
        )
        lines = raw.splitlines()
        need(
            len(lines) == 100_000 and set(lines) <= {b"0 0", b"1 0", b"0 1", b"1 1"},
            "two digits",
        )
        start = 10_000 + 3 * 22_500
        win = bytes((r[0] != r[2]) == (i == 3) for r in lines[start : start + LOOKS[1]])
        data.append(win)
    return data


def enclose(data, parts):
    """For each partition, subtract the *other* lower masses from one."""
    lo = max(sum(p[k] for k in parts) * PPB // Q for p in data)
    hi = min(
        PPB - sum(z for j, z in enumerate(p) if j not in parts) * PPB // Q for p in data
    )
    need(0 <= lo <= hi <= PPB, "incompatible probability evaluations")
    return [lo, hi]


def registered():
    b = REGISTERED.read_bytes()
    need(hashlib.sha256(b).hexdigest() == PIN, "original result identity")
    z = json.loads(b)
    need(
        z["gates"]["setting"] == GATE and [cutoff(t) for t in LOOKS] == [12511, 12899],
        "gates",
    )
    return z


def join(orig, partitions):
    old = orig["batches"][3]["result"]["arms"]
    need(
        old["setting"]["quantile_slots"] == [16000, 16500]
        and old["averaged"]["quantile_slots"] == [13000, 13000],
        "scope",
    )
    need(len(partitions) == len(SPLITS), "all partitions")
    for p in partitions:
        need(
            len(p) == 4
            and all(type(v) is int and 0 <= v <= Q for v in p)
            and sum(p) <= Q,
            "mass domain",
        )
    # Simplex consistency is stronger than checking each marginal alone.
    need(
        sum(max(v) for v in zip(*partitions, strict=True)) <= Q,
        "inconsistent lower masses",
    )
    names = ("neither", "first_only", "second_only", "both")
    bands = {k: enclose(partitions, [i]) for i, k in enumerate(names)}
    either = enclose(partitions, [1, 2, 3])
    margins = [enclose(partitions, [1, 3]), enclose(partitions, [2, 3])]
    cdf = old["setting"]["first_ppb"]
    early = cdf[29][1]
    need(early == 351900, "earlier crossing bound")
    bound = [max(either[0], cdf[31][0]), min(either[1] + early, cdf[31][1])]
    need(bound[0] <= bound[1], "inconsistent CDF")
    for look, p in zip(LOOKS, margins, strict=True):
        r = orig["batches"][3]["points"][look // 500 - 1]
        # An in-band lower limit also bounds the unconditional probability.
        need(r["t"] == look and p[1] >= r["mass"][1][0], "marginal lower")
        need(p[0] <= r["mass"][1][1] + orig["failure_ppb"], "marginal upper")
    low = 16500 if bound[1] < TARGET else 16000
    high = 16000 if bound[0] >= TARGET else 16500
    need(low <= high and cdf[30][1] < TARGET <= cdf[32][0], "quantile")
    return {
        "scope": "Post-evaluation. Fourth fixed group, hypothetical fair choices, single setting-wise test.",
        "original_sha256": PIN,
        "c_sha256": hashlib.sha256(C_SOURCE.read_bytes()).hexdigest(),
        "groups": [list(p) for p in SPLITS],
        "dates": list(LOOKS),
        "win_cutoffs": [cutoff(t) for t in LOOKS],
        "order": list(names),
        "mass_scale": Q,
        "partition_lower_units": partitions,
        "joint_ppb": bands,
        "individual_looks_ppb": margins,
        "either_ppb": either,
        "earlier_union_upper_ppb": early,
        "first_by_16000_ppb": bound,
        "quantile_slots": [low, high],
        "saving_vs_average_slots": [low - 13000, high - 13000],
    }


def compute(origin, exe):
    z = registered()
    wins = source(z["input"], origin)
    recorded = []
    for indexes in SPLITS:
        print("Counting", indexes, flush=True)
        probs = calculate(
            exe,
            LOOKS[0],
            LOOKS[1] - LOOKS[0],
            *(cutoff(t) for t in LOOKS),
            [wins[r] for r in indexes],
        )
        print("Masses", probs, flush=True)
        recorded.append(probs)
    return join(z, recorded)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path)
    cli.add_argument("--write", type=Path)
    a = cli.parse_args()
    if a.source:
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(
            dir=ROOT / "build", ignore_cleanup_errors=True
        ) as d:
            body = compute(a.source, compile_program(Path(d)))
            need(
                hashlib.sha256((Path(d) / "program.c").read_bytes()).hexdigest()
                == body["c_sha256"],
                "source changed during calculation",
            )
    else:
        if a.write:
            cli.error("--write requires sources")
        body = join(
            registered(), json.loads(OUTPUT.read_bytes())["partition_lower_units"]
        )
        print(
            "Arithmetic only. Use --source to verify the joint masses against the original records."
        )
    encoded = (json.dumps(body, sort_keys=True, indent=2) + "\n").encode("ascii")
    if a.write:
        with a.write.open("xb") as f:
            f.write(encoded)
    else:
        need(encoded == OUTPUT.read_bytes(), "joint result changed")
    print(
        "CDF at 16,000 in ppb",
        body["first_by_16000_ppb"],
        "quantile",
        body["quantile_slots"],
    )


if __name__ == "__main__":
    main()
