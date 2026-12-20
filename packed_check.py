"""Optional isolated packed checker. Native byte counts plus the unmodified math checker.

Use only a locally built kernel from native/packed_counts.c. All paths to
trusted code come from the operator, never from a transcript or plan.
"""

import argparse
import ctypes as ct
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import check as mathcheck
from check import canonical, decode, ensure, single

COUNTS = ct.c_uint32 * 32
PREFIX = b"bell-xor/2\0"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build(folder):
    """The caller owns a fresh private directory and trusts the local C compiler."""
    compiler = shutil.which("cc")
    ensure(compiler and os.name == "posix", "POSIX cc required for optional kernel")
    src = ROOT / "native/packed_counts.c"
    target = folder / ("packed.dylib" if sys.platform == "darwin" else "packed.so")
    ensure(not target.exists(), "kernel output already exists")
    subprocess.run(
        [
            compiler,
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-O3",
            "-fPIC",
            "-dynamiclib" if sys.platform == "darwin" else "-shared",
            str(src),
            "-o",
            str(target),
        ],
        check=True,
    )
    return target


class Kernel:
    def __init__(self, trusted_path):
        self.lib = ct.CDLL(str(trusted_path.resolve(strict=True)))
        self.fn = self.lib.packed_counts
        self.fn.argtypes = (ct.c_char_p, ct.c_size_t, ct.POINTER(ct.c_uint32))
        self.fn.restype = ct.c_int

    def count(self, block):
        ensure(
            type(block) is bytes and 0 < len(block) <= 15_000_000, "invalid byte block"
        )
        bins = COUNTS()
        ensure(self.fn(block, len(block), bins) == 0, "invalid packed slot")
        return list(bins)


def validate(plan_file, trace_file, cert_file, raw_file, pin, kernel, scratch):
    """Project away raw fields only after checking their values and the original chain."""
    p, spec = single(plan_file)
    ensure(sha(spec) == pin, "unregistered plan")
    ensure(p["evidence"] in ("packed-replay", "laboratory"), "packed bytes required")
    ensure(type(p["block"]) is int and 1 <= p["block"] <= 15_000_000, "block limit")
    projected = canonical({**p, "evidence": "binned-replay"})
    inner_pin = sha(projected)
    whole = hashlib.sha256(PREFIX + spec)
    inner = hashlib.sha256(PREFIX + projected)
    plan = scratch / "projected.plan"
    trace = scratch / "projected.trace"
    result = scratch / "projected.cert"
    with plan.open("xb") as f:
        f.write(projected)
    total = 0
    with ExitStack() as files:
        incoming = (
            sys.stdin.buffer
            if str(trace_file) == "-"
            else files.enter_context(open(trace_file, "rb"))
        )
        source = files.enter_context(open(raw_file, "rb"))
        out = files.enter_context(trace.open("xb"))
        while b := incoming.readline(65537):
            row = decode(b)
            freq = mathcheck.vector(row["counts"], 32, 0, p["block"])
            amount = sum(freq)
            total += amount
            ensure(0 < amount <= p["block"] and total <= 60_000_000, "raw extent")
            block = source.read(amount)
            ensure(
                len(block) == amount and sha(block) == row["packed_sha256"],
                "raw commitment",
            )
            ensure(kernel.count(block) == freq, "different raw counts")
            whole.update(b)
            encoded = canonical({**row, "packed_sha256": None})
            inner.update(encoded)
            out.write(encoded)
    cert, _ = single(cert_file)
    ensure(
        canonical(cert["plan"]) == spec
        and cert["plan_sha256"] == pin
        and cert["chain_sha256"] == whole.hexdigest(),
        "certificate binding",
    )
    other = {
        **cert,
        "plan": decode(projected),
        "plan_sha256": inner_pin,
        "chain_sha256": inner.hexdigest(),
    }
    with result.open("xb") as f:
        f.write(canonical(other))
    mathcheck.check(plan, trace, result, pin=inner_pin)
    return cert


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("trace", type=Path)
    p.add_argument("certificate", type=Path)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--pin", required=True)
    p.add_argument("--require-crossing", action="store_true")
    p.add_argument(
        "--trusted-kernel", type=Path, help="optional operator-built native library"
    )
    a = p.parse_args()
    scratch = ROOT / "build"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch, ignore_cleanup_errors=True) as td:
        private = Path(td)
        native = Kernel(a.trusted_kernel or build(private))
        cert = validate(a.plan, a.trace, a.certificate, a.raw, a.pin, native, private)
        ensure(not a.require_crossing or cert["status"] == "CROSSING", "no crossing")
    print(
        "CHECKED",
        cert["plan"]["evidence"],
        cert["status"],
        cert["consumed"],
        "slots. External registration and physical facts remain unverified.",
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        RecursionError,
        OverflowError,
        subprocess.SubprocessError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
