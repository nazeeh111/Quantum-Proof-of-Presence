"""Share one risk budget across unknown broadcast conditions and predictable blackouts."""

import argparse
import hashlib
import io
import math
from contextlib import ExitStack
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

import channel_check
import check
import portfolio_check
from qpv import core, lab
from qpv.core import require, wire
from scripts import channel, ports
from scripts.advance import receive

UNIT = core.UNIT
SIZE = 2**24
DEMO = channel.ROOT / "data" / "portfolio.json"


@lru_cache(8192)
def surcharge(weight):
    return core.log_tick(SIZE, weight, True)


class Limit:
    """Solve the linear log-moment bound for the number of scored packets."""

    def __init__(self, p, lost, bursts):
        require(
            type(p) is dict and p.get("schema") == "broadcast-design/1",
            "model designs only",
        )
        menu = channel_check.verify(p)
        w = p["policy"]
        require(
            menu and w["streak"] and p["model"]["lag"] == 1,
            "each input needs a positive lag-one predictive design",
        )
        self.block = p["model"]["packet"]
        self.cap = p["model"]["horizon"] // self.block
        # Normalize to the action following a positive last sign. At depth
        # one, polarity does not change which histories trigger a bet.
        indices = channel.SWAPPED if w["order"] * w["polarity"] < 0 else range(32)
        self.key = (
            w["streak"],
            w["polarity"] if w["streak"] > 1 else 1,
            tuple(w["table"][j] for j in indices),
        )
        ticks, price = ports.table(w["table"])
        m = w["degree"]
        head = F(w["vector"][w["streak"]], min(w["vector"])) - 1
        good = F(10**18 - w["rate"], 10**18) * (1 - F(lost, 10**6))
        penalty = (max(0, -min(ticks[:8])) + m * UNIT * head) * F(bursts, 10**6)
        self.progress = self.block * (m * UNIT * good - 1 - penalty)
        self.cost = channel.HIT + 480 * price + m * UNIT * (head + F(37833, 10000))
        require(self.progress > 0, "no positive contraction at this outage allowance")
        self.baseline = self.look(SIZE)
        require(
            self.baseline <= self.cap, "outage allowance defeats a standalone deadline"
        )

    def look(self, w):
        return 1 + math.ceil((self.cost + surcharge(w)) / self.progress)

    def needed(self, slack):
        last = min(self.cap, self.baseline + slack)
        lo, hi = 0, SIZE + 1
        while hi - lo > 1:
            mid = (hi + lo) // 2
            if self.look(mid) <= last:
                hi = mid
            else:
                lo = mid
        return hi


def allocate(designs, lost=0, bursts=0):
    require(1 <= len(designs) <= 8, "choose one to eight input designs")
    require(
        all(type(t) is int and 0 <= t <= 10**6 for t in (lost, bursts))
        and bool(lost) == bool(bursts),
        "specify both outage rates in 0..1000000",
    )
    lines = [Limit(p, lost, bursts) for p in designs]
    first = designs[0]
    for p in designs[1:]:
        require(
            (p["model"]["packet"], p["model"]["horizon"], p["geometry"])
            == (first["model"]["packet"], first["model"]["horizon"], first["geometry"]),
            "use the same geometry, packet and horizon",
        )
    limit = lines[0].cap

    def prices(slack):
        out = {}
        for r in lines:
            out[r.key] = max(out.get(r.key, 0), r.needed(slack))
        return out

    low, high = -1, limit
    require(
        sum(prices(high).values()) <= SIZE,
        "no simultaneous deadline within the horizon",
    )
    while low + 1 < high:
        k = (low + high) // 2
        if sum(prices(k).values()) > SIZE:
            low = k
        else:
            high = k
    weights = prices(high)
    # Use any leftover risk to improve earlier-listed models without delaying
    # any other deadline. Multiple verified laws may use one identical rule.
    spare = SIZE - sum(weights.values())
    for line in lines:
        now = weights[line.key]
        best = line.look(now + spare)
        give = max(now, line.needed(best - line.baseline)) - now
        require(0 <= give <= spare, "residual allocation")
        weights[line.key] += give
        spare -= give
    weights[lines[-1].key] += spare
    plan = {
        "schema": "broadcast-portfolio/1",
        "scope": "one model for the entire test, pilot neutral, simulated or replayed only",
        "pool": SIZE,
        "outage_ppm": lost,
        "bursts_per_million": bursts,
        "designs": designs,
        "weights": [weights[r.key] for r in lines],
        "baseline": [r.baseline * r.block for r in lines],
        "slots": [r.look(weights[r.key]) * r.block for r in lines],
        "extra_packets": high,
        "obstruction": [r.needed(high - 1) if high else 0 for r in lines],
    }
    portfolio_check.verify(plan)
    return plan


