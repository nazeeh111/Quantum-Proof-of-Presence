"""Independent reader for data-derived plans. Uses only checker primitives."""

import hashlib
import math
import re
from collections import deque
from fractions import Fraction as F
from itertools import product

import check
import port_check
from advance_check import DECODE, gated
from check import UNIT, canonical, ensure

GRID = 10**18
PPM = 10**6
MAXLEN = 60000000
STEP = 12500
PERM = [j % 8 + 8 * (j >> 4) + 16 * ((j >> 3) & 1) for j in range(32)]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def ascertain(candidate, reference, message):
    ensure(canonical(candidate) == canonical(reference), message)


def follow(source, commit, start, n, ages, geometry, timed):
    """Recount directly with a short queue. Each section starts from empty."""
    tails = deque(maxlen=8)
    hist = [[0] * 32 for _ in ages]
    pos = start
    while pos < start + n:
        take = min(8191, start + n - pos)
        size = take * (38 if timed else 1)
        buf = bytearray()
        while len(buf) < size:
            chunk = source.read(size - len(buf))
            ensure(chunk and len(chunk) <= size - len(buf), "short pilot")
            buf.extend(chunk)
        raw = bytes(buf)
        commit.update(raw)
        symbols = (
            gated(raw, pos, geometry["gates_ps"]) if timed else raw.translate(DECODE)
        )
        for j in symbols:
            ensure(j < 32, "invalid pilot byte")
            for r, lag in enumerate(ages):
                if lag == 0:
                    hist[r][j] += 1
                elif len(tails) >= lag and tails[-lag] in (1, 2):
                    hist[r][j if tails[-lag] == 1 else PERM[j]] += 1
            tails.append(j >> 3)
        pos += take
    return hist


def signed(index):
    return [1 - 2 * ((index >> i) & 1) for i in range(5)]


def coefficients(directed):
    """Independent contrasts in the raw bit order."""
    effect, design = [], []
    for j in range(32):
        x, y, a, b, c = signed(j)
        v = [2 * x, 2 * y, 2 * x * y, 2 * a * y, 2 * a * x * y]
        if directed:
            b, c = (b, c) if y > 0 else (c, b)
            v += [2 * x * b, 2 * x * y * b, 2 * x * c, 2 * x * y * c]
            effect.append(64 * a * b)
        else:
            v += [x * (b + c), x * y * (b + c)]
            effect.append(32 * a * (b + c))
        v += [2 * x * b * c, 2 * x * y * b * c]
        design.append(v)
    return effect, list(zip(*design, strict=True))


def nearest(a, b):
    base, rem = divmod(a, b)
    if 2 * rem > b or (2 * rem == b and base & 1):
        base += 1
    return min(32, max(-32, base))


def gram(sequence):
    # Gram matrix of the zero-padded signal and its first eight shifts.
    # These necessary conditions catch inconsistent long-lag summaries even
    # when they do not affect which table wins.
    a = [[F(sequence[abs(i - j)]) for j in range(9)] for i in range(9)]
    for k in range(9):
        pivot = a[k][k]
        ensure(pivot >= 0, "impossible lag correlation")
        if not pivot:
            ensure(not any(a[k][k + 1 :]), "impossible lag correlation")
        else:
            for i in range(k + 1, 9):
                for j in range(k + 1, 9):
                    a[i][j] -= a[i][k] * a[k][j] / pivot


def consistency(data, train):
    """Necessary conditions only. A raw pilot is still checked separately."""
    for row in data:
        check.vector(row, 32, 0, train)
    root = data[0]
    count = sum(root[8:24])
    signed_pairs = [count]
    pairs = [count]
    for row in data[1:]:
        # Lag d drops just the last possible trigger from lag d-1.
        total = sum(row)
        ensure(count - total in (0, 1), "inconsistent lag trigger counts")
        count = total
        for j, k in enumerate(PERM):
            ensure(row[j] + row[k] <= root[j] + root[k], "inconsistent lag orbit")
        # In the reordered data, a click of the first port means that
        # trigger and response have the same physical sign.
        same, other = sum(row[8:16]), sum(row[16:24])
        pairs.append(same + other)
        signed_pairs.append(same - other)
    gram(pairs)
    gram(signed_pairs)


