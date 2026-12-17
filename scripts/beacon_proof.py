"""Verify the signatures and data commitments for the five transfer rounds.

Only the pinned CURBy-Q and Bell v1 records are in scope. No entropy,
network-wide consistency, physical custody or position claim follows.
"""

import argparse
import base64
import json
import math
import struct
from datetime import datetime, timedelta
from hashlib import sha3_512, sha256
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
CURBY = "bafyriqhijw5soalbtppuwwjbskfiriqy6swa5qd5trgbzx4nypnu7mp7iyhx7m2iin2nxnglmngvjgirzb7bvlisxq3uygoik7ozbybxnftiw"
BELL = "bafyriqe3zxf5g4ifgqhea5zozxpdcfi5qcpkfpogtxzbizmmuxdjuzuq44a2cifbr7xplo4kcfsdz2c5pxfxektavrqxxb3nvbmclxz7qiz6e"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unb64(s, url=False):
    raw = base64.b64decode(
        s + "=" * (-len(s) % 4), altchars=b"-_" if url else None, validate=True
    )
    enc = base64.urlsafe_b64encode if url else base64.b64encode
    require(enc(raw).decode("ascii").rstrip("=") == s, "base64 form")
    return raw


def cid_bytes(s):
    require(len(s) == 110 and s[0] == "b", "CID size")
    raw = base64.b32decode(s[1:].upper() + "===")
    require(
        raw[:4] == b"\x01\x71\x14\x40"
        and "b" + base64.b32encode(raw).decode().lower().rstrip("=") == s,
        "CID format",
    )
    return raw


def header(major, n):
    if n < 24:
        return bytes([major * 32 + n])
    for idx, size in enumerate((1, 2, 4, 8)):
        if n < (1 << (8 * size)):
            return bytes([major * 32 + 24 + idx]) + n.to_bytes(size, "big")
    raise ValueError("large integer")


def cbor(value):
    """The canonical DAG-CBOR subset present in the measured records."""
    if value is None:
        return b"\xf6"
    if isinstance(value, bool):
        return b"\xf5" if value else b"\xf4"
    if type(value) is int:
        return header(0, value) if value >= 0 else header(1, -1 - value)
    if type(value) is float and math.isfinite(value):
        return b"\xfb" + struct.pack(">d", value)
    if isinstance(value, str):
        raw = value.encode("utf-8")
        return header(3, len(raw)) + raw
    if isinstance(value, list):
        return header(4, len(value)) + b"".join(map(cbor, value))
    if isinstance(value, dict):
        if "/" in value:
            require(len(value) == 1, "link shape")
            inner = value["/"]
            if isinstance(inner, str):
                raw = b"\x00" + cid_bytes(inner)
                return header(6, 42) + header(2, len(raw)) + raw
            require(isinstance(inner, dict) and set(inner) == {"bytes"}, "blob format")
            raw = unb64(inner["bytes"])
            return header(2, len(raw)) + raw
        pairs = sorted((cbor(k), v) for k, v in value.items())
        return header(5, len(pairs)) + b"".join(k + cbor(v) for k, v in pairs)
    raise ValueError("unexpected value")


def multihash(value):
    return b"\x14\x40" + sha3_512(cbor(value)).digest()


def link(record):
    require(set(record) == {"/"}, "reference shape")
    return record["/"]


def verify(record, ident, key):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding

    require(
        set(record) == {"cid", "data"}
        and set(record["data"]) == {"content", "signature"},
        "record shape",
    )
    data = record["data"]
    require(
        link(record["cid"]) == ident and cid_bytes(ident)[2:] == multihash(data),
        "record digest",
    )
    head, payload, signature = data["signature"].split(".")
    require(unb64(head, True) == b'{"alg":"RS256"}', "signature algorithm")
    require(unb64(payload, True) == multihash(data["content"]), "signed digest")
    key.verify(
        unb64(signature, True),
        (head + "." + payload).encode("ascii"),
        padding.PKCS1v15(),
        hashes.SHA256(),
    )
    return data["content"]


