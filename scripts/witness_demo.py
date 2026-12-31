"""Manufactured supervised job with a disposable signing key held in memory.

This control is not a registry. It trusts its own synthetic controller.
The checker runs separately. No signing key is read, persisted or exported.
"""

import hashlib
import json
import secrets
import subprocess
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import job_demo


def encode(item):
    return (
        json.dumps(item, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Control:
    """In-memory witness for a known sequence, never use on real input."""

    order = (
        ("register", 0),
        ("reserve", 1),
        ("close", 1),
        ("reserve", 2),
        ("close", 2),
        ("reserve", 3),
        ("close", 3),
        ("checkpoint", 3),
    )

    def __init__(self):
        self.lines = []
        self._signer = Ed25519PrivateKey.generate()
        self.key = self._signer.public_key().public_bytes_raw()
        self.pin = None
        self.head = None

    def observe(self, kind, attempt, record, challenge=None):
        if (kind, attempt) != self.order[len(self.lines)]:
            raise ValueError("unexpected synthetic command order")
        if kind == "register":
            self.pin = record
        if kind == "close":
            self.head = record
        if kind == "checkpoint" and (self.head != record or challenge is None):
            raise ValueError("expected a fresh request and the current closure")
        item = {
            "version": "bell-job-witness/1",
            "event": kind,
            "attempt": attempt,
            "registration_sha256": self.pin,
            "previous_signed_sha256": digest(self.lines[-1]) if self.lines else None,
            "witness_key_sha256": digest(self.key),
            "record_sha256": record,
            "challenge": challenge,
        }
        signature = self._signer.sign(b"bell-job-witness/1\x00" + encode(item))
        self.lines.append(encode({"event": item, "signature": signature.hex()}))


def exercise(variant="original", *, parent=None):
    ctrl = Control()
    count = 1 if variant in job_demo.SINGLE else 3
    if count == 1:
        ctrl.order = (*ctrl.order[:3], ("checkpoint", 1))
    base = job_demo.demonstrate(ctrl.observe, variant, parent=parent)
    challenge = secrets.token_hex(32)
    ctrl.observe("checkpoint", count, ctrl.head, challenge)
    journal = base / "witness.jsonl"
    with journal.open("xb") as f:
        f.writelines(ctrl.lines)
    command = [
        sys.executable,
        "-I",
        str(ROOT / "check_witness.py"),
        str(base / "registration.json"),
        str(base / "events"),
        str(journal),
        "--raw",
        str(base / "originals"),
        "--pin",
        ctrl.pin,
        "--key",
        ctrl.key.hex(),
        "--challenge",
        challenge,
        "--require-crossing",
    ]
    result = json.loads(subprocess.check_output(command))
    if (
        result["checked_signatures"] != 2 * count + 2
        or result["decision"] != "CROSSING"
        or result["conditional_claim"] != result["registered_claim"]
        or result["physical_premises"] != "unverified"
        or result["history"]["spent"] != count
    ):
        raise ValueError("unexpected witness result")
    with (base / "witness-result.json").open("xb") as f:
        f.write(encode(result))
    print(
        f"Verified {2 * count + 2} signatures across the full history. Physical facts remain unverified."
    )
    print("Synthetic public key", ctrl.key.hex())
    print("Synthetic challenge", challenge)
    return base, command, result


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument(
        "--variant",
        choices=("original", "advance", "ordered", *job_demo.SINGLE, "all"),
        default="original",
    )
    args = ap.parse_args()
    for variant in (
        ("original", "advance", "ordered", *job_demo.SINGLE)
        if args.variant == "all"
        else (args.variant,)
    ):
        print("Testing", variant, flush=True)
        exercise(variant)
