"""Independent arithmetic checks for the grouped inputs and a sharper tube probability.

No imports from the benchmark, statistical producer or position verifier.
Re-evaluate the published affine witnesses, conditional masses, segment
witnesses and clock-free CDFs with an alternative grouping of the lists.
The optional input is a directory of the original ordered shot records.
"""

import argparse
import hashlib
import json
import math
from bisect import bisect_left
from functools import lru_cache
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAVED = "b059853734776750ee7248b18c972685a3643ea5c7e3115ceb6fa48270e95a7c"
SCALE = 10**9
P = 108
DEN = 1 << P
GATES = (108361419555836864, 140361419555836544)
FLOOR = -223143551314210
DIFF = 64538521137571 - FLOOR
GOAL = 977250000
BLOCK = 500
STOP = 60000
TIMES = range(BLOCK, STOP + 1, BLOCK)
TARGET = ROOT / "results/grouped-independent.json"


def must(ok, reason):
    if not ok:
        raise ValueError(reason)


def box(t):
    must(t % 4 == 0, "integer center")
    m = math.isqrt(6 * t)
    return max(0, t // 4 - m), min(t, t // 4 + m)


def gate(t, i):
    return -((t * FLOOR - GATES[i]) // DIFF)


def pack(row, width):
    return int.from_bytes(b"".join(x.to_bytes(width, "little") for x in row), "little")


def survival(n, looks, bounds, bits=80):
    """First departure of a single setting count from the scheduled boxes.

    Multiply nonnegative integer polynomials by packing one coefficient per
    field. Both sums are at most one at scale 2^bits. Thus every coefficient
    fits even if the entire product contributes at one index.
    """
    den = 1 << bits
    field = (2 * bits + 8) // 8
    identity = 1 << (2 * n)
    law = [math.comb(n, i) * 3 ** (n - i) for i in range(n + 1)]
    must(sum(law) == identity and 1 << (8 * field) > den * den, "polynomial width")
    increment = [(w * den) // identity for w in law]
    fixed = pack(increment, field)
    alive = [den]
    previous = 0
    error = 0
    series = []
    for t in looks:
        a, b = bounds(t)
        must(previous <= a <= b <= t, "ordered band")
        first = a - previous
        length = b - a + 1
        convolution = pack(alive, field) * fixed
        mask = (1 << (length * field * 8)) - 1
        slab = ((convolution >> (first * field * 8)) & mask).to_bytes(
            length * field, "little"
        )
        new = [
            int.from_bytes(slab[i : i + field], "little") >> bits
            for i in range(0, len(slab), field)
        ]
        must(sum(new) <= sum(alive) <= den, "probability mass")
        # Conditional mass lost by rounding the packet, then the retained vector.
        error += den - sum(increment) + length
        missed = den - sum(new)
        series.append((max(0, missed - error), missed))
        previous = a
        alive = new
    return series


def surface():
    tail = survival(BLOCK, TIMES, box)
    den = 1 << 80
    intervals = [[(a * 10**15) // den, -((-b * 10**15) // den)] for a, b in tail]
    last = tail[-1][1]
    return {
        "scale": 10**15,
        "per_queue_first_exit": intervals,
        "all_four_stay_lower_ppb": (den - 4 * last) * SCALE // den,
        "four_separate_schedules_lower_ppb": (den - 16 * last) * SCALE // den,
    }


def read(folder, meta):
    queues = []
    for r, id in enumerate(("00", "10", "01", "11")):
        name = "rigetti_a" + id[0] + "b" + id[1] + "_raw.txt"
        v = (folder / name).read_bytes()
        saved = meta["files"][r]
        must(
            hashlib.sha256(v).hexdigest() == saved["sha256"] and saved["file"] == name,
            "provenance",
        )
        pairs = v.splitlines()
        alphabet = [b"0 0", b"0 1", b"1 0", b"1 1"]
        must(
            len(pairs) == 100000
            and [pairs.count(b) for b in alphabet] == saved["counts"],
            "row counts",
        )
        allowed = alphabet[1:3] if r == 3 else alphabet[::3]
        queues.append(bytes(b in allowed for b in pairs))
    return queues


def support(f, t, prices):
    a, b = box(t)
    result = []
    for q, direction in zip(prices, (-1, 1), strict=True):
        value = direction * q * t
        for y in f:
            value += max(direction * (1000 * y[j] - q * j) for j in range(a, b + 1))
        result.append(direction * (value // 1000))
    return result


@lru_cache(None)
def central():
    """Floor the exact binomial numerator at the mode once per n."""
    w = 1
    result = [DEN]
    for n in range(1, STOP + 1):
        w = (w * n) // ((n + 1) // 2)
        result.append((w << P) >> n)
    return result


@lru_cache(2500)
def restricted(n, radius):
    """Symmetric support about n/2 with stepwise lower dyadic weights."""
    lo = (n - radius) // 2
    a = central()[n]
    half = []
    for j in range(n // 2, lo - 1, -1):
        half.append(a)
        a = (a * j) // (n + 1 - j)
    law = half[::-1] + half[(1 - n % 2) :]
    must(len(law) == radius + 1 and sum(law) <= DEN, "weights")
    return law


def pair(A, B, n, a, b):
    """Conditional mass keyed by total first-list and second-list wins."""
    start = max(n - b, a)
    end = min(b, n - a)
    w = restricted(n, end - start)
    values = {}
    for j, x in enumerate(w, start):
        score = A[j] + B[n - j]
        values[score] = values.get(score, 0) + x
    return values


def conditional(f, t, need):
    """Split by the first setting bit instead of the second.

    One pair uses survival sums against the sorted wins of the other pair.
    """
    a, b = box(t)
    lower = 0
    count = 0
    first = max(2 * a, t - 2 * b)
    masses = restricted(t, t - 2 * first)
    for n, p in enumerate(masses, first):
        evens = pair(f[0], f[2], n, a, b)
        odds = pair(f[1], f[3], t - n, a, b)
        keys = sorted(odds)
        tail = list(accumulate((odds[v] for v in reversed(keys)), initial=0))[::-1]
        lower += p * sum(
            k * tail[bisect_left(keys, need - z)] for z, k in evens.items()
        )
        count += (min(b, n - a) - max(a, n - b) + 1) ** 2
    upper = lower + count * (3 * t + 3) * DEN**2
    return lower * SCALE // DEN**3, min(SCALE, -((-upper * SCALE) // DEN**3))


def segment(f, t, u):
    """Scan the right endpoint backwards while maximizing over later returns."""
    a, b = box(t)
    c, d = box(u)
    best = u - t
    for q in (780, 800, 820):
        v = q * (u - t)
        for arr in f:
            right = d
            maximum = delta = -(10**10)
            for i in range(b, a - 1, -1):
                while right >= max(c, i):
                    maximum = max(maximum, 1000 * arr[right] - q * right)
                    right -= 1
                delta = max(delta, maximum - 1000 * arr[i] + q * i)
            v += delta
        best = min(best, v // 1000)
    return DIFF * best + FLOOR * (u - t)


def detail(f, ref):
    points = ref["points"]
    result = ref["result"]
    must([u["t"] for u in points] == list(TIMES), "looks")
    compared = []
    for i, z in enumerate(points):
        t = z["t"]
        l, h = support(f, t, z["prices"])
        must([l, h] == z["wins"], "affine witness")
        for j in range(2):
            k = gate(t, j)
            x, y = z["mass"][j]
            if h < k:
                must(x == y == 0, "impossible look")
            elif l >= k:
                must(y == SCALE and SCALE - x < 50000, "certain on count event")
            else:
                a, b = conditional(f, t, k)
                must(x <= a <= b <= y, "reported band misses dyadic result")
                compared.append([t, j, a, b])
    must(len(compared) > 0, "no tests near transitions")
    for j, name in enumerate(("averaged", "setting")):
        curve = result["arms"][name]["first_ppb"]
        # Independently bound coverage with the whole-horizon tube.
        eps = SCALE - surface_once()["all_four_stay_lower_ppb"]
        earliest = latest = None
        total = 0
        guaranteed = 0
        for v, original in zip(points, curve, strict=True):
            t = v["t"]
            k = gate(t, j)
            if v["wins"][0] >= k:
                a, b = SCALE - eps, SCALE
            elif v["wins"][1] < k:
                a = b = 0
            else:
                a, b = next((l, h) for time, r, l, h in compared if (time, r) == (t, j))
            total += b
            guaranteed = max(guaranteed, a)
            must(
                guaranteed <= original[1] and original[0] <= total + eps,
                "CDF inconsistency",
            )
            if total + eps >= GOAL and earliest is None:
                earliest = t
            if guaranteed >= GOAL and latest is None:
                latest = t
        must(
            [earliest, latest] == result["arms"][name]["quantile_slots"],
            "target mismatch",
        )
    # Re-derive possible low hit indices, tested cuts, and both lead endpoints.
    first_high = next(v["t"] for v in points if v["wins"][0] >= gate(v["t"], 1))
    first_low = next(v["t"] for v in points if v["wins"][1] >= gate(v["t"], 0))
    last_low = next(v["t"] for v in points if v["wins"][0] >= gate(v["t"], 0))
    delays = []
    cuts = []
    for start in points:
        t = start["t"]
        if t > last_low:
            break
        if start["wins"][1] < gate(t, 0):
            continue
        rows = []
        end = None
        for v in points:
            u = v["t"]
            if u < t or v["wins"][1] < gate(u, 1):
                continue
            m = segment(f, t - BLOCK, u)
            rows.append([u, m])
            if m > GATES[1] - GATES[0]:
                delays.append(u - t)
                end = u
                break
        cuts.append([t, end, rows])
    must(cuts == result["lead"]["candidates"], "paired segments")
    must(
        [min(delays), first_high - first_low] == result["lead"]["paired_lead_slots"],
        "lead",
    )
    return compared


@lru_cache(None)
def surface_once():
    return surface()


def run(folder):
    raw = (ROOT / "results/grouped.json").read_bytes()
    must(hashlib.sha256(raw).hexdigest() == SAVED, "frozen record")
    output = {"source_sha256": SAVED, "tube": surface_once()}
    print(
        "Probability lower bound in ppb",
        output["tube"]["all_four_stay_lower_ppb"],
        flush=True,
    )
    if folder:
        recorded = json.loads(raw)
        lists = read(folder, recorded["input"])
        output["recomputed"] = []
        for j, ref in enumerate(recorded["batches"]):
            x = 10000 + 22500 * j
            f = [list(accumulate(v[x : x + 22500], initial=0)) for v in lists]
            out = detail(f, ref)
            output["recomputed"].append(out)
            print("Cross-checked", j, len(out), "conditional masses", flush=True)
    return output


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path)
    ap.add_argument("--write", type=Path)
    opt = ap.parse_args()
    data = run(opt.source)
    if not opt.source:
        if opt.write:
            ap.error("--source required to write all tests")
        saved = json.loads(TARGET.read_bytes())
        must(all(saved[k] == v for k, v in data.items()), "tube differs")
        print(
            "No individual measurements read. Only the count-process bound was regenerated."
        )
        return
    content = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("ascii")
    if opt.write:
        with opt.write.open("xb") as f:
            f.write(content)
    else:
        must(content == TARGET.read_bytes(), "different dyadic cross-check")


if __name__ == "__main__":
    main()
