"""Verify 8 March whole-file pins and derive commitments to the exact gated reads."""

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, parse, require
from scripts import march2017 as m

PACKETS = "d752cd0150924b5314d1a87be191d6fc2e3509743cadcbb006723f17bf9f56ce"
INDEX = ROOT / "data/march-packets.json"
CAL_FRAMES = m.CAL // m.SIZE
N = (m.TEST + m.SIZE - 1) // m.SIZE


def packetize(folder, rows, size):
    """Hash each byte once for the instrument file and once for the gated stream."""
    result = []
    carry = bytearray()
    for item in rows:
        src = folder / item["file"]
        n = item["bytes"]
        require(
            not src.is_symlink() and src.is_file() and src.stat().st_size == n,
            "wrong raw extent",
        )
        h = hashlib.sha256()
        with src.open("rb", buffering=0) as f:
            while n:
                data = f.read(min(n, size - len(carry)))
                require(data, "short source")
                h.update(data)
                carry.extend(data)
                n -= len(data)
                if len(carry) == size:
                    result.append(digest(carry))
                    carry.clear()
            require(not f.read(1) and h.hexdigest() == item["sha256"], "wrong raw file")
    if carry:
        result.append(digest(carry))
    return result


def generate(folder):
    source = m.inventory()[0]
    require(m.CAL == CAL_FRAMES * m.SIZE, "alignment")
    pins = packetize(folder, source["files"][4:], 8 * m.SIZE)
    require(len(pins) == CAL_FRAMES + N, "inventory")
    return {
        "source": m.SOURCE,
        "calibration": pins[:CAL_FRAMES],
        "test": pins[CAL_FRAMES:],
    }


def committed():
    raw = INDEX.read_bytes()
    require(digest(raw) == PACKETS, "wrong packet index")
    data = parse(raw)
    require(
        data["source"] == m.SOURCE
        and len(data["calibration"]) == CAL_FRAMES
        and len(data["test"]) == N,
        "index schema",
    )
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("source", type=Path, help="local directory with original recordings")
    a = p.parse_args()
    data = generate(a.source)
    require(data == committed(), "index drift")
    print("Verified all ten 8 March files and", CAL_FRAMES, "+", N, "packet digests.")
