"""Re-evaluate the original five timing families and their two extensions.

No refitting, new observations, change to eligibility or extension of a study.
Inputs are the audited inference records at the actual closing prefixes.
"""

from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations

from qpv.core import require, wire
from scripts import cold_stats as cold
from scripts import fixed_stats as fixed
from scripts import grouped as queues
from scripts import grouped_stats as grouped
from scripts import ingest_stats as signed
from scripts import paired_stats as prior
from scripts import service_stats as stored

GOAL = F(3909, 4000)
HALF = F(1, 2)
FAMILIES = 5
SIZE = {"prior": 2, "fixed": 3, "stored": 31, "queues": 696, "fresh": 2, "signed": 196}


def passes(n, successes, bet, factor=FAMILIES, q=GOAL):
    """Clear all denominators. This is an independent check of the Fraction gate."""
    require(
        type(n) is type(successes) is int and n > 0 and 0 <= successes <= n,
        "invalid totals",
    )
    z, risk = bet
    require(
        0 < q < 1
        and z > 0
        and z != 1
        and 0 < risk < 1
        and type(factor) is int
        and factor >= 1,
        "invalid gate",
    )
    u, v = z.numerator, z.denominator
    a, b = q.numerator, q.denominator
    left = risk.numerator * pow(u, n - successes) * pow(v, successes) * pow(b, n)
    right = risk.denominator * factor * pow(a * v + (b - a) * u, n)
    return left >= right


@lru_cache(None)
def boundary(n, bet, factor=FAMILIES, q=GOAL):
    """Least sufficient count for a lower claim, greatest for upper. None means unattainable."""
    increasing = bet[0] < 1
    low, high = -1, n + 1
    while high - low > 1:
        k = (low + high) // 2
        if passes(n, k, bet, factor, q) == increasing:
            high = k
        else:
            low = k
    k = high if increasing else low
    return k if 0 <= k <= n else None


class Budget:
    def __init__(self, name, n, factor):
        self.name, self.n, self.factor = name, n, factor
        self.count = 0
        self.spent = F(0)
        self.needed = {}

    def gate(self, tag, k, bet, q=GOAL):
        self.count += 1
        self.spent += bet[1] / self.factor
        cut = boundary(self.n, bet, self.factor, q)
        require(cut == self.needed.setdefault(tag, cut), "inconsistent gate")
        ok = passes(self.n, k, bet, self.factor, q)
        require(
            ok == (cut is not None and (k >= cut if bet[0] < 1 else k <= cut)),
            "threshold inversion",
        )
        return ok

    def seal(self, details):
        require(
            self.count == SIZE[self.name] and self.spent == F(1, 20 * self.factor),
            "family allocation",
        )
        return {
            "n": self.n,
            "tests": self.count,
            "budget": str(self.spent),
            "count_cutoffs": self.needed,
            **details,
        }


def simple(name, r, factor):
    b = Budget(name, r["n"], factor)
    if name == "fixed":
        require(r["n"] in fixed.CHECKS, "fixed closure")
        x, y, z = r["L1_L2_U"]
        a = b.gate("minimum_joint", x, fixed.LOW)
        c = b.gate("minimum_joint", y, fixed.LOW)
        d = b.gate("maximum_possible", z, fixed.HIGH)
        return b.seal(
            {
                "gates": [a, c, d],
                "average_vs_reference": a and d,
                "coupled_vs_same_score": c and d,
                "both": a and c and d,
            }
        )
    cfg, key = (
        (prior, "possibly_early_reference")
        if name == "prior"
        else (cold, "possible_early")
    )
    require(r["n"] == cfg.N, "partial calendar")
    a = b.gate("minimum_joint", r["joint_timely"], cfg.LOW)
    u = b.gate("maximum_possible", r[key], cfg.HIGH)
    return b.seal({"gates": [a, u], "qualifies": a and u})


def service(r, factor):
    n = r["n"]
    require(
        stored.FIRST <= n <= stored.LAST and n % stored.STEP == 0, "unregistered prefix"
    )
    b = Budget("stored", n, factor)
    candidates, references = [], []
    for t, (s, l, h) in zip(
        stored.DEADLINES, r["joint_and_possible_counts"], strict=True
    ):
        require(t == s, "stored grid")
        if b.gate("minimum_joint", l, stored.LOW):
            candidates.append(t)
        if b.gate("maximum_possible", h, stored.HIGH):
            references.append(t)
    majority = b.gate("minimum_wins", r["wins"], stored.GAIN, HALF)
    x, y = min(candidates, default=None), max(references, default=None)
    return b.seal(
        {
            "candidate_at_most_s": x,
            "reference_above_s": y,
            "majority": majority,
            "qualifies": bool(x and y and 4 * y >= 5 * x and majority),
        }
    )


