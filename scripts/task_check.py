"""Independent verifier for the specific 27-file-pair IBM replay.

Only the Python standard library. No imports of the experiment, the policy,
the primary MATLAB decoder or the position verifier. A saved report alone
supports a consistency check. Original files are needed to verify decisions.
"""

import argparse
import hashlib
import io
import itertools
import json
import sys
import zipfile
import zlib
from decimal import ROUND_FLOOR, Decimal, localcontext
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data/tasks.sha256"
AUDIT = ROOT / "results/tasks.json"
BLOB = "44fd11f6eb1e5db94268515b971847959fa6364a1b2de3add669361efc7b9cb9"
UNIT = 10**15
RISK = 44_361_419_555_836_544
METHODS = (
    "frequency_fixed",
    "frequency_endpoint",
    "frequency_locked",
    "frequency_online",
    "threshold_fixed",
    "threshold_endpoint",
    "threshold_locked",
    "threshold_online",
    "geometric",
    "invalid_product",
)


def check(x, why):
    if not x:
        raise ValueError(why)


def encode(v):
    return (json.dumps(v, sort_keys=True, indent=2) + "\n").encode("ascii")


def sha(x):
    return hashlib.sha256(x).hexdigest()


def unique(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs), "duplicate field")
    return result


def integer(data, offset):
    return int.from_bytes(data[offset : offset + 4], "little")


