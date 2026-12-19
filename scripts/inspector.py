"""Build an offline inspector with checked, reproducible examples and no runtime downloads."""

import argparse
import base64
import hashlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
from qpv.core import digest, parse, verify, wire

OUT = ROOT / "output/inspector.html"
SRC = ROOT / "inspector"
PINS = {
    "transfer": "28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01",
    "model": "546fbca9e7fa3ba88aa972883158710ff1ad900ea6eaba1e129b0312e7cc8e66",
}


def fixtures():
    # The first chronological pulse supplies the prior only. Keep the ordered
    # following stream intact. The stream reads stop when the threshold is met.
    data = (ROOT / "data/curby-bins.json").read_bytes()
    if (
        digest(data)
        != "f816977e52334223365a899c73417e7e4324d98c150d59120bd69ae0592c8eee"
    ):
        raise ValueError("transfer input digest")
    archive = json.loads(data)
    if [p["round"] for p in archive] != list(range(28293, 28298)):
        raise ValueError("round order")
    transfers = (r for p in archive[1:] for r in p["seconds"])
    demo = (
        parse(r)
        for r in (ROOT / "data/demo.jsonl").read_bytes().splitlines(keepends=True)
    )
    drop = ([62500] * 4 + [0] * 28 for _ in range(240))
    result = {}
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "build", ignore_cleanup_errors=True
    ) as folder:
        a, t, c = [Path(folder) / name for name in ("plan", "trace", "cert")]
        for name, source, counts, end, status in (
            ("transfer", "curby", transfers, 5750000, "CROSSING"),
            ("model", "demo", demo, 30500000, "CROSSING"),
            ("timeout", "demo", drop, 60000000, "TIMEOUT"),
        ):
            plan = (ROOT / "data" / (source + ".plan")).read_bytes()
            if digest(plan) != PINS.get(name, PINS["model"]):
                raise ValueError("plan drift")
            stream = io.BytesIO()
            cert = verify(parse(plan), ((row, None) for row in counts), stream)
            a.write_bytes(plan)
            c.write_bytes(wire(cert))
            t.write_bytes(stream.getvalue())
            checked = check.check(a, t, c, pin=digest(plan))
            if (checked["consumed"], checked["status"]) != (end, status):
                raise ValueError("different example outcome")
            result[name] = {
                "planText": plan.decode("ascii"),
                "traceText": t.read_text(),
                "certificateText": c.read_text(),
                "pin": digest(plan),
            }
    return result


def render():
    frame = (SRC / "page.html").read_text()
    payload = json.dumps(fixtures(), separators=(",", ":"), allow_nan=False)
    if "<" in payload:
        raise ValueError("input escaped script")
    engine = (SRC / "engine.js").read_text()
    ui = (SRC / "figures.js").read_text() + "\n" + (SRC / "ui.js").read_text()
    code = engine + "\nconst EXAMPLES=" + payload + ";\n" + ui
    if "</script" in code.lower():
        raise ValueError("script injection")
    style = (SRC / "style.css").read_text()

    def signature(text):
        return (
            "sha256-"
            + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
        )

    bindings = {
        "ENGINE": code,
        "STYLE": style,
        "CSS_PIN": signature(style),
        "JS_PIN": signature(code),
    }
    for key, val in bindings.items():
        marker = "@@" + key + "@@"
        if frame.count(marker) != 1:
            raise ValueError(marker)
        frame = frame.replace(marker, val)
    return frame.encode()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    body = render()
    if args.check:
        if OUT.read_bytes() != body:
            raise SystemExit(
                "Regenerate output/inspector.html with python3 -I scripts/inspector.py"
            )
    else:
        OUT.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.NamedTemporaryFile(dir=OUT.parent, delete=False) as tmp:
            tmp.write(body)
        os.replace(tmp.name, OUT)
        OUT.chmod(0o644)
    print("Checked three pinned examples. Inspector SHA-256", digest(body))
