"""Opt-in POSIX decoder. Compile the bundled source into fresh private scratch.

The C routine can only return per-block counts. The chain, evidence, timing
enclosure and stopping rule are still computed and checked independently.
"""

import ctypes as ct
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from qpv.core import digest, require

ROOT = Path(__file__).resolve().parent
TAGS = ROOT / "native/tags.c"
Gates = ct.c_int64 * 6
Bins = ct.c_uint32 * 32
ERRORS = (
    "ok",
    "torn or oversize tag block",
    "slot sequence",
    "nonbinary setting or reply",
    "time tag envelope",
)


class Decoder:
    def __init__(self, library):
        self._lib = library
        fn = library.bell_tags
        fn.argtypes = [
            ct.c_char_p,
            ct.c_size_t,
            ct.c_uint64,
            ct.POINTER(ct.c_int64),
            ct.POINTER(ct.c_uint32),
        ]
        fn.restype = ct.c_int
        self._count = fn

    def histogram(self, raw, first, gates):
        require(
            type(raw) is bytes and type(first) is int and 0 <= first < 60_000_000,
            "need immutable bytes and a valid starting slot",
        )
        require(
            len(gates) == 6 and all(type(t) is int and 0 <= t <= 10**12 for t in gates),
            "time bounds",
        )
        bins = Bins()
        code = self._count(raw, len(raw), first, Gates(*gates), bins)
        if code:
            raise ValueError(
                ERRORS[code] if 0 < code < len(ERRORS) else "decoder failure"
            )
        result = list(bins)
        require(38 * sum(result) == len(raw), "decoder slot count")
        return result

    def frames(self, source, plan):
        require(plan["evidence"] == "timed-lab", "native input requires time tags")
        gates = plan["geometry"]["gates_ps"]
        first = 0
        while first < plan["expected_slots"]:
            size = 38 * min(plan["block"], plan["expected_slots"] - first)
            block = source.read(size)
            if not block:
                return
            if len(block) < size:
                buf = bytearray(block)
                while len(buf) < size:
                    data = source.read(size - len(buf))
                    if not data:
                        break
                    buf.extend(data)
                block = bytes(buf)
            require(len(block) <= size, "reader overrun")
            yield self.histogram(block, first, gates), digest(block)
            if len(block) < size:
                return
            first += len(block) // 38


@contextmanager
def compiled():
    compiler = shutil.which("cc")
    require(os.name == "posix" and compiler is not None, "POSIX C11 compiler required")
    scratch = ROOT / "build"
    scratch.mkdir(exist_ok=True)
    require(not scratch.is_symlink(), "unexpected build directory")
    with tempfile.TemporaryDirectory(dir=scratch, ignore_cleanup_errors=True) as tmp:
        mac = sys.platform == "darwin"
        artifact = Path(tmp) / ("gate.dylib" if mac else "gate.so")
        # Only a fixed, reviewed source file is compiled, with no plan-supplied
        # paths, flags or libraries. The compiler and local checkout are trusted.
        subprocess.run(
            [
                compiler,
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-pedantic",
                "-Wconversion",
                "-Werror",
                "-O3",
                "-fPIC",
                "-dynamiclib" if mac else "-shared",
                str(TAGS),
                "-o",
                str(artifact),
            ],
            check=True,
            stdin=subprocess.DEVNULL,
        )
        yield Decoder(ct.CDLL(str(artifact)))