def recalculate(data, total):
    """Refit with a Gram matrix. Check the declared winner including ties."""
    consistency(data, total // 3)
    best = None
    for age, hist in enumerate(data):
        train = total // 3 - age
        size = total - total // 3 - age
        ensure(sum(hist) <= train and (age or sum(hist) == train), "training sizes")
        effect, basis = coefficients(age > 0)
        for orientation in [1, -1] if age else [1]:
            h = hist if orientation == 1 else [hist[i] for i in PERM]
            contrasts = [
                sum(h[i] * effect[i] for i in range(k, 32, 4)) for k in range(4)
            ]
            scores = {}
            for s in product((1, -1), repeat=4):
                if math.prod(s) == -1:
                    mask = sum((val < 0) << k for k, val in enumerate(s))
                    scores[mask] = sum(a * b for a, b in zip(s, contrasts, strict=True))
            mask = min(scores, key=lambda k: (-scores[k], k))
            start = [
                (1 - 2 * ((mask >> (j % 4)) & 1)) * v - 32 for j, v in enumerate(effect)
            ]

            def inner(u, v, h=h):
                return sum(
                    (count + 8) * a * b for count, a, b in zip(h, u, v, strict=True)
                )

            gram = [[inner(x, y) for y in basis] for x in basis]
            grad = [inner(x, start) for x in basis]
            correction = [0] * len(basis)
            for j in list(range(len(basis))) * 2:
                step = nearest(-grad[j], gram[j][j])
                correction[j] += step
                grad = [r + t * step for r, t in zip(grad, gram[j], strict=True)]
            r = [
                value + sum(a * b[i] for a, b in zip(correction, basis, strict=True))
                for i, value in enumerate(start)
            ]
            second = sum(n * a * a for n, a in zip(h, r, strict=True))
            profit = sum(n * a for n, a in zip(h, r, strict=True))
            penalty = math.isqrt(((age + 1) * 10 * train * second) // size)
            gain = profit - penalty
            admissible = 320000 // max(-min(r), max(r))
            stake = max(1, min(admissible, 2000, 480000 * gain // max(1, second)))
            # Compare the same quadratic objective, expressed in natural units.
            ratio = F(stake, 640000)
            merit = (ratio * gain - F(2, 3) * second * ratio**2) / (
                train * (45 + 13 * (age + 1) + F(480 * stake, 10000))
            )
            if best is None or merit > best:
                best = merit
                winner = age, orientation, mask, stake, r, h
    d, sign, face, scale, residual, chosen = winner
    w = [10**10 + (scale * z * 10**10) // 640000 for z in residual]
    return (
        d,
        chosen,
        {
            "streak": int(d > 0),
            "polarity": sign,
            "order": 1,
            "degree": 3,
            "mask": face,
            "stake": scale,
            "table": w,
        },
    )


def ceiling_cube(table):
    out = []
    for factor in table:
        target = (GRID**3 * 10**10 + factor - 1) // factor
        # Integer Newton iteration from above.
        n = 2 * GRID
        while (proposal := (2 * n + target // (n * n)) // 3) < n:
            n = proposal
        n += int(n**3 < target)
        ensure((n - 1) ** 3 < target <= n**3, "cube root")
        out.append(n - GRID)
    return out


def validation_bet(n, d, h, z):
    t = n // 3
    sum_sq = sum(count * e**2 for count, e in zip(h, z, strict=True))

    def valid(q):
        return (
            2 * max(map(abs, z)) * q <= PPM * GRID
            and sum_sq * (n - t - d) * q**2 <= 9 * (d + 1) * (t - d) * (PPM * GRID) ** 2
        )

    lo, hi = 0, PPM * GRID
    while hi > lo + 1:
        k = (lo + hi) // 2
        if valid(k):
            lo = k
        else:
            hi = k
    ensure(lo > 0 and valid(lo) and not valid(lo + 1), "validation bet")
    return lo


def check_forecast(p, d, dev, price, bet):
    m = p["pilot"]
    N = m["length"]
    size = N - N // 3 - d
    counts = check.vector(m["validation"], 32, 0, size)
    ensure(sum(counts) <= size and (d or sum(counts) == size), "validation size")
    ensure(
        type(m["drift_ppm"]) is int and 0 <= m["drift_ppm"] <= PPM,
        "transfer range",
    )
    lam = F(bet, PPM)
    ticks = sum(
        n * check.ln_bounds(1 - lam * F(z, GRID))[0]
        for n, z in zip(counts, dev, strict=True)
    )
    upper = (F(2303 * (d + 1), 500) - F(ticks, UNIT)) / (size * lam)
    width = F(max(dev) - min(dev), GRID)
    ensure(width > 0 and min(dev) <= 0 <= max(dev), "moment range")

    def clearance(k):
        n = k * STEP
        fee = F(64 * check.ln_bounds(F(2))[1] + 480 * price + n, 3 * UNIT)
        margin = -F(4363 * (d + 1), 1000) - fee - (n - d) * upper
        return math.floor(margin * PPM / ((n - d) * width))

    cap = MAXLEN // STEP
    tolerance = max(-1, min(PPM, clearance(cap)))
    slot = 0
    if m["drift_ppm"] <= tolerance:
        a, b = 0, cap
        while a + 1 < b:
            mid = (a + b) // 2
            if clearance(mid) >= m["drift_ppm"]:
                b = mid
            else:
                a = mid
        slot = b * STEP
    ascertain(
        p["forecast"],
        {
            "slots": slot,
            "max_drift_ppm": tolerance,
            "upper_excess": str(upper),
            "validation_ticks": ticks,
        },
        "invalid forecast",
    )


def verify(p, source=None):
    """Check compact statistics, optionally reconstruct them from the raw pilot."""
    tag = p["pilot"]
    ascertain(
        sorted(tag),
        sorted(
            [
                "timed",
                "length",
                "sha256",
                "training",
                "training_sha256",
                "freeze",
                "validation",
                "lambda_ticks",
                "drift_ppm",
            ]
        ),
        "pilot fields",
    )
    n = tag["length"]
    ensure(
        type(n) is int and 300 <= n <= MAXLEN and type(tag["timed"]) is bool,
        "pilot setup",
    )
    ensure(
        type(tag["training"]) is list and len(tag["training"]) == 9, "all lag options"
    )
    for k in ("training_sha256", "sha256", "freeze"):
        ensure(
            type(tag[k]) is str and re.fullmatch("[a-f0-9]{64}", tag[k]), "pilot digest"
        )
    d, chosen, policy = recalculate(tag["training"], n)
    ascertain(p["policy"], policy, "training selection")
    expected = {
        "schema": "ordered-pilot/1",
        "scope": "simulation or offline replay only",
        "transfer": "pathwise bound on future mean lagged inverse moment excess, plus range times drift_ppm/1000000",
        "assumptions": check.TRUST,
        "risk_bits": 64,
        "budget": 480,
        "calibration_error_ppm": 10000,
        "future_error_ppm": 12750,
        "geometry": p["geometry"],
        "model": {"lag": max(1, d), "packet": STEP, "horizon": MAXLEN},
        "policy": policy,
        "pilot": tag,
        "forecast": p["forecast"],
    }
    ascertain(p, expected, "pilot premises")
    check.enclosure(p["geometry"], MAXLEN)
    ensure(p["geometry"]["period_ps"] == 4000000, "rate")
    w = policy["table"]
    ticks, price = port_check.factors(w)
    ensure(
        price == policy["stake"] * (UNIT // 10000)
        and ticks == [check.ln_bounds(F(x, 10**10))[0] for x in w],
        "table scale",
    )
    z = ceiling_cube(w)
    bet = validation_bet(n, d, chosen, z)
    ascertain(tag["lambda_ticks"], bet, "bet chosen before validation")
    ascertain(
        tag["freeze"],
        digest(canonical([tag["training_sha256"], d, policy, bet])),
        "training commitment",
    )
    check_forecast(p, d, z, price, bet)
    if source is not None:
        commit = hashlib.sha256()
        rows = follow(source, commit, 0, n // 3, range(9), p["geometry"], tag["timed"])
        ascertain(tag["training"], rows, "training counts")
        ensure(commit.hexdigest() == tag["training_sha256"], "training digest")
        valid = follow(
            source, commit, n // 3, n - n // 3, [d], p["geometry"], tag["timed"]
        )[0]
        if policy["polarity"] < 0:
            valid = [valid[i] for i in PERM]
        ascertain(tag["validation"], valid, "validation counts")
        ensure(
            source.read(1) == b"" and commit.hexdigest() == tag["sha256"],
            "pilot digest or suffix",
        )
    return ticks, price
