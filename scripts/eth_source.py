"""Two independent readers for the Bell columns of the ETH deposit.

Only original station data, their order and the four exported bit vectors
are read. No file is extracted, imported, interpreted or deserialized.
"""

import ctypes
import hashlib
import subprocess
import sys
import zipfile
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, require

MANIFEST = ROOT / "data/eth26.json"
BASE = "Experimental Randomness Amplification dataset & analysis/data_analysis/data/"
STATIONS = ("Aphrodite", "Bacchus")
PIECE = 1 << 20
LANES = tuple(
    part + "_" + device + ".dat"
    for device in STATIONS
    for part in ("inputs", "outputs")
)


def manifest():
    import json

    m = json.loads(MANIFEST.read_bytes())
    require(
        len(set(m["blocks"])) == len(m["blocks"]) == 20
        and all(len(x) == 6 and x.isdigit() and x.isascii() for x in m["blocks"])
        and m["blocks"] == sorted(m["blocks"])
        and m["slots"] == 2**26 == m["fixed"] + m["history"] + m["evaluation"]
        and (m["fixed"], m["history"], m["packet"]) == (60_000_000, 1_000_000, 1000)
        and m["station_bytes"] == 2**25 + 128
        and m["stakes"][0] == 334_000_000
        and m["source_rate_hz"] == 50_000
        and m["replay_only"] is True,
        "ETH manifest",
    )
    return m


def file_hash(file):
    h = hashlib.sha256()
    while part := file.read(1 << 20):
        h.update(part)
    return h.hexdigest()


class Independent:
    def __init__(self, folder):
        out = folder / "eth-check.so"
        require(not out.exists(), "new build directory required")
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O3",
                "-shared",
                "-fPIC",
                ROOT / "native/eth_rows.c",
                "-o",
                out,
            ],
            check=True,
        )
        self.check = ctypes.CDLL(str(out.resolve())).eth_rows
        self.check.argtypes = [
            ctypes.c_size_t,
            *([ctypes.c_char_p] * 4),
            ctypes.POINTER(ctypes.c_uint64),
        ]
        self.check.restype = ctypes.c_size_t

    def counts(self, a, b, u, packed):
        n = len(packed)
        require(
            all(type(v) is bytes for v in (a, b, u, packed))
            and 0 < n <= PIECE
            and n % 128 == 0
            and n == 4 * len(a) == 4 * len(b) == 8 * len(u),
            "independent reader extent",
        )
        counts = (ctypes.c_uint64 * 16)()
        mismatch = self.check(n, a, b, u, packed, counts)
        require(mismatch == 0, f"independent station or split mismatch at {mismatch}")
        return list(counts)


def unpack(a, b, u):
    """Decode the documented bit order, retaining both station outputs."""
    import numpy as np

    def station(buf):
        bits = np.unpackbits(np.frombuffer(buf, dtype="u1"), bitorder="big")
        return bits.reshape(-1, 128, 2)[:, ::-1, :].reshape(-1, 2).T

    require(len(a) == len(b) == 2 * len(u) and len(a) % 32 == 0 and a, "row extent")
    x, r = station(a)
    y, s = 1 - station(b)
    split = np.unpackbits(np.frombuffer(u, dtype="u1"), bitorder="little")
    tape = (x + 2 * split + 4 * (y ^ split) + 8 * r + 48 * s).tobytes()
    lanes = [np.packbits(v, bitorder="little").tobytes() for v in (x, r, y, s)]
    bins = np.bincount(x + 2 * y + 4 * r + 8 * s, minlength=16).tolist()
    return tape, lanes, bins