def demo():
    specs = [
        channel.model("finite", coupled=True, rho="9/16:1"),
        channel.model("cutoff", coupled=True),
        channel.model("finite", visibility="15/16", coupled=True),
        channel.model("finite", rho="-9/10:-3/4", coupled=True),
        channel.model("drift", coupled=True),
    ]
    return allocate([channel.propose_design(spec) for spec in specs], 50000, 4)


def issue(p, source, spool, *, timed=False):
    """Sorted packet histograms for each distinct prediction rule."""
    portfolio_check.verify(p)
    members = p["designs"]
    geometry = members[0]["geometry"]
    step = members[0]["model"]["packet"]
    horizon = members[0]["model"]["horizon"]
    m = len(members)
    scores = [0] * m
    active = [0] * m
    fees = [channel.HIT + surcharge(w) for w in p["weights"]]
    cost = []
    counters = {}
    for i, model in enumerate(members):
        w = model["policy"]
        logs, price = ports.table(w["table"])
        cost.append(480 * price)
        k, polarity = w["streak"], w["polarity"]
        if polarity * w["order"] < 0:
            logs = [logs[j] for j in channel.SWAPPED]
        counters.setdefault((k, polarity), []).append((i, logs))
    tails = dict.fromkeys(counters, 0)
    total = 0
    winner = None
    digest = hashlib.sha256()
    trace = hashlib.sha256()
    while winner is None and total < horizon:
        raw = receive(source, step * (38 if timed else 1))
        digest.update(raw)
        data = (lab.convert(raw, total, geometry) if timed else raw).translate(
            core.INDEX
        )
        require(len(data) == step and 255 not in data, "invalid packet")
        require(spool.write(raw) == len(raw), "spool write")
        if total:
            for pattern, choices in counters.items():
                depth, sign = pattern
                histogram = [0] * 32
                last = tails[pattern]
                for j in data:
                    if abs(last) == depth:
                        histogram[j if last > 0 else channel.SWAPPED[j]] += 1
                    label = channel.LABELS[j]
                    last = label * (
                        min(depth, abs(last) + 1) if last * label * sign > 0 else 1
                    )
                tails[pattern] = last
                n = sum(histogram)
                for idx, row in choices:
                    active[idx] += n
                    scores[idx] += core.dot(histogram, row)
        total += step
        trace.update(wire([total, active, scores]))
        winner = next((i for i in range(m) if scores[i] >= cost[i] + fees[i]), None)
    return {
        "schema": "portfolio-prefix/1",
        "plan": p,
        "pin": core.digest(wire(p)),
        "timed": timed,
        "status": "CROSSING" if winner is not None else "TIMEOUT",
        "winner": winner,
        "consumed": total,
        "active": active,
        "lower_log_ticks": scores,
        "threshold_upper_ticks": fees,
        "debit_upper_ticks": cost,
        "unit": UNIT,
        "risk_denominator": 1 << 64,
        "budget": 480,
        "raw_sha256": digest.hexdigest(),
        "trace_sha256": trace.hexdigest(),
        "enclosure": core.geometry(members[0], total),
        "physical_verified": False,
    }


class Example:
    """Offline midpoint example with an optional periodic two-port outage."""

    def __init__(self, p, index, outages):
        require(1 <= index <= len(p["designs"]), "scenario number")
        self.source = channel.Simulator(p["designs"][index - 1]["model"], 5240 + index)
        self.j = 0
        self.outages = outages
        if outages:
            require(
                p["outage_ppm"] >= 50000
                and p["bursts_per_million"] * p["designs"][0]["model"]["packet"]
                >= 50000,
                "every twentieth scored packet would exceed the specified outage envelope",
            )

    def read(self, n):
        raw = self.source.read(n)
        current = self.j
        self.j += 1
        if self.outages and current and current % 20 == 0:
            return raw.translate(bytes(j % 16 for j in range(256)))
        return raw