def decode(data, outcomes):
    """Read dense columns in sequence. Check tag, dimensions, length and padding."""
    check(
        data[:19] == b"MATLAB 5.0 MAT-file" and data[124:128] == bytes((0, 1, 73, 77)),
        "MAT type",
    )
    check(
        integer(data, 128) == 15 and integer(data, 132) == len(data) - 136, "zlib tag"
    )
    stream = zlib.decompressobj()
    m = stream.decompress(data[136:], 181000)
    check(
        stream.eof and stream.unused_data == stream.unconsumed_tail == b"",
        "bad deflate",
    )
    check(integer(m, 0) == 14 and integer(m, 4) == len(m) - 8, "MAT matrix")
    pos = 8

    def field(kind, length):
        nonlocal pos
        check(integer(m, pos) == kind and integer(m, pos + 4) == length, "array tag")
        pos += 8
        value = m[pos : pos + length]
        pos += len(value)
        check(
            len(value) == length and not any(m[pos : ((pos + 7) // 8) * 8]),
            "array padding",
        )
        pos = ((pos + 7) // 8) * 8
        return value

    check(field(6, 8) == bytes((9, 0, 0, 0, 0, 0, 0, 0)), "uint8 class")
    shape = field(5, 8 if outcomes else 4)
    check(
        [integer(shape, j) for j in range(0, len(shape), 4)]
        == ([1800, 100] if outcomes else [1800]),
        "shape",
    )
    check(field(1, 11) == b"Expression1", "array name")
    a = field(2, 180000 if outcomes else 1800)
    check(pos == len(m) and set(a) <= {0, 1, 2, 3}, "tail or value")
    return tuple(a[i : i + 1800] for i in range(0, len(a), 1800))


@lru_cache(None)
def lower_ticks(j, k):
    # Finite decimal input (denominator 3200). Decimal.ln is correctly
    # rounded. Bound the rounding on both sides before taking the floor.
    with localcontext() as c:
        c.prec = 70
        x = 1 + Decimal(j) * (4 * k - 300) / 3200
        if x == 1:
            return 0
        check(Decimal("0.0625") <= x <= Decimal("1.3125"), "factor domain")
        y = x.ln()

        def tick(v):
            return int((UNIT * v).to_integral_value(rounding=ROUND_FLOOR))

        low = tick(y - Decimal("1e-60"))
        check(low == tick(y + Decimal("1e-60")), "ambiguous tick")
        return low


def decision(blocks, counts, method, b):
    """Reconstruct choices from a task histogram, independently of the producer."""
    control = method in ("geometric", "invalid_product")
    threshold = method.startswith("threshold")
    slope = (3 if threshold else 2) * (UNIT // 32)
    transform = (
        [100 if i >= 76 else 0 for i in range(101)] if threshold else list(range(101))
    )
    scores = [[lower_ticks(j, i) for i in range(101)] for j in range(11)]
    prior = [0] * 101
    for y in counts[:600]:
        prior[transform[y]] += 1
    choices = []
    total = maximum = 0
    for row in range(600, 1800):
        if control:
            pick = 4
        elif method.endswith(("_fixed", "_endpoint")):
            pick = 8
        elif method.endswith("_locked") and choices:
            pick = choices[0]
        else:
            # Only occupied values are needed for the dot product.
            mass = [(i, n) for i, n in enumerate(prior) if n]

            def objective(j, observed=row, high=maximum, mass=mass):
                value = sum(scores[j][i] * n for i, n in mass)
                return (observed * b * max(high, j * slope) - 1200 * value, j)

            pick = min(range(11), key=objective)
        choices.append(pick)
        maximum = max(maximum, pick * slope)
        k = transform[counts[row]]
        prior[k] += 1
        if control:
            inc = (100 - k) * scores[4][0] + k * scores[4][100]
            if method == "geometric":
                inc //= 100
        else:
            inc = scores[pick][k]
        total += inc
        if total >= RISK + b * maximum and not method.endswith("_endpoint"):
            break
    hit = total >= RISK + b * maximum
    label = "CROSSING" if hit else "TIMEOUT"
    if method == "invalid_product":
        label = "INVALID_HIT" if hit else "INVALID_NO_HIT"
    return {
        "status": label,
        "tasks": len(choices),
        "first_j": choices[0],
        "last_j": choices[-1],
        "switches": sum(a != b for a, b in itertools.pairwise(choices)),
        "log_ticks": total,
        "max_slope_ticks": maximum,
        "debit_ticks": maximum * b,
        "choices_sha256": sha(bytes(choices)),
        "consumed_sha256": sha(b"".join(blocks[600 : 600 + len(choices)])),
    }


def verify_pair(xfile, yfile, d):
    settings = decode(xfile, False)[0]
    series = decode(yfile, True)
    blocks = [bytes(row) for row in zip(settings, *series, strict=True)]

    def parity(x, y):
        return int(((y // 2) ^ (y % 2)) == ((x // 2) & (x % 2)))

    counts = [sum(parity(row[0], y) for y in row[1:]) for row in blocks]
    for key, i, j in [("history", 0, 600), ("test", 600, 1800)]:
        a = {
            "n": j - i,
            "ordered_sha256": sha(b"".join(blocks[i:j])),
            "wins": sum(counts[i:j]),
            "above_three_quarters": sum(4 * k > 300 for k in counts[i:j]),
            "setting_counts": [settings[i:j].count(k) for k in range(4)],
        }
        check(encode(a) == encode(d[key]), "incorrect task coverage")
    for b in (0, 480):
        e = d[str(b)]
        first = []
        for shots in series:
            t = 0
            mark = None
            for r in range(600, 1800):
                t += lower_ticks(4, 100 * parity(settings[r], shots[r]))
                if t >= RISK + b * UNIT // 4:
                    mark = r - 599
                    break
            first.append(mark)
        expected = {
            "crossings": sum(i is not None for i in first),
            "first_hits_sha256": sha(encode(first)),
        }
        check(encode(e["single_columns"]) == encode(expected), "column control")
        for m in METHODS:
            check(
                encode(decision(blocks, counts, m, b)) == encode(e[m]),
                "first hit, selection or commitment changed at " + m,
            )


def basic(report, pin, index):
    entries = report["entries"]
    check(
        encode({k: v for k, v in report.items() if k not in ("entries", "summary")})
        == encode(
            {
                "format": "task-replay-v1",
                "source_sha256": BLOB,
                "task_width": 100,
                "manifest_sha256": pin,
                "tick_unit": UNIT,
                "risk_ticks": RISK,
                "scope": "Descriptive archive. No position, independent settings or device times asserted. The invalid product is ineligible.",
            }
        ),
        "study identity",
    )
    check(len(entries) == 27, "configuration count")
    files = set()
    for key, d in entries.items():
        check(
            set(d) == {"input", "output", "history", "test", "0", "480"}, "entry keys"
        )
        for label in ("input", "output"):
            file = d[label]
            stem = file.rsplit("/", 1)[-1]
            check(stem == key + label.title() + ".mat", "entry name")
            files.add(file)
    check(
        files == {s for s in index if s.endswith(".mat")} and len(files) == 54,
        "missing matrices",
    )
    for b in ("0", "480"):
        for m in METHODS:
            complete = []
            dev = {}
            bad = m == "invalid_product"
            for name, v in entries.items():
                items = v[b]
                check(set(items) == {*METHODS, "single_columns"}, "method list")
                r = items[m]
                j = r["tasks"]
                check(
                    type(j) is int
                    and 1 <= j <= 1200
                    and (not m.endswith("_endpoint") or j == 1200),
                    "terminal row",
                )
                check(
                    type(r["max_slope_ticks"]) is int
                    and r["debit_ticks"] == int(b) * r["max_slope_ticks"],
                    "debit",
                )
                event = r["log_ticks"] >= RISK + r["debit_ticks"]
                label = (
                    ("INVALID_HIT" if event else "INVALID_NO_HIT")
                    if bad
                    else ("CROSSING" if event else "TIMEOUT")
                )
                check(r["status"] == label and (event or j == 1200), "decision")
                if b == "480" and not bad:
                    check(not event, "impossible short crossing")
                if event:
                    complete.append(j)
                slots = dev.setdefault(
                    name.split("Circuit")[0].split("_")[0].rstrip("0123456789"), [0, 0]
                )
                slots[0] += int(event)
                slots[1] += 1
            events = len(complete)
            stat = {
                "eligible_score": not bad,
                "events": events,
                "no_event": 27 - events,
                "by_device": dev,
                "target_task": max(complete) if events == 27 and not bad else None,
                "steps_task_events": [
                    [t, sum(v <= t for v in complete)] for t in sorted(set(complete))
                ],
            }
            check(
                encode(report["summary"]["curves"][b][m]) == encode(stat),
                "summary changed",
            )
        check(set(report["summary"]["curves"][b]) == set(METHODS), "curves")
    check(report["summary"]["n"] == 27 == report["summary"]["rank"], "wrong rank")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, help="folder with the original archive")
    p.add_argument("--report", type=Path, default=AUDIT)
    p.add_argument("--pin", help="independently supplied SHA-256 for a new report")
    a = p.parse_args()
    if a.report != AUDIT and a.pin is None:
        p.error("give the registered --pin for a separate report")
    if a.pin:
        expected = a.pin
    else:
        expected, filename = (
            (ROOT / "data/task-results.sha256")
            .read_text(encoding="ascii")
            .strip()
            .split("  ")
        )
        check(filename == "results/tasks.json", "wrong results path")
    raw = a.report.read_bytes()
    check(sha(raw) == expected, "report digest")
    result = json.loads(raw, object_pairs_hook=unique)
    check(encode(result) == raw, "noncanonical result")
    member = json.loads(
        (ROOT / "data/task-archive.json").read_bytes(), object_pairs_hook=unique
    )
    check(member["sha256"] == BLOB, "source identity")
    basic(result, sha(MANIFEST.read_bytes()), member["members"])
    if a.source:
        path = a.source / "IBMQ_Data.zip"
        check(
            not path.is_symlink() and path.is_file() and path.stat().st_size == 1398234,
            "source file",
        )
        zbytes = path.read_bytes()
        check(sha(zbytes) == BLOB, "archive differs")
        with zipfile.ZipFile(io.BytesIO(zbytes)) as z:
            check(
                sorted(z.namelist()) == sorted(member["members"]),
                "archive completeness",
            )
            for entry in result["entries"].values():
                pair = []
                for label in ("input", "output"):
                    key = entry[label]
                    buf = z.read(key)
                    check(
                        sha(buf) == member["members"][key]["sha256"], "member mismatch"
                    )
                    pair.append(buf)
                verify_pair(*pair, entry)
        print(
            "Recomputed 27 configurations, 540 task records and 5,400 column decisions from source."
        )
    else:
        print(
            "Summary, digest and threshold checks only. Supply --source for first hits and decisions."
        )
    print("Two-party circuit data with repeated settings. No physical certification.")


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        IndexError,
        zlib.error,
        zipfile.BadZipFile,
    ) as e:
        sys.exit("Task check failed. " + str(e))
