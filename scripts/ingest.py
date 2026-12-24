"""Cold signed-source replay, from the original compressed files through delivery.

The transfer is the recorded CURBy path. Every schedule uses the same
pinned signatures, one synthetic split and a copied remote response.
This is a replay tool, never a laboratory input protocol.
"""

import argparse
import base64
import gzip
import hashlib
import io
import json
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import packed_check
import packed_service
from qpv.__main__ import allocate
from qpv.core import digest, require, validate, wire
from scripts import beacon_clock as b
from scripts import paired_clock as c
from scripts import service_study as stored

METHODS = {
    "staged": "range_adapt",
    "streamed": "range_adapt",
    "stopped": "paper_stop",
    "endpoint": "paper_endpoint",
}
RECORD = ROOT / "results/beacon-clock.json.gz"
TARGETS = ROOT / "data/ingest-targets.json"
now = time.perf_counter_ns


def targets():
    """Check the new manifest against the prior fixed decisions."""
    reference = json.loads(gzip.decompress(RECORD.read_bytes()))[0]
    table = json.loads(TARGETS.read_bytes())
    require(
        set(table) == set(METHODS) and table["staged"] == table["streamed"], "methods"
    )
    for method, arm in METHODS.items():
        expected = reference["arms"][arm]
        require(
            all(
                expected[key] == data
                for key, data in table[method].items()
                if key != "raw_sha256"
            ),
            "not the original decision",
        )
    return table


def setup(folder):
    import numpy as np

    require(np.__version__ == "2.3.5", "pinned NumPy generator")
    pins = b.original("data/curby.json")["records"]
    rows = b.original("data/curby-bins.json")
    signatures = b.original("results/beacon.json")["rows"]
    entries = []
    for k, (pin, tape, sig) in enumerate(zip(pins, rows, signatures, strict=True)):
        require(
            pin["round"] == tape["round"] == sig["round"] == 28293 + k
            and len(tape["seconds"]) == 60,
            "ordered signed rounds",
        )
        entries.append(
            (folder / "curby" / (str(pin["round"]) + ".bin"), pin, tape, sig)
        )
    require(len(entries) == 5, "five pulses")
    return entries


def calibration(entry):
    """Use all 60 full seconds of the fixed prior, ending before the test."""
    import numpy as np

    path, pin, record, sig = entry
    data = b.decode(path, pin, sig)
    require(len(data) == record["available"], "prior length")
    counts = [0] * 32
    for i, expected in enumerate(record["seconds"]):
        x, y, a, z = data[i * c.SIZE : (i + 1) * c.SIZE].T
        require(
            len(x) == c.SIZE
            and min(x.min(), y.min()) >= 1
            and max(x.max(), y.max()) <= 2,
            "prior input",
        )
        coded = (x - 1) + 2 * (y - 1) + 4 * (a != 0) + 24 * (z != 0)
        hist = np.bincount(coded, minlength=32).tolist()
        require(hist == expected, "prior drift")
        counts = [v + w for v, w in zip(counts, hist, strict=True)]
    return wire(counts)


def compressed(entry):
    """Authenticate the actual file object again immediately before use."""
    path, pin, _, sig = entry
    with path.open("rb") as f:
        raw = f.read(pin["bytes"] + 1)
    require(
        len(raw) == pin["bytes"]
        and digest(raw) == pin["sha256"]
        and hashlib.sha3_512(raw).hexdigest() == sig["data_sha3_512"],
        "changed payload",
    )
    return base64.b64decode(b"".join(raw.split()), validate=True)


class Inflater:
    """Bounded streaming DEFLATE reader. Never emit more than the active request."""

    def __init__(self, data):
        self.z = zlib.decompressobj()
        self.data = data
        self.pos = 0

    def read(self, count):
        require(type(count) is int and count > 0, "positive request")
        result = bytearray()
        while len(result) < count:
            require(not self.z.eof, "short compressed input")
            if self.z.unconsumed_tail:
                pending = self.z.unconsumed_tail
            else:
                pending = self.data[self.pos : self.pos + 65536]
                self.pos += len(pending)
            chunk = self.z.decompress(pending, count - len(result))
            require(chunk or pending, "short input")
            result.extend(chunk)
        require(len(result) == count, "inflater length")
        return result


class Requested:
    """Produce one second only when the score has already been selected."""

    def __init__(self, entries):
        import numpy as np

        self.entries = entries
        self.cursor = 0
        self.split = np.random.Generator(np.random.PCG64(b.SEED))
        self.decoder = None

    def read(self, amount):
        import numpy as np

        require(amount == c.SIZE and self.cursor < 240, "request boundary")
        group, slot = divmod(self.cursor, 60)
        entry = self.entries[group + 1]
        if slot == 0:
            self.decoder = Inflater(compressed(entry))
        data = self.decoder.read(c.SIZE * 4)
        x, y, a, z = np.frombuffer(data, dtype=np.uint8).reshape(c.SIZE, 4).T
        require(
            1 <= min(x.min(), y.min()) and max(x.max(), y.max()) <= 2,
            "impossible setting",
        )
        u = self.split.integers(0, 2, c.SIZE, dtype=np.uint8)
        v = u ^ (y - 1)
        packed = ((x - 1) + 2 * u + 4 * v + 8 * (a > 0) + 48 * (z > 0)).astype(np.uint8)
        # Count the packed symbols independently of the score and the checker.
        hist = np.bincount(packed, minlength=64).tolist()
        folded = [0] * 32
        for j, k in enumerate(hist):
            folded[(j & 1) + 2 * (((j >> 1) ^ (j >> 2)) & 1) + 4 * (j >> 3)] += k
        require(folded == entry[2]["seconds"][slot], "different packed distribution")
        self.cursor += 1
        return packed.tobytes()