class BitExport:
    """Compare one raw little-endian sequence. The enclosing object is opaque."""

    def __init__(self, stream, overhead):
        require(0 <= overhead <= 64, "export size")
        self.stream, self.overhead = stream, overhead
        self.position = None
        self.tail = b""
        self.hashed = hashlib.sha256()
        self.length = 0

    def compare(self, expected):
        need = len(expected) + (self.overhead if self.position is None else 0)
        buf = self.stream.read(need)
        require(len(buf) == need, "short export")
        self.hashed.update(buf)
        if self.position is None:
            offset = buf.find(expected)
            require(
                offset >= 0 and buf.find(expected, offset + 1) < 0, "export alignment"
            )
            self.position = offset
            buf = buf[offset:]
        current = self.tail + buf
        require(current.startswith(expected), "export differs")
        self.tail = current[len(expected) :]
        self.length += len(expected)

    def finish(self, size):
        require(
            self.length == size
            and self.position is not None
            and len(self.tail) == self.overhead - self.position
            and self.stream.read(1) == b"",
            "export extent",
        )
        return {
            "bytes": size + self.overhead,
            "offset": self.position,
            "sha256": self.hashed.hexdigest(),
        }


def read(source, out):
    """Provision surrogate packets in private storage before any timed request."""
    m = manifest()
    path = source / m["archive"]
    require(not path.is_symlink() and path.stat().st_size == m["bytes"], "archive size")
    verify = Independent(out)
    with path.open("rb") as local, ExitStack() as stack:
        require(file_hash(local) == m["sha256"], "archive digest")
        local.seek(0)
        archive = stack.enter_context(zipfile.ZipFile(local))
        names = archive.namelist()
        require(len(names) == len(set(names)) == 119, "archive members")
        order = archive.getinfo(BASE + "list_to_read.txt")
        require(order.file_size < 4096, "order size")
        text = archive.read(order)
        h, sequence = text.decode("ascii").splitlines()[:2]
        require(h.split() == ["13", "20"] and sequence.split() == m["blocks"], "order")
        for station in STATIONS:
            prefix = BASE + station + "/"
            actual = sorted(
                n[len(prefix) :] for n in names if n.startswith(prefix) and n != prefix
            )
            require(actual == m["blocks"], "station names")
        length = m["slots"] * len(m["blocks"]) // 8
        exports = []
        for name in LANES:
            member = archive.getinfo(BASE + name)
            exports.append(
                BitExport(
                    stack.enter_context(archive.open(member)), member.file_size - length
                )
            )
        rows = []
        for number in m["blocks"]:
            members, station_pins = [], []
            for station in STATIONS:
                item = archive.getinfo(BASE + station + "/" + number)
                require(item.file_size == m["station_bytes"], "station extent")
                raw = archive.read(item)
                require(len(raw) == m["station_bytes"], "truncated station")
                members.append(raw)
                station_pins.append(digest(raw))
            mask = hashlib.shake_256(("eth26-" + number).encode("ascii")).digest(
                m["slots"] // 8
            )
            line = hashlib.sha256()
            bins = [0] * 16
            with (out / (number + ".slots")).open("xb") as stream:
                for j in range(0, m["slots"], PIECE):
                    aa, bb = (buf[j // 4 : (j + PIECE) // 4] for buf in members)
                    u = mask[j // 8 : (j + PIECE) // 8]
                    frame, lanes, counts = unpack(aa, bb, u)
                    require(verify.counts(aa, bb, u, frame) == counts, "tallies")
                    for lane, value in zip(exports, lanes, strict=True):
                        lane.compare(value)
                    bins = [x + y for x, y in zip(bins, counts, strict=True)]
                    stream.write(frame)
                    line.update(frame)
            require(sum(bins) == m["slots"], "decoded extent")
            rows.append(
                {
                    "block": number,
                    "stations_sha256": station_pins,
                    "tape_sha256": line.hexdigest(),
                    "counts": bins,
                }
            )
            print("Decoded and checked", number, flush=True)
        return {
            "archive_sha256": m["sha256"],
            "order_sha256": digest(text),
            "station_bytes_unused": m["station_bytes"] - m["slots"] // 4,
            "exports": {
                name: obj.finish(length)
                for name, obj in zip(LANES, exports, strict=True)
            },
            "records": rows,
        }
