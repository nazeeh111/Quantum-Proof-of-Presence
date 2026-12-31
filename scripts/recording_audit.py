"""Audit both historical Bell controls without writing expanded slot recordings.

Process one source at a time. Only short plans, traces and receipts enter the
temporary directory. No download or live measurement is performed.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from qpv.core import digest, require, wire
from scripts import ingest_release
from scripts import march2017 as march
from scripts import recorded_replay as signed

MARCH_PINS = "62653b0b3ac03be42f17ceb5c5b7856799058abefb35556c56e55e909736d0c7"
MARCH_FIT = "eb84d1ed617436bb67e9a0c0abda58cbe158582c308a2b3b344e289cf40e68a8"
MARCH_RESULT = "21b976ef751705fc35ac5f859167df6eb7849fbb5930ae28224f498b63afa295"


class Packets:
    """A bounded, write-once sink for the existing March converter."""

    def __init__(self, extent, size):
        require(
            type(extent) is int
            and 0 < extent <= 60000000
            and type(size) is int
            and size > 0,
            "packet limits",
        )
        self.extent = extent
        self.size = size
        self.used = 0
        self.opened = False
        self.parts = []

    def open(self, mode):
        require(mode == "xb" and not self.opened, "reused transfer")
        self.opened = True
        return nullcontext(self)

    def write(self, b):
        require(
            self.opened
            and type(b) is bytes
            and 0 < len(b) == min(self.extent - self.used, self.size),
            "packet length",
        )
        self.used += len(b)
        self.parts.append(b)
        return len(b)

    def finish(self):
        require(self.used == self.extent, "incomplete tape")
        return tuple(self.parts)


def send(cmd, blocks):
    """Feed one static, exact prefix. An early pipe close is a failure."""
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, cwd=ROOT) as proc:
        try:
            with proc.stdin as sink:
                for b in blocks:
                    require(sink.write(b) == len(b), "short pipe write")
        except BrokenPipeError as e:
            raise ValueError("a reader stopped before the last supplied byte") from e
        require(proc.wait() == 0, "independent reader rejected the transfer")


def packed(folder, name, blocks, trace, cert, pin, node):
    """Supply the same charged prefix to both readers, including the last byte."""
    require(
        cert["plan_sha256"] == pin and cert["plan"]["evidence"] == "packed-replay",
        "unexpected plan",
    )
    require(
        cert["risk_denominator"] == 1 << 64
        and cert["max_total_standard_robustness"] == 480,
        "changed allowance",
    )
    n = cert["frames"]
    require(type(n) is int and 0 < n <= len(blocks), "missing packets")
    prefix = blocks[:n]
    require(sum(map(len, prefix)) == cert["consumed"], "wrong prefix length")
    d = folder / name
    d.mkdir()
    files = [d / "plan.json", d / "trace.jsonl", d / "certificate.json"]
    for p, b in zip(files, [wire(cert["plan"]), trace, wire(cert)], strict=True):
        with p.open("xb") as f:
            require(f.write(b) == len(b), "metadata write")
    send(
        [
            sys.executable,
            "-IBS",
            "check.py",
            *files,
            "--pin",
            pin,
            "--raw",
            "/dev/stdin",
        ],
        prefix,
    )
    if node:
        send(["node", "scripts/pipe_check.cjs", *files, pin], prefix)
    print(
        name,
        cert["status"],
        cert["consumed"],
        "slots  certificate",
        digest(wire(cert)),
        flush=True,
    )


def colorado(folder, source, node):
    """Reconstruct the signed transfers and compare all four service identities."""
    stored = signed.released_service()
    signed.study.inspect(stored)
    info = signed.recorded()
    observed, tapes = signed.derive(source)
    require(wire(info) == wire(observed), "recorded conversion or fitted plan differs")
    if node:
        subprocess.run(
            ["node", "scripts/check_beacon.cjs", source / "curby"], check=True, cwd=ROOT
        )
    (folder / "bins").mkdir()
    receipts = signed.rebuild(info, folder, node=node)
    signed.check_identities(stored, receipts)
    table = signed.counts()
    for name, expected in signed.LOOKS.items():
        mode = "zero" if name == "timeout" else "recorded"
        frames = zip(table[mode], info["packets"][mode], strict=True)
        trace, c = signed.make(info["plans"][name], frames)
        ref = receipts[name][0]
        require(
            c["frames"] == expected
            and digest(wire(c)) == ref["certificate_sha256"]
            and digest(trace) == ref["trace_sha256"],
            "Colorado prefix",
        )
        packed(folder, name, tapes[mode], trace, c, ref["plan_sha256"], node)
    ingest_release.inspect()
    print(
        "Colorado   Rechecked 27 signatures, five files and 2,048 archived deliveries."
    )
    print(
        "Five recorded comparisons and one zero-output timeout. No clock remeasurement."
    )


def nist(folder, source, node):
    """Reproduce the published training fit before decoding the reserved suffix."""
    require(digest(march.PINS.read_bytes()) == MARCH_PINS, "changed March inventory")
    prior = march.PREFIT.read_bytes()
    saved = march.RESULT.read_bytes()
    require(
        digest(prior) == MARCH_FIT and digest(saved) == MARCH_RESULT,
        "changed March anchors",
    )
    info, docs = march.inventory()
    march.authenticate(source, info, docs, False)
    fit = march.summary(source, info)
    require(wire(fit) == prior, "March calibration")
    tape = Packets(march.TEST, march.SIZE)
    rebuilt, direct = march.collect(source, info, fit["plans"], tape)
    packets = tape.finish()
    if node:
        send(["node", "scripts/check_march2017.cjs", source, "/dev/stdin"], packets)
    rebuilt["decisions"] = march.audit(
        info, fit, rebuilt, folder, direct=direct, node=node
    )
    require(wire(rebuilt) == saved, "March packet history or crossing")
    decisions = json.loads(saved)["decisions"]
    for name in march.ARM:
        trace, cert = direct[name]
        packed(folder, name, packets, trace, cert, decisions[name]["plan_sha256"], node)
    print("March 2017   Rechecked 14 binaries, Table S2 and all five raw prefixes.")


class OneSource(argparse.Action):
    """A second path must never hide an earlier requested recording."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"specify {option_string} only once")
        setattr(namespace, self.dest, values)