def describe(p):
    block = p["designs"][0]["model"]["packet"]
    print(
        f"One attempt, 2^-64 total risk, 480 robustness units. First {block:,} slots neutral."
    )
    print(
        f"Allows up to {p['outage_ppm']:,} erased slots and {p['bursts_per_million']:,} bursts per million scored slots by the deadline."
    )
    print(
        "Single-model and shared 97.725% acquisition bounds in seconds, including the neutral packet."
    )
    print(
        "Model    Alone     Shared    Risk units     h, low, visibility, signed persistence"
    )
    for i, design in enumerate(p["designs"]):
        desc = "  ".join(
            ":".join(dict.fromkeys(design["model"][k])) for k in channel.KEYS
        )
        a, b = map(channel.seconds, (p["baseline"][i], p["slots"][i]))
        print(f"{i + 1:>4} {a:>9} {b:>10} {p['weights'][i]:>12,}     {desc}")
    print(portfolio_check.optimality(p))
    print(
        "Identical rules share risk. One model must hold throughout. Conditional calculation only."
    )
    print("Plan SHA-256", core.digest(wire(p)))


def start(args):
    cli = argparse.ArgumentParser(
        prog="./channel portfolio", description=__doc__, allow_abbrev=False
    )
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--demo", action="store_true", help="check the included five-model design"
    )
    choice.add_argument(
        "--rebuild",
        action="store_true",
        help="rebuild the demo from the parameter intervals",
    )
    choice.add_argument(
        "--designs",
        type=Path,
        nargs="+",
        help="one to eight positive lag-one predictive designs",
    )
    choice.add_argument("--use", type=Path, help="existing portfolio, requires --pin")
    cli.add_argument("--pin", help="independently registered SHA-256")
    cli.add_argument("--save", type=Path, help="write plan to a new file")
    cli.add_argument(
        "--outage-ppm", type=int, help="maximum erased share in parts per million"
    )
    cli.add_argument(
        "--bursts", type=int, help="maximum erasure runs per million scored slots"
    )
    action = cli.add_mutually_exclusive_group()
    action.add_argument(
        "--simulate",
        type=int,
        metavar="MODEL",
        help="illustrate a midpoint, numbered from one",
    )
    action.add_argument(
        "--replay", type=Path, help="consume a packed recording with a pinned plan"
    )
    cli.add_argument(
        "--periodic",
        action="store_true",
        help="erase every twentieth scored packet in simulation",
    )
    cli.add_argument("--timed", action="store_true", help="use 38-byte tagged replay")
    cli.add_argument(
        "--export",
        type=Path,
        help="save the consumed prefix and decision in a new directory",
    )
    opt = cli.parse_args(args)
    require(bool(opt.use) == bool(opt.pin), "use --use with --pin")
    require(not opt.replay or opt.use, "replay requires a pinned portfolio")
    require(not opt.timed or opt.replay, "timed replay only")
    require(
        not opt.periodic or opt.simulate is not None, "periodic outages need simulation"
    )
    require(
        not opt.export or opt.replay or opt.simulate is not None, "no run to export"
    )
    require(
        opt.designs or (opt.outage_ppm is None and opt.bursts is None),
        "outage options require --designs",
    )
    if opt.designs:
        p = allocate(
            [check.single(f)[0] for f in opt.designs],
            opt.outage_ppm or 0,
            opt.bursts or 0,
        )
    elif opt.rebuild:
        p = demo()
    else:
        p = check.single(opt.use or DEMO)[0]
    portfolio_check.verify(p, opt.pin)
    if opt.save:
        channel.save(opt.save, wire(p))
    describe(p)
    if opt.simulate is not None or opt.replay:
        with ExitStack() as stack:
            source = (
                Example(p, opt.simulate, opt.periodic)
                if opt.simulate is not None
                else stack.enter_context(opt.replay.open("rb"))
            )
            if opt.export:
                opt.export.mkdir(mode=0o700)
                channel.save(opt.export / "plan.json", wire(p))
                spool = stack.enter_context((opt.export / "prefix.bin").open("x+b"))
            else:
                spool = (
                    io.BytesIO() if opt.simulate is not None else channel.Rewind(source)
                )
            answer = issue(p, source, spool, timed=opt.timed)
            spool.seek(0)
            actual = portfolio_check.evidence(p, core.digest(wire(p)), spool, opt.timed)
            require(wire(answer) == wire(actual), "different independent decision")
            if opt.export:
                channel.save(opt.export / "certificate.json", wire(answer))
            print(
                "CHECKED",
                "simulation" if opt.simulate is not None else "replay",
                actual["status"],
                actual["consumed"],
                "slots.",
            )
            print("Physical premises and clock truth remain unverified.")
