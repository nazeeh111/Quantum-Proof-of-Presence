"""Run the completed Bell service on full, release-gated March packets."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qpv.__main__ import allocate
from qpv.core import digest, parse, require, wire
from scripts import advance
from scripts import march2017 as m
from scripts import march_packets as packets
from scripts import march_service as source

BASE = "paper_stop"


class Fragments:
    """Charge the full packet before exposing even its first byte to the scorer."""

    def __init__(self, reader):
        self.reader = reader
        self.held = b""

    def read(self, n):
        if not self.held:
            count = min(m.SIZE, m.TEST - self.reader.count)
            require(0 < n <= count, "unexpected head")
            self.held = self.reader.read(count)
        else:
            require(n == len(self.held), "unexpected suffix")
        head, self.held = self.held[:n], self.held[n:]
        return head


def verified(folder, plan, stream):
    """Separate process checks every incorporated byte before publication."""
    pending = folder / "candidate"
    journal = folder / "trace.jsonl"
    raw = folder / "prefix.slots"
    args = [
        sys.executable,
        "-I",
        ROOT / "advance_check.py",
        folder / "plan",
        journal,
        pending,
        "--raw",
        raw,
        "--pin",
        digest(wire(plan)),
        "--exact-size",
        "--follow",
    ]
    with (
        journal.open("xb") as trace,
        raw.open("xb") as spool,
        subprocess.Popen(args, stdin=subprocess.PIPE) as child,
    ):
        try:
            cert = advance.consume(plan, stream, trace, spool, child.stdin)
            with pending.open("xb") as out:
                out.write(wire(cert))
            child.stdin.close()
            require(child.wait() == 0, "independent rejection")
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait()
    require(pending.read_bytes() == wire(cert), "publication changed")
    os.link(pending, folder / "certificate.json")
    pending.unlink()
    return cert


def serve(folder, mode, origin, start):
    folder.mkdir(mode=0o700)

    def stamp():
        return source.now() - start

    import numpy as np

    require(np.__version__ == "2.3.5", "NumPy version")
    info = m.inventory()[0]
    rows = info["files"][4:]
    pins = packets.committed()
    cal = source.Gated(origin, rows, pins["calibration"], start, mode, True)
    history = cal.history(info)
    calibrated = stamp()
    plans, fallback = m.clock.fit_plans(history, m.JOB, m.SOURCE, 240)
    baseline = dict(plans[BASE], expected_slots=m.TEST)
    frozen = m.PREFIT.read_bytes()
    require(
        fallback is False
        and digest(frozen) == source.PREFIT
        and wire(baseline) == wire(parse(frozen)["plans"][BASE]),
        "unregistered fit",
    )
    plan = dict(baseline, version=advance.VERSION)
    advance.prepare(plan)
    fitted = stamp()
    (folder / "plan").write_bytes(wire(plan))
    allocate(folder / "registry.sqlite", plan)
    reader = source.Requested(origin, rows, pins["test"], start, mode)
    feed = Fragments(reader)
    registered = stamp()
    cert = verified(folder, plan, feed)
    published = stamp()
    require(cert["consumed"] + len(feed.held) == reader.count, "buffer size")
    return {
        "calibration": cal.timeline,
        "calibrated": calibrated,
        "fitted": fitted,
        "registered": registered,
        "test": reader.timeline,
        "published": published,
        "response": cert,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("mode", choices=("cold", "disk"))
    ap.add_argument("origin", type=Path)
    ap.add_argument("folder", type=Path)
    ap.add_argument("start", type=int)
    a = ap.parse_args()
    require(os.write(1, b"+") == 1 and os.read(0, 1) == b"!", "start barrier")
    sys.stdout.buffer.write(wire(serve(a.folder, a.mode, a.origin, a.start)))
