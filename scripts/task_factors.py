"""Certified integer log ticks and the declared task-level comparisons.

An archive task has a single pair of settings and 100 recorded output pairs.
This extension is a two-party research diagnostic. It cannot issue a position
certificate. The control called invalid_product is deliberately ineligible.
"""

import hashlib
from fractions import Fraction as Q
from functools import lru_cache

SCALE = 10**15
BIT = 693_147_180_559_946
HISTORY = 600
TEST = 1200
SHOTS = 100
STAKES = tuple(range(11))
RISK = 64 * BIT
NAMES = ("frequency", "threshold")
RULES = ("fixed", "endpoint", "locked", "online")
CONTROLS = ("geometric", "invalid_product")
METHODS = tuple(f + "_" + s for f in NAMES for s in RULES) + CONTROLS


def need(ok, message):
    if not ok:
        raise ValueError(message)


def log_reduced(r, n=20):
    """Two-sided atanh bound on [1,2]."""
    need(1 <= r <= 2, "logarithm range")
    u = (r - 1) / (r + 1)
    x = u
    a = 0
    for k in range(n):
        a += x / (2 * k + 1)
        x *= u * u
    return 2 * a, 2 * a + 2 * x / ((2 * n + 1) * (1 - u * u))


def log_limits(r, n=20):
    """Fraction inputs. Scale by powers of two without floating point."""
    need(isinstance(r, Q) and r > 0, "positive rational")
    shift = r.numerator.bit_length() - r.denominator.bit_length()
    y = r / (Q(2) ** shift)
    if y < 1:
        shift -= 1
        y *= 2
    a, b = log_reduced(y, n)
    if shift == 0:
        return a, b
    l, h = log_reduced(Q(2), n)
    return a + min(shift * l, shift * h), b + max(shift * l, shift * h)


@lru_cache(None)
def tick(r):
    a, b = log_limits(r)
    lo = a * SCALE // 1
    need(lo == b * SCALE // 1, "ambiguous rounding")
    return lo


def joint_factor(family, j, left, right):
    """One common rule and stake for both ports, averaged before taking logs."""
    need(family in NAMES and type(j) is int and j in STAKES, "score or stake")
    need(
        all(type(k) is int and 0 <= k <= SHOTS for k in (left, right)),
        "invalid win count",
    )
    rate = (
        Q(left + right, 2 * SHOTS)
        if family == "frequency"
        else Q(int(4 * left > 3 * SHOTS) + int(4 * right > 3 * SHOTS), 2)
    )
    return 1 + Q(j, 32) * (4 * rate - 3)


@lru_cache(None)
def columns(family):
    # The archive has only one outcome pair per shot. Restrict to
    # the diagonal of the two-reply calculation for this diagnostic.
    return tuple(
        tuple(tick(joint_factor(family, j, k, k)) for k in range(SHOTS + 1))
        for j in STAKES
    )


def mark(row):
    """Commit to one setting byte and the 100 outputs, then count wins."""
    need(
        type(row) is bytes and len(row) == SHOTS + 1 and max(row) <= 3,
        "task alphabet or width",
    )
    odd = row.count(1, 1) + row.count(2, 1)
    return odd if row[0] == 3 else SHOTS - odd


class Stream:
    """Choose before requesting a setting or response. Full rows only."""

    def __init__(self, method, budget, history):
        need(method in METHODS and type(budget) is int and budget in (0, 480), "plan")
        need(len(history) == HISTORY, "need 600 historical tasks")
        self.method = method
        self.budget = budget
        self.control = method in CONTROLS
        family, rule = ("frequency", method) if self.control else method.split("_")
        self.rule = rule
        self.tables = columns(family)
        self.slopes = [
            (3 if family == "threshold" else 2) * j * (SCALE // 32) for j in STAKES
        ]
        rates = [mark(row) for row in history]
        self.pred = [sum(col[k] for k in rates) for col in self.tables]
        self.maximum = self.log = self.t = 0
        self.first = self.last = None
        self.changed = 0
        self.schedule = hashlib.sha256()
        self.source = hashlib.sha256()
        self.hit = False

    def next_index(self):
        if self.control:
            return 4
        if self.rule in ("fixed", "endpoint"):
            return 8
        if self.rule == "locked" and self.first is not None:
            return self.first
        n = HISTORY + self.t
        # Python's max returns the first maximum in this increasing order.
        return max(
            STAKES,
            key=lambda j: (
                TEST * self.pred[j]
                - n * self.budget * max(self.maximum, self.slopes[j])
            ),
        )

    def take(self, j, row):
        need(not self.hit and self.t < TEST, "task after terminal decision")
        need(type(j) is int and j == self.next_index(), "unregistered choice")
        k = mark(row)
        if self.first is None:
            self.first = j
        elif self.last != j:
            self.changed += 1
        self.last = j
        self.schedule.update(bytes((j,)))
        self.source.update(row)
        self.t += 1
        self.maximum = max(self.maximum, self.slopes[j])
        if self.control:
            total = k * self.tables[4][SHOTS] + (SHOTS - k) * self.tables[4][0]
            self.log += total // SHOTS if self.rule == "geometric" else total
        else:
            self.log += self.tables[j][k]
        for a, col in enumerate(self.tables):
            self.pred[a] += col[k]
        self.hit = (
            self.rule != "endpoint" or self.t == TEST
        ) and self.log >= RISK + self.budget * self.maximum

    def run(self, test):
        it = iter(test)
        while self.t < TEST and not self.hit:
            j = self.next_index()
            row = next(it, None)
            need(row is not None, "missing task")
            self.take(j, row)
        label = "CROSSING" if self.hit else "TIMEOUT"
        if self.rule == "invalid_product":
            label = "INVALID_HIT" if self.hit else "INVALID_NO_HIT"
        return {
            "status": label,
            "tasks": self.t,
            "first_j": self.first,
            "last_j": self.last,
            "switches": self.changed,
            "log_ticks": self.log,
            "max_slope_ticks": self.maximum,
            "debit_ticks": self.maximum * self.budget,
            "choices_sha256": self.schedule.hexdigest(),
            "consumed_sha256": self.source.hexdigest(),
        }


def shot_columns(test, budget):
    need(len(test) == TEST and budget in (0, 480), "column analysis")
    fixed = columns("frequency")[4]
    gate = RISK + budget * SCALE // 4
    hits = []
    for i in range(1, SHOTS + 1):
        total = 0
        first = None
        for t, row in enumerate(test, 1):
            good = (row[i] in (1, 2)) == (row[0] == 3)
            total += fixed[SHOTS if good else 0]
            if total >= gate:
                first = t
                break
        hits.append(first)
    return hits
