"""Frozen CHSH comparison and retrospective bound for the 20 ETH blocks.

Every returned certificate has one prospective policy. The path-dependent
constant-stake bound is computed separately and never used for acceptance.
"""

import hashlib
import os
import sys
from fractions import Fraction
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import port_check
from qpv.__main__ import allocate
from qpv.core import (
    SCALE,
    UNIT,
    ceiling,
    digest,
    histogram,
    log_tick,
    parse,
    require,
    wire,
)
from scripts import eth_source, ports

CFG = eth_source.manifest()
ROOT_PIN = digest(eth_source.MANIFEST.read_bytes())
STAKES = tuple(CFG["stakes"])
FIXED = STAKES[0]
ARMS = ("reference", "adaptive", "locked", "forecast")
PRIMARY = "primary"
BUDGET = 480
HORIZON = 60_000_000
GATE = 64 * log_tick(2, 1, True)
LOW_GATE = 64 * log_tick(2, 1)
PACKET = CFG["packet"]
START = CFG["fixed"] + CFG["history"]


def is_win(j):
    x, y, a = j & 1, (j >> 1) & 1, (j >> 2) & 1
    return (a ^ ((j >> (3 + y)) & 1)) == (x & y)


def wins(counts):
    return sum(counts[j] for j in range(32) if is_win(j))


