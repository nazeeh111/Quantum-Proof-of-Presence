# Measured delivery on a 2017 NIST Bell recording

**Every cold pair cleared its registered five-second lead.** Allowing for both clocks, the averaged rule delivered at least **26.879770865 s earlier** than the corrected reference with valid stopping on all ten cold requests. On each pair this was a reduction of at least 15.88%. The smallest lead over the reference's own conservative input-release floor was 19.341951561 s. All five alternatives returned their expected checked certificates in each complete group.

![Cumulative delivery on the cold schedule and paired time differences for cold and unrestricted reads](../output/march-delivery.svg)

This is an end-to-end measurement of **software replay** on a shared arm64 Mac. We timed delivery from a common local request through separate process startup, packet release, conversion, fitting, registration, independent checking, publication, worker exit and receipt verification. The [original observations](march2017-results.md) are two-party NIST measurements with nominal cadence 100 kHz. The paced services gated raw reads at the illustrative verification rate of 250 kHz. They used synthetic challenge shares and copied one remote reply to both ports. No optical acquisition, remote return or inter-site latency was observed in this comparison.

## Matched alternatives

The [decision freeze](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/583aab40fc786c970c4505760bfc5614a264b7dc) preceded decoding of the evaluation suffix. The five outcomes were already known when we [specified the service comparison](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/229afaf37eb225f135f2958466350b6409540bc6). The host study started from a clean checkout of [the measurement revision](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/6bd97e951353f40fcc11f21ce8cf59b88c4c990d). It retains the five earlier plans, 2⁻⁶⁴ risk, pathwise 480-unit allowance, loss mapping, geometry and trust model. Each arm is a separate hypothetical one-attempt deployment. We never combine their chances of acceptance. The [later subpacket decisions](advance-results.md) did not enter this clock.

Ten groups use each schedule. Every launch rechecks and refits its own history. The 97.725% **empirical** quantile in a ten-group panel is rank ten, its maximum. A timeout has infinite time to acceptance. The table encloses each empirical rank in seconds, rounded out to milliseconds. Clock uncertainty allows the entire span of UTC and monotone readings, plus 1 ms and 100 parts per million of the greater reading on each end. The largest difference between those clocks was 3.324417 ms. This allowance is a measurement premise.

| Method | Test slots | Cold paced | History ready | Local disk |
|---|---:|---:|---:|---:|
| Corrected endpoint | 55,110,210 | [247.101, 247.154] | [238.310, ∞] | [269.820, 269.878] |
| Corrected reference with early looks | 37,000,000 | [177.357, 177.396] | [193.165, ∞] | [209.623, 209.669] |
| Tuned common score | 35,000,000 | [170.065, 170.103] | [186.613, ∞] | [208.954, 209.000] |
| Adaptive average | 29,750,000 | [148.607, 148.641] | [138.542, ∞] | [197.696, 197.740] |
| Locked initial average | 29,750,000 | [153.396, 153.430] | [138.336, ∞] | [202.670, 202.715] |

There were 30 groups, 149 retained receipts and zero verified statistical timeouts. Enrollment 12 was interrupted by a host shutdown before the ready-history endpoint receipt. All five arms count as unknown for that group, including the four partial receipts. We did not retry the enrollment. All upper rank limits in that panel are consequently infinite.

## What survived the comparisons

The columns count definite paired leads of the adaptive average after widening the clocks. Parentheses give the smallest lead lower limit over complete pairs, in seconds, rounded down. A negative lower limit means the pair failed to establish a lead. All such pairs here favored the other method even after widening.

| Other procedure | Cold paced, 10 | History ready, 9 complete + 1 unknown | Unrestricted disk, 10 |
|---|---:|---:|---:|
| Endpoint | 10 (+96.290) | 9 (+93.413) | 10 (+7.002) |
| Validly stopped reference | 10 (+26.879) | 9 (+18.217) | 8 (−4.587) |
| Tuned common score | 10 (+17.309) | 9 (+7.023) | 8 (−4.725) |
| Locked initial average | 4 (−1.667) | 4 (−5.779) | 4 (−15.723) |

