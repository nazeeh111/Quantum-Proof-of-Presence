"""Independent numerical challenge to the two ideal-law certificates.

Separate decimal calculation, combinatorial first hits, optional dense
recursion in C. No imports from the study or the rational calculation.
The exact published bounds come from the latter, not this agreement test.
"""

import argparse
import collections
import itertools
import json
import math
import subprocess
import tempfile
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = 10**15
M = 10**12
RISK = 44361419555836544
BIT = 693147180559946
TOL = D("1e-48")
CUNIT = 1 << 62


def check(ok, why):
    if not ok:
        raise ValueError(why)


def scaled(v, rounding):
    n = v * T
    if v == 0:
        return 0
    u = rounding(n - TOL)
    check(u == rounding(n + TOL), "precision of tick")
    return u


def enclosed(p, values):
    check(
        values[0] <= p * M <= values[1] and values[1] - values[0] <= 2,
        "probability outside directed interval",
    )


def cap(p, stored):
    check(0 <= stored <= M and 0 <= D(stored) - p * M < 2, "probability upper bound")


def lower(p, stored):
    check(0 <= stored <= M and 0 <= p * M - D(stored) < 2, "probability lower bound")


def dist(m, p):
    return [D(math.comb(m, k)) * p**k * (1 - p) ** (m - k) for k in range(m + 1)]


def charge(n, b, coefficient, kind):
    if kind == "max":
        return math.ceil(T * b * coefficient)
    return scaled(n * (1 + b * coefficient / n).ln(), math.ceil)


def first(n, b, p, kind, bits):
    """Count paths with their *first* hit at the earliest date for each loss count."""
    a = scaled(D("1.25").ln(), math.floor)
    l = scaled(D(".25").ln(), math.floor)
    dates = []
    bound = -1
    for t in range(1, n + 1):
        v = (a * t - bits * BIT - charge(t, b, D(".75"), kind)) // (a - l)
        if v > bound:
            check(v == bound + 1, "one-step first hit increments")
            dates.append(t)
            bound = v
    ways = []
    prior = total = D(0)
    for k, t in enumerate(dates):
        # Remove each path already counted at an earlier date, including
        # all completions to the new number of losses.
        w = math.comb(t, k) - sum(
            x * math.comb(t - dates[j], k - j) for j, x in enumerate(ways)
        )
        check(w > 0, "first-hit multiplicity")
        ways.append(w)
        y = w * p ** (t - k) * (1 - p) ** k
        total += y
        if t < n:
            prior += y
    return prior, total


def analytic(results, p):
    hundred = dist(100, p)
    copies = dist(4, p)
    many = dist(512, p)
    yes = sum(hundred[76:])
    all_pass = sum(many[385:])
    check(p**4 < D(".75"), "four-group reversal")
    for m, v in ((4, p**4), (100, yes), (512, all_pass)):
        enclosed(v, results["threshold_task"][str(m)])
    for b in [0, 480]:
        branch = results["budgets"][str(b)]
        for kind, bits, record in [
            ("max", 64, branch["threshold"]),
            ("exact", 64, branch["threshold_product_envelope"]),
            ("max", 65, branch["two_half_risks"]["threshold"]),
        ]:
            prev, at = first(record["tasks"], b, yes, kind, bits)
            check(prev < D("0.97725") <= at, "quantile")
            enclosed(prev, record["previous"])
            enclosed(at, record["hit"])
        pair = branch["paired"]
        for k, table, bits in [
            ("frequency", hundred, 64),
            ("copy_4_frequency", copies, 64),
            ("two_half_risks", copies, 65),
        ]:
            row = branch[k]
            h = D(BIT * bits) / T + D(b) / 2
            n = row.get("sufficient", 4000)
            lam = D(row["inverse_order"]) if k == "frequency" else D(".5")
            size = len(table) - 1
            loss = sum(
                w * (D(".25") + D(i) / size) ** (-lam) for i, w in enumerate(table)
            )
            lower(
                1 - (lam * (h + D(n) / T)).exp() * loss**n,
                row["lower"]
                if "lower" in row
                else row["copy_4_frequency_at_4000_lower"],
            )
        hz = D(RISK) / T + D(b) / 2
        for t, order, c in (
            (pair["frequency_early_task"], pair["positive_order"], pair["early_upper"]),
            (
                branch["frequency"]["necessary"] - 1,
                1,
                branch["frequency"]["upper_one_before"],
            ),
        ):
            mom = sum(
                w * (D(".25") + D(i) / 100) ** order for i, w in enumerate(hundred)
            )
            cap(mom**t * (-order * hz).exp(), c)
        check(
            pair["lead_tasks_at_least"]
            == pair["frequency_early_task"] + 1 - branch["threshold"]["tasks"]
            and pair["lower"]
            == branch["threshold"]["hit"][0]
            - pair["early_upper"]
            - pair["no_hit_upper"],
            "lead",
        )
        for group, rate, limit in [
            ("all", 1 / D(3), D(1)),
            ("additive", (D(2).sqrt() - 1) / 2, 2 / D(3)),
        ]:
            for kind in ("max", "exact"):
                a = branch["classes"][group][kind]
                t = a["minimum_tasks"] - 1
                if kind == "max":
                    slope = limit if not b else max(0, min(limit, D(t) / b - 1 / rate))
                    value = (1 + rate * slope) ** t * (-b * slope).exp()
                else:
                    value = max(1, ((1 + rate * limit) / (1 + b * limit / t)) ** t)
                cap(value / (1 << 64), a["previous_cap_up"])
                check(a["previous_cap_up"] < 977250000000, "necessary limit")
    constants = results["optimal"]
    for tag, d, n, b, kind in (
        ("basic", D(".333"), 155, 0, "max"),
        ("bounded", 31 / D(120), 1812, 480, "max"),
        ("bounded_constant_control", D(".333"), 1616, 480, "exact"),
    ):
        row = constants[tag]
        check(
            row["tasks"] == n
            and row["width"] == 512
            and row["budget"] == b
            and row["convention"] == kind
            and as_decimal(row["d"]) == d
            and row["debit_upper_ticks"] == charge(n, b, 3 * d, kind)
            and row["margin_ticks"]
            == n * scaled((1 + d).ln(), math.floor) - RISK - charge(n, b, 3 * d, kind)
            > 0,
            "constant branch",
        )
        lower(1 - n * (1 - all_pass), row["success_lower"])
    return all_pass


