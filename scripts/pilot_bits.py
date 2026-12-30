"""Minimize individual isolated pilot queries for two fixed visibility levels."""

import argparse
import hashlib
import io
import math
import sys
from contextlib import ExitStack
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bits_check as reader
import check
from qpv import core
from qpv.core import digest, require, wire
from scripts import channel, memory_stream, ports, visibility
from scripts import memory_math as law
from scripts.advance import receive

M = core.UNIT
P = 12500
CAP = 2700


def weights(p, i, n):
    w = p["witnesses"][i]
    values = p["tables"][["D", "F", "D", "P", "F"][i]]
    slope = ports.table(values)[1]
    r = F(w["r"], 10**18)
    u = w["v"]
    fee = channel.HIT + 480 * slope
    if i <= 1:
        log = (r - 1) * n + F(fee + n, 3 * M)
    else:
        log = max(F(0), r - 1) * n - F(fee, 2 * M)
    log += F(u[0], min(u)) - 1
    return M if log >= 0 else math.ceil(M * law.exp_inverse(-log))


def region(n, left, right):
    """Exact likelihood order. Cumulative masses use one denominator per law."""
    p, q = left.numerator, left.denominator
    hd, ld = 416**n, 104**n
    x, y = 397**n, 97**n
    hi = lo = 0
    for k in range(n + 1):
        if (hi + x) * q >= p * hd:
            return (
                k,
                F(p * hd - q * hi, q * x),
                F(right.numerator * ld - right.denominator * lo, right.denominator * y),
            )
        hi += x
        lo += y
        x = (x * (n - k) * 19) // ((k + 1) * 397)
        y = (y * (n - k) * 7) // ((k + 1) * 97)
    raise ValueError("probability demands outside the attainable range")


def first(left, right):
    if left <= right:
        return 0
    if left > 1 or right < 0:
        return CAP + 1
    a, b = -1, CAP + 1
    while b - a > 1:
        mid = (a + b) // 2
        _, lo, hi = region(mid, left, right)
        if lo <= hi:
            b = mid
        else:
            a = mid
    return b


def design(normal=800000, faint=30000000, target=977250):
    require(type(target) is int and 1 <= target < 10**6, "target ppm")
    require(
        all(
            type(n) is int and 2 * P <= n <= 60000000 and n % P == 0
            for n in (normal, faint)
        ),
        "deadlines must be whole 50 ms looks after the pilot, through 240 s",
    )
    base, raw = check.single(visibility.PLAN)
    require(digest(raw) == reader.PARENT, "changed two-model reference")
    bounds = [
        weights(base, j, (normal if j in (0, 4) else faint) - P) for j in (0, 1, 4, 2)
    ]
    eh, el, a, b = [F(t, M) for t in bounds]
    eta = F(target, 10**6)
    left, right = F(0), F(1)
    if a < eta and b < eta:
        left = (eta - a) / (1 - a)
        right = (1 - eta) / (1 - b)
    low = first(left, right)
    point = region(low - 1, left, right)[0] if low else None

    left = eta + eh + F(1, 10**9)
    right = 1 - eta - el - F(1, 10**9)
    available = None
    for k in range(first(left, right), CAP + 1):
        j, s, t = region(k, left, right)
        minimum, maximum = math.ceil(s * 1024), min(1024, math.floor(t * 1024))
        if minimum <= maximum:
            coin = max(minimum, math.floor((s + min(F(1), t)) * 512))
            available = [k, j, min(maximum, coin)]
            break
    plan = {
        "schema": "individual-pilot/1",
        "scope": reader.SCOPE,
        "parent": base,
        "deadlines": [normal, faint],
        "target_ppm": target,
        "probability_ticks": bounds,
        "necessary": low,
        "separating_count": point,
        "query": available,
    }
    reader.verify(plan)
    return plan


def indices(p, pilot):
    require(
        len(pilot) == P and not any(x & 200 for x in pilot),
        "receiver file needs 12500 six-bit slots with isolated bit cleared",
    )
    require(p["query"] is not None, "no certified construction")
    chosen = []
    for i, x in enumerate(pilot):
        if len(chosen) == p["query"][0]:
            break
        if (x & 6) in (0, 6) and x >= 16:
            chosen.append(i)
    return chosen


