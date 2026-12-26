#!/usr/bin/env python3
"""Verify an external witness journal and replay one complete registered Bell job.

Caller supplies a trusted raw Ed25519 public key, the prior registration digest,
and a fresh checkpoint challenge through channels outside the evidence directory.
No private key, network, producer import or locally chosen history head is used.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_job as jobs

require = jobs.require
canonical = jobs.canonical
sha = jobs.sha
DOMAIN = b"bell-job-witness/1\x00"


def octets(value, size, label):
    require(
        type(value) is str
        and len(value) == 2 * size
        and re.fullmatch("[0-9a-f]+", value) is not None,
        label,
    )
    return bytes.fromhex(value)


def event(key, pin, previous, kind, index, record, nonce=None):
    """Public payload for a register, reservation, closure or current-state reply."""
    fingerprint = sha(octets(key, 32, "witness public key"))
    octets(pin, 32, "registration pin")
    octets(record, 32, "record digest")
    require(type(index) is int and 0 <= index <= 64, "ordinal")
    require(kind in ("register", "reserve", "close", "checkpoint"), "event")
    if kind == "register":
        require(
            index == 0 and previous is None and record == pin, "initial registration"
        )
    else:
        require(index > 0, "missing ordinal")
        octets(previous, 32, "previous witness receipt")
    if kind == "checkpoint":
        octets(nonce, 32, "checkpoint challenge")
    else:
        require(nonce is None, "challenge reserved for checkpoint")
    return {
        "version": "bell-job-witness/1",
        "witness_key_sha256": fingerprint,
        "registration_sha256": pin,
        "previous_signed_sha256": previous,
        "event": kind,
        "attempt": index,
        "record_sha256": record,
        "challenge": nonce,
    }


def message(payload):
    """Exact bytes for the external signer, including the canonical trailing LF."""
    return DOMAIN + canonical(payload)


def checked_line(raw, expected, key):
    """Validate one detached signature against a locally reconstructed event."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    row = jobs.check.decode(raw)
    require(type(row) is dict and set(row) == {"event", "signature"}, "witness schema")
    require(canonical(row["event"]) == canonical(expected), "different witnessed event")
    signature = octets(row["signature"], 64, "witness signature encoding")
    pub = Ed25519PublicKey.from_public_bytes(octets(key, 32, "witness public key"))
    try:
        pub.verify(signature, message(expected))
    except InvalidSignature as exc:
        raise ValueError("invalid witness signature") from exc
    return sha(raw)


def verify(
    reg,
    directory,
    journal,
    *,
    pin,
    key,
    challenge,
    raw,
    arrays=False,
    require_crossing=False,
):
    """Authenticate the sequence first, then replay all admitted original prefixes."""
    octets(key, 32, "witness public key")
    octets(pin, 32, "registration pin")
    octets(challenge, 32, "checkpoint challenge")
    require(raw.is_dir() and not raw.is_symlink(), "original records directory")
    require(journal.is_file() and not journal.is_symlink(), "witness file")
    registered, expected = jobs.load(reg)
    require(pin == expected, "registration pin differs")
    if registered["template"]["version"] == "bell-xor/2":
        reader = jobs
    else:
        import check_stream_job as reader
    job, series = reader.registration(reg, pin)
    n = jobs.sequence(directory, len(series))
    require(n > 0, "no witnessed attempt")
    head, attempts, _ = reader.examine(job, series, pin, directory, n)
    with journal.open("rb") as stream:

        def consume(expected):
            return checked_line(stream.readline(65537), expected, key)

        prev = consume(event(key, pin, None, "register", 0, pin))
        prior = pin
        for j, item in enumerate(attempts, 1):
            start = sha(canonical(jobs.start_row(j, pin, prior, series[j - 1])))
            prev = consume(event(key, pin, prev, "reserve", j, start))
            prior = item["closed_sha256"]
            prev = consume(event(key, pin, prev, "close", j, prior))
        require(prior == head, "history end")
        end = consume(event(key, pin, prev, "checkpoint", n, head, challenge))
        require(stream.read(1) == b"", "events after checkpoint")
    outcome = reader.verify(reg, directory, pin, head, raw, arrays=arrays)
    require(
        outcome["spent"] == n
        and [v["closed_sha256"] for v in outcome["attempts"]]
        == [v["closed_sha256"] for v in attempts],
        "job changed during verification",
    )
    hit = outcome["status"] == "CROSSING"
    require(not require_crossing or hit, "no crossing")
    template = series[0]
    geo = template["geometry"]
    return {
        "version": "bell-witness-check/1",
        "witness_key_sha256": sha(bytes.fromhex(key)),
        "checkpoint_sha256": end,
        "challenge": challenge,
        "checked_signatures": 2 * n + 2,
        "history": outcome,
        "decision": outcome["status"],
        "registered_claim": template["claim"],
        "conditional_claim": template["claim"] if hit else None,
        "evidence": template["evidence"],
        "source": template["source"],
        "epoch": geo["epoch"],
        "region_mm": geo["target_mm"],
        "window_ps": geo["window_ps"],
        "assumptions": template["assumptions"],
        "verified": "signatures, ordered events, recorded prefixes and certificate arithmetic",
        "external_trust": [
            "witness key, registration pin, challenge generation and single use",
            "witness custody, actual event order, complete register and absence of rollback",
            "instrument, settings, isolation, clocks, survey and cut resources",
        ],
        "physical_premises": "unverified",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("registration", type=Path)
    ap.add_argument("directory", type=Path)
    ap.add_argument("journal", type=Path)
    ap.add_argument("--pin", required=True, help="prior SHA-256 registration pin")
    ap.add_argument(
        "--key", required=True, help="trusted raw Ed25519 public key, lower hex"
    )
    ap.add_argument(
        "--challenge",
        required=True,
        help="fresh 32-byte relying-party challenge, lower hex",
    )
    ap.add_argument(
        "--raw",
        type=Path,
        required=True,
        help="attempt-NN.raw for every completed recording",
    )
    ap.add_argument("--require-crossing", action="store_true")
    ap.add_argument("--arrays", action="store_true")
    a = ap.parse_args()
    try:
        result = verify(
            a.registration,
            a.directory,
            a.journal,
            pin=a.pin,
            key=a.key,
            challenge=a.challenge,
            raw=a.raw,
            arrays=a.arrays,
            require_crossing=a.require_crossing,
        )
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        ArithmeticError,
        IndexError,
        RecursionError,
        ImportError,
    ) as exc:
        sys.exit("REJECTED " + str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
