# Signed provenance of the two-party transfer

The five Bell files are **secondary software inputs**. They lack independent XOR challenges, two timed returns and the survey of a position-verification experiment. The transfer copies one observed return. Its 23-block crossing is a computation on those observations with a hypothetical second return. It cannot measure honest success at a physical position.

## What was verified

The [signed-record checker](../scripts/beacon_proof.py) uses the two chain identifiers published in the [official client at revision 95397f5](https://github.com/buff-beacon-project/curby-js-client/blob/95397f5e9fcc8ad57ef410c54473862e0b83bc59/src/chains.js). The [result](../results/beacon.json) lists content identifiers, per-round hashes and elapsed intervals. It covers the two chain records, 15 CURBy-Q pulses at indices 84,632–84,646 and 10 Bell instrument pulses at 59,304–59,313. All 27 signatures, all 14 and 9 immediate predecessor links within the respective segments and all five data commitments verified.

* Recompute the content identifiers of the pinned chains, obtain the RSA verification keys and check their self-signatures. Use the same procedure for the linked pulses, with the corresponding chain key. The code implements the observed [DAG-CBOR subset](https://ipld.io/specs/codecs/dag-cbor/spec/), SHA3-512 multihashes and [compact JWS](https://www.rfc-editor.org/rfc/rfc7515) with [RS256](https://www.rfc-editor.org/rfc/rfc7518#section-3.3). Only these pinned records and encoding forms are supported.
* For every round verify request, queue, Bell result, precommitment and randomness release in that order by their signed timestamps. Check the request reference and cross-chain link on the queue and result. Require the same Bell result on the precommitment and release. Check the response status and the requested 15-million-slot stopping criterion. Require the SHA3-512 of the downloaded bytes to agree with all three data-hash fields and the SHA-256 to agree with the separately [pinned source list](../data/curby.json).
* The request field `isQuantum` was false throughout. According to the [official extractor documentation](https://github.com/buff-beacon-project/trevisan_python_interface/blob/a8becf7b656f878123fcc41b04093fa2efbc97d8/README.md), this selects probability estimation factors in place of quantum estimation factors in the beacon's randomness workflow. It does not label the observations as simulated. The QPV test does not use either set of beacon factors.

## Elapsed intervals from the signed records

All entries are in seconds. The first four columns after the round are consecutive intervals. The last column is the elapsed time from request to randomness release.

| Round | To queue | Queue to Bell result | To precommitment | To release | Total |
|---|---:|---:|---:|---:|---:|
| [28293](https://random.colorado.edu/api/curbyq/round/28293) | 200.471 | 420.519 | 20.428 | 47.585 | 689.003 |
| [28294](https://random.colorado.edu/api/curbyq/round/28294) | 201.565 | 433.740 | 11.686 | 40.350 | 687.341 |
| [28295](https://random.colorado.edu/api/curbyq/round/28295) | 198.227 | 466.569 | 14.561 | 39.352 | 718.709 |
| [28296](https://random.colorado.edu/api/curbyq/round/28296) | 201.563 | 519.732 | 9.365 | 47.274 | 777.934 |
| [28297](https://random.colorado.edu/api/curbyq/round/28297) | 202.303 | 561.334 | 10.707 | 63.494 | 837.838 |

The signatures attest to the recorded timestamp fields relative to pinned keys. We do not independently verify the clocks. These are stage intervals for a different service. In particular the queue-to-result interval is not a detector exposure time. The per-station margins in the receipt are reported for a different apparatus and do not enter the QPV geometry calculation.

We assume the public chain identifiers designate the intended parties. The audit covers linked segments only. It does not establish absence of forks, check all skip links and external mixins, verify the seed or randomness extraction, certify entropy, authenticate detectors, or validate physical isolation. See the [client's broader workflow](https://github.com/buff-beacon-project/curby-js-client/blob/95397f5e9fcc8ad57ef410c54473862e0b83bc59/src/dirng.ts) and [beacon architecture](https://random.colorado.edu/concepts/curby-network).

## Repeat the check

Use Python 3.12 with the optional `cryptography` package (tested with 51.0.1). From the project root run

```sh
mkdir -p build
python3 -I scripts/beacon_proof.py raw --fetch > build/beacon.json && cmp results/beacon.json build/beacon.json
```

Omit `--fetch` to use existing records. Automatic network retrieval depends on access to the two public hosts. The checked run used the locally acquired public responses, since the shell network policy blocked direct retrieval. The package excludes the corresponding third-party records and binary files.

Use `DIR/curby/ROUND.bin` and `DIR/beacon/round-ROUND.json` from the respective Colorado endpoints. The JSON endpoint is shown in the table and the binary endpoint adds `/data`. Store `DIR/beacon/curbyq-chain.json` and `DIR/beacon/bell-chain.json` from `https://api.entwine.me/chains/CHAIN` with the pinned identifiers in the receipt. Our copies of these two content-addressed chain records came from the [official client fixtures](https://github.com/buff-beacon-project/curby-js-client/blob/95397f5e9fcc8ad57ef410c54473862e0b83bc59/src/test/mocks.js). Under the Bell chain append `/pulses/CID` to obtain the signed experiment result and its predecessor. Store those as `bell-ROUND-0.json` (result) and `bell-ROUND-1.json` (queue) in the beacon directory. Each receipt row orders the Bell identifiers chronologically, queue then result. JSON whitespace is immaterial. The binary hashes cover the exact encoded bytes.

When `DIR/beacon` exists, `./audit --source DIR` also performs the signature check if the optional package is installed. A missing dependency is reported explicitly. The direct command above requires it.