def main():
    cli = argparse.ArgumentParser(
        description=__doc__, prog="./audit --recordings", allow_abbrev=False
    )
    cli.add_argument(
        "--colorado",
        type=Path,
        action=OneSource,
        help="directory containing beacon/ and curby/",
    )
    cli.add_argument(
        "--march",
        type=Path,
        action=OneSource,
        help="directory containing the 14 NIST binaries and sidecars",
    )
    cli.add_argument(
        "--workbook", type=Path, action=OneSource, help="original Figure 4 workbook"
    )
    cli.add_argument(
        "--node",
        action="store_true",
        help="also decode originals and recheck prefixes with Node 18+",
    )
    args = cli.parse_args()
    sources = [
        (name, path, run)
        for name, path, run in (
            ("colorado", args.colorado, colorado),
            ("march", args.march, nist),
        )
        if path is not None
    ]
    require(sources or args.workbook, "specify a recording directory or a workbook")
    require(not args.node or sources, "--node requires a recording")
    for name, path, _ in sources:
        require(path.is_dir(), "missing " + name + " recording directory")
    if args.node:
        require(shutil.which("node"), "install Node 18+ for --node")
    if sources:
        require(
            os.name == "posix" and os.path.lexists("/dev/stdin"),
            "POSIX /dev/stdin required",
        )
        import numpy as np

        require(np.__version__ == "2.3.5", "use the registered NumPy 2.3.5")
    if args.workbook:
        subprocess.run(
            [
                sys.executable,
                "-IBS",
                ROOT / "scripts/workbook_precision.py",
                "--check",
                "--",
                args.workbook,
            ],
            check=True,
        )
    if not sources:
        return
    print(
        "Historical two-party controls with synthetic input shares and a copied reply.",
        flush=True,
    )
    output = ROOT / "build"
    output.mkdir(exist_ok=True)
    for name, path, run in sources:
        print("Checking", name, "from the original files.", flush=True)
        with tempfile.TemporaryDirectory(
            dir=output, prefix="receipt-", ignore_cleanup_errors=True
        ) as tmp:
            run(Path(tmp), path.resolve(), args.node)
        # Some restricted environments can remove files but not the empty
        # temporary directories. Never report cleanup if a trace survived.
        require(
            not any(p.is_file() for p in Path(tmp).rglob("*")),
            "temporary metadata still present in " + tmp,
        )
    print(
        "Recording audit passed with",
        "Python and JavaScript." if args.node else "Python.",
    )
    print(
        "No expanded slot files written. These controls cannot verify a physical position."
    )


if __name__ == "__main__":
    try:
        main()
    except (
        TypeError,
        ValueError,
        ArithmeticError,
        IndexError,
        KeyError,
        ImportError,
        OSError,
        subprocess.CalledProcessError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
