"""Cold service on archived NIST files. Gate source reads, never laboratory clocks."""

import argparse
import hashlib
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import packed_check
import packed_service
from qpv.__main__ import allocate
from qpv.core import digest, parse, require, validate, wire
from scripts import march2017 as m
from scripts import march_packets as archive

PREFIT = "eb84d1ed617436bb67e9a0c0abda58cbe158582c308a2b3b344e289cf40e68a8"
NS = 10**9
SLOT_NS = 4000
PROFILES = ("cold", "ready", "disk")
now = time.perf_counter_ns


def due(profile, cal, end):
    """Availability of the last slot, as a delay from the group request."""
    require(profile in PROFILES and 0 < end <= (m.CAL if cal else m.TEST), "release")
    if profile == "disk" or (cal and profile == "ready"):
        return 0
    return SLOT_NS * (end + (m.CAL if not cal and profile == "cold" else 0))


class Gated:
    """Every record is read unbuffered after its scheduled release, before decoding."""

    def __init__(self, folder, rows, pins, start, profile, cal):
        self.start = start
        self.profile = profile
        self.cal = cal
        self.count = 0
        self.timeline = []
        self.pins = pins
        self.limit = m.CAL if cal else m.TEST
        self.raw = m.chunks(folder, rows, 0 if cal else m.CAL, self.limit, size=m.SIZE)

    def raw_packet(self, size):
        require(0 < size == min(self.limit - self.count, m.SIZE), "unexpected read")
        request = now() - self.start
        release = due(self.profile, self.cal, self.count + size)
        while (left := self.start + release - now()) > 0:
            time.sleep(left / NS)
        opened = now() - self.start
        raw = next(self.raw)
        require(
            len(raw) == 8 * size and digest(raw) == self.pins[len(self.timeline)],
            "packet identity",
        )
        self.count += size
        return raw, [request, opened, now() - self.start]

    def history(self, info):
        require(self.cal, "calibration requested on test stream")
        h = hashlib.sha256()
        cells = [0] * 32
        while self.count < m.CAL:
            raw, record = self.raw_packet(m.SIZE)
            h.update(raw)
            _, row = m.decode(raw)
            cells = [x + y for x, y in zip(cells, row, strict=True)]
            self.timeline.append([*record, now() - self.start])
        require(
            h.hexdigest() == info["training_sha256"] and sum(cells) == m.CAL,
            "calibration identity",
        )
        return wire(cells)


class Requested(Gated):
    def __init__(self, folder, rows, pins, start, profile):
        import numpy as np

        super().__init__(folder, rows, pins, start, profile, False)
        self.rng = np.random.Generator(np.random.PCG64(m.SEED))

    def read(self, size):
        raw, record = self.raw_packet(size)
        symbols, _ = m.decode(raw)
        block = m.transfer(symbols, self.rng)
        require(len(block) == size, "transfer extent")
        self.timeline.append([*record, now() - self.start])
        return block


def service(folder, profile, source, arm, start):
    # Refit without access to the prior answer, then check against the frozen plan.
    folder.mkdir(mode=0o700)

    def stamp():
        return now() - start

    def build():
        t = stamp()
        path = packed_check.build(folder)
        return path, [t, stamp()]

    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(build)
        import numpy as np

        require(np.__version__ == "2.3.5", "NumPy version")
        info = m.inventory()[0]
        rows = info["files"][4:]
        pins = archive.committed()
        cal = Gated(source, rows, pins["calibration"], start, profile, True)
        history = cal.history(info)
        calibrated = stamp()
        plans, fallback = m.clock.fit_plans(history, m.JOB, m.SOURCE, 240)
        require(fallback is False, "unexpected fit")
        plan = dict(plans[arm], expected_slots=m.TEST)
        validate(plan)
        frozen = m.PREFIT.read_bytes()
        require(
            digest(frozen) == PREFIT
            and wire(plan) == wire(parse(frozen)["plans"][arm]),
            "unregistered fit",
        )
        fitted = stamp()
        kernel, build_times = future.result()

    path = folder / "plan"
    path.write_bytes(wire(plan))
    allocate(folder / "registry.sqlite", plan)
    output = folder / "checked"
    output.mkdir(mode=0o700)
    reader = Requested(source, rows, pins["test"], start, profile)
    registered = stamp()
    cert = packed_service.projected(path, plan, reader, output, kernel)
    published = stamp()
    require(
        cert["frames"] == len(reader.timeline) and cert["consumed"] == reader.count,
        "spool mismatch",
    )
    return {
        "build": build_times,
        "calibration": cal.timeline,
        "calibrated": calibrated,
        "fitted": fitted,
        "registered": registered,
        "test": reader.timeline,
        "published": published,
        "response": cert,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("profile", choices=PROFILES)
    p.add_argument("arm", choices=m.ARM)
    p.add_argument("source", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("start", type=int)
    a = p.parse_args()
    # Parent has externally recorded every worker group before releasing any.
    require(os.write(1, b"+") == 1 and os.read(0, 1) == b"!", "start barrier")
    record = service(a.folder, a.profile, a.source, a.arm, a.start)
    sys.stdout.buffer.write(wire(record))


if __name__ == "__main__":
    main()
