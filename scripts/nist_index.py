"""Verify the exact NIST DCAT snapshot and the scope of the negative lookup.

Never use an inventory or a negative search as a position-test source.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

PIN = "d49b19ab182e87eca031489bb7b5889d1484ffcc7d96930f8f749b213a04672f"
OLD = "a796b0d27b9179bdd8c996bf75cfd0df4f9d839dccb542c14a7773e24210bac8"
SIZE = 8_087_369
BELL = "63B8D44FD72FCC6BE0531A57068170351888"
SEARCH = (
    "mds2-4322",
    "position verification",
    "quantum position",
    "kavuri",
    "untrusted devices",
    "s41586-026-11247-3",
)
CONTROL = ("bell test", "superluminal", "shalm")


def scan(data):
    if data.get("@type") != "dcat:Catalog" or not data.get("dataset"):
        raise ValueError("expected a nonempty DCAT catalog")
    rows = data["dataset"]
    text = [json.dumps(d, ensure_ascii=False).casefold() for d in rows]
    return {
        "records": len(rows),
        "latest_modified": max(d.get("modified", "") for d in rows),
        "largest_mds2_number_in_text": max(
            (int(v) for t in text for v in re.findall(r"mds2-([0-9]+)", t)),
            default=None,
        ),
        "matches": {
            term: [d["identifier"] for d, t in zip(rows, text) if term in t]
            for term in SEARCH + CONTROL
        },
    }


def audit(path):
    with path.open("rb") as f:
        blob = f.read(SIZE + 1)
    if len(blob) != SIZE or hashlib.sha256(blob).hexdigest() != PIN:
        raise ValueError(
            "expected published v1.27.6 content. A newer release needs a new review"
        )
    result = scan(json.loads(blob))
    if result != {
        "records": 1169,
        "latest_modified": "2025-03-07 10:00:05",
        "largest_mds2_number_in_text": 3735,
        "matches": {**{t: [] for t in SEARCH}, **{t: [BELL] for t in CONTROL}},
    }:
        raise ValueError("different search outcome")
    return result


def sidecar(path):
    with path.open("rb") as f:
        key = f.read(67)
    if key.strip() == OLD.encode():
        raise ValueError("the accompanying checksum belongs to v1.26.0")
    if key not in (PIN.encode(), (PIN + "\n").encode(), (PIN + "\r\n").encode()):
        raise ValueError("sidecar does not match v1.27.6")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("catalog", type=Path)
    cli.add_argument("--sidecar", type=Path, help="also require the sidecar to agree")
    opts = cli.parse_args()
    try:
        info = audit(opts.catalog)
        if opts.sidecar:
            sidecar(opts.sidecar)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
    print(json.dumps(info, sort_keys=True))
    print(
        "Only the published 2025 inventory snapshot was checked. Later holdings are unknown."
    )