def grouped_report(warm, factor):
    b = Budget("queues", grouped.N, factor)
    details = {}
    for mode in grouped.MODES:
        outcomes = {}
        for name in queues.ARMS:
            arm = warm[mode]["arms"][name]
            require(arm["n"] == b.n, "incomplete grid")
            left, right = None, None
            for t, (s, l, h) in zip(
                grouped.GRID, arm["grid_ms_certain_possible"], strict=True
            ):
                require(s == t and l <= h, "grouped grid")
                if b.gate("minimum_certain", l, grouped.LOWER) and right is None:
                    right = t
                if b.gate("maximum_possible", h, grouped.UPPER):
                    left = t
            require(None in (left, right) or left < right, "inverted limits")
            interval = [left, right]
            if factor == 1:
                require(
                    interval == arm["conditional_ms_open_left"],
                    "registered interval mismatch",
                )
            outcomes[name] = interval
        eligible = []
        for earlier, later in combinations(queues.ARMS, 2):
            a = outcomes[earlier][1]
            l, h = outcomes[later]
            if None not in (a, l, h) and l >= a:
                eligible.append(later + " minus " + earlier)
        if factor == 1:
            require(
                set(eligible)
                == {k for k, r in warm[mode]["comparisons"].items() if r["qualifies"]},
                "registered comparison mismatch",
            )
        details[mode] = {"open_left_ms": outcomes, "qualified": eligible}
    return b.seal(details)


def calculate(p, f, s, c, warm, factor):
    result = {
        "prior": simple("prior", p, factor),
        "fixed": simple("fixed", f, factor),
        "stored": service(s, factor),
        "queues": grouped_report(warm, factor),
        "fresh": simple("fresh", c, factor),
    }
    require(
        sum(r["tests"] for r in result.values()) == 734
        and sum(F(r["budget"]) for r in result.values()) == F(FAMILIES, 20 * factor),
        "total allocation",
    )
    return result


def audit(p, f, s, c, warm):
    """First demand agreement with each original algorithm, then apply the single budget."""
    check = calculate(p, f, s, c, warm, 1)
    for name, reg, keys in (
        ("prior", p, ["qualifies"]),
        ("fresh", c, ["qualifies"]),
        (
            "fixed",
            f,
            ["gates", "both", "coupled_vs_same_score", "average_vs_reference"],
        ),
        (
            "stored",
            s,
            ["majority", "qualifies", "candidate_at_most_s", "reference_above_s"],
        ),
    ):
        require(all(reg[k] == check[name][k] for k in keys), "registered gate mismatch")
    return calculate(p, f, s, c, warm, FAMILIES)


def signed_report(r, factor):
    """Independent grid inversion and paired tests, keeping both estimands."""
    require(factor in (1, 6, 7) and r["n"] == signed.N, "signed calendar")
    b = Budget("signed", r["n"], factor)
    limits = {}
    require(set(r["arms"]) == set(signed.ARMS), "signed arms")
    for name, row in r["arms"].items():
        left = right = None
        prev = 0, 0
        for t, (s, lo, hi) in zip(signed.GRID, row["grid"], strict=True):
            require(
                t == s and prev[0] <= lo <= hi and prev[1] <= hi,
                "signed deadline grid",
            )
            prev = lo, hi
            passed = b.gate("minimum_certain", lo, signed.LOW)
            if passed and right is None:
                right = t
            if b.gate("maximum_possible", hi, signed.HIGH):
                left = t
        require(None in (left, right) or left < right, "signed quantile contradiction")
        expected = (
            signed.limits(row["grid"], 7)
            if factor == 7
            else row["limits_s" if factor == 1 else "six_limits_s"]
        )
        require([left, right] == expected, "signed confidence inversion")
        limits[name] = [left, right]
    contrasts = {}
    for earlier, later in signed.PAIRS:
        key = later + " minus " + earlier
        data = r["contrasts"][key]
        major = b.gate("minimum_wins", data["wins"], signed.WIN, HALF)
        z, a = signed.WIN
        reference = (
            prior.reaches(signed.N, data["wins"], (z, a / factor), HALF)
            if factor == 7
            else data["paired_majority" if factor == 1 else "paired_majority_six"]
        )
        require(major == reference, "signed majority test")
        az, lo, hi = limits[earlier][1], *limits[later]
        lead = None not in (az, lo, hi) and az <= lo
        d = (
            signed.qualification(limits[earlier], limits[later])
            if factor == 7
            else data
            if factor == 1
            else data["six"]
        )
        require(
            lead == d["qualifies"]
            and d["strict_lead_s"] == (lo - az if lead else None),
            "signed lead disagreement",
        )
        contrasts[key] = {
            "qualifies": lead,
            "strict_lead_s": d["strict_lead_s"],
            "majority": major,
            "wins": data["wins"],
        }
    require(set(contrasts) == set(r["contrasts"]), "signed comparisons")
    return b.seal({"open_left_s": limits, "comparisons": contrasts})


def six(p, f, s, c, warm, report):
    """Separate joint sensitivity analysis. Keep the five-family result intact."""
    result = calculate(p, f, s, c, warm, 6)
    result["signed"] = signed_report(report, 6)
    require(
        set(result) == set(SIZE)
        and sum(r["tests"] for r in result.values()) == 930
        and sum(F(r["budget"]) for r in result.values()) == F(1, 20),
        "six-family allocation",
    )
    return result


def seven(p, f, s, c, warm, report, rows, expected):
    """Use the raw serial calendar. Never take its conclusions on trust."""
    from scripts import ingest, serial_stats

    serial = serial_stats.report(rows, ingest.targets())
    require(wire(serial) == wire(expected), "serial conclusions or counts differ")
    result = calculate(p, f, s, c, warm, 7)
    result["signed"] = signed_report(report, 7)
    result["serial"] = serial["seven"]
    require(
        set(result) == set(SIZE) | {"serial"}
        and result["serial"]["n"] == 1152
        and result["serial"]["tests"] == 418
        and sum(r["tests"] for r in result.values()) == 1348
        and sum(F(r["budget"]) for r in result.values()) == F(1, 20),
        "seven-family allocation",
    )
    return result
