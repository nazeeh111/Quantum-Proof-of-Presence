"""Post-freeze bounded software exercise. No optical, network or location evidence.

Feed a synthetic packed tape to the identical independent checker in each run.
The parent times fresh interpreter launches. The child models a ready source
by delaying reads until the corresponding packet would have arrived.
"""

import argparse
import hashlib
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
NS = 1_000_000_000
RATE = 250_000
SEED = 2026121667
PROFILE = ("paper_endpoint", "paper_stop", "constant_ns_tuned", "range_adapt")
# Cyclically balance each policy across the four launch positions.
ORDERS = [PROFILE[i:] + PROFILE[:i] for i in (0, 2, 3, 1)]
FRAME_NS = 27_000_000
now = time.perf_counter_ns


class Tape:
    def __init__(self, src, origin, period, transit):
        self.src, self.origin = src, origin
        self.period, self.transit = period, transit
        self.releases = []
        self.returns = []

    def read(self, size):
        if size != RATE:
            raise ValueError("one packed second required")
        t = self.origin + (len(self.releases) + 1) * self.period + self.transit
        while (delay := t - now()) > 0:
            time.sleep(delay / NS)
        block = self.src.read(size)
        if len(block) != size:
            raise ValueError("unexpected end")
        self.releases.append(now() - t)
        return block


def prepare(d, short):
    import numpy as np

    from qpv.core import wire
    from qpv.design import law

    rng = np.random.Generator(np.random.PCG64(SEED))
    p = law()
    counts = rng.multinomial(150_000_000, p)
    (d / "history.json").write_bytes(wire(counts.tolist()))
    hasher = hashlib.sha256()
    with (d / "tape.slots").open("xb") as f:
        for _ in range(3 if short else 240):
            ids = np.repeat(np.arange(32, dtype=np.uint8), rng.multinomial(RATE, p))
            rng.shuffle(ids)
            u = rng.integers(0, 2, RATE, dtype=np.uint8)
            v = u ^ ((ids >> 1) & 1)
            buf = ((ids & 1) | (u << 1) | (v << 2) | ((ids >> 2) << 3)).tobytes()
            hasher.update(buf)
            f.write(buf)
    return {
        "tape_sha256": hasher.hexdigest(),
        "history_sha256": hashlib.sha256((d / "history.json").read_bytes()).hexdigest(),
        "numpy": np.__version__,
    }


def child(d, method, start, short):
    import fastpacked
    from qpv.core import digest, require, wire
    from qpv.parallel import joined
    from qpv.policies import calibrate, policies

    base = d.parent
    history = (base / "history.json").read_bytes()
    design = json.loads((ROOT / "data/policy.json").read_bytes())
    prior = calibrate(json.loads(history), digest(history))
    plan = policies(
        "bounded",
        prior,
        design,
        job="synthetic-paced-control",
        source="synthetic-150M-calibration",
        evidence="packed-replay",
    )[method]
    if short:
        plan["expected_slots"] = 3 * RATE
    spec = d / "plan"
    spec.write_bytes(wire(plan))
    epoch = now()
    period = NS if not short else NS // 100
    transit = FRAME_NS if not short else 0
    with (base / "tape.slots").open("rb") as src:
        tape = Tape(src, epoch, period, transit)

        def streaming(incoming):
            for frame in fastpacked.frames(incoming, plan):
                yield frame
                tape.returns.append(now() - epoch)

        cert = joined(spec, plan, tape, streaming, d)
        checked = now()
        require(src.tell() == cert["consumed"], "past first stop")
    require(
        len(tape.releases) == cert["frames"] and min(tape.releases) >= 0,
        "release order",
    )
    require(
        len(tape.returns) == cert["frames"] - 1 or len(tape.returns) == cert["frames"],
        "timing sample",
    )
    due = epoch + len(tape.releases) * period + transit
    data = {
        "method": method,
        "status": cert["status"],
        "blocks": cert["frames"],
        "launch_to_ready_ns": epoch - start,
        "ready_to_checked_ns": checked - epoch,
        "due_to_checked_ns": checked - due,
        "release_lags_ns": tape.releases,
        "returned_for_next_ns": tape.returns,
        "certificate_sha256": digest(wire(cert)),
        "plan_sha256": digest(wire(plan)),
    }
    (d / "observed.json").write_bytes(wire(data))


