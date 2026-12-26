"""Check the ETH cross-device diagnostic without issuing any position claim."""

import argparse
import json
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from qpv.core import digest, require, wire
from scripts import eth_policy as p
from scripts import eth_source as src

CFG = p.CFG
RESULT = ROOT / "results/eth26.json"
PINS = ROOT / "data/eth26.sha256"
SCOPE = "Two-party ETH recordings, copied response and synthetic shares. No clock or position evidence."


def freeze(path=PINS):
    items = {}
    for row in path.read_text("ascii").splitlines():
        h, sep, name = row.partition("  ")
        require(
            sep and name not in items and (ROOT / name).is_file(), "registration line"
        )
        require(
            digest((ROOT / name).read_bytes()) == h, "frozen input changed: " + name
        )
        items[name] = h
    require(
        {
            "data/eth26.json",
            "scripts/eth_policy.py",
            "docs/eth-design.md",
            "scripts/eth_source.py",
            "native/eth_rows.c",
            "port_check.py",
            "scripts/eth26.py",
        }
        <= set(items),
        "incomplete registration",
    )
    return digest(path.read_bytes())


def sha(value):
    require(
        type(value) is str and len(value) == 64 and bytes.fromhex(value).hex() == value,
        "digest",
    )


def totals(records):
    bins = [sum(r["counts"][i] for r in records) for i in range(16)]
    return p.bell(bins)


def verify_source(data):
    require(
        data["archive_sha256"] == CFG["sha256"]
        and data["station_bytes_unused"] == CFG["station_bytes"] - CFG["slots"] // 4,
        "source",
    )
    sha(data["order_sha256"])
    require(set(data["exports"]) == set(src.LANES), "missing export")
    for v in data["exports"].values():
        sha(v["sha256"])
        require(
            type(v["offset"]) is int
            and type(v["bytes"]) is int
            and 0
            <= v["offset"]
            <= v["bytes"] - len(CFG["blocks"]) * CFG["slots"] // 8
            <= 64,
            "export span",
        )
    require([v["block"] for v in data["records"]] == CFG["blocks"], "source order")
    for row in data["records"]:
        require(len(row["stations_sha256"]) == 2, "stations")
        for tag in [row["tape_sha256"], *row["stations_sha256"]]:
            sha(tag)
        require(p.bell(row["counts"])["trials"] == CFG["slots"], "row count")


def accounting(counts, prior, primary, suffix, lengths):
    """Use each observed row once, even if several services reached it."""
    total = p.wins(counts[:8] + [0] * 16 + counts[8:])
    used = p.wins(prior) + sum(primary) + sum(suffix)
    seen = sum(prior) + sum(lengths)
    require(0 <= total - used <= sum(counts) - seen, "excess observed wins or losses")


def analyze(data):
    p.verify_menu()
    require(
        data["scope"] == SCOPE and data["registration"] == freeze(),
        "study registration",
    )
    source = data["source"]
    verify_source(source)
    result = totals(source["records"])
    require(wire(result) == wire(data["source_statistics"]), "source statistics")
    for key in ("chsh", "mdl"):
        print(
            key.upper(),
            format(float(Fraction(result[key])), ".10f"),
            "on",
            result["trials"],
            "rows",
        )
    require(
        [r["block"] for r in data["evaluation"]] == CFG["blocks"], "evaluation order"
    )
    for row, checked in zip(data["evaluation"], source["records"], strict=True):
        name = row["block"]
        prior = row["prior"]
        require(
            len(prior) == 32
            and all(type(k) is int and k >= 0 for k in prior)
            and sum(prior) == CFG["history"]
            and not any(prior[8:24]),
            "prior",
        )
        require(
            all(
                prior[j if j < 8 else j + 16] <= c
                for j, c in enumerate(checked["counts"])
            ),
            "excess history",
        )
        services = row["services"]
        require(set(services) == set(p.ARMS) | {p.PRIMARY}, "method set")
        common = {}
        for arm, entry in services.items():
            counts = row["primary_wins"] if arm == p.PRIMARY else row["suffix_wins"]
            old = [0] * 32 if arm in (p.PRIMARY, "reference") else prior
            expected = p.receipt(name, arm, old, counts, entry["prefix_sha256"])
            require(wire(expected) == wire(entry), "different crossing or receipt")
            k = (arm == p.PRIMARY, entry["consumed"])
            require(
                common.setdefault(k, entry["prefix_sha256"]) == entry["prefix_sha256"],
                "different common prefix",
            )
        require(
            services["locked"]["initial_stake"]
            == services["adaptive"]["initial_stake"],
            "lock",
        )
        for series, methods in (("primary_wins", [p.PRIMARY]), ("suffix_wins", p.ARMS)):
            n = max(services[k]["consumed"] for k in methods)
            require(len(row[series]) == (n + p.PACKET - 1) // p.PACKET, "packet extent")
        accounting(
            checked["counts"],
            prior,
            row["primary_wins"],
            row["suffix_wins"],
            (
                services[p.PRIMARY]["consumed"],
                max(services[k]["consumed"] for k in p.ARMS),
            ),
        )
        f = p.frontier(row["suffix_wins"])
        require(wire(f) == wire(row["fixed_frontier"]), "constant bound")
        for arm in ("reference", "locked", "forecast"):
            outcome = services[arm]
            if outcome["status"] == "CROSSING":
                require(
                    f["earliest_possible"]
                    and f["earliest_possible"] <= outcome["consumed"],
                    "retrospective bound",
                )
    for arm in (p.PRIMARY, *p.ARMS):
        receipts = [row["services"][arm] for row in data["evaluation"]]
        times = [r["consumed"] for r in receipts if r["status"] == "CROSSING"]
        tail = max(times) if len(times) == len(receipts) else "infinite"
        print(
            arm,
            len(times),
            "crossings,",
            len(receipts) - len(times),
            "timeouts, empirical target",
            tail,
        )
    return data


def generate(source, folder):
    spec = freeze()
    p.verify_menu()
    tape = src.read(source, folder)
    rows = []
    for record in tape["records"]:
        name = record["block"]
        path = folder / (name + ".slots")
        with path.open("rb") as f:
            require(src.file_hash(f) == record["tape_sha256"], "staged tape changed")
        rows.append(p.replay(name, path, folder / name))
        print("Independently checked all services for", name, flush=True)
    return {
        "scope": SCOPE,
        "registration": spec,
        "source": tape,
        "source_statistics": totals(tape["records"]),
        "evaluation": rows,
    }


def stored():
    raw = RESULT.read_bytes()
    obj = json.loads(raw)
    require(wire(obj) == raw, "summary encoding")
    return analyze(obj)


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument(
        "--source", type=Path, help="private directory containing archive.zip"
    )
    ap.add_argument(
        "--export", type=Path, help="new private directory for indexed replay files"
    )
    ap.add_argument("--write", type=Path, help="new computed result file")
    a = ap.parse_args()
    if (a.write or a.export) and not a.source:
        ap.error("original archive required")
    if not a.source:
        stored()
        print(
            "Summary arithmetic only. Original bits and claimed digests were not regenerated."
        )
        return
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, ignore_cleanup_errors=True) as tmp:
        home = a.export or Path(tmp) / "checked"
        home.mkdir(mode=0o700, parents=True)
        body = analyze(generate(a.source, home))
        blob = wire(body)
        if a.write:
            with a.write.open("xb") as f:
                f.write(blob)
        else:
            require(blob == RESULT.read_bytes(), "raw replay drift")
    print(SCOPE)


if __name__ == "__main__":
    main()