def mask(p, full):
    require(len(full) == P and max(full) < 64, "pilot input")
    receivers = full.translate(bytes(n & 55 for n in range(256)))
    ids = indices(p, receivers)
    out = bytearray((len(ids) + 7) // 8)
    for i, idx in enumerate(ids):
        out[i // 8] |= ((full[idx] >> 3) & 1) << (i % 8)
    return receivers, bytes(out)


def select(p, pilot, answers):
    k, t, boundary = p["query"]
    requested = indices(p, pilot)
    n = len(requested)
    require(len(answers) == (n + 7) // 8, "expected one answer per request")
    if n % 8:
        require(answers[-1] >> (n % 8) == 0, "nonzero padding")
    error = sum(1 - ((answers[i // 8] >> (i % 8)) & 1) for i in range(n))
    coin = 0
    for slot in reversed(pilot[:10]):
        coin = 2 * coin + (slot // 2) % 2
    choose = n == k and (1024 * error + coin < 1024 * t + boundary)
    return ["D" if choose else "F", n, error, coin]


def issue(p, pilot, answers, src, sink):
    reader.verify(p)
    require(p["query"] is not None, "no executable allocation")
    choose = select(p, pilot, answers)
    return {
        "schema": "individual-prefix/1",
        "plan": p,
        "pin": digest(wire(p)),
        "selection": choose,
        "receiver_sha256": digest(pilot),
        "answers_sha256": digest(answers),
        "indices_sha256": digest(wire(indices(p, pilot))),
        **score_test(p, choose[0], src, sink),
    }


def score_test(p, name, src, sink):
    """Score a fresh post-pilot stream from a reset predictor."""
    ticks, slope = ports.table(p["parent"]["tables"][name])
    path = hashlib.sha256()
    seen = P
    score = active = 0
    previous = b"\0"
    while seen < 60000000:
        raw = receive(src, P)
        cells = raw.translate(core.INDEX)
        require(255 not in cells, "invalid test symbol")
        path.update(raw)
        require(sink.write(raw) == P, "short capture")
        h, previous = memory_stream.update(cells, previous, 1)
        score += core.dot(ticks, h)
        active += sum(h)
        seen += P
        if score >= channel.HIT + 480 * slope:
            break
    return {
        "scored_sha256": path.hexdigest(),
        "consumed": seen,
        "active": active,
        "status": "CROSSING" if score >= channel.HIT + 480 * slope else "TIMEOUT",
        "lower_log_ticks": score,
        "debit_upper_ticks": 480 * slope,
        "threshold_upper_ticks": channel.HIT,
        "unit": M,
        "risk_denominator": 2**64,
        "budget": 480,
        "physical_verified": False,
        "enclosure": core.geometry(p["parent"], seen),
    }


def seconds(s):
    x = channel.arg(s) * 250000
    require(x.denominator == 1, "fractional slot")
    return int(x)


def describe(p):
    print("Pilot query budget for one choice between D and F.")
    print(
        f"Target {p['target_ppm'] / 10000:g}%   normal {channel.seconds(p['deadlines'][0])} s   faint {channel.seconds(p['deadlines'][1])} s."
    )
    low = p["necessary"]
    if p["query"] is not None:
        n, t, c = p["query"]
        print(
            f"EXACT MINIMUM   {n:,} isolated pilot outcomes."
            if low == n
            else f"CHECKED RANGE   at least {low:,} and at most {n:,} individual outcomes."
        )
        print(
            f"Choose D below {t} errors. At equality use D for {c}/1024 of the fair tie values."
        )
        print(
            f"Up to {(n + 7) // 8} bytes of packed answers. All test outcomes are still required."
        )
    else:
        print(
            f"Necessary lower bound {low:,}. No construction certified within {CAP:,} queries."
        )
    print(
        "Individual queries only. Fixed two-law model, no claim about arbitrary messages or live timing."
    )
    print("Plan SHA-256", digest(wire(p)), flush=True)


def main():
    if sys.argv[1:2] == ["adaptive"]:
        from scripts import adaptive_pilot

        return adaptive_pilot.main(sys.argv[2:])
    ap = argparse.ArgumentParser(
        description=__doc__,
        prog="./pilot-bits",
        allow_abbrev=False,
        epilog="For a certified reduction in average queries, try ./pilot-bits adaptive --help.",
    )
    ap.add_argument(
        "--normal",
        type=seconds,
        help="normal-visibility deadline in seconds (default 3.2)",
    )
    ap.add_argument(
        "--faint", type=seconds, help="low-visibility deadline in seconds (default 120)"
    )
    ap.add_argument(
        "--target-ppm", type=int, help="common target in ppm (default 977250)"
    )
    ap.add_argument("--use", type=Path, help="pinned query design")
    ap.add_argument("--pin", help="independently supplied digest")
    ap.add_argument("--save", type=Path, help="write checked plan to a new path")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument(
        "--simulate", choices=("normal", "faint"), help="one illustrative stream"
    )
    mode.add_argument(
        "--requests",
        type=Path,
        help="with --use, emit zero-based indices for a masked receiver pilot",
    )
    mode.add_argument(
        "--replay",
        type=Path,
        help="with --use, directory containing receiver.bin, answers.bin and test.bin",
    )
    ap.add_argument(
        "--export", type=Path, help="new output folder with the consumed evidence only"
    )
    opt = ap.parse_args()
    require(bool(opt.use) == bool(opt.pin), "use --use with --pin")
    require(not opt.export or opt.simulate or opt.replay, "export needs a decision")
    require(
        not (opt.requests or opt.replay) or opt.use,
        "offline data require --use and --pin",
    )
    args = {
        k: getattr(opt, k) for k in ("normal", "faint") if getattr(opt, k) is not None
    }
    if opt.target_ppm is not None:
        args["target"] = opt.target_ppm
    require(not opt.use or not args, "no overrides of a fixed design")
    p = check.single(opt.use)[0] if opt.use else design(**args)
    reader.verify(p, opt.pin)
    if opt.save:
        channel.save(opt.save, wire(p))
    if opt.requests:
        with opt.requests.open("rb") as f:
            pilot = f.read(P + 1)
        wanted = indices(p, pilot)
        require(wanted == reader.request(p, pilot), "indices differ")
        sys.stdout.buffer.write(wire(wanted))
        return
    describe(p)
    if not (opt.replay or opt.simulate):
        return
    require(p["query"] is not None, "no sufficient protocol")
    with ExitStack() as stack:
        if opt.simulate:
            src = channel.Simulator(
                channel.model(
                    visibility="63/64" if opt.simulate == "normal" else "15/16"
                ),
                9613,
            )
            pilot, answers = mask(p, src.read(P))
        else:
            with (opt.replay / "receiver.bin").open("rb") as f:
                pilot = f.read(P + 1)
            with (opt.replay / "answers.bin").open("rb") as f:
                answers = f.read(340)
            src = stack.enter_context((opt.replay / "test.bin").open("rb"))
        if opt.export:
            opt.export.mkdir(mode=0o700)
            sink = stack.enter_context((opt.export / "test.bin").open("x+b"))
        else:
            sink = io.BytesIO() if opt.simulate else channel.Rewind(src)
        observed = issue(p, pilot, answers, src, sink)
        sink.seek(0)
        checked = reader.evidence(p, digest(wire(p)), pilot, answers, sink)
        require(wire(observed) == wire(checked), "independent reader differs")
        if opt.export:
            for name, raw in (
                ("receiver.bin", pilot),
                ("answers.bin", answers),
                ("plan.json", wire(p)),
                ("certificate.json", wire(checked)),
            ):
                channel.save(opt.export / name, raw)
        print(
            "CHECKED",
            "simulation" if opt.simulate else "replay",
            checked["selection"][0],
            checked["status"],
            checked["consumed"],
            "slots. Physical premises unverified.",
        )
        if opt.simulate:
            deadline = p["deadlines"][int(opt.simulate == "faint")]
            met = checked["status"] == "CROSSING" and checked["consumed"] <= deadline
            print(
                opt.simulate,
                "model deadline",
                deadline,
                "slots",
                "MET" if met else "MISSED",
            )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        ArithmeticError,
        OSError,
        RecursionError,
    ) as e:
        sys.exit("REJECTED " + str(e))
