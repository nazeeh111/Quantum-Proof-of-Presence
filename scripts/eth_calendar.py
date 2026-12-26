"""Timed host-only replay. The audit path never enrolls a request."""

import argparse
import fcntl
import gzip
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import port_check
from qpv.core import digest, histogram, require, wire
from scripts import eth26
from scripts import eth_clock as c
from scripts import eth_policy as p
from scripts import paired_clock as util

PINS = ROOT / "data/eth-clock.sha256"
LIVE = ROOT / "build/eth-calendar"
TAPE = "eth-clock.json.gz"
SUMMARY = "eth-clock.json"
now = time.perf_counter_ns


def identity():
    eth26.freeze()
    for row in PINS.read_text("ascii").splitlines():
        pin, name = row.split("  ")
        require(
            digest((ROOT / name).read_bytes()) == pin, "frozen calendar changed " + name
        )
    return digest(PINS.read_bytes())


def read(path):
    raw = path.read_bytes()
    data = json.loads(raw)
    require(wire(data) == raw, "record encoding")
    return data


def records():
    summary = eth26.stored()
    decisions = {r["block"]: r["services"] for r in summary["evaluation"]}
    raw = {r["block"]: r["tape_sha256"] for r in summary["source"]["records"]}
    return decisions, raw


def stored_index(path, pin):
    raw = path.read_bytes()
    require(digest(raw) == pin, "block index changed")
    return json.loads(raw)


def pack(data, width):
    return [digest(data[j : j + width]) for j in range(0, len(data), width)]


def prepare(home, source, tapes):
    first = now()
    utc = time.time_ns()
    times = []
    commitments = {}
    for name, h in tapes.items():
        start = now()
        file = source / (name + ".slots")
        require(
            not file.is_symlink() and file.stat().st_size == p.CFG["slots"],
            "tape extent",
        )
        buf = file.read_bytes()
        require(digest(buf) == h, "tape identity")
        got = now()
        hist = buf[p.CFG["fixed"] : p.START]
        prior = histogram(hist)
        old = pack(hist, c.HISTORY_PACKET)
        counted = now()
        future = pack(buf[p.START :], p.PACKET)
        indexed = now()
        data = {"prior": prior, "history": old, "test": future}
        commitments[name] = digest(wire(data))
        util.save(home / (name + ".index"), data)
        times.append([got - start, counted - got, indexed - counted])
        del buf
    util.save(home / "indexes.json", commitments)
    return commitments, {
        "per_block": times,
        "total_ns": now() - first,
        "wall_ns": time.time_ns() - utc,
    }


