# Scheduling authentication and calibration on signed recordings

**The overlap schedule improved typical latency. The 97.725% lead was inconclusive.** The closed [1,152-group calendar](serial-design.md) compared three services in sequence on a shared arm64 machine. One worker was alive at a time in this experiment. The order was fixed before launch. There was no artificial delay. All compressed files were already local. Other studies and unrelated machine load could interfere.

Each service independently verifies the 27 signatures and five file commitments, compiles a fresh counter, validates and decodes the history, fits, registers, reads test data on demand, issues and independently checks, publishes, exits and returns. Waiting for the full verification before calibration and allowing a private provisional fit during verification deliver identical tuned certificates. **Neither can touch the test data until authentication succeeds.** The stopped reference uses the overlapping schedule. Comparing the first two isolates a scheduling change, while comparison with the reference also changes the score.

All use the [same Colorado input](beacon.md), scoring geometry and trust, one attempt at 2⁻⁶⁴ and 480 units of total conditional standard robustness. One two-party reply is copied and the setting shares are synthetic. The tuned workers require 5.75 million test slots and the stopped reference 7.75 million. The comparison covers cold local service delivery after staging the input. It measures neither remote links nor physical acquisition.

## What closed

Every completed group delivered all three expected certificates. There were **1,146 complete groups** and no observed statistical timeouts. Groups 58, 343, 373, 466, 1,057 and 1,083 were interrupted. We kept partial receipts but assigned every arm the full unknown interval [0, infinity] for each such group. There were no replacements. See the [handoff](serial-recovery.md) and [diagnostic records](delivery-interruptions.md).

| Service | Median monotone cost among completed groups (s) | Empirical 97.725% time, rank 1,126 (s) | Registered simultaneous interval (s) |
|---|---:|---:|---:|
| Tuned, overlap | 20.030 | [56.540283197, 60.204373736] | (30, 120] |
| Tuned, wait | 27.450 | [73.783358004, 78.420531169] | (60, 120] |
| Stopped reference | 21.463 | [60.345483222, 64.649599214] | (30, infinity] |

Subtracting empirical rank intervals gives **13.578984268 to 21.880247972 s** against waiting and **0.141109486 to 8.109316017 s** against the stopped reference. These margins include both clocks, the 1 ms plus 100 ppm widening and missing groups. They are descriptive and do not clear the registered marginal criterion. Under the seven-study allocation none of these three upper confidence limits is finite. Six missing groups and one further unavailable-by-120-s delivery already leave the overlap service short of its seven-study threshold of 1,146.

### Paired leads

The event requires a lead of **at least 100 ms**, after both clock envelopes and with both services crossing. The [observable-history test](conditional-monitors.md) uses every enrollment and permits correlated service times and changes of load. It targets the average of the conditional probabilities along encountered histories. The paired median below is across the 1,146 complete comparisons.

| Alternative compared with overlap | Certain 100 ms wins for overlap | Paired median lead (s) | Above 50% | Above 97.725% |
|---|---:|---:|---|---|
| Wait | 1,096 / 1,152 | [6.476096240, 6.493710555] | Supported | Inconclusive |
| Stopped reference | 709 / 1,152 | [0.806688314, 0.819185144] | Supported | Inconclusive |

The [independent clock reader](../scripts/receipt_clocks.py) also computes the lower median over **all 1,152 assignments**. Give each of the six unknown differences the interval [−∞,∞]. For rank 576, take ranks 570 and 576 of the finite lower and upper ends. The resulting intervals are [6.444811783, 6.522474293] s against waiting and [0.792577175, 0.831932096] s against the stopped reference. These are descriptive. Run `python3 -I scripts/receipt_clocks.py --sensitivity` to check both denominators.

The registered count cutoffs are 684 and 1,143 respectively. With the error allowance divided among seven schedules they rise to 687 and 1,144. Both majority results survive. Even granting every unresolved group a win could not reach the paired probability target. The 418 tests include both directions on each of 69 grid times for three services and two paired tests per comparator. No independence approximation enters these decisions.

### Acceptance against wall time

Each entry gives counts from certain to possible by the indicated elapsed second, always out of 1,152. The registered grid skips from 30 to 60 to 120 seconds. The 75-second row is descriptive.

| Seconds | Tuned, overlap | Tuned, wait | Stopped reference |
|---:|---:|---:|---:|
| 10 | 121–127 | 104–110 | 117–123 |
| 20 | 569–575 | 336–343 | 516–522 |
| 30 | 866–872 | 653–660 | 822–828 |
| 60 | 1,125–1,131 | 1,086–1,094 | 1,119–1,125 |
| 75 | 1,136–1,142 | 1,122–1,130 | 1,133–1,139 |

For group 463 the wait-service UTC duration exceeded the monotone reading by about 1,035 s. The analysis retained the full disagreement. At 60 s the overlap service is one certain delivery short of attaining empirical rank 1,126 by that time.

## Mean elapsed cost on complete groups

Seconds below are monotone wall times. Rounding is per cell. Packet reads include their decoding. Checking and local communication can overlap the producer. The stage totals count the overlap once.

| Disjoint stage | Overlap | Wait | Reference |
|---|---:|---:|---:|
| Dispatch to entry | 2.203 | 2.188 | 2.192 |
| Through numerical library readiness | 1.406 | 1.416 | 1.375 |
| Wait before history | <0.001 | 8.160 | <0.001 |
| Process history | 9.309 | 8.983 | 9.373 |
| Fit | 1.234 | 1.256 | 1.226 |
| Remaining join | 0.131 | 0.032 | 0.151 |
| Register | 0.399 | 0.412 | 0.408 |
| Read packets | 5.109 | 5.145 | 6.297 |
| Issuance and checking outside reads | 1.710 | 1.711 | 1.721 |
| Publication through exit and receipt | 1.397 | 1.427 | 1.514 |
| **Total** | **22.898** | **30.729** | **24.257** |

Signature verification averaged 9.676, 9.511 and 9.803 s respectively. Compilation averaged 2.172, 2.076 and 2.190 s. These times are already included. Authentication overlapped calibration and fitting by 8.221, 0 and 8.356 seconds on average. The lower medians by first, second or third launch were 20.044, 19.739, 20.586 s for overlap, 27.178, 27.372, 27.794 s for wait, and 21.842, 21.542, 21.263 s for the reference.

These are fresh processes with uncontrolled shared caches. There is no empirical amortized series for this specific schedule. The [provisioned-input](packed-results.md) and [full-staging comparison](ingest-results.md) answer separate questions. A trusted preauthenticated feed would change both admission and cost.

## Verification

Use the [compressed records](../results/serial.json.gz), [derived steps](../results/serial-summary.json) and the following read-only commands. Supply `--source raw` on the first command for local original-file verification. Reanalysis cannot independently authenticate the local time source.

~~~sh
python3 -I scripts/serial_clock.py --combined
python3 -I scripts/lost_pipe.py serial
python3 -I scripts/retired.py serial
python3 -I scripts/undelivered.py serial
~~~
