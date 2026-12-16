"""Reference tagger interface. One fixed little-endian record per scheduled slot."""

from struct import Struct

from .core import digest, histogram, require

# slot, X,U,V,A,Z1,Z2, two send lower bounds, A' start lower & end upper,
# A and B reply-time upper bounds. All times relative to slot sync in ps.
TAG = Struct("<Q6B6i")


def convert(data, expected, g):
    require(len(data) % TAG.size == 0, "torn timing record")
    s, t, r, u, begin, end = g["gates_ps"]
    out = bytearray()
    for i, x, y, z, a, b, c, e1, e2, lo, hi, k, l in TAG.iter_unpack(data):
        require(i == expected and max(x, y, z, a, b, c) <= 1, "gap or malformed choice")
        require(
            s <= e1 <= r and t <= e2 <= u and begin <= lo <= hi <= end,
            "timing envelope",
        )
        require(min(k, l) >= -1, "invalid reply tag")
        b = b if 0 <= k <= r else 0
        c = c if 0 <= l <= u else 0
        out.append(x + 2 * y + 4 * z + 8 * a + 16 * b + 32 * c)
        expected += 1
    return bytes(out)


def fast_convert(data, expected, g):
    """Optional integer vectorization. Same fixed-width grammar as convert()."""
    import numpy as np

    dtype = np.dtype([("slot", "<u8"), ("bits", "u1", (6,)), ("tags", "<i4", (6,))])
    require(
        len(data) % TAG.size == 0 and dtype.itemsize == TAG.size, "torn timing record"
    )
    block = np.frombuffer(data, dtype=dtype)
    require(
        np.array_equal(
            block["slot"], np.arange(expected, expected + len(block), dtype=np.uint64)
        ),
        "clock sequence",
    )
    require(np.all(block["bits"] < 2), "malformed bit")
    s, t, r, u, beg, end = g["gates_ps"]
    ta, tb, x, y, za, zb = block["tags"].T
    valid = (
        (s <= ta)
        & (ta <= r)
        & (t <= tb)
        & (tb <= u)
        & (beg <= x)
        & (x <= y)
        & (y <= end)
        & (za >= -1)
        & (zb >= -1)
    )
    require(np.all(valid), "timing envelope")
    a, l, h, k, m, n = block["bits"].T
    left = m * ((za >= 0) & (za <= r))
    right = n * ((zb >= 0) & (zb <= u))
    return (
        (a + 2 * l + 4 * h + 8 * k + 16 * left + 32 * right).astype(np.uint8).tobytes()
    )


def timed_frames(src, p, fast=False):
    n = p["expected_slots"]
    seen = 0
    while seen < n:
        size = min(n - seen, p["block"]) * TAG.size
        block = bytearray()
        while len(block) < size:
            part = src.read(size - len(block))
            if not part:
                break
            block.extend(part)
        if not block:
            return
        gated = (fast_convert if fast else convert)(block, seen, p["geometry"])
        yield histogram(gated), digest(block)
        if len(block) < size:
            return
        seen += len(gated)
