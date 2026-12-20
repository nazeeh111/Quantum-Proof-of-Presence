"""Acquire a NIST metadata snapshot and hashed payloads, without inventing a slot order.

Default reads only the targeted public record. --download is explicit. Files
stay under the operator's private input directory. Never extracts or executes
data, creates Bell frames or decides who was present.
"""

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ITEM = "mds2-4322"
ENDPOINT = f"https://data.nist.gov/od/id/{ITEM}?format=nerdm"
MAX_METADATA = 32 * 1024 * 1024


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def unique(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "duplicate metadata key")
    return obj


def target(url, identifier):
    parts = urlsplit(url)
    require(
        parts.scheme == "https"
        and parts.netloc == "data.nist.gov"
        and not parts.query
        and not parts.fragment
        and "\\" not in url,
        "unsupported payload origin",
    )
    decoded = unquote(parts.path, errors="strict")
    prefix = "/od/ds/" + identifier + "/"
    require(decoded.startswith(prefix), "other dataset")
    rel = decoded[len(prefix) :]
    require(
        all(t not in ("", ".", "..") for t in rel.split("/"))
        and not re.search(r"[\\\x00-\x1f]", rel),
        "invalid data path",
    )
    return rel


def inventory(blob, item=ITEM):
    """The optional item parameter is for offline format controls only."""
    require(len(blob) <= MAX_METADATA, "oversized inventory")
    m = json.loads(blob.decode("utf-8"), object_pairs_hook=unique)
    ark = "ark:/88434/" + item
    doi = "10.18434/" + item
    require(
        m["@id"] == ark
        and m.get("ediid", ark) == ark
        and m["doi"].lower() in (doi, "doi:" + doi, "https://doi.org/" + doi),
        "wrong DOI or ARK",
    )
    require(
        "nrdp:DataPublication" in m["@type"] and type(m["components"]) is list,
        "expected a data publication with components",
    )
    files = []
    unsupported = []
    paths = set()
    for index, part in enumerate(m["components"]):
        kinds = part["@type"]
        require(type(kinds) is list, "component type")
        if "nrdp:ChecksumFile" in kinds or "nrdp:Subcollection" in kinds:
            continue
        if "nrdp:DataFile" not in kinds:
            unsupported.append(index)
            continue
        name = part["filepath"]
        require(type(name) is str and name not in paths, "duplicate file")
        paths.add(name)
        try:
            url = part["downloadURL"]
            require(target(url, ark) == name, "inconsistent name")
            size = part["size"]
            c = part["checksum"]
            require(
                type(size) is int
                and size >= 0
                and c["algorithm"]["tag"].lower() == "sha256"
                and re.fullmatch(r"[a-fA-F0-9]{64}", c["hash"]),
                "missing SHA-256 or size",
            )
            files.append(
                {"file": name, "url": url, "bytes": size, "sha256": c["hash"].lower()}
            )
        except (KeyError, AttributeError, TypeError, ValueError):
            unsupported.append(index)
    return {
        "ark": ark,
        "doi": doi,
        "metadata_sha256": hashlib.sha256(blob).hexdigest(),
        "publication_version": m.get("version"),
        "objects": files,
        "unsupported_components": unsupported,
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def public(url):
    req = Request(url, headers={"User-Agent": "Bell-record-inventory/1"})
    return build_opener(NoRedirect()).open(req, timeout=120)


def valid(path, info):
    if not path.exists():
        return False
    require(
        not path.is_symlink()
        and path.is_file()
        and path.stat().st_size == info["bytes"],
        "wrong local object size or type",
    )
    h = hashlib.sha256()
    with path.open("rb") as src:
        while block := src.read(1024 * 1024):
            h.update(block)
    require(h.hexdigest() == info["sha256"], "existing object changed")
    return True


def acquire(folder, info):
    dest = folder / info["sha256"]
    if valid(dest, info):
        return
    with tempfile.NamedTemporaryFile(dir=folder) as tmp:
        with public(info["url"]) as src:
            require(src.status == 200, "expected complete response")
            while block := src.read(1024 * 1024):
                require(tmp.tell() + len(block) <= info["bytes"], "transfer overrun")
                tmp.write(block)
        tmp.flush()
        require(valid(Path(tmp.name), info), "missing transfer")
        os.link(tmp.name, dest)


def save_once(path, blob):
    if path.exists():
        require(not path.is_symlink() and path.read_bytes() == blob, "snapshot differs")
    else:
        with tempfile.NamedTemporaryFile(dir=path.parent) as fp:
            fp.write(blob)
            fp.flush()
            os.link(fp.name, path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "folder", type=Path, help="private input directory, e.g. raw/nist-2024"
    )
    p.add_argument(
        "--metadata",
        type=Path,
        help="use a locally obtained NERDm record instead of querying NIST",
    )
    p.add_argument(
        "--download",
        action="store_true",
        help="retrieve supported files after saving their metadata",
    )
    p.add_argument("--pin", help="require this SHA-256 of the NERDm record")
    args = p.parse_args()
    if args.metadata is None:
        with public(ENDPOINT) as response:
            require(response.status == 200, "incomplete metadata")
            blob = response.read(MAX_METADATA + 1)
    else:
        with args.metadata.open("rb") as f:
            blob = f.read(MAX_METADATA + 1)
    data = inventory(blob)
    pin = data["metadata_sha256"]
    require(args.pin is None or pin == args.pin, "metadata drift")
    dest = args.folder / pin
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not dest.is_symlink(), "snapshot cannot be a symlink")
    save_once(dest / "nerdm.json", blob)
    save_once(
        dest / "inventory.json",
        (json.dumps(data, sort_keys=True, indent=2) + "\n").encode(),
    )
    objs = data["objects"]
    print(
        "Metadata SHA-256",
        pin,
        "supported files",
        len(objs),
        "bytes",
        sum(e["bytes"] for e in objs),
        "unsupported components",
        len(data["unsupported_components"]),
        flush=True,
    )
    if args.download:
        require(
            objs and not data["unsupported_components"],
            "review incomplete inventory before acquisition",
        )
        for j, info in enumerate(objs, 1):
            acquire(dest, info)
            print("verified", j, info["sha256"], flush=True)
    print(
        "No temporal order, detector flags, lab acceptance or position claim inferred."
    )


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        RecursionError,
    ) as exc:
        raise SystemExit(
            "NIST acquisition unavailable or incomplete. " + str(exc)
        ) from exc
