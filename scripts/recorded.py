"""Optional authenticated-by-digest retrieval and audit of the additional experiments.

The offline path requires no scientific packages. No third-party code is
imported from the experimental archives and no position evidence is created.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import delft, optical, optical_epoch

FILES = {
    "delft1.zip": (
        "DenBraun/onto2d",
        "1f8a5d15c02e12933999f4ba27147394111b0f18",
        152913,
        delft.DIGESTS[0],
    ),
    "delft2.zip": (
        "DenBraun/onto2d",
        "015b392ee060c9d4ae653b25dc83d370965ebc01",
        131394,
        delft.DIGESTS[1],
    ),
    "train.hdf5": (
        "cinfis1977/final",
        "c2f1bd085ceceba75a3a87a2571a5e9dbed45c38",
        87774101,
        optical.TRAIN,
    ),
    "click2015.npz": (
        "EnterOgawa/p-model",
        "4e828c1548f408d1d21706eb3faaf4609643de17",
        63857671,
        optical.EVENTS,
    ),
}


def acquire(folder, name, fetch=False):
    repo, blob, size, sha = FILES[name]
    dest = folder / name
    if dest.exists() or not fetch:
        optical.pinned(dest, sha, size)
        return
    folder.mkdir(parents=True, exist_ok=True)
    request = Request(
        f"https://api.github.com/repos/{repo}/git/blobs/{blob}",
        headers={
            "Accept": "application/vnd.github.raw+json",
            "User-Agent": "Bell-record-audit/1",
        },
    )
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        tmp = Path(scratch) / "incoming"
        with urlopen(request, timeout=180) as source, tmp.open("xb") as sink:
            while b := source.read(1 << 19):
                if sink.tell() + len(b) > size:
                    raise ValueError("archive exceeds recorded byte count")
                sink.write(b)
        optical.pinned(tmp, sha, size)
        os.link(tmp, dest)


DIGESTS = {
    "delft": "163c00a6f02846d871579ae642857c4588e7e13de1ee615dfe0e2ad1eedce84a",
    "optical": "191117a23a7e0863fe80476af25e294c6020930d8ce27283984ee8f3ca9622d8",
}


def saved(name, folder=ROOT / "results"):
    blob = (folder / (name + ".json")).read_bytes()
    if hashlib.sha256(blob).hexdigest() != DIGESTS[name]:
        raise ValueError("different archived summary: " + name)
    return json.loads(blob)


def frozen():
    for row in (ROOT / "data/transfer.sha256").read_text().splitlines():
        sha, path = row.split("  ")
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != sha:
            raise ValueError("original transfer protocol drift: " + path)
    delft.check_report(saved("delft"))
    optical_epoch.audit(saved("optical"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, help="directory for the four pinned archives")
    p.add_argument(
        "--fetch",
        action="store_true",
        help="download missing public files into --source",
    )
    p.add_argument(
        "--delft-only", action="store_true", help="skip the optional HDF5 dependency"
    )
    a = p.parse_args()
    frozen()
    if not a.source:
        if a.fetch or a.delft_only:
            p.error("supply --source DIR")
        print(
            "Delft power, summaries and NIST epoch accounting checked offline. No raw input read."
        )
        return
    for name in FILES:
        if not a.delft_only or name.endswith(".zip"):
            acquire(a.source, name, a.fetch)
    for title in ["delft"] if a.delft_only else ["delft", "optical_epoch"]:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / (title + ".py")),
                "--source",
                str(a.source.resolve()),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
