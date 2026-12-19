"""Exercise the same serialized artifacts in three independent implementations."""

import base64
import copy
import io
import json
import random
import re
import shutil
import subprocess
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import check
from qpv.core import digest, packed_frames, parse, table, verify, wire
from qpv.design import GATES, plan
from qpv.lab import TAG, timed_frames
from scripts.inspector import OUT, ROOT, fixtures, render

NODE = shutil.which("node")
MODES = ("floor", "range", "constant", "constant_ns")
K = 10**10


def packet(p, events, raw=None):
    trace = io.BytesIO()
    c = verify(p, events, trace)
    with tempfile.TemporaryDirectory() as d:
        a, b, f, r = (Path(d) / x for x in "abfr")
        a.write_bytes(wire(p))
        b.write_bytes(trace.getvalue())
        f.write_bytes(wire(c))
        if raw is not None:
            r.write_bytes(raw)
        pin = digest(wire(p))
        original = check.check(a, b, f, r if raw is not None else None, pin)
        if original != c:
            raise AssertionError("Python check failed")
        return {
            "file": {
                "planText": a.read_text(),
                "traceText": b.read_text(),
                "certificateText": f.read_text(),
                "pin": pin,
            },
            "raw": base64.b64encode(raw).decode() if raw is not None else None,
            "want": c["reason"],
        }


def corpus():
    samples = fixtures()
    cases = [
        {"file": source, "want": json.loads(source["certificateText"])["reason"]}
        for source in samples.values()
    ]
    # Include 30-digit signed epochs and largest attempt allocation.
    for i, mode in enumerate(MODES):
        for schedule in ("adaptive", "anytime", "endpoint"):
            for arm in ("bounded", "basic"):
                t0 = ((-1) ** i) * (10**29 + i)
                g = dict(GATES, t0_ps=t0, window_ps=[t0 - 10**9, t0 + 10**15])
                p = plan(
                    arm=arm,
                    schedule=schedule,
                    extension=mode,
                    slots=64,
                    attempt=64,
                    expected_slots=4011,
                    block=2000,
                    geometry=g,
                    prior=[0] * 32,
                    evidence="binned-replay",
                )
                # An intermediate high score does not permit an endpoint stop.
                j = max(range(32), key=table(p["candidates"][0], mode)[0].__getitem__)
                events = [
                    ([size * int(k == j) for k in range(32)], None)
                    for size in (2000, 2000, 11)
                ]
                cases.append(packet(p, events))
    p = plan(block=2000, expected_slots=4000, arm="basic", schedule="anytime")
    j = max(range(32), key=table(p["candidates"][0], "range")[0].__getitem__)
    item = packet(p, [([1999 * int(k == j) for k in range(32)], None)])
    assert item["want"] == "premature-eof"
    cases.append(item)
    # All packed symbols. An unused suffix must remain unread.
    raw = bytes(range(64)) * 2 + b"\xff"
    for ev in ("packed-replay", "laboratory"):
        p = plan(block=17, expected_slots=128, evidence=ev)
        packed = packet(p, packed_frames(io.BytesIO(raw), p), raw)
        cases.append(packed)
    p = plan(block=7, expected_slots=81, evidence="timed-lab", extension="constant_ns")
    s, t, r, u, lo, hi = GATES["gates_ps"]
    rows = [
        TAG.pack(
            k,
            *(k >> i & 1 for i in range(6)),
            s,
            t,
            lo,
            hi,
            (-1, r, r + 1)[k % 3],
            (u, u + 1, -1)[k % 3],
        )
        for k in range(64)
    ]
    tags = b"".join(rows)
    timed = packet(p, timed_frames(io.BytesIO(tags), p), tags)
    cases.append(timed)

    def bad(failure, ref=cases[0]):
        changed = copy.deepcopy(ref)
        changed["failure"] = failure
        cases.append(changed)
        return changed["file"]

    bad("digest")["pin"] = "0" * 64
    bad("pin")["pin"] = None
    bad("after|follows")["traceText"] += samples["transfer"]["traceText"]
    bad("LF")["traceText"] = samples["transfer"]["traceText"].rstrip()
    bad("duplicate")["planText"] = samples["transfer"]["planText"].replace(
        '{"arm":', '{"arm":"basic","arm":'
    )
    for key, value in [
        ("slots", True),
        ("slots", 3),
        ("slots", 1.0),
        ("attempt", 2),
        ("assumptions", []),
        ("geometry", {**GATES, "target_mm": [1, 2, 3]}),
        ("geometry", {**GATES, "period_ps": 10}),
        ("geometry", {**GATES, "aprime_min_mm": 1}),
        ("geometry", {**GATES, "window_ps": [0, 10000000]}),
    ]:
        file = bad("encoding|attempt|assumptions|region|window|isolated|Overlapping")
        q = json.loads(file["planText"])
        q[key] = value
        file["planText"] = wire(q).decode()
        file["pin"] = digest(wire(q))
    for key in [
        "debit_upper_ticks",
        "log_lower_ticks",
        "frames",
        "max_slope_ticks",
        "threshold_upper_ticks",
        "max_total_standard_robustness",
        "risk_denominator",
        "consumed",
        "unit",
        "nominal_n",
    ]:
        file = bad("mismatch in " + key)
        c = json.loads(file["certificateText"])
        c[key] += 1
        file["certificateText"] = wire(c).decode()
    for key, value, why in [
        ("choice", 999, "factor"),
        ("first", 1, "gap"),
        ("packed_sha256", "0" * 64, "raw digest"),
        ("counts", [-1] * 32, "counts"),
    ]:
        file = bad(why)
        first, rest = file["traceText"].split("\n", 1)
        row = json.loads(first)
        row[key] = value
        file["traceText"] = wire(row).decode() + rest
    bad("required", timed)
    cases[-1]["raw"] = None
    bad("bind raw")
    cases[-1]["raw"] = timed["raw"]
    bad("short raw", timed)
    cases[-1]["raw"] = base64.b64encode(tags[:-1]).decode()
    for offset, val, why in [
        (0, 1, "Slot gap"),
        (4, 1, "Slot gap"),
        (9, 2, "bits"),
        (14, s - 1, "trusted gate"),
        (26, hi + 1, "trusted gate"),
        (30, -2, "trusted gate"),
        (12, 1, "histogram"),
    ]:
        data = bytearray(tags)
        if offset < 14:
            data[offset] = val
        else:
            data[offset : offset + 4] = val.to_bytes(4, "little", signed=True)
        # Valid raw digest and chain, deliberately invalid event itself.
        file = bad(why, timed)
        cases[-1]["raw"] = base64.b64encode(data).decode()
        if offset == 12:
            data[30:34] = r.to_bytes(4, "little", signed=True)
            cases[-1]["raw"] = base64.b64encode(data).decode()
        rebind(file, data[: 7 * 38])
    file = bad("packed slot", packed)
    forged = b"\x40" + raw[1:]
    cases[-1]["raw"] = base64.b64encode(forged).decode()
    rebind(file, forged[:17])
    bad("raw digest", packed)
    cases[-1]["raw"] = base64.b64encode(forged).decode()
    return cases


