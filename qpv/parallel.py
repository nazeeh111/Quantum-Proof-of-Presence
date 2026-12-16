"""Feed an isolated verifier one committed frame at a time. No shared scoring code."""

import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path

from .core import digest, require, verify, wire


class Mirror:
    def __init__(self, src, spool):
        self.src = src
        self.spool = spool

    def read(self, n):
        chunk = self.src.read(n)
        self.spool.write(chunk)
        return chunk


class Delivery:
    def __init__(self, file, child, spool):
        self.file = file
        self.child = child
        self.spool = spool

    def write(self, frame):
        if self.spool is not None:
            self.spool.flush()
        self.file.write(frame)
        self.file.flush()
        self.child.write(frame)
        self.child.flush()


def joined(plan_file, p, stream, decoder, out, fast=False):
    """Require a new output location. Publish certificate only after checker success."""
    pending = out / "unchecked.json"
    cmd = [
        sys.executable,
        "-I",
        str(Path(__file__).resolve().parents[1] / "check.py"),
        str(plan_file),
        "-",
        str(pending),
        "--pin",
        digest(wire(p)),
    ]
    with ExitStack() as files:
        copy = None
        if p["evidence"] in ("packed-replay", "laboratory", "timed-lab"):
            raw = out / "captured.raw"
            copy = files.enter_context(raw.open("xb"))
            stream = Mirror(stream, copy)
            cmd.extend(["--raw", str(raw)])
        if fast:
            cmd.append("--arrays")
        trace = files.enter_context((out / "trace.jsonl").open("xb"))
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as child:
            try:
                sink = Delivery(trace, child.stdin, copy)
                cert = verify(p, decoder(stream), sink)
                pending.write_bytes(wire(cert))
                child.stdin.close()
                require(child.wait() == 0, "independent rejection")
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.wait()
    pending.rename(out / "certificate.json")
    return cert
