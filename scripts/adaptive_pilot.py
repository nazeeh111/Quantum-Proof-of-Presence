"""Choose a verified pilot batch schedule or replay only the requested outcomes."""

import argparse
import io
import itertools
import sys
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import check
import query_check as reader
from qpv.core import digest, require, wire
from scripts import channel
from scripts import pilot_bits as fixed
from scripts import query_policy as policy


def pack(bits):
    raw = bytearray((len(bits) + 7) // 8)
    for i, bit in enumerate(bits):
        require(type(bit) is int and bit in (0, 1), "invalid answer")
        raw[i // 8] |= bit << (i % 8)
    return bytes(raw)


def read_bits(raw, n):
    require(
        type(n) is int and 0 <= n <= policy.N and len(raw) == (n + 7) // 8,
        "answer count",
    )
    bits = [v >> i & 1 for v in raw for i in range(8)]
    require(not any(bits[n:]), "answer padding")
    return bits[:n]


def batches(plan, pilot):
    """Drive a verified plan. Yield one index list, receive a list of bits.

    The caller controls the local source. Only the first decisive count
    is used, including when additional answers arrived in that batch.
    """
    ids = fixed.indices(plan["parent"], pilot)
    coin = 0
    for byte in reversed(pilot[:48]):
        coin = 2 * coin + int(bool(byte & 2))
    upto = 0
    for branch, size in enumerate(plan["weights"]):
        upto += size
        if coin < upto:
            break
    ends = plan["endpoints"]
    extra = {}
    if "mix" in plan:
        lottery = 0
        for v in reversed(pilot[48:96]):
            lottery = 2 * lottery + ((v // 2) % 2)
        extra["grid"] = int(lottery >= plan["mix"])
        if extra["grid"]:
            ends = plan["alternate"]
    if len(ids) < policy.N:
        return (
            {
                **extra,
                "score": "F",
                "branch": branch,
                "decisive": 0,
                "errors": 0,
                "requested": 0,
                "batches": 0,
                "shortage": True,
            },
            [],
        )
    rules = policy.policies(plan["knots"], branch)
    n = errors = 0
    for batch, end in enumerate(ends, 1):
        bits = yield ids[n:end]
        require(
            len(bits) == end - n and all(type(b) is int and b in (0, 1) for b in bits),
            "incomplete batch",
        )
        for bit in bits:
            n += 1
            errors += bit == 0
            lo, hi = rules[n]
            if errors <= lo or errors >= hi:
                return (
                    {
                        **extra,
                        "score": "F" if errors >= hi else "D",
                        "branch": branch,
                        "decisive": n,
                        "errors": errors,
                        "requested": end,
                        "batches": batch,
                        "shortage": False,
                    },
                    ids[:end],
                )
    raise ValueError("unfinished pilot")


def collect(plan, pin, pilot, fetch):
    """Call fetch(indices) only for needed batches, after checking the pin."""
    plan = check.decode(wire(plan))
    pilot = bytes(pilot)
    require(pin == digest(wire(plan)), "registration pin")
    reader.verify(plan, pin)
    engine = batches(plan, pilot)
    supplied = []
    response = None
    while True:
        try:
            ids = engine.send(response)
        except StopIteration as done:
            raw = pack(supplied)
            require(
                done.value == reader.selection(plan, pilot, raw),
                "pilot selection differs",
            )
            return raw, done.value[0]
        response = list(itertools.islice(fetch(list(ids)), len(ids) + 1))
        require(len(response) == len(ids), "wrong number of answers")
        supplied.extend(response)


def resume(plan, pilot, supplied, partial=False):
    """Reconstruct the next request or the first complete decision."""
    engine = batches(plan, pilot)
    start = 0
    buf = None
    while True:
        try:
            want = engine.send(buf)
        except StopIteration as done:
            if partial:
                require(len(supplied) == start, "extra answers after decision")
            else:
                read_bits(supplied, start)
            return done.value
        if partial and len(supplied) == start:
            return None, want
        end = start + len(want)
        if partial:
            require(len(supplied) >= end, "partial batch")
            buf = supplied[start:end]
        else:
            require(8 * len(supplied) >= end, "incomplete answer stream")
            buf = [supplied[i // 8] >> (i % 8) & 1 for i in range(start, end)]
        start = end


def issue(plan, pilot, answers, src, sink):
    decision, ids = resume(plan, pilot, answers)
    return {
        "schema": "adaptive-pilot-prefix/1",
        "plan": plan,
        "pin": digest(wire(plan)),
        "selection": decision,
        "receiver_sha256": digest(pilot),
        "answers_sha256": digest(answers),
        "indices_sha256": digest(wire(ids)),
        **fixed.score_test(plan["parent"], decision["score"], src, sink),
    }


def bounded(folder, key, n):
    with (folder / key).open("rb") as f:
        data = f.read(n + 1)
    require(len(data) <= n, "oversize " + key)
    return data


def request(plan, pin, folder, count):
    pilot = bounded(folder, "receiver.bin", fixed.P)
    path = folder / "answers.bin"
    raw = bounded(folder, "answers.bin", 226) if count or path.exists() else b""
    supplied = read_bits(raw, count)
    decision, ids = resume(plan, pilot, supplied, partial=True)
    return {
        "plan_sha256": pin,
        "receiver_sha256": digest(pilot),
        "answers_sha256": digest(raw),
        "answered": count,
        "indices": [] if decision else ids,
        "next_count": count if decision else count + len(ids),
        "selection": decision,
    }


def price(text):
    x = 1000 * channel.arg(text)
    require(
        x.denominator == 1 and 0 <= x <= 10**9, "use a nonnegative price in thousandths"
    )
    return int(x)


def main(argv):
    cli = argparse.ArgumentParser(
        description=__doc__, prog="./pilot-bits adaptive", allow_abbrev=False
    )
    cli.add_argument(
        "--price",
        type=price,
        help="batch overhead in units of one read, up to 3 decimals",
    )
    workload = cli.add_mutually_exclusive_group()
    workload.add_argument(
        "--minimax",
        action="store_true",
        help="optimize the worse of the two expected costs without assuming their frequencies",
    )
    workload.add_argument(
        "--normal-ppm", type=int, help="normal workload weight, default 500000"
    )
    cli.add_argument("--save", type=Path, help="new file for the plan")
    cli.add_argument("--use", type=Path, help="use a previously registered plan")
    cli.add_argument("--pin", help="externally expected SHA-256 with --use")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument(
        "--next",
        type=Path,
        help="show next request given receiver.bin and packed answers.bin",
    )
    modes.add_argument("--simulate", choices=("normal", "faint"))
    modes.add_argument(
        "--replay", type=Path, help="folder with receiver.bin, answers.bin and test.bin"
    )
    cli.add_argument("--answered", type=int, help="exact answer count for --next")
    cli.add_argument("--export", type=Path, help="new evidence directory")
    opt = cli.parse_args(argv)
    require((opt.use is None) == (opt.pin is None), "supply both --use and --pin")
    require(
        not opt.use
        or (
            opt.price is None
            and opt.normal_ppm is None
            and not opt.save
            and not opt.minimax
        ),
        "no plan changes on replay",
    )
    require(
        not (opt.next or opt.replay) or opt.use, "register a plan and supply its pin"
    )
    require(bool(opt.next) == (opt.answered is not None), "--next requires --answered")
    require(not opt.export or opt.simulate or opt.replay, "export needs an input")
    if opt.use:
        plan = check.single(opt.use)[0]
    elif opt.minimax:
        plan = policy.minimax(opt.price or 0)
    else:
        plan = policy.proposal(
            opt.price or 0, 500000 if opt.normal_ppm is None else opt.normal_ppm
        )
    pin = digest(wire(plan))
    require(not opt.use or opt.pin == pin, "registration pin")
    _, result = reader.verify(plan, pin)
    if opt.next:
        sys.stdout.buffer.write(wire(request(plan, pin, opt.next, opt.answered)))
        return
    if opt.save:
        channel.save(opt.save, wire(plan))
    reader.report(plan, result)
    for key in ("endpoints", "alternate"):
        ends = plan.get(key)
        if ends:
            print(
                "Cumulative batch endpoints"
                if key == "endpoints"
                else "Alternate endpoints",
                *ends if len(ends) <= 24 else [*ends[:7], "...", ends[-1]],
            )
    print("Plan SHA-256", pin, flush=True)
    if not (opt.simulate or opt.replay):
        return
    with ExitStack() as stack:
        if opt.simulate:
            vis = "63/64" if opt.simulate == "normal" else "15/16"
            src = channel.Simulator(channel.model(visibility=vis), 9613)
            full = src.read(fixed.P)
            pilot = bytes(v & 55 for v in full)
            answers, _ = collect(
                plan, pin, pilot, lambda ids: [full[i] >> 3 & 1 for i in ids]
            )
        else:
            pilot = bounded(opt.replay, "receiver.bin", fixed.P)
            answers = bounded(opt.replay, "answers.bin", 226)
            src = stack.enter_context((opt.replay / "test.bin").open("rb"))
        if opt.export:
            opt.export.mkdir(mode=0o700)
            sink = stack.enter_context((opt.export / "test.bin").open("x+b"))
        else:
            sink = io.BytesIO() if opt.simulate else channel.Rewind(src)
        got = issue(plan, pilot, answers, src, sink)
        sink.seek(0)
        receipt = reader.evidence(plan, pin, pilot, answers, sink)
        require(wire(got) == wire(receipt), "independent reader differs")
        if opt.export:
            for name, data in [
                ("plan.json", wire(plan)),
                ("receiver.bin", pilot),
                ("answers.bin", answers),
                ("certificate.json", wire(receipt)),
            ]:
                channel.save(opt.export / name, data)
        action = receipt["selection"]
        print(
            "CHECKED",
            "simulation" if opt.simulate else "replay",
            action["score"],
            receipt["status"],
            receipt["consumed"],
            "slots.",
        )
        print(
            "Decisive at",
            action["decisive"],
            "read",
            action["requested"],
            "in",
            action["batches"],
            "batches.",
        )
        if opt.simulate:
            cut = plan["parent"]["deadlines"][int(opt.simulate == "faint")]
            met = receipt["status"] == "CROSSING" and receipt["consumed"] <= cut
            print(
                opt.simulate, "model deadline", cut, "slots", "MET" if met else "MISSED"
            )
        print("The physical premises and provenance require independent evidence.")
