"""Acquire and fingerprint the reserved IBM task archive. Never extract members."""

import argparse
import hashlib
import io
import json
import os
import stat
import tempfile
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "data/task-archive.json"
FILE = "IBMQ_Data.zip"
REPO = "ycliangTW/AlmostDICertCrossTalks"
REV = "23f871ea784ee9c13c7becb4bd1937624af8a5e5"
URL = "https://raw.githubusercontent.com/" + REPO + "/" + REV + "/" + FILE
BLOB = "714893c711fa3a38463e37a6e2bcb1c63a0d6c7a"
SIZE = 1398234


def demand(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("ascii")


def members(data):
    demand(len(data) == SIZE, "wrong archive size")
    tag = b"blob " + str(len(data)).encode("ascii") + b"\x00"
    demand(hashlib.sha1(tag + data).hexdigest() == BLOB, "different Git object")
    sizes = {}
    with zipfile.ZipFile(io.BytesIO(data)) as arc:
        entries = arc.infolist()
        demand(
            len(entries) <= 1024
            and sum(p.file_size for p in entries) <= 128 * 1024 * 1024,
            "unexpected archive dimensions",
        )
        for item in entries:
            f = item.filename
            demand(
                f
                and f == item.orig_filename
                and f not in sizes
                and not "\\" in f
                and all(
                    p not in ("", ".", "..") for p in f.removesuffix("/").split("/")
                )
                and f.isprintable()
                and not stat.S_ISLNK(item.external_attr >> 16),
                "unsafe or duplicated member",
            )
            size = item.file_size
            demand(
                0 <= size <= 16 * 1024 * 1024 and (not item.is_dir() or size == 0),
                "unexpected member size",
            )
            with arc.open(item) as src:
                blob = src.read(size + 1)
            demand(len(blob) == size, "member length")
            sizes[f] = {
                "type": "folder" if item.is_dir() else "file",
                "bytes": size,
                "sha256": sha(blob),
            }
    return {
        "url": URL,
        "commit": REV,
        "git_object": BLOB,
        "bytes": SIZE,
        "sha256": sha(data),
        "members": sizes,
    }


def load(folder, fetch=False, pin=PIN):
    p = folder / FILE
    demand(not p.is_symlink(), "archive symlink")
    if p.exists():
        demand(p.is_file() and p.stat().st_size == SIZE, "invalid existing file")
        data = p.read_bytes()
    else:
        demand(fetch, "missing archive. Provide --source DIR or --fetch")
        with urlopen(
            Request(URL, headers={"User-Agent": "ordered-task-replay/1"}), timeout=90
        ) as r:
            demand(r.status == 200 and r.geturl() == URL, "different download")
            data = r.read(SIZE + 1)
    info = members(data)
    if pin is not None:
        demand(pin.read_bytes() == canonical(info), "member list or digest")
    if not p.exists():
        folder.mkdir(mode=0o700, exist_ok=True, parents=True)
        with tempfile.NamedTemporaryFile(dir=folder) as f:
            f.write(data)
            f.flush()
            os.link(f.name, p)
    demand(
        not p.is_symlink()
        and p.is_file()
        and p.stat().st_size == SIZE
        and p.read_bytes() == data,
        "source changed",
    )
    return data, info


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT / "raw/ibm")
    p.add_argument("--fetch", action="store_true")
    p.add_argument(
        "--inventory",
        type=Path,
        help="write only the member descriptions to a new file",
    )
    a = p.parse_args()
    _, d = load(a.source, a.fetch, None if a.inventory else PIN)
    if a.inventory:
        with a.inventory.open("xb") as f:
            f.write(canonical(d))
    print("Pinned Git object with", len(d["members"]), "members. SHA-256", d["sha256"])


if __name__ == "__main__":
    main()