def strategy(optimal, all_pass):
    """Full setting enumeration followed by a second charge calculation."""
    seq = [12, 25, 53, 119, 332, 346, 754]
    n = 1615
    price = D(n) / (n + 480)
    b = D("0.999999999")
    check(
        {k: x for k, x in optimal.items() if k not in ("branches", "success_lower")}
        == {
            "tasks": n,
            "width": 512,
            "price": "323/419",
            "base": "999999999/1000000000",
            "blend_milli": seq,
            "favorable_mass": "503/512",
        }
        and as_decimal(optimal["price"]) == price
        and as_decimal(optimal["base"]) == b
        and [r["first"] for r in optimal["branches"]] == [1, 2, 3, 4, 5, 6, 7, None],
        "different adaptive rule or horizon",
    )
    agenda = []
    for events in itertools.product(range(4), repeat=7):
        j = next((i + 1 for i, k in enumerate(events) if k < (2 if i < 5 else 1)), None)
        agenda.append(j)
    frequencies = collections.Counter(agenda)
    check(len(frequencies) == 8, "input branches")
    for record in optimal["branches"]:
        j = record["first"]
        stakes = [(D(seq[i]) / 1000 if i < (j or 7) else D(0)) for i in range(7)]
        check(
            frequencies.pop(j) == math.prod([4] * 7) * as_decimal(record["weight"]),
            "path mass",
        )
        log = 0
        debit = math.ceil(price * T * 480)
        for i, s in enumerate(stakes + [D(0)]):
            count = 1 if i < 7 else n - 7
            factor = (1 - s) * (1 + b / 3) + (
                s * (2 if i < 5 else 4) if i + 1 == j else 0
            )
            log += scaled(factor.ln(), math.floor) * count
            c = (1 - s) * b
            allocated = max(D(0), 1 / price - 1 / c)
            cost = (1 + c * allocated).ln() - price * allocated
            debit += scaled(cost, math.ceil) * count
        check(
            (record["gross_ticks"], record["debit_upper_ticks"], record["margin_ticks"])
            == (log, debit, log - debit - RISK),
            "branch charge",
        )
        check((log >= debit + RISK) == (j is not None), "first favorable input")
    check(not frequencies, "branch coverage")
    lower(D(503) / 512 - n * (1 - all_pass), optimal["success_lower"])


def as_decimal(v):
    t = v.split("/")
    return D(t[0]) if len(t) == 1 else D(t[0]) / D(t[1])


def binary_test(item, p):
    n = item["n"]
    k = item["miss_cut"]
    r = as_decimal(item["coefficient"])
    b = item["budget"]
    q = (1 + r) * D(".75")
    a = D(1) / (1 << 64)
    if b and item["pricing"] == "max":
        c = max(0, min(1, D(n) / b - 1 / r))
        a *= (1 + r * c) ** n * (-c * b).exp()
    # Work directly with the probability of k or fewer misses.
    rule = (p / q) ** (n - k) * ((1 - p) / (1 - q)) ** k
    bound = rule * a
    for i in range(k):
        bound += math.comb(n, i) * (
            p ** (n - i) * (1 - p) ** i - rule * q ** (n - i) * (1 - q) ** i
        )
    cap(bound, item["upper"])
    check(
        item["upper"] < 977250000000 and item["required_at_least"] == n + 1,
        "binary compression",
    )


