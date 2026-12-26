"""Replay the reserved 2017 two-party controls. Never accept a position claim."""

import argparse
import hashlib
import io
import itertools
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import Stream, digest, parse, require, wire
from scripts import paired_clock as clock
from scripts import recorded_replay as checker

PINS = ROOT / "data/march2017-pins.json"
META = ROOT / "data/march2017.json"
PREFIT = ROOT / "data/march2017-prefit.json"
RESULT = ROOT / "results/march2017.json"
CAL = 5_000_000
TEST = 55_110_210
SIZE = 250_000
SEED = 2026122647
ARM = clock.ARMS
JOB = "NIST-2017-03-08-held-out"
SOURCE = "NIST17-synthetic-U-copied-B-" + digest(PINS.read_bytes())
SCOPE = "Two-party file replay. V = U xor Y, simulated U and copied B. Illustrative gates only. No positional or live timing evidence."


def inventory():
    info = json.loads(PINS.read_bytes())
    docs = json.loads(META.read_bytes())
    files = info["files"]
    require(
        digest(META.read_bytes()) == info["catalogue_sha256"]
        and len(files) == len(docs) == 14,
        "inventory",
    )
    last = ""
    for r, e in zip(files, docs, strict=True):
        name = r["file"]
        require(
            name == e["file"]
            and name > last
            and Path(name).name == name
            and e["url"] == "https://s3.amazonaws.com/nist-midas/1888/" + name
            and e["checksum"] == e["url"] + ".sha256",
            "order and origin",
        )
        require(r["bytes"] % 8 == 0 and 0 < r["bytes"] <= 240_000_000, "file extent")
        last = name
    require(
        [r["bytes"] // 8 for r in files[:4]] == info["development"]
        and sum(r["bytes"] for r in files[4:]) == 8 * (CAL + TEST)
        and files[4]["bytes"] >= 8 * CAL
        and info["published_training"] == CAL
        and info["published_test"] == TEST,
        "paper sizes",
    )
    return info, docs


def authenticate(folder, info, docs, fetch):
    for r, e in zip(info["files"], docs, strict=True):
        for suffix, size, pin, url in (
            (".sha256", 64, digest(r["sha256"].encode()), e["checksum"]),
            ("", r["bytes"], r["sha256"], e["url"]),
        ):
            dst = folder / (r["file"] + suffix)
            require(not dst.is_symlink(), "input link")
            if fetch and not dst.exists():
                folder.mkdir(parents=True, exist_ok=True)
                with (
                    tempfile.NamedTemporaryFile(dir=folder) as out,
                    urlopen(url, timeout=240) as src,
                ):
                    h = hashlib.sha256()
                    while buf := src.read(1024**2):
                        require(out.tell() + len(buf) <= size, "excess data")
                        h.update(buf)
                        out.write(buf)
                    require(h.hexdigest() == pin and out.tell() == size, "download")
                    out.flush()
                    os.link(out.name, dst)
            require(dst.is_file() and dst.stat().st_size == size, "input size")
            h = hashlib.sha256()
            with dst.open("rb") as src:
                while buf := src.read(1024**2):
                    h.update(buf)
            require(h.hexdigest() == pin, "input digest")


def chunks(folder, rows, skip, count, size=SIZE):
    """Emit fixed packets across file boundaries, stopping at the exact requested record."""
    require(type(skip) is int and skip >= 0 and count > 0 and size > 0, "slice")
    carry = bytearray()
    for e in rows:
        n = e["bytes"] // 8
        if skip >= n:
            skip -= n
            continue
        with (folder / e["file"]).open("rb", buffering=0) as src:
            src.seek(8 * skip)
            n -= skip
            skip = 0
            while n and count:
                need = min(n, size - len(carry) // 8, count)
                buf = src.read(8 * need)
                require(len(buf) == 8 * need, "truncated input")
                carry.extend(buf)
                count -= need
                n -= need
                if len(carry) == size * 8 or count == 0:
                    yield bytes(carry)
                    carry.clear()
            if not count:
                return
    raise ValueError("incomplete slice")


def decode(data):
    import numpy as np

    require(0 < len(data) <= 8 * SIZE and len(data) % 8 == 0, "record alignment")
    x, y, a, b = np.frombuffer(data, dtype="<u2").reshape(-1, 4).T
    require(x.min() >= 1 and x.max() <= 2 and y.min() >= 1 and y.max() <= 2, "setting")
    require(max(a.max(), b.max()) < 16384, "unexpected pulse")
    # First four bits encode X,Y,A,B, and bit four repeats the B response.
    symbols = ((x - 1) + 2 * (y - 1) + 4 * (a > 0) + 24 * (b > 0)).astype("u1")
    return symbols, np.bincount(symbols, minlength=32).tolist()


def summary(folder, info):
    import numpy as np

    require(np.__version__ == "2.3.5", "use NumPy 2.3.5")
    docs = info["files"]
    earlier = []
    for e in docs[:4]:
        bins = [0] * 32
        for data in chunks(folder, [e], 0, e["bytes"] // 8):
            _, row = decode(data)
            bins = [x + y for x, y in zip(bins, row, strict=True)]
        require(sum(bins) * 8 == e["bytes"], "development length")
        earlier.append(bins)
    history = [0] * 32
    h = hashlib.sha256()
    for data in chunks(folder, docs[4:], 0, CAL):
        h.update(data)
        _, row = decode(data)
        history = [x + y for x, y in zip(history, row, strict=True)]
    require(h.hexdigest() == info["training_sha256"], "training digest")
    table = [
        [history[x + 2 * y + z] for z in (28, 4, 24, 0)] for x in (0, 1) for y in (0, 1)
    ]
    require(table == info["table_s2"] and sum(history) == CAL, "Table S2")
    plans, fallback = clock.fit_plans(wire(history), JOB, SOURCE, 240)
    plans = {k: dict(plans[k], expected_slots=TEST) for k in ARM}
    return {
        "source": SOURCE,
        "history": history,
        "development_counts": earlier,
        "fallback": fallback,
        "plans": plans,
        "policy_sha256": clock.POLICY,
    }


def transfer(symbols, rng):
    import numpy as np

    u = rng.integers(0, 2, len(symbols), dtype=np.uint8)
    v = u ^ ((symbols >> 1) & 1)
    return ((symbols & 1) + 2 * u + 4 * v + ((symbols & 28) << 1)).tobytes()


def collect(folder, info, plans, path):
    """Each active verifier selects before requesting this frame. Endpoint consumes all."""
    import numpy as np

    engines = {k: Stream(plans[k]) for k in ARM}
    traces = {k: io.BytesIO() for k in ARM}
    rng = np.random.Generator(np.random.PCG64(SEED))
    h = hashlib.sha256()
    frames = []
    source = iter(chunks(folder, info["files"][4:], CAL, TEST))
    with path.open("xb") as spool:
        for start in range(0, TEST, SIZE):
            choices = {k: m.next_choice() for k, m in engines.items() if not m.accepted}
            require("paper_endpoint" in choices, "early endpoint")
            symbols, counts = decode(next(source))
            packet = transfer(symbols, rng)
            require(len(packet) == min(SIZE, TEST - start), "packet extent")
            h.update(packet)
            spool.write(packet)
            sha = digest(packet)
            frames.append([counts, sha])
            for k, choice in choices.items():
                traces[k].write(wire(engines[k].take(counts, sha, choice)))
    require(next(source, None) is None, "unread suffix")
    direct = {k: (traces[k].getvalue(), engines[k].finish()) for k in ARM}
    return {
        "frames": frames,
        "tape_sha256": h.hexdigest(),
        "scope": SCOPE,
        "prefit_sha256": digest(PREFIT.read_bytes()),
    }, direct


def location(files, n):
    for j, e in enumerate(files):
        rows = e["bytes"] // 8
        if n <= rows:
            return j, n
        n -= rows
    raise ValueError("position outside recording")


def audit(info, prior, result, folder, raw=None, direct=None, node=False):
    require(
        set(prior["plans"]) == set(ARM)
        and prior["source"] == SOURCE
        and digest((ROOT / "data/policy.json").read_bytes())
        == prior["policy_sha256"]
        == clock.POLICY,
        "fit identity",
    )
    require(
        result["scope"] == SCOPE
        and result["prefit_sha256"] == digest(PREFIT.read_bytes()),
        "scope",
    )
    frames = result["frames"]
    require(len(frames) == (TEST + SIZE - 1) // SIZE, "frame count")
    for j, (bins, sha) in enumerate(frames):
        require(
            len(bins) == 32
            and all(type(v) is int and v >= 0 for v in bins)
            and sum(bins) == min(SIZE, TEST - j * SIZE)
            and sum(bins[8:24]) == 0
            and len(sha) == 64
            and bytes.fromhex(sha).hex() == sha,
            "frame",
        )
    if raw is not None:
        require(raw.stat().st_size == TEST, "packed extent")
        h = hashlib.sha256()
        with raw.open("rb") as f:
            for _, sha in frames:
                packet = f.read(SIZE)
                h.update(packet)
                require(digest(packet) == sha, "packet commitment")
        require(h.hexdigest() == result["tape_sha256"], "tape")
    out = {}
    for name in ARM:
        p = prior["plans"][name]
        require(
            p["job"] == JOB
            and p["source"] == SOURCE
            and p["source_sha256"] == digest(wire(prior["history"]))
            and p["expected_slots"] == TEST
            and p["block"] == SIZE
            and p["evidence"] == "packed-replay",
            "plan",
        )
        trace, c = checker.make(p, frames)
        if direct is not None:
            require(direct[name] == (trace, c), "online and replay paths")
        consumed = c["consumed"]
        require(
            c["risk_denominator"] == 1 << 64
            and c["max_total_standard_robustness"] == 480
            and (
                name != "paper_endpoint"
                and c["status"] == "CROSSING"
                or consumed == TEST
            ),
            "accounting",
        )
        if raw:
            checker.independent(folder / name, c, trace, raw, node)
        projected, b = checker.make(
            dict(p, evidence="binned-replay"), ((r, None) for r, _ in frames)
        )
        require(
            wire(checker.arithmetic(c)) == wire(checker.arithmetic(b)),
            "count projection",
        )
        checker.independent(folder / ("bins-" + name), b, projected, None, node)
        choices = [json.loads(line)["choice"] for line in trace.splitlines()]
        last, index = location(info["files"][4:], CAL + consumed)
        out[name] = {
            "status": c["status"],
            "consumed": consumed,
            "packets": c["frames"],
            "last_run": last,
            "rows_of_last_run": index,
            "changes": sum(a != b for a, b in itertools.pairwise(choices)),
            "log_lower_ticks": c["log_lower_ticks"],
            "debit_upper_ticks": c["debit_upper_ticks"],
            "threshold_upper_ticks": c["threshold_upper_ticks"],
            "plan_sha256": c["plan_sha256"],
            "trace_sha256": digest(trace),
            "certificate_sha256": digest(wire(c)),
            "binned_certificate_sha256": digest(wire(b)),
        }
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--source", type=Path)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--node", action="store_true")
    p.add_argument("--export", type=Path)
    options = p.add_mutually_exclusive_group()
    options.add_argument(
        "--prepare",
        type=Path,
        help="write the fit from development and the calibration prefix only",
    )
    options.add_argument(
        "--seal", type=Path, help="write a result after both independent paths agree"
    )
    a = p.parse_args()
    if (a.prepare or a.seal or a.fetch) and not a.source:
        p.error("originals required")
    if a.seal and not a.node:
        p.error("sealing requires both checkers")
    info, docs = inventory()
    if a.source:
        authenticate(a.source, info, docs, a.fetch)
        fit = summary(a.source, info)
        if a.prepare:
            with a.prepare.open("xb") as f:
                f.write(wire(fit))
            print("Calibration only. No evaluation records decoded.")
            return
        require(wire(fit) == PREFIT.read_bytes(), "different calibration")
    prior = parse(PREFIT.read_bytes())
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as tmp:
        folder = a.export or Path(tmp) / "run"
        folder.mkdir(parents=True)
        raw = direct = None
        if a.source:
            raw = folder / "march.slots"
            result, direct = collect(a.source, info, prior["plans"], raw)
            if a.node:
                subprocess.run(
                    ["node", ROOT / "scripts/check_march2017.cjs", a.source, raw],
                    check=True,
                )
        else:
            result = json.loads(RESULT.read_bytes())
        result["decisions"] = audit(info, prior, result, folder, raw, direct, a.node)
        if a.seal:
            with a.seal.open("xb") as f:
                f.write(wire(result))
        else:
            require(wire(result) == RESULT.read_bytes(), "different decision or record")
    print(SCOPE)
    print(
        "Checked original files and packed prefixes."
        if a.source
        else "Checked released counts only."
    )
    for k, x in result["decisions"].items():
        print(
            k,
            x["status"],
            x["consumed"],
            "switches",
            x["changes"],
            "last file",
            x["last_run"],
            x["plan_sha256"],
        )


if __name__ == "__main__":
    main()
