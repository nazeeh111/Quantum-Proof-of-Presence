"""Recover a sealed primary decision using Python integers and one PCG64 state."""

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import memory_check
from qpv.core import digest, require, wire
from scripts import memory_stream as stream

MULT = 47026247687942121848144207491837523525
MASK = 2**64 - 1


def check_states(states):
    import numpy as np

    require(np.__version__ == "2.3.5", "use NumPy 2.3.5 for seed initialization")
    for i, item in enumerate(states, 10000):
        state = np.random.PCG64([2026122917, 0, i]).state["state"]
        require(item == f"{state['state']:032x}{state['inc']:032x}", "seed " + str(i))
    print(
        "Reconstructed all",
        len(states),
        "primary initial states from the registered seed labels.",
    )


class Tape:
    """PCG XSL RR 128/64, then the registered finite emission law.

    Only the two initial integers per run come from NumPy. The stream contains
    neither time tags nor hidden labels. This implementation has no NumPy,
    native generator or archived prefix dependency.
    """

    def __init__(self, pair):
        self.state = int(pair[:32], 16)
        self.increment = int(pair[32:], 16)
        require(self.increment % 2 == 1 and len(pair) == 64, "bad PCG state")
        self.side = None
        self.total = 0

    def read(self, n):
        require(n == 12500 and self.total + n <= 60000000, "unexpected read")
        out = bytearray(n)
        i = 0
        while i < n:
            self.state = (self.state * MULT + self.increment) % (1 << 128)
            high = self.state >> 64
            mixed = (high ^ self.state) & MASK
            shift = high >> 58
            w = (mixed >> shift) | ((mixed << (64 - shift)) & MASK)
            residue = w >> 42
            if residue >= (2**22 // 13) * 13:
                continue
            if self.side is None:
                self.side = (w >> 40) & 1
            elif (w >> 4) & 31 < 7:
                self.side ^= 1
            y = ((w >> 1) ^ (w >> 2)) & 1
            z = w >> 3 & 1
            good = 832 + 63 * (5 if y else 12)
            a = z ^ (w & y) ^ (((w >> 31) & 127) + 128 * (residue % 13) >= good)
            b = z and ((w >> 9) & 2047) < (2016 if self.side else 1173)
            c = z and ((w >> 20) & 2047) < (1173 if self.side else 2016)
            out[i] = (w & 7) + 8 * a + 16 * b + 32 * c
            i += 1
        self.total += i
        return bytes(out)


def replay(day, state, folder=None):
    """Use a new input stream. Read only through the issuer's terminal packet."""
    tape = Tape(state)
    plan = stream.plan("predict", f"SIMULATED.broadcast.finite.{day['id']}")
    pin = digest(wire(plan))
    with io.BytesIO() as spool:
        result = stream.consume(plan, tape, spool)
        require(
            result["consumed"] == tape.total == (day["slots"][0] or 60000000),
            "different terminal point",
        )
        payload = wire(result)
        require(
            [pin, result["raw_sha256"], digest(payload)] == day["fast_identity"],
            "different plan, ordered prefix or certificate",
        )
        spool.seek(0)
        recovered = memory_check.verify(plan, pin, spool, payload)
        if folder is not None:
            folder.mkdir(mode=0o700)
            with spool.getbuffer() as buffer:
                for name, content in (
                    ("plan.json", wire(plan)),
                    ("certificate.json", payload),
                    ("prefix.bin", buffer),
                ):
                    with (folder / name).open("xb") as out:
                        require(out.write(content) == len(content), "short write")
        return recovered