def equivalent(d, record):
    """Recompute with the unaccelerated producer in a separate untimed pass."""
    import io

    from qpv.core import digest, packed_frames, require, verify, wire

    plan = json.loads((d / "plan").read_bytes())
    with (d.parent / "tape.slots").open("rb") as f:
        trace = io.BytesIO()
        cert = verify(plan, packed_frames(f, plan), trace)
    require(
        trace.getvalue() == (d / "trace.jsonl").read_bytes(),
        "unaccelerated trace differs",
    )
    require(
        wire(cert) == (d / "certificate.json").read_bytes()
        and digest(wire(cert)) == record["certificate_sha256"],
        "unaccelerated certificate differs",
    )


def run(root, short, progress):
    report = {
        "scope": "Synthetic paced packed replay on one shared host. No optical hardware or network.",
        "smoke": short,
        "seed": SEED,
        "arm": "bounded",
        "slots_per_packet": RATE,
        "period_ns": NS // 100 if short else NS,
        "transit_ns": 0 if short else FRAME_NS,
        "host": [
            platform.system(),
            platform.release(),
            platform.machine(),
            platform.python_version(),
        ],
    }
    report.update(prepare(root, short))
    rows = report["runs"] = []
    certs = {}
    for k, order in enumerate(ORDERS[:1] if short else ORDERS):
        for name in order:
            d = root / (str(k) + "-" + name)
            d.mkdir()
            print("cycle", k + 1, name, flush=True)
            start = now()
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    str(d),
                    "--child",
                    name,
                    "--start",
                    str(start),
                    *(["--smoke"] if short else []),
                ],
                check=True,
                cwd=ROOT,
                stdout=subprocess.DEVNULL,
            )
            elapsed = now() - start
            row = json.loads((d / "observed.json").read_bytes())
            row.update(cycle=k + 1, wall_ns=elapsed)
            if (
                elapsed < row["launch_to_ready_ns"] + row["ready_to_checked_ns"]
                or row["due_to_checked_ns"] < 0
            ):
                raise RuntimeError("monotonic clock mismatch")
            if (
                certs.setdefault(name, row["certificate_sha256"])
                != row["certificate_sha256"]
            ):
                raise RuntimeError("different certificate")
            if k == 0:
                equivalent(d, row)
            rows.append(row)
            with progress.open("a") as snapshot:
                snapshot.write(json.dumps(row) + "\n")
            print(row["status"], row["blocks"], round(elapsed / NS, 3), "s", flush=True)
    report["median_wall_seconds"] = {
        method: statistics.median(r["wall_ns"] for r in rows if r["method"] == method)
        / NS
        for method in PROFILE
    }
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument(
        "--smoke",
        action="store_true",
        help="compressed three-block timeout controls only",
    )
    cli.add_argument("--child", choices=PROFILE, help=argparse.SUPPRESS)
    cli.add_argument("--start", type=int, help=argparse.SUPPRESS)
    args = cli.parse_args()
    if args.child:
        child(args.out, args.child, args.start, args.smoke)
    else:
        (ROOT / "build").mkdir(exist_ok=True)
        if args.out.exists():
            raise SystemExit("choose an unused output file")
        progress = args.out.with_suffix(".progress.jsonl")
        if progress.exists():
            raise SystemExit("choose a new progress file prefix")
        with tempfile.TemporaryDirectory(
            dir=ROOT / "build", ignore_cleanup_errors=True
        ) as tmp:
            report = run(Path(tmp), args.smoke, progress)
            with args.out.open("x") as dest:
                json.dump(report, dest, indent=2)
                dest.write("\n")
            print(report["median_wall_seconds"], flush=True)
