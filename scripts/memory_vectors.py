"""Second, vectorized decoder of the simulated source, with explicit time gates.

This path never imports the native generator. It can read a single packet at a
time. The high channel changes at a slot boundary, never after seeing a setting.
"""

import hashlib
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require
from qpv.design import GATES
from qpv.lab import TAG

LAWS = {
    "finite": (0, 1173, 7, 63),
    "cutoff": (1, 1024, 7, 63),
    "white": (2, 1024, 16, 63),
    "fog": (3, 1173, 7, 60),
    "outages": (4, 1173, 7, 63),
    "stable": (5, 1173, 0, 63),
}
SIZE = 12500
DTYPE = np.dtype([("slot", "<u8"), ("bits", "u1", (6,)), ("times", "<i4", (6,))])


class Source:
    """Read exactly one complete 50 ms packet on each pull, without prefetch."""

    def __init__(self, case, number, timed=False):
        self.case = case
        code, self.weak, self.flips, self.visibility = LAWS[case]
        self.random = np.random.PCG64([2026122917, code, number])
        self.timed = timed
        self.count = 0
        self.state = None
        self.late = [0, 0]
        self.missing = [0, 0]
        self.switches = self.rejected = 0

    def words(self):
        k = SIZE
        parts = []
        while k:
            batch = self.random.random_raw(k)
            accepted = batch[batch < np.uint64(2**64 // (13 * 2**42) * (13 * 2**42))]
            self.rejected += k - len(accepted)
            parts.append(accepted)
            k -= len(accepted)
        return np.concatenate(parts)

    def read(self, n):
        if self.count == 60_000_000:
            return b""
        require(n == SIZE * (TAG.size if self.timed else 1), "whole packets only")
        words = self.words()
        j = self.count
        self.count += SIZE

        def field(pos, width=1):
            return (words >> pos) % (1 << width)

        transition = (field(4, 5) < self.flips).astype(np.int64)
        if self.state is None:
            transition[0] = 0
            self.state = int(field(40)[0])
        self.switches += int(transition.sum())
        left = (self.state + transition.cumsum()) % 2
        self.state = int(left[-1])
        x, u, v, z = map(field, range(4))
        y = u ^ v
        draw = field(31, 7) + 128 * ((words >> 42) % 13)
        odds = 832 + self.visibility * np.where(y, 5, 12)
        a = z ^ (x & y) ^ (draw >= odds)
        reply = []
        arrivals = []
        for side, (start, deadline) in enumerate(((9, 2341800), (20, 2209500))):
            limit = np.where(left == 1 - side, 2016, self.weak)
            reaches = (field(start, 11) < limit) & (z == 1)
            if self.case == "outages" and j > 0 and j % 250000 == 0:
                reaches.fill(False)
            late = ~reaches & (z == 1) & (field(38 + side) == 1)
            self.late[side] += int(late.sum())
            self.missing[side] += (
                int((z == 1).sum()) - int(reaches.sum()) - int(late.sum())
            )
            # Two separate upper timestamps in ps including any model margin.
            # Unobserved clicks are absent. The rejected pulses are 1 ns late.
            t = np.where(
                reaches,
                deadline - 60000 - 1000 * field(41).astype(np.int32),
                np.where(late, deadline + 1000, -1),
            )
            arrivals.append(t)
            reply.append(((t >= 0) & (t <= GATES["gates_ps"][2 + side])).astype("u1"))
        if not self.timed:
            return (
                (x + 2 * u + 4 * v + 8 * a + 16 * reply[0] + 32 * reply[1])
                .astype("u1")
                .tobytes()
            )
        records = np.empty(SIZE, dtype=DTYPE)
        records["slot"] = np.arange(j, j + SIZE)
        for idx, bit in enumerate((x, u, v, a, z, z)):
            records["bits"][:, idx] = bit
        for idx, val in enumerate((1291000, 1429000, 1750000, 1860000, *arrivals)):
            records["times"][:, idx] = val
        return records.tobytes()


def statistics(case, number, n):
    """Independently rebuild all three histograms per packet with separate lags."""
    require(n % SIZE == 0 and SIZE <= n <= 60_000_000, "extent")
    s = Source(case, number)
    bins = np.zeros((n // SIZE, 3, 32), dtype="<u2")
    before = np.zeros(2, dtype="u1")
    mismatch = 0
    for row in range(len(bins)):
        packed = np.frombuffer(s.read(SIZE), dtype="u1")
        x, u, v, a, b, c = [(packed >> k) & 1 for k in range(6)]
        direct = x + 2 * (u ^ v) + 4 * a + 8 * b + 16 * c
        other = x + 2 * (u ^ v) + 4 * a + 8 * c + 16 * b
        bins[row, 0] = np.bincount(direct, minlength=32)
        flags = b + 2 * c
        mismatch += int((b != c).sum())
        if row == 1:
            before.fill(0)
        joined = np.concatenate((before, flags))
        for lag in (1, 2):
            prev = joined[2 - lag : -lag]
            cells = np.where(prev == 1, direct, other)
            bins[row, lag] = np.bincount(cells[(prev == 1) | (prev == 2)], minlength=32)
        before = flags[-2:].copy()
    return bins, {
        "late": s.late,
        "absent": s.missing,
        "switches": s.switches,
        "disagreement": mismatch,
        "rejected_words": s.rejected,
        "stats_sha256": hashlib.sha256(bins.tobytes()).hexdigest(),
    }