**No repeated-adaptation gain was demonstrated.** The adaptive selector never changed tables on this recording. Locking the first average reproduced all the same stopping lengths and charged scores. The data support a gain against the constant-disagreement reference under the specified release schedule. Repeated score selection is no explanation for that gain.

**Unrestricted software speed was variable.** Without the release clock the averaged service lost twice to the stopped reference. The worst loss is in [4.567, 4.587] s. These measurements cannot predict speed on another machine or workload. Splitting descriptively at the interruption, mean disk-only duration fell from 140.099 to 40.212 s for the adaptive average and 160.462 to 43.034 s for the stopped reference. We did not control background load or caches. The cold primary comparisons passed on both sides of the interruption.

## Elapsed cost, counted once

Group means in monotone seconds are shown below. Cold calibration consumes five million slots, with 20 s of release time overlapping launch and setup. The test has its own 119 or 148 full packets for the two stopped methods. History ready omits the imposed 20 s release wait. Local disk imposes no wait. The wait columns include scheduler delays. Calibration and test I/O include reading and hashing. Processing includes conversion. The residual covers gaps between calls, local interprocess work, score updates and all waiting through checked publication. Receipt includes exit and controller validation. Individual rows are rounded independently.

| Service | Launch | Calibration wait | Read and decode history | Fit | Register and join | Test wait | Read and decode test | Residual | Receipt | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cold stopped | 11.725 | 8.105 | 4.838 | 2.456 | 0.902 | 109.171 | 21.505 | 10.855 | 2.634 | 172.191 |
| Cold average | 11.960 | 7.829 | 5.482 | 3.045 | 1.654 | 82.787 | 16.700 | 11.472 | 2.372 | 143.300 |
| Ready stopped | 12.103 | 0.007 | 6.883 | 1.837 | 1.215 | 90.088 | 26.227 | 13.796 | 4.978 | 157.134 |
| Ready average | 12.320 | 0.001 | 6.618 | 3.046 | 0.694 | 65.719 | 22.585 | 12.361 | 2.711 | 126.055 |
| Disk stopped | 14.448 | 0.000 | 7.300 | 2.655 | 3.208 | 0.020 | 44.974 | 14.840 | 2.560 | 90.005 |
| Disk average | 14.165 | 0.002 | 5.997 | 2.906 | 3.301 | 0.086 | 37.435 | 13.867 | 2.408 | 80.167 |

The average's cold compiler work lasted 4.467 s on average and intersected the calibration interval by 1.019 s. Both are already included. [Provisioning the digest index](march-arrival.md) took a further 18.412 s in one separate measurement starting with the original local binaries. The index is bundled, so its rebuild is outside the primary service. With a newly rebuilt index charged serially at that observed cost, add 18.412 s per single use or 0.576 s per use across 32 replays. These are allocations and cannot substitute for a fresh clock study. None of the panels includes the original download or instrument preparation.

## Statistical claim and audit

Under the [predeclared dependence model](march-arrival-design.md), the joint probability of ten primary successes and a mean conditional primary probability at most one half is at most **1/1,024**. This is the sole inferential claim for this experiment. The primary event requires both services to deliver and the averaged service's upper receipt bound to precede both lower reference times by at least **five seconds**. The observed minimum of 26.879770865 s is descriptive. The two larger separations, the locked comparison and all other scheduling contrasts are also descriptive. Ten repetitions cannot establish 97.725% population delivery, and a single known tape cannot estimate physical honest success. Replay gives no security bound.

```sh
./arrival-check
python3 -I scripts/march_calendar.py --csv build/march-steps.csv
```

The first command reads the [gzip archive](../results/march-arrival.json.gz), reconstructs the [full report](../results/march-arrival.json), and cross-checks all packet floors, clock intervals, stage sums, acceptance curves and margins with [a separate reader](../scripts/march_figure.py). No service is launched. Choose a fresh CSV path whose parent exists. Add `--source raw/midas-2017` to the first command to verify the ten original 8 March files too. An independent review recomputed the results from the archived times. Those checks cannot authenticate the host clocks. See the [implementation and excluded engineering controls](march-arrival.md) for a fresh replay.
