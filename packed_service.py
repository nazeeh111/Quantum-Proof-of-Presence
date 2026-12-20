"""Run a pre-registered packed job and wait for an isolated independent checker."""

import argparse
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import fastpacked
from qpv.__main__ import allocate
from qpv.core import digest, parse, require, validate, verify, wire
from qpv.parallel import Delivery, Mirror, joined


def projected(plan, p, stream, output, kernel):
    """Same raw/trace hand-off as joined. Keep the result private until approval."""
    pending = output / "unchecked.json"
    raw = output / "captured.raw"
    cmd = [
        sys.executable,
        "-I",
        str(ROOT / "packed_check.py"),
        str(plan),
        "-",
        str(pending),
        "--pin",
        digest(wire(p)),
        "--raw",
        str(raw),
    ]
    if kernel is not None:
        cmd.extend(["--trusted-kernel", str(kernel)])
    with (
        raw.open("xb") as copy,
        (output / "trace.jsonl").open("xb") as trace,
        subprocess.Popen(cmd, stdin=subprocess.PIPE) as child,
    ):
        try:
            sink = Delivery(trace, child.stdin, copy)
            cert = verify(p, fastpacked.frames(Mirror(stream, copy), p), sink)
            pending.write_bytes(wire(cert))
            child.stdin.close()
            require(child.wait() == 0, "independent checker failed")
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait()
    pending.rename(output / "certificate.json")
    return cert


def run(plan, pin, input_path, output, ledger, backend="projected", kernel=None):
    with plan.open("rb") as f:
        spec = f.read(65537)
    require(digest(spec) == pin, "unexpected plan")
    p = parse(spec)
    validate(p)
    require(
        p["evidence"] in ("packed-replay", "laboratory"),
        "use the time-tag station for gated records",
    )
    require(
        backend in ("reference", "projected")
        and (kernel is None or backend == "projected"),
        "checker selection",
    )
    output.mkdir(exist_ok=False, parents=True, mode=0o700)
    # Neither core backend can publish to the caller's directory on failure.
    with tempfile.TemporaryDirectory(
        dir=output.parent, prefix=".pending-", ignore_cleanup_errors=True
    ) as tmp:
        staged = Path(tmp)
        with ExitStack() as stack:
            stream = stack.enter_context(
                os.fdopen(sys.stdin.fileno(), "rb", buffering=0, closefd=False)
                if str(input_path) == "-"
                else input_path.open("rb", buffering=0)
            )
            if stream.seekable():
                require(stream.tell() == 0, "input must start at offset zero")
            allocate(ledger, p)
            if backend == "reference":
                cert = joined(
                    plan, p, stream, lambda source: fastpacked.frames(source, p), staged
                )
            else:
                cert = projected(plan, p, stream, staged, kernel)
            if stream.seekable():
                require(stream.tell() == cert["consumed"], "overshot prefix")
        require(
            (staged / "captured.raw").stat().st_size == cert["consumed"], "spool size"
        )
        require(
            (staged / "certificate.json").read_bytes() == wire(cert),
            "publication bytes",
        )
        for name in ("captured.raw", "trace.jsonl", "certificate.json"):
            (staged / name).rename(output / name)
    return cert


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("input", type=Path, help="raw one-byte records or -")
    parser.add_argument("output", type=Path, help="new directory")
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument(
        "--backend", choices=["reference", "projected"], default="projected"
    )
    parser.add_argument(
        "--trusted-kernel",
        type=Path,
        help="optional operator-built packed_counts native library",
    )
    args = parser.parse_args()
    cert = run(
        args.plan,
        args.pin,
        args.input,
        args.output,
        args.ledger,
        args.backend,
        args.trusted_kernel,
    )
    print("PUBLISHED", cert["plan_sha256"], cert["status"], cert["consumed"], "slots")
    print(
        "Trust in gates, registry, calibration and physical premises remains external."
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        sqlite3.Error,
        RecursionError,
        ImportError,
    ) as exc:
        sys.exit("ABORT " + str(exc))
