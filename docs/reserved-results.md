# A second Colorado replay from five separated recordings

The adaptive score first crossed at **3,750,000 slots**, the stopped reference at **5,000,000**. Both used only the first available test file. The adaptive score selected the same candidate throughout, so locking its first selection also gave 3,750,000. The 25% reduction in consumed slots did not move the time of file availability by a single millisecond.

**This is one two-party transfer diagnostic.** The [reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/2b27adcf51e8eed36d01a112d861641a888fdafb) preceded the [analysis freeze](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/f1a9842999411aec116fbf0941b5a4e98c110a80). A clean checkout of that freeze produced the [decision record](../results/reserved-curby.json) from the five original [Colorado files](../data/reserved-curby.json). Its raw and count projections passed the independent Python and JavaScript readers. A separate problem with the original study's closed list of modules was [fixed](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/bae9aa70c3ace13ba38dac58df9cd48c7f842085) without changing any of these frozen inputs. The reference is our corrected reconstruction with the published schedule or the stronger early-stopping control.

| Policy | First eligible crossing in packets | Consumed slots | Last round | Release offset in seconds |
|---|---:|---:|---:|---:|
| Reference at endpoint | 240 | 60,000,000 | 26000 | 41,314,196.977 |
| Same reference with stopping | 20 | 5,000,000 | 15000 | 418.494 |
| Tuned constant | 17 | 4,250,000 | 15000 | 418.494 |
| Adaptive average | 15 | 3,750,000 | 15000 | 418.494 |
| Locked average | 15 | 3,750,000 | 15000 | 418.494 |

Each row is a separate hypothetical deployment with one attempt at 2⁻⁶⁴ and a single 480-unit standard-robustness allowance. There were no timeouts or fitting fallback. The result gives no license to choose between these rows after seeing the data. The split of Y into two challenges is synthetic and the remote result was copied to both reply fields. The illustrative gates have no station clocks. These data do not estimate position-test success, error or travel time. Replay cannot support the security proof.

The offset is the signed time of randomness release minus the signed request time of round 15000. With whole-file availability, the request started at 03:30:40.245 UTC on 7 March 2024 and the last release occurred at 07:40:37.222 UTC on 28 June 2025. The public rounds are intentionally far apart. The 478-day gap is not an acquisition cost, waiting-time improvement or optical cadence. File transport, decoding and checking were outside these timestamps. This study has no new elapsed-time experiment.

## Source accounting

After verifying all five independently [listed hashes and lengths](https://github.com/christosgeorgitzikis47/cross-trial-bell-bound/blob/fabfb634e22742c8e1664cf9338243fa6236ffc0/results/curby_manifest.json), we used only the first 15 million observations per file. The 1,053,453 remaining records were counted separately. The files contributed one calibration and four chronological test segments under the [frozen rule](reserved-design.md).

| Round | Date UTC | Unused slots | Queue to result, s | Request to release, s |
|---|---|---:|---:|---:|
| 1000, calibration | 31 Oct 2023 | 228,817 | 142.789 | 208.218 |
| 15000 | 7 Mar 2024 | 227,680 | 234.261 | 418.494 |
| 22000 | 17 Jul 2024 | 223,405 | 304.698 | 537.209 |
| 23000 | 13 May 2025 | 182,270 | 362.941 | 568.852 |
| 26000 | 28 Jun 2025 | 191,281 | 419.185 | 657.663 |

The [metadata checker](../scripts/reserved_proof.py) verified the two [chain anchors](beacon.md), 15 CURBy-Q messages, 11 Bell messages and all five binary commitments using the original public keys. In total 28 signatures were checked, including the same two chain records used in the earlier study. The [receipt](../results/reserved-signatures.json) records the exact content identifiers, indices and inter-message times in chronological order within each group. Adjacency is required along each chain inside each segment. Nothing fills the gaps between segments. Authenticating a timestamp does not independently calibrate its clock.

**Exception and correction.** The first metadata pass expected a queue message immediately before every result and rejected the last group. The signed predecessor of Bell result 53226 was an active-status message at 53225. Its predecessor 53224 is the queue entry. We extended the provenance reader after inspection to require that specific extra step, both predecessor links, consecutive indices, the current request in the cross-chain links and strict time order. No policy, recording, calibration or decision changed. In local negative controls the reader refused omission or replacement of the intermediate message, modified status and a changed binary. The status message's ancillary frequency table did not enter the replay.

## Reproduce

Python 3.10+ can check the summaries. Node 18+ enables the second reader. Verifying the original files additionally requires NumPy 2.3.5 and cryptography. The commands below choose a fresh export directory. Use an unused destination on later runs.

```sh
python3 -I scripts/reserved_curby.py --node
python3 -I scripts/reserved_proof.py --source raw/reserved-curby --fetch
python3 -I scripts/reserved_curby.py --source raw/reserved-curby --node --export build/second
python3 -I check.py build/second/range_adapt/plan build/second/range_adapt/trace.jsonl \
  build/second/range_adapt/certificate.json --raw build/second/full.slots \
  --pin a54ee47e05f79e29ac2ff375d2517902971c573277d4d626880368cbc44b20c2 --require-crossing
```

Omit `--fetch` for local verification. The checker looks for the two chain records in the sibling `beacon` directory. Only the metadata checker authenticates signatures. Only the original bytes can verify the recorded settings and packed packet commitments. A check with released counts alone establishes the count-based decisions. The original optical data and signed source files remain outside the repository.