class Reader:
    """One demand, one committed block. The file descriptor is unbuffered."""

    def __init__(self, file, mode, start, index, events):
        self.file, self.mode, self.start, self.index, self.events = (
            file,
            mode,
            start,
            index,
            events,
        )
        self.seen = 0

    def packet(self, n, calibration):
        key = "history" if calibration else "test"
        seq = self.events[key]
        requested = now() - self.start
        self.seen += n
        if calibration:
            floor = self.seen * (c.SECOND // 50_000) if self.mode == "cold" else 0
        else:
            floor = (
                0
                if self.mode == "disk"
                else (
                    self.seen * 20_000 + (20 * c.SECOND if self.mode == "cold" else 0)
                )
            )
        while (remaining := floor - (now() - self.start)) > 0:
            time.sleep(remaining / c.SECOND)
        opened = now() - self.start
        buf = self.file.read(n)
        require(
            len(buf) == n and digest(buf) == self.index[key][len(seq)],
            "input packet failed",
        )
        seq.append([n, requested, opened, now() - self.start])
        return buf

    def read(self, n):
        return self.packet(n, False)

    def prior(self, arm):
        if arm == "reference":
            return [0] * 32
        if self.mode in ("warm", "disk"):
            return self.index["prior"][:]
        self.file.seek(p.CFG["fixed"])
        counts = [0] * 32
        for _ in range(p.CFG["history"] // c.HISTORY_PACKET):
            cell = histogram(self.packet(c.HISTORY_PACKET, True))
            counts = [x + y for x, y in zip(counts, cell, strict=True)]
        self.seen = 0
        require(counts == self.index["prior"], "history mismatch")
        return counts


def service(name, arm, mode, folder, path, index, start, pin):
    marks = {"loaded": now() - start, "history": [], "test": []}

    def mark(key):
        marks[key] = now() - start

    with path.open("rb", buffering=0) as f:
        reader = Reader(f, mode, start, index, marks)
        history = reader.prior(arm)
        mark("history_end")
        plan = p.make_plan(name, arm, history)
        require(digest(wire(plan)) == pin, "registered plan mismatch")
        f.seek(p.START)
        cert = p.issue(folder, plan, reader, mark)
        mark("published")
    marks["certificate_sha256"] = digest(wire(cert))
    marks["plan_sha256"] = pin
    return marks


def cold(folder):
    args = read(folder / "command.json")
    index = stored_index(
        folder.parent.parent / (args["name"] + ".index"), args.pop("block_pin")
    )
    args["path"] = Path(args["path"])
    marks = service(folder=folder / "checked", index=index, **args)
    sys.stdout.buffer.write(wire(marks))


def launch(folder, source, arm, header, index, block_pin, ref, lease):
    mode = header["mode"]
    name = header["block"]
    path = source / (name + ".slots")
    pin = ref["plan_sha256"]
    folder.mkdir()
    utc = time.time_ns()
    start = now()
    if mode == "cold":
        args = {
            "name": name,
            "arm": arm,
            "mode": mode,
            "path": str(path),
            "start": start,
            "pin": pin,
            "block_pin": block_pin,
        }
        util.save(folder / "command.json", args)
        with (
            (folder / "diagnostic.log").open("xb") as log,
            subprocess.Popen(
                [sys.executable, "-I", Path(__file__).resolve(), "--child", folder],
                pass_fds=(lease.fileno(),),
                start_new_session=True,
                stdout=subprocess.PIPE,
                stderr=log,
                stdin=subprocess.DEVNULL,
            ) as proc,
        ):
            util.save(folder / "worker.group", proc.pid)
            data, _ = proc.communicate()
            require(proc.returncode == 0 and not log.tell(), "cold service failure")
        marks = json.loads(data)
        require(wire(marks) == data, "worker response")
    else:
        marks = service(name, arm, mode, folder / "checked", path, index, start, pin)
    result = folder / "checked/certificate.json"
    require(
        digest(result.read_bytes())
        == marks["certificate_sha256"]
        == ref["certificate_sha256"],
        "controller receipt",
    )
    stop = now()
    marks.update(start=start, utc=utc, receipt=stop - start, wall=time.time_ns() - utc)
    c.cost(marks, mode, arm, ref)
    util.save(folder / "receipt.json", marks)
    return marks


def reconcile(folder, ref, name="certificate.json"):
    cert = port_check.verify(
        folder / "plan",
        folder / "choices.bin",
        folder / name,
        folder / "prefix.bin",
        ref["plan_sha256"],
    )
    require(digest(wire(cert)) == ref["certificate_sha256"], "retained spool")


def retained(home, decisions, *, resume=False):
    rows = []
    folders = sorted(x for x in home.iterdir() if x.name.isdecimal())
    for i, d in enumerate(folders):
        require(
            d.name == f"{i:03d}" and d.is_dir() and not d.is_symlink(), "calendar gap"
        )
        require(
            not (d / "fault.json").exists() and not (d / "fault.partial").exists(),
            "unresolved fault",
        )
        if not (d / "enrolled.json").exists():
            require(
                resume and not any(d.iterdir()) and i == len(folders) - 1,
                "missing enrollment",
            )
            break
        header = read(d / "enrolled.json")
        require(
            wire(header) == wire(dict(c.order(i), enrolled=header["enrolled"])),
            "enrollment",
        )
        settled = d / "settled.json"
        arms = {}
        for k in header["order"]:
            folder = d / k
            if not folder.exists():
                continue
            util.retired(folder)
            log = folder / "diagnostic.log"
            require(not log.exists() or log.stat().st_size == 0, "worker diagnostics")
            ref = decisions[header["block"]][k]
            checked = folder / "checked"
            # A candidate is durable before publication and must never be
            # promoted to an observed acceptance on recovery.
            if (checked / "candidate").exists():
                reconcile(checked, ref, "candidate")
            if (folder / "receipt.json").exists():
                arms[k] = read(folder / "receipt.json")
                reconcile(checked, ref)
            elif (checked / "certificate.json").exists():
                reconcile(checked, ref)
        if not settled.exists():
            require(resume and i == len(folders) - 1, "unsettled group")
            require(not (d / "settled.partial").exists(), "partial settlement")
            end = {"interrupted": True, "settled": time.time_ns()}
        else:
            end = read(settled)
        require(set(end) == {"interrupted", "settled"}, "settlement schema")
        row = dict(**header, arms=arms, **end)
        c.check_group(row, i, decisions, rows[-1]["settled"] if rows else 0)
        if not settled.exists():
            util.save(settled, end)
        rows.append(row)
    return rows


def warm_setup(home, keys):
    first = now()
    utc = time.time_ns()
    tables = {
        name: stored_index(home / (name + ".index"), h) for name, h in keys.items()
    }
    p.verify_menu()
    return tables, [now() - first, time.time_ns() - utc]


def run(source, dest=None):
    home = LIVE
    started, utc = now(), time.time_ns()
    decisions, tapes = records()
    pin = identity()
    preflight = [now() - started, time.time_ns() - utc]
    home.mkdir(parents=True, exist_ok=True)
    with (home / "lease").open("ab") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        reg = home / "registration.json"
        if not reg.exists():
            require(
                not dest and not any(x.name != "lease" for x in home.iterdir()),
                "inspect interrupted preparation",
            )
            keys, provision = prepare(home, source, tapes)
            util.save(
                reg,
                {
                    "manifest": pin,
                    "host": util.host(),
                    "index_sha256": digest(wire(keys)),
                    "preparation": provision,
                },
            )
        config = read(reg)
        keys = read(home / "indexes.json")
        require(
            config["manifest"] == pin
            and config["host"] == util.host()
            and config["index_sha256"] == digest(wire(keys))
            and set(keys) == set(tapes),
            "registration changed",
        )
        rows = retained(home, decisions, resume=dest is None)
        startup = sorted(home.glob("setup-*.json"))
        if dest:
            require(
                not dest.exists() and len(rows) == c.SCHEDULE, "fixed closure required"
            )
            for name, h in keys.items():
                stored_index(home / (name + ".index"), h)
            data = {
                "registration": config,
                "rows": rows,
                "setup": [read(f) for f in startup],
            }
            report = c.report(data, decisions, pin)
            dest.mkdir()
            with (dest / TAPE).open("xb") as f:
                f.write(gzip.compress(wire(data), mtime=0))
            util.save(dest / SUMMARY, report)
            return
        if len(rows) == c.SCHEDULE:
            print("Closed", len(rows))
            return
        tables, start = warm_setup(home, keys)
        util.save(
            home / f"setup-{len(startup):04d}.json", [len(rows), *start, *preflight]
        )
        while len(rows) < c.SCHEDULE:
            i = len(rows)
            header = c.order(i)
            d = home / f"{i:03d}"
            d.mkdir(exist_ok=True)
            header["enrolled"] = time.time_ns()
            util.save(d / "enrolled.json", header)
            print("Enrolled", i, flush=True)
            try:
                name = header["block"]
                arms = {}
                for k in header["order"]:
                    arms[k] = launch(
                        d / k,
                        source,
                        k,
                        header,
                        tables[name],
                        keys[name],
                        decisions[name][k],
                        lease,
                    )
                end = {"interrupted": False, "settled": time.time_ns()}
                row = dict(**header, arms=arms, **end)
                c.check_group(row, i, decisions, rows[-1]["settled"] if rows else 0)
                util.save(d / "settled.json", end)
                rows.append(row)
            except Exception as exc:
                util.save(d / "fault.json", {"reason": type(exc).__name__})
                raise
            print("Complete", i, flush=True)
    print("Closed", len(rows), flush=True)


def audit(folder):
    with gzip.open(folder / TAPE, "rb") as f:
        raw = f.read(180_000_001)
    require(len(raw) <= 180_000_000, "archive size")
    data = json.loads(raw)
    require(wire(data) == raw, "archive format")
    report = c.report(data, records()[0], identity())
    require((folder / SUMMARY).read_bytes() == wire(report), "statistics drift")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--measure", type=Path, help="private verified tape folder for a fresh calendar"
    )
    options.add_argument("--seal", type=Path, help="new folder after closure")
    options.add_argument("--child", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    if args.child:
        cold(args.child)
        return
    if args.measure:
        require(not args.csv, "cannot export while enrolling")
        run(args.measure.resolve())
        return
    if args.seal:
        run(None, args.seal)
    report = audit(args.seal or ROOT / "results")
    if args.csv:
        c.output_csv(report, args.csv)
    print(
        "Verified",
        len(report["panels"]),
        "schedules. Unknown groups",
        report["interrupted"],
    )
    print(report["scope"])


if __name__ == "__main__":
    main()