class Marks:
    def __init__(self, reader, start):
        self.reader = reader
        self.start = start
        self.reads = []
        self.hash = hashlib.sha256()

    def read(self, n):
        begin = now() - self.start
        data = self.reader.read(n)
        require(len(data) == n == c.SIZE, "request size")
        self.hash.update(data)
        self.reads.append([begin, now() - self.start])
        return data


def pinned(folder):
    """Offline cross-check of every byte against the eager signed reader."""
    from qpv.core import verify
    from scripts import paired_audit

    history, tape, _ = stored.signed(folder)
    entries = setup(folder)
    require(
        calibration(entries[0]) == history and digest(history) == stored.HISTORY,
        "calibration",
    )
    r = Requested(entries)
    for expected in tape:
        require(r.read(c.SIZE) == expected, "compressed stream drift")
    require(r.cursor == 240 and c.tape_hash(tape) == stored.TAPE, "complete tape")
    plans, _ = c.fit_plans(history, b.JOB, b.SOURCE, 240)
    frames = paired_audit.folded(tape)
    table = {}
    for method, key in METHODS.items():
        p = plans[key]
        out = io.BytesIO()
        cert = verify(p, iter(frames), out)
        table[method] = {
            "plan_sha256": digest(wire(p)),
            "trace_sha256": digest(out.getvalue()),
            "certificate_sha256": digest(wire(cert)),
            "raw_sha256": c.tape_hash(tape[: cert["frames"]]),
            "chain_sha256": cert["chain_sha256"],
            "status": cert["status"],
            "frames": cert["frames"],
        }
    return table


def work(source, method, start, base):
    """Fresh worker. All elapsed stamps referenced to a common monotone origin."""
    from contextlib import ExitStack

    stamps = {"entry": now() - start}

    def call(func, arg):
        u = now() - start
        result = func(arg)
        return result, [u, now() - start]

    base.mkdir(mode=0o700)
    ref = targets()[method]
    # Overlap verifier launch costs without releasing any unchecked input.
    with ThreadPoolExecutor(2) as pool:
        signature = pool.submit(call, stored.authenticate, source)
        build = pool.submit(call, packed_check.build, base)
        _, stamps["libraries"] = call(setup, source)
        _, stamps["authentication"] = signature.result()
        library, stamps["build"] = build.result()
    stamps["ready"] = now() - start
    with ExitStack() as stack:
        if method == "staged":
            history, tape, _ = b.material(source)
            initial = base / "full.slots"
            stored.write_tape(initial, tape)
            del tape
            require(stored.hashfile(initial) == stored.TAPE, "staged source")
            reader = stack.enter_context(initial.open("rb", buffering=0))
        else:
            entries = setup(source)
            history = calibration(entries[0])
            reader = Requested(entries)
        require(digest(history) == stored.HISTORY, "wrong history")
        stamps["available"] = now() - start
        plans, fallback = c.fit_plans(history, b.JOB, b.SOURCE, 240)
        plan = plans[METHODS[method]]
        spec = wire(plan)
        require(
            plan["evidence"] == "packed-replay" and digest(spec) == ref["plan_sha256"],
            "plan drift",
        )
        validate(plan)
        stamps["fit"] = now() - start
        planfile = base / "plan"
        planfile.write_bytes(spec)
        allocate(base / "registry.sqlite", plan)
        staged = base / "checked"
        staged.mkdir(mode=0o700)
        stamps["registered"] = now() - start
        marks = Marks(reader, start)
        cert = packed_service.projected(planfile, plan, marks, staged, library)
        stamps["published"] = now() - start
        encoded = wire(cert)
        require(
            (staged / "certificate.json").read_bytes() == encoded
            and digest(encoded) == ref["certificate_sha256"]
            and cert["frames"] == len(marks.reads)
            and cert["consumed"] == len(marks.reads) * c.SIZE
            and marks.hash.hexdigest() == ref["raw_sha256"],
            "unapproved delivery",
        )
    cpu = time.process_time_ns() + stored.children_ns()
    return {
        "stamps": stamps,
        "reads": marks.reads,
        "cpu_ns": cpu,
        "fallback": fallback,
        "response": cert,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument(
        "--prepare",
        type=Path,
        help="offline pin to a new path after matching both sources",
    )
    p.add_argument("--worker", type=Path)
    p.add_argument("--start", type=int)
    p.add_argument("--method", choices=METHODS)
    a = p.parse_args()
    if a.worker:
        sys.stdout.buffer.write(b"+")
        sys.stdout.buffer.flush()
        require(
            a.start and a.method and not a.prepare and sys.stdin.buffer.read(1) == b"!",
            "unregistered worker",
        )
        sys.stdout.buffer.write(wire(work(a.source, a.method, a.start, a.worker)))
    else:
        table = pinned(a.source)
        if a.prepare:
            with a.prepare.open("xb") as x:
                x.write(wire(table))
        else:
            require(wire(table) == wire(targets()), "different signed targets")
        print(
            "Reverified all 27 signatures, 5 payload commitments, history, 60 million packed bytes and four receipt identities."
        )


if __name__ == "__main__":
    main()
