# A faster checked answer from signed files

On one shared arm64 host, the tuned verifier that converted observations on demand reached the 97.725% delivery target in **at most 8 s**. Preparing the entire recording first took **over 12 s** for the same target and the same certificate. This is a reduction of more than one third. The limits hold in the [registered analysis](ingest-design.md) and the stricter [six-study comparison](family-check.md).

This measures end-to-end **software delivery** on a single two-party Colorado recording. We can isolate a real time saving for delivering an unchanged result. We cannot estimate honest optical success, infer live detector rates or establish that a geographically isolated quantum operation occurred. The split challenge was generated in software, and the single remote response was copied. Repeating a delivery creates no new quantum trials.

## What was timed

[Reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/2654dbe7ba1cac87a5b7708418e05470076e4e78) and [frozen implementation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/624c0fb9b28143babb55c9223f7d35359fc883cc) preceded all 512 groups. The data and earlier timings were known. All four fresh processes in each group shared a start clock and ran concurrently in seeded order. Every group completed. The 2,048 receipts contain no timeouts, missing groups or calibration fallbacks. The host ran Darwin 27.3.0 on arm64, Python 3.12.16 and NumPy 2.3.5. Process creation was cold. Shared caches, other processes and contention were uncontrolled.

Start with five original compressed files and chain records on disk. Include startup, the launch barrier, all 27 signature checks, all five file commitments, a fresh C build, calibration, plan fitting, registration, input conversion, scoring, local communication, independent raw-prefix checking, publication, controller validation and successful exit. Stop before retrospective reconciliation. The clock excludes initial acquisition, remote retrieval, research enrollment and preparation of the experiment controller. The [existing release-calendar experiment](beacon-clock.md) shows how waiting for whole files can dominate the elapsed time.

## Delivery at the same target

![Observed deliveries and simultaneous target intervals](../output/signed-delivery.svg)

The left panel counts certain arrivals by each deadline, using the later clock limit. The colored curves give the **same tuned certificate**. The dark intervals on the right refer to separate controls with different plans. Open circles mark excluded lower bounds. Filled circles mark included upper bounds. The [renderer](../scripts/signed_figure.py) checks the seven-study allocation as well as the underlying record. Run `python3 -I scripts/signed_figure.py --check` to reproduce the figure.

Each median in this report uses the lower middle observation, rank 256 of 512. The median cost uses the recorded monotone clock. Paired lead bounds use both clocks and round outwards.

| Service | Checked slots | Median cost, s | Observed rank 501, s | Conditional target, s |
|---|---:|---:|---:|---:|
| Tuned average, convert on demand | 5,750,000 | 4.031 | [5.563, 5.567] | (5, 8] |
| Same tuned average, stage full tape | 5,750,000 | 11.366 | [15.635, 15.641] | (12, 18] |
| Reconstructed reference, early looks | 7,750,000 | 4.205 | [5.927, 5.931] | (5, 8] |
| Same reference, mandatory endpoint | 60,000,000 | 9.712 | [13.321, 13.327] | (12, 18] |

The [recorded prefix checker](packed-results.md#recheck) reconstructs each workload. The tuned services matched on all original plan, input prefix, trace and certificate commitments. Both use the same observed calibration, adaptive choices, one registered attempt at 2⁻⁶⁴ risk, full 480-unit allowance, example geometry, timing window, trust premises and honest statistical decision. Staging includes whole-tape conversion, storage, count checks and tail diagnostics. A different eager implementation could be faster. The two reference services change only the allowed looks. Their score is a published-method reconstruction, since the individual original tables are unavailable.

The conditional targets concern the average of the service-time CDFs conditional on preceding groups. Each clock range spans the UTC and monotone readings, widened on both sides by 1 ms and 100 ppm of the larger reading. Interpretation requires correct clocks. The [proof](conditional-monitors.md) allows dependence and drift. The 95% simultaneous analysis uses 196 tests with 24 deadlines per arm. At the registered level, at least 511 certain deliveries support a finite upper limit. At most 483 possible deliveries support a strict lower limit. The six-study correction changes these counts to 512 and 481. In the order above, 458, 300, 427 and 458 deliveries were possible by the respective lower cutoffs. All 512 in each arm were certain by the upper cutoffs. These limits concern this workload and reveal order. The empirical column uses only order statistics and clock uncertainty.

## What changed when both services could stop

| Reference minus candidate | Wins by at least 100 ms | Median paired lead, s | Guaranteed target lead |
|---|---:|---:|---:|
| Staged minus on demand | 512 | [7.374, 7.382] | >4 s |
| Mandatory endpoint minus on demand | 512 | [5.663, 5.671] | >4 s |
| Mandatory endpoint minus stopped reference | 512 | [5.456, 5.464] | >4 s |
| Stopped reference minus on demand | 419 | [0.166, 0.172] | Inconclusive |

The first three contrasts each exceeded the 100 ms margin in every observed group. In the first, the minimum observed adverse lead was 4,856,429,163 ns. The limit of over 4 s compares two marginal target times. It is not a lower bound on a future individual difference. The fourth contrast passed the majority test even after the correction, but both target intervals are (5, 8]. No gain at 97.725% is established for the tuned policy against the stopped reference. One comparison of the fixed initial choice against repeated adaptation on this tape gives the very same stopping length.

## Where the time went

These disjoint mean costs in seconds run from the same clock origin through receipt. The production column subtracts all timed reads from the concurrent interval. The stage totals telescope to elapsed time before rounding.

| Service | Launch | Startup | Source | Fit | Register | Reads | Produce and check | Deliver and exit | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| On demand | .383 | 1.324 | 1.175 | .169 | .007 | .725 | .220 | .084 | 4.087 |
| Staged | .383 | 1.324 | 9.262 | .156 | .006 | .014 | .400 | .030 | 11.577 |
| Stopped | .384 | 1.321 | 1.173 | .172 | .009 | .882 | .245 | .084 | 4.270 |
| Endpoint | .383 | 1.324 | 1.174 | .169 | .007 | 5.513 | 1.204 | .077 | 9.851 |

For on-demand delivery, mean authentication, numerical library startup and build times were 1.321, 0.261 and 0.140 s. Their overlap accounted for 0.401 s of duplicate duration. The source stage includes history conversion. The [stored comparison](packed-results.md) reports separate cold and amortized costs.

## Reproduce

For a [low-disk check](reproduce.md#check-original-recordings-without-expanded-slot-files) with the original recordings, run `./audit --recordings --colorado raw --node`. The verifier pipes the consumed prefixes directly to both readers and keeps no expanded slot files.

Run `./signed-check --node` with Python 3.10+ on POSIX and Node 18+. Omit `--node` for the standard-library audit. It pins the [full record](../results/ingest.json.gz) and [result](../results/ingest-summary.json), checks all deadlines, paired differences and decisions and exports independently checked count transcripts under `build/`. An [independent integer inversion](../scripts/family.py) checks both error allocations. The summary also includes all acceptance step functions. With the [original files](beacon.md) and numerical dependencies, run `./signed-check --source raw --node` to reauthenticate the source, refit each plan and check the packed prefixes. Replaying cannot reproduce clock readings or certify host integrity.
