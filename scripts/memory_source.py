"""Synthetic six-bit broadcast, including two independent gated returns.

Only simulation scripts import NumPy. The mathematical receipt and streaming
checker have separate standard-library paths.
"""

import ctypes as ct
import hashlib
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import require

BLOCK = 12500
LIMIT = 60_000_000
SEED = 2026122917
# weak reception / 2048, switch probability / 32, visibility / 64, outage mode
SCENARIOS = {
    "finite": (1173, 7, 63, 0),
    "cutoff": (1024, 7, 63, 0),
    "white": (1024, 16, 63, 0),
    "fog": (1173, 7, 60, 0),
    "outages": (1173, 7, 63, 1),
    "stable": (1173, 0, 63, 0),
}
CUT = 2**22 // 13 * 13


class State(ct.Structure):
    _fields_ = [
        ("seen", ct.c_uint32),
        ("left", ct.c_uint32),
        ("recent", ct.c_uint32),
        ("older", ct.c_uint32),
        ("rejects", ct.c_uint64),
        ("late", ct.c_uint64 * 2),
        ("missing", ct.c_uint64 * 2),
        ("flips", ct.c_uint64),
        ("disagreement", ct.c_uint64),
    ]


@contextmanager
def compiled():
    cc = shutil.which("cc")
    require(cc and np.__version__ == "2.3.5", "C11 compiler and NumPy 2.3.5 required")
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(
        prefix="broadcast-", suffix=".so", dir=ROOT / "build"
    ) as work:
        target = Path(work.name)
        flag = "-dynamiclib" if sys.platform == "darwin" else "-shared"
        subprocess.run(
            [
                cc,
                "-O3",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                flag,
                "-fPIC",
                ROOT / "native/memory.c",
                "-o",
                target,
            ],
            check=True,
        )
        api = ct.CDLL(str(target)).broadcast
        api.argtypes = [
            ct.POINTER(State),
            np.ctypeslib.ndpointer(np.uint64, ndim=1, flags="C_CONTIGUOUS"),
            ct.c_size_t,
            np.ctypeslib.ndpointer(
                np.uint16, ndim=3, flags=("C_CONTIGUOUS", "WRITEABLE")
            ),
            ct.c_uint32,
            ct.c_void_p,
            *([ct.c_uint] * 4),
        ]
        api.restype = ct.c_size_t
        yield api


def generator(case, i):
    return np.random.PCG64([SEED, list(SCENARIOS).index(case), i])


def collect(api, case, i, n=LIMIT, keep=False, chunk=250_000):
    """Return per-packet order-sensitive counts, never an optical record."""
    require(0 < n <= LIMIT and n % BLOCK == 0, "unaligned source")
    require(0 < chunk <= 2_000_000, "chunk")
    state = State()
    stats = np.zeros((n // BLOCK, 3, 32), dtype=np.uint16)
    if keep:
        require(n <= 4_000_000, "use a short control for packed validation")
    prefix = np.empty(n, dtype="u1") if keep else None
    output = prefix.ctypes.data if keep else None
    rng = generator(case, i)
    while state.seen < n:
        buf = rng.random_raw(min(chunk, n - state.seen))
        count = api(ct.byref(state), buf, len(buf), stats, n, output, *SCENARIOS[case])
        require(count == len(buf), "unconsumed raw words")
    require((stats[:, 0].sum(axis=1) == BLOCK).all(), "lost trials")
    require(int(stats[:, 0, 8:24].sum()) == state.disagreement, "disagreement total")
    require(state.seen == n, "unexpected horizon")
    record = {
        "late": list(state.late),
        "absent": list(state.missing),
        "switches": state.flips,
        "disagreement": state.disagreement,
        "rejected_words": state.rejects,
        "stats_sha256": hashlib.sha256(
            stats.astype("<u2", copy=False).tobytes()
        ).hexdigest(),
    }
    return stats, record, prefix
