# Earlier stops versus whole-file availability

The [frozen design](beacon-clock-design.md) compares two release conventions on the same signed recordings. Both complete runs used a [clean, committed checkout](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/4f4ef242b98aea814e3f8029c2d76b7f87c137a8). This is a measured local software result on **one two-party record path**. It does not estimate a position-test success rate or establish physical security.

## What changed

The first run released 250,000 observations per second plus 27 ms modeled transit after each plan was registered. The second used the elapsed time from the recorded request for round 28294 until the signed CURBy-Q release of each round. It imposed those waits against a real monotone clock. The assumption that a file first becomes usable as a single batch at its release is a scenario. Earlier online access could change the result.

| Bounded service | Blocks | Continuous receipt, s | Whole-file receipt, s | First usable batch, s |
|---|---:|---:|---:|---:|
| Corrected endpoint | 240 | 245.720 | 3,215.396 | 3,207.330 |
| Same reference with early stopping | 31 | 34.639 | 693.958 | 687.341 |
| Tuned constant with coupling | 26 | 32.170 | 691.545 | 687.341 |
| Tuned average | 23 | 27.305 | 690.723 | 687.341 |
| Locked initial average | 23 | 29.222 | 691.107 | 687.341 |

Numbers are elapsed local request to checked receipt, rounded to milliseconds. Every row crossed on both runs. All five services ran concurrently on a shared computer with fresh processes, a stored calibration summary, separate attempt registries, raw captures, socket transfer, independent checking and byte-for-byte confirmation of the reply. Archive integrity, conversion and packing took another 63.247 and 70.233 seconds respectively before the two requests. The signature audit is separate. Post-delivery reconciliation and source auditing are outside the clocks. Times fluctuate with contention. The [archive](../results/beacon-clock.json.gz) contains all packet requests, actual sends, receives, publication markers, hashes and elapsed measurements. Compute sensitivity brackets using the earlier [clock convention](paired-design.md).

**The lead in data availability over the other stopped policies vanishes with batch release.** All four stop in the first file. The 8-second difference in required acquisition between the stopped reference and tuned average reduces to zero in this availability model. The 3.235-second difference in measured receipts after waiting for the same file reflects processing and scheduling. Relative to the endpoint the first-file advantage is 2,519.989 s. Using the earlier signed Bell result events would instead give 635.305 s for all early policies and 3,133.129 s for the endpoint. These differences include inter-request gaps in another service. They cannot be transferred to a live 240 s position experiment.

## Provenance and negative controls

We rechecked [the signatures and links](beacon.md), both hash families, all 300 retained one-second histograms and all previously reported bounded stop lengths. The 15 million observations from 28293 supply the sole history. Its signed release precedes the first test request by 62.062 s. The ordered four later pulses supply 60 million test observations. We create a reproducible hypothetical split U,V with their xor equal to the observed second setting. The same recorded remote outcome is used for both end responses. Neither guard geometry nor two independent output gates were present. The resulting packed certificates have identical bytes across the two clocks within each method, which gives no evidence that the physical times fit their hypothetical window.

Beyond the public 15-million-slot rule, the [reserved suffixes](clock-reservation.md) total 941,285 observations. All have recognizable settings. Their lengths are 191,016, 182,571, 186,766, 190,447 and 190,485. None enter the fitted history or any crossing. A preflight ungated exercise retained all five checked receipts, then failed cleaning up an empty temporary directory under local filesystem restrictions. A fresh control preserved the per-service evidence directories explicitly. Only the two registered paced runs appear above.

## Recheck

```sh
python3 -I scripts/beacon_clock.py
python3 -I scripts/beacon_clock.py --source raw
```

The first checks calendars, service order, chronology, crossing counts and within-arm certificate identity. The second also rebuilds the archived inputs, choices, raw digests, traces and certificates with NumPy 2.3.5. See [input paths](beacon.md). For new timing measurements supply `--source raw --launch seconds --folder build/run/seconds` and then `--source raw --launch releases --folder build/run/releases`. Use a fresh directory. The second schedule alone takes at least 3,207.330 s. To package a full pair, use `--source raw --folder build/run --seal build/clock-copy.json.gz`. Timing measurements vary and must not replace the registered observations.