def chain_key(record, ident):
    from cryptography.hazmat.primitives.asymmetric import rsa

    require(ident in (CURBY, BELL), "chain pin")
    require(
        link(record["cid"]) == ident
        and cid_bytes(ident)[2:] == multihash(record["data"]),
        "chain digest",
    )
    jwk = record["data"]["content"]["key"]
    require(
        jwk["alg"] == "RS256" and jwk["kty"] == "RSA" and jwk["e"] == "AQAB",
        "key parameters",
    )
    n = int.from_bytes(unb64(jwk["n"], True), "big")
    require(n.bit_length() == 4096, "RSA modulus size")
    key = rsa.RSAPublicNumbers(65537, n).public_key()
    verify(record, ident, key)
    return key


def distinct(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate key")
    return result


def read_source(source, fetch, url, maximum):
    if source.is_file():
        require(source.stat().st_size <= maximum, "large local record")
        data = source.read_bytes()
    elif fetch:
        with urlopen(url, timeout=90) as res:
            data = res.read(maximum + 1)
    else:
        raise FileNotFoundError(source)
    require(0 < len(data) <= maximum, "size")
    return data


def store_new(path, raw):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(raw)


def read_json(source, fetch, url):
    data = read_source(source, fetch, url, 100000)
    return json.loads(data.decode("utf-8"), object_pairs_hook=distinct)


def save_record(path, value):
    store_new(path, json.dumps(value, separators=(",", ":")).encode() + b"\n")


def mix(content, chain):
    matches = [link(m["value"]) for m in content["mixins"] if link(m["chain"]) == chain]
    require(len(matches) == 1, "ambiguous or missing mixin")
    return matches[0]


def stamp(content):
    s = content["payload"]["timestamp"]
    require(s.endswith("Z"), "time zone")
    return datetime.fromisoformat(s[:-1] + "+00:00")


def milliseconds(t0, t1):
    value, left = divmod(t1 - t0, timedelta(milliseconds=1))
    require(not left and value > 0, "timestamp order or precision")
    return value


def checked_pulse(record, cid, anchor, key, previous):
    content = verify(record, cid, key)
    require(
        link(content["chain"]) == anchor and type(content["index"]) is int,
        "chain membership",
    )
    if previous is not None:
        require(
            (content["index"], link(content["links"][0]))
            == (previous[0] + 1, previous[1]),
            "predecessor",
        )
    return content, (content["index"], cid)


def audit(source, fetch=False):
    prefix = "https://api.entwine.me/chains/"
    folder = source / "beacon"
    keys = {}
    for name, anchor in (("curbyq", CURBY), ("bell", BELL)):
        path = folder / (name + "-chain.json")
        record = read_json(path, fetch, prefix + anchor)
        keys[anchor] = chain_key(record, anchor)
        save_record(path, record)
    hx = json.loads((ROOT / "data/curby.json").read_bytes())["records"]
    require([e["round"] for e in hx] == list(range(28293, 28298)), "rounds")
    rows = []
    last_cu = last_bell = None
    prior_release = None
    for entry in hx:
        i = entry["round"]
        loc = folder / f"round-{i}.json"
        base = f"https://random.colorado.edu/api/curbyq/round/{i}"
        series = read_json(loc, fetch, base)
        require(type(series) is list and len(series) == 3, "three stages")
        seq = []
        for record, stage in zip(
            series, ("request", "precommit", "randomness"), strict=True
        ):
            content, last_cu = checked_pulse(
                record, link(record["cid"]), CURBY, keys[CURBY], last_cu
            )
            require(
                content["payload"]["stage"] == stage
                and content["payload"]["round"] == i,
                "round or stage",
            )
            seq.append(content)
        request, precommit, result = seq
        req = link(series[0]["cid"])
        require(
            request["payload"]["timestamp"] == entry["requested_utc"], "request time"
        )
        parameters = request["payload"]["parameters"]
        require(
            parameters["stoppingCriteria"] == 15000000
            and parameters["isQuantum"] is False,
            "analysis convention",
        )
        h = precommit["payload"]["dataHash"]
        require(result["payload"]["dataHash"] == h, "inconsistent data commitment")
        bell_tip = mix(precommit, BELL)
        require(mix(result, BELL) == bell_tip, "changed Bell reference")
        # Read the Bell result named in the CURBy-Q precommitment.
        cid_bytes(bell_tip)
        pulse_base = prefix + BELL + "/pulses/"
        path = folder / f"bell-{i}-0.json"
        reply = read_json(path, fetch, pulse_base + bell_tip)
        signed = verify(reply, bell_tip, keys[BELL])
        require(link(signed["chain"]) == BELL, "Bell chain")
        msg = signed["payload"]
        require(
            msg["type"] == "result"
            and msg["status"] == 0
            and link(msg["ref"]) == req
            and mix(signed, CURBY) == req
            and msg["dataHash"] == h,
            "unmatched result",
        )
        prior_id = link(signed["links"][0])
        cid_bytes(prior_id)
        prior_path = folder / f"bell-{i}-1.json"
        prior = read_json(prior_path, fetch, pulse_base + prior_id)
        body, last_bell = checked_pulse(prior, prior_id, BELL, keys[BELL], last_bell)
        signed, last_bell = checked_pulse(reply, bell_tip, BELL, keys[BELL], last_bell)
        require(
            body["payload"]["type"] == "queued"
            and link(body["payload"]["ref"]) == req
            and mix(body, CURBY) == req
            and link(body["links"][0]) == mix(request, BELL),
            "queue or request reference",
        )
        margins = msg["spacelikeSeparation"]
        require(margins["units"] == "ns", "margin unit")
        binary = source / "curby" / f"{i}.bin"
        blob = read_source(binary, fetch, base + "/data", 20000000)
        require(
            len(blob) == entry["bytes"]
            and sha256(blob).hexdigest() == entry["sha256"]
            and sha3_512(blob).hexdigest() == h,
            "Bell file digest",
        )
        times = list(map(stamp, (request, signed, precommit, result)))
        queued = stamp(body)
        require(prior_release is None or times[0] > prior_release, "round sequence")
        prior_release = times[-1]
        rows.append(
            {
                "round": i,
                "curby_indices": [q["index"] for q in seq],
                "bell_indices": [body["index"], signed["index"]],
                "curby_cids": [link(item["cid"]) for item in series],
                "bell_cids": [prior_id, bell_tip],
                "data_sha3_512": h,
                "reported_margins_ns": [margins[x]["margin"] for x in ("alice", "bob")],
                "reported_uncertainties_ns": [
                    margins[x]["uncertainty"] for x in ("alice", "bob")
                ],
                "request_to_queued_ms": milliseconds(times[0], queued),
                "queued_to_result_ms": milliseconds(queued, times[1]),
                "request_to_result_ms": milliseconds(times[0], times[1]),
                "result_to_precommit_ms": milliseconds(times[1], times[2]),
                "precommit_to_release_ms": milliseconds(times[2], times[3]),
                "request_to_release_ms": milliseconds(times[0], times[3]),
            }
        )
        save_record(loc, series)
        save_record(path, reply)
        save_record(prior_path, prior)
        store_new(binary, blob)
    return {
        "scope": "Two-party transfer only. Public-key attribution, timing and apparatus remain trust assumptions.",
        "pins": {"CURBy-Q": CURBY, "Bell": BELL},
        "signature": "RS256",
        "chain_records": 2,
        "curby_pulses": 15,
        "bell_pulses": 10,
        "curby_adjacent_links": 14,
        "bell_adjacent_links": 9,
        "rows": rows,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("--fetch", action="store_true")
    opts = ap.parse_args()
    print(json.dumps(audit(opts.source, opts.fetch), indent=2))