@lru_cache(maxsize=128)
def terms(t):
    require(type(t) is int and 0 <= 3 * t <= SCALE and t % 2 == 0, "stake grid")
    return (
        log_tick(2 * SCALE + t, 2 * SCALE),
        log_tick(2 * SCALE - 3 * t, 2 * SCALE),
        t * (UNIT // SCALE),
    )


def value(t, w, n):
    win, loss, _ = terms(t)
    return w * win + (n - w) * loss


def stake_menu(arm, prior):
    """The reference is known without reading calibration. Other arms see only it."""
    if arm in (PRIMARY, "reference"):
        require(prior == [0] * 32, "reference cannot use history")
        return (FIXED,)
    require(
        arm in ARMS
        and len(prior) == 32
        and all(type(c) is int and c >= 0 for c in prior)
        and sum(prior) == CFG["history"]
        and not any(prior[8:24]),
        "calibration",
    )
    if arm == "adaptive":
        return STAKES
    n, w = sum(prior), wins(prior)
    if arm == "locked":
        return (
            max(
                STAKES,
                key=lambda t: HORIZON * value(t, w, n) - n * BUDGET * terms(t)[2],
            ),
        )
    best, num, den = FIXED, None, 1
    for t in STAKES:
        reward = value(t, w, n)
        charge = GATE + BUDGET * terms(t)[2]
        if reward > 0 and (num is None or charge * den < num * reward):
            best, num, den = t, charge, reward
    return (best,)


def make_plan(name, arm, prior):
    require(name in CFG["blocks"], "unregistered block")
    menu = stake_menu(arm, prior)
    origin = 0 if arm == PRIMARY else START
    count = CFG["fixed"] if arm == PRIMARY else CFG["evaluation"]
    p = parse((ROOT / "math/matched-reference.plan").read_bytes())
    p.update(
        version=ports.VERSION,
        extension=ports.EXTENSION,
        source="ETH26-two-party-synthetic-split-copied-B-" + name,
        source_sha256=digest(wire([ROOT_PIN, name, origin, count, arm])),
        job="ETH26-" + name + "-" + arm,
        evidence="packed-replay",
        block=PACKET,
        expected_slots=count,
        candidates=[ports.win(t) for t in menu],
        prior=prior,
        schedule="adaptive" if arm == "adaptive" else "anytime",
    )
    require(p["attempt"] == p["slots"] == 1 and p["arm"] == "bounded", "budget")
    return p


def verify_menu():
    """Check the two-outcome representation by both ordered-score compilers."""
    for t in STAKES:
        win, loss, rate = terms(t)
        expected = ([win if is_win(i) else loss for i in range(32)], rate)
        row = ports.win(t)
        require(expected == ports.table(row) == port_check.factors(row), "factor check")


def issue(home, plan, reader, mark=None):
    """Local one-attempt replay with an independent exact-size prefix check."""
    pin = digest(wire(plan))
    home.mkdir(mode=0o700, parents=True)
    spec = home / "plan"
    spec.write_bytes(wire(plan))
    allocate(home / "registry.sqlite", plan)
    raw = home / "prefix.bin"
    trace = home / "choices.bin"
    if mark:
        mark("registered")
    with raw.open("xb") as prefix, trace.open("xb") as choices:
        cert = ports.consume(plan, reader, prefix, choices)
    if mark:
        mark("decision")
    pending = home / "candidate"
    pending.write_bytes(wire(cert))
    other = port_check.verify(spec, trace, pending, raw, pin)
    require(wire(cert) == wire(other), "receipt disagreement")
    if mark:
        mark("checked")
    target = home / "certificate.json"
    os.link(pending, target)
    pending.unlink()
    require(target.read_bytes() == wire(cert), "publication")
    return cert


def bracket(n, w):
    """Enclose the best real constant score. Return a feasible rounded witness too."""
    require(type(w) is int and type(n) is int and 0 <= w <= n and n > 0, "win counts")

    def derivative(z):
        plus, minus = 2 * SCALE + z, 2 * SCALE - 3 * z
        return (
            SCALE * (w * minus - 3 * (n - w) * plus) - BUDGET * plus * minus,
            plus * minus,
        )

    # Strictly concave. Bracket the constrained maximizer within two grid units.
    lo, hi = 0, SCALE // 6 + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if derivative(2 * mid)[0] >= 0:
            lo = mid
        else:
            hi = mid
    z = 2 * lo
    a, b = derivative(z)
    extra = ceiling(2 * max(a, 0) * UNIT, b * SCALE)
    toll = BUDGET * terms(z)[2]
    upper = (
        w * log_tick(2 * SCALE + z, 2 * SCALE, True)
        + (n - w) * log_tick(2 * SCALE - 3 * z, 2 * SCALE, True)
        - toll
        + extra
    )
    lower = value(z, w, n) - toll
    if 3 * (z + 2) <= SCALE:
        alternate = value(z + 2, w, n) - BUDGET * terms(z + 2)[2]
        if alternate > lower:
            lower, z = alternate, z + 2
    require(lower <= upper, "tangent enclosure")
    return upper, lower, z


def frontier(sequence):
    """A lower bound from foresight. Never consume it in issue() or make_plan()."""
    w = n = 0
    previous = None
    for block in sequence:
        size = min(PACKET, CFG["evaluation"] - n)
        require(type(block) is int and 0 <= block <= size and size > 0, "packet")
        w += block
        n += size
        hi, lo, t = bracket(n, w)
        # Exclude even exact real stakes only below a *lower* bound on
        # 64 log(2). A feasible executable witness must clear the upper gate.
        if hi >= LOW_GATE:
            hit = lo >= GATE
            return {
                "through": n,
                "earliest_possible": n,
                "feasible": hit,
                "witness": t if hit else None,
                "margin_ticks": lo - GATE if hit else None,
                "earlier_gap_ticks": previous,
            }
        gap = LOW_GATE - hi
        previous = min(previous, gap) if previous is not None else gap
    require(n == CFG["evaluation"], "an observed constant hit escaped the upper bound")
    return {
        "through": n,
        "earliest_possible": None,
        "feasible": False,
        "witness": None,
        "margin_ticks": None,
        "earlier_gap_ticks": previous,
    }


def summary(name, arm, prior, packet_wins, prefix):
    """Independently reconstruct plans, individual choices and all paid scores."""
    spec = make_plan(name, arm, prior)
    pin = digest(wire(spec))
    window = spec["expected_slots"]
    menu = stake_menu(arm, prior)
    hit = False
    n = score = peak = 0
    w = wins(prior)
    total = sum(prior)
    selected = bytearray()
    for k in packet_wins:
        require(not hit and n < window, "packet after decision")
        size = min(window - n, PACKET)
        require(type(k) is int and 0 <= k <= size, "wins outside packet")
        best = max(
            range(len(menu)),
            key=lambda i: (
                HORIZON * value(menu[i], w, total)
                - total * BUDGET * max(peak, terms(menu[i])[2])
            ),
        )
        stake = menu[best]
        selected.append(best)
        peak = max(peak, terms(stake)[2])
        score += value(stake, k, size)
        n += size
        total += size
        w += k
        hit = score >= GATE + BUDGET * peak
        if hit or n == window:
            break
    require(hit or n == window, "short count record")
    raw = bytes.fromhex(prefix)
    require(len(raw) == 32 and raw.hex() == prefix, "prefix hash")
    th = hashlib.sha256(selected).digest()
    return {
        "plan": spec,
        "plan_sha256": pin,
        "prefix_sha256": prefix,
        "choices_sha256": th.hex(),
        "binding_sha256": digest(b"bell-ports/1\0" + wire(spec) + raw + th),
        "frames": len(selected),
        "consumed": n,
        "nominal_n": HORIZON,
        "status": "CROSSING" if hit else "TIMEOUT",
        "risk_denominator": 1 << 64,
        "max_total_standard_robustness": BUDGET,
        "unit": UNIT,
        "threshold_upper_ticks": GATE,
        "max_slope_ticks": peak,
        "debit_upper_ticks": BUDGET * peak,
        "log_lower_ticks": score,
        "enclosure": port_check.check.enclosure(spec["geometry"], n),
    }, [menu[i] for i in selected]


def receipt(name, arm, prior, counts, prefix):
    cert, seq = summary(name, arm, prior, counts, prefix)
    return {
        "plan_sha256": cert["plan_sha256"],
        "prefix_sha256": prefix,
        "certificate_sha256": digest(wire(cert)),
        "status": cert["status"],
        "consumed": cert["consumed"],
        "log_lower_ticks": cert["log_lower_ticks"],
        "debit_upper_ticks": cert["debit_upper_ticks"],
        "initial_stake": seq[0],
        "switches": sum(x != y for x, y in pairwise(seq)),
    }


def packet_counts(path, offset, size):
    out = []
    with path.open("rb", buffering=0) as f:
        f.seek(offset)
        while size:
            m = min(size, PACKET)
            block = f.read(m)
            require(len(block) == m, "short count prefix")
            out.append(wins(histogram(block)))
            size -= m
    return out


def calibration(file):
    file.seek(CFG["fixed"])
    data = file.read(CFG["history"])
    require(len(data) == CFG["history"], "history length")
    return histogram(data)


def replay(name, tape, folder):
    primary = [0] * 32
    certs = {}
    with tape.open("rb", buffering=0) as f:
        certs[PRIMARY] = issue(folder / PRIMARY, make_plan(name, PRIMARY, primary), f)
        prior = calibration(f)
        for arm in ARMS:
            p = make_plan(name, arm, primary if arm == "reference" else prior)
            f.seek(START)
            certs[arm] = issue(folder / arm, p, f)
    early = packet_counts(tape, 0, certs[PRIMARY]["consumed"])
    late = packet_counts(tape, START, max(certs[a]["consumed"] for a in ARMS))
    entries = {}
    for arm, cert in certs.items():
        r = receipt(
            name,
            arm,
            cert["plan"]["prior"],
            early if arm == PRIMARY else late,
            cert["prefix_sha256"],
        )
        require(r["certificate_sha256"] == digest(wire(cert)), "receipt derivation")
        entries[arm] = r
    return {
        "block": name,
        "prior": prior,
        "primary_wins": early,
        "suffix_wins": late,
        "services": entries,
        "fixed_frontier": frontier(late),
    }


def bell(counts):
    require(
        len(counts) == 16 and all(type(n) is int and n >= 0 for n in counts),
        "Bell counts",
    )
    bases = [sum(counts[j::4]) for j in range(4)]
    require(min(bases) > 0, "missing basis")
    s = sum(
        (1 if i != 3 else -1)
        * Fraction(counts[i] + counts[i + 12] - counts[i + 4] - counts[i + 8], n)
        for i, n in enumerate(bases)
    )
    # Inputs first. The fourth cell has x=y=1 and a=b=0.
    mdl = Fraction(
        197**2 * counts[0] - 203**2 * (counts[10] + counts[5] + counts[3]),
        400**2 * sum(counts),
    )
    return {"trials": sum(counts), "chsh": str(s), "mdl": str(mdl)}