def rebind(file, first):
    row, rest = file["traceText"].split("\n", 1)
    data = json.loads(row)
    data["packed_sha256"] = digest(first)
    file["traceText"] = wire(data).decode() + rest
    c = json.loads(file["certificateText"])
    c["chain_sha256"] = digest(
        b"bell-xor/2\0" + file["planText"].encode() + file["traceText"].encode()
    )
    file["certificateText"] = wire(c).decode()


class Offline(unittest.TestCase):
    def test_build(self):
        self.assertEqual(OUT.read_bytes(), render())
        html = OUT.read_text()
        from hashlib import sha256

        for tag in ("script", "style"):
            (body,) = re.findall(r"<" + tag + ">(.*?)</" + tag + ">", html, re.DOTALL)
            sig = base64.b64encode(sha256(body.encode()).digest()).decode()
            self.assertIn(tag + "-src 'sha256-" + sig + "'", html)
        self.assertIn("connect-src 'none'", html)
        self.assertNotRegex(html, r"\b(?:fetch|WebSocket|XMLHttpRequest|sendBeacon)\(")
        ids = re.findall(r'\sid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse(set(re.findall(r'\bel\("([A-Za-z]+)"\)', html)) - set(ids))

    @unittest.skipUnless(NODE, "Node required for independent JavaScript checks")
    def test_roundtrip(self):
        rng = random.Random(521)
        tiny = [K // 2, K // 2 + 1, K - 1, K, K + 1, 3 * K // 2 - 1, 3 * K // 2]
        ds = [[x] * 16 for x in (K // 2, K, 3 * K // 2)]
        ds += [rng.choices(tiny, k=16) for _ in range(13)]
        ds += [[rng.randint(K // 2, 3 * K // 2) for _ in range(16)] for _ in range(16)]
        tables = []
        for diag in ds:
            for mode in MODES:
                a, b = check.factors(diag, mode)
                self.assertEqual((a, b), table(diag, mode))
                tables.append([diag, mode, list(map(str, a)), str(b)])
        logs = [
            [str(a), str(b), *map(str, check.ln_bounds(Fraction(a, b)))]
            for a in tiny
            for b in tiny
        ]
        cases = corpus()
        request = json.dumps({"cases": cases, "tables": tables, "logs": logs})
        out = subprocess.check_output(
            [NODE, "scripts/check_inspector.cjs"], cwd=ROOT, input=request, text=True
        )
        self.assertEqual(json.loads(out), [128, len(cases), 49])

    @unittest.skipUnless(NODE, "Node required for inspector controls")
    def test_controls(self):
        p = plan(arm="basic", schedule="endpoint", block=2000, expected_slots=4000)
        j = max(range(32), key=table(p["candidates"][0], "range")[0].__getitem__)
        packets = [
            packet(p, [([n * int(k == j) for k in range(32)], None)])["file"]
            for n in [2000, 1999]
        ]
        subprocess.run(
            [NODE, "scripts/check_controls.cjs", "--endpoints"],
            cwd=ROOT,
            check=True,
            text=True,
            input=json.dumps(packets),
        )

    @unittest.skipUnless(NODE, "Node required for inspector CLI")
    def test_cli(self):
        examples = fixtures()
        with tempfile.TemporaryDirectory() as d:
            for key in ("transfer", "timeout"):
                src = examples[key]
                cmd = [NODE, str(ROOT / "inspector/verify.cjs")]
                for k in ("planText", "traceText", "certificateText"):
                    path = Path(d) / k
                    path.write_bytes(src[k].encode())
                    cmd.append(str(path))
                cmd += ["--pin", src["pin"], "--json"]
                obj = json.loads(subprocess.check_output(cmd))
                self.assertEqual(
                    obj["certificate"], parse(src["certificateText"].encode())
                )
                self.assertEqual(obj["physical"], "unverified")
                stop = subprocess.run(
                    cmd + ["--require-crossing"], capture_output=True, check=False
                )
                self.assertEqual(stop.returncode, int(key == "timeout"))


if __name__ == "__main__":
    unittest.main()