def dense(exe, r, p):
    """Different grid, at every task, with bounded absolute missing mass."""
    grid = 10**11
    width = r["width"]
    d = D(r["stake_thousandths"]) / 1000
    peak = scaled((1 + d).ln(), math.floor)
    n = r["quantile"][1]
    limits = [
        max(-1, (t * peak - RISK - charge(t, r["budget"], 3 * d, r["pricing"])) // grid)
        for t in range(1, n + 1)
    ]
    size = 1 + max(limits)
    branches = []
    for direction in (math.ceil, math.floor):
        weights = collections.Counter()
        for k, w in enumerate(dist(100, p)):
            x = max(1 - 3 * d, min(1 + d, 1 + d * (k - 75) / width))
            cost = peak - scaled(x.ln(), math.floor)
            q = direction(D(cost) / grid)
            weights[q] += max(0, math.floor(w * CUNIT - TOL))
        error = n * (size + (CUNIT - sum(weights.values())))
        check(0 <= error < CUNIT, "rounding cost")
        text = [
            f"{n} {size} {len(weights)}",
            *(f"{k} {w}" for k, w in sorted(weights.items())),
            " ".join(map(str, limits)),
        ]
        reply = subprocess.check_output(
            [exe], input=("\n".join(text) + "\n").encode("ascii")
        )
        prev, hit = map(int, reply.split())
        if direction == math.ceil:
            check(D(hit) / CUNIT >= D(".97725"), "dense lower")
            lower = [D(y) / CUNIT for y in (prev, hit)]
        else:
            check(D(prev + error) / CUNIT < D(".97725"), "dense upper")
            upper = [D(y + error) / CUNIT for y in (prev, hit)]
        branches.append([prev, hit, error])
    for i, row in enumerate((n - 1, n)):
        check(lower[i] <= upper[i], "grid direction")
        _, l, h = next(q for q in r["near_target"] if q[0] == row)
        check(
            lower[i] * M <= h and upper[i] * M >= l,
            "inconsistent first-passage enclosures",
        )
    print(
        "Dense task audit",
        n,
        "previous upper",
        format(upper[0], ".10f"),
        "target lower",
        format(lower[1], ".10f"),
        flush=True,
    )


def verify(results, clips, native=False):
    with localcontext() as ctx:
        ctx.prec = 94
        check(
            results["tick_unit"] == T
            and all(
                v["target"] == "3909/4000" and v["probability_unit"] == M
                for v in (results, clips)
            ),
            "unit or target",
        )
        check(
            set(results["budgets"]) == {"0", "480"}
            and [
                (
                    z["clipped"]["budget"],
                    z["clipped"]["pricing"],
                    z["clipped"]["width"],
                    z["clipped"]["stake_thousandths"],
                )
                for z in clips["comparisons"]
            ]
            == [(0, "max", 3, 333), (480, "max", 2, 255), (480, "exact", 3, 333)],
            "comparison designs",
        )
        p = (D(2).sqrt() + 2) / 4
        a = analytic(results, p)
        strategy(results["optimal"]["bounded_adaptive"], a)
        rate = sum(dist(100, p)[76:])
        for c in clips["comparisons"]:
            binary_test(c["binary"], rate)
            x = c["clipped"]
            y = c["binary"]
            lo, hi = x["quantile"]
            band = {i: (a, b) for i, a, b in x["near_target"]}
            check(
                lo == hi
                and band[lo - 1][1] < 977250000000 <= band[lo][0]
                and x["budget"] == y["budget"]
                and x["pricing"] == y["pricing"]
                and y["n"] + 1 - hi == c["minimum_lead"] > 0,
                "predecessor, crossing or class difference",
            )
        print(
            "Reproduced two-point first-hit path counts, resource envelopes, setting branches and binary limits.",
            flush=True,
        )
        if native:
            (ROOT / "build").mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(
                dir=ROOT / "build", ignore_cleanup_errors=True
            ) as tmp:
                exe = Path(tmp) / "direct"
                subprocess.run(
                    [
                        "cc",
                        "-std=c11",
                        "-O3",
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        ROOT / "native/task_direct.c",
                        "-o",
                        exe,
                    ],
                    check=True,
                )
                for z in clips["comparisons"]:
                    dense(exe, z["clipped"], p)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--native",
        action="store_true",
        help="also compile the dense independent recursion",
    )
    a = p.parse_args()
    verify(
        json.loads((ROOT / "results/task-power.json").read_bytes()),
        json.loads((ROOT / "results/task-clip.json").read_bytes()),
        a.native,
    )


if __name__ == "__main__":
    main()
