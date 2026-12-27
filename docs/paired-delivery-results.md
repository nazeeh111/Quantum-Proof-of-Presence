# Delivery of the completed score on the March tape

**The registered test failed at the second look.** We observed 277 qualifying pairs in 280 assignments. The empirical 97.725% delivery quantile was **25.950 to 33.523 seconds earlier** for the completed score, with the exact bounds below. This result describes the measured workload. It cannot establish the target probability for an additional request.

The [design](paired-delivery-design.md) and [two services](paired-service.md) precede these observations. Both use one attempt at risk 2⁻⁶⁴ and the same 480 units of total conditional standard robustness. Ten original NIST files from 8 March 2017, the timing and geometry assumptions, verifier trust, gated losses, 5 million calibration slots and independent receipt requirement are held fixed. The original 2017 apparatus supplied two-party data at a nominal 100 kHz. The release schedule here is imposed at 250 kHz. It includes no remote link. The compared algorithms are separate deployments. Pooling their positive outcomes would change the test.

## Cold requests

The timer starts before both processes. Each reads the calibration, refits, registers, receives a sequence of whole test packets, publishes its independently checked result and returns to the controller. The host, original files, code and authenticated packet index are provisioned in advance. Each request pays for fresh processes. Previously cached filesystem contents and unrelated host activity are uncontrolled. No time was measured for first installation or a new physical survey.

| Alternative | Scored | Charged test packets | First possible release | Checked crossings | Empirical rank 274, seconds |
|---|---:|---:|---:|---:|---:|
| Completed | 29,499,402 | 118 | 138 s | 279 | [145.057620895, 149.645142918] |
| Stopped reference | 37,000,000 | 148 | 168 s | 279 | [175.596141252, 178.580356150] |

The last 598 buffered observations save no release time. We found zero observed statistical timeouts and one interruption on each arm. For every receipt take the interval spanned by the monotone and UTC durations and enlarge it on each side by 1 ms plus 100 ppm of the larger reading. Use [0, infinity] for the unresolved assignment. Subtracting marginal rank intervals yields [25.950998334, 33.522735255] seconds. These endpoints use different requests. On paired requests, 278 improvements were certain, one pair had overlapping clock intervals, and one was unknown.

### Earlier than the reference could read its final packet

Even with no reference computation, its last required packet reaches the imposed release gate at 168 s. Allowing the stated 1 ms and 100 ppm error on that release gives a floor of 167.9822 s. The candidate delivery upper endpoint was strictly earlier in **278 of 280** requests. At rank 274 the lead over this floor was at least **18.337057082 s**. This separate comparison needs the first-read gate, bounded release clock and the reference's original fixed decision on this tape. It gives no credit for a slower reference implementation. A reference allowed to consult the future tape would violate the release rule.

## Why the test stopped

At 180 groups there were two misses, versus the required zero. By 280 there were three, versus an allowance of one. Qualification even at 348 would require at most two misses. The rule therefore closed at 280 for futility. The registered error bounds over all three looks sum to 0.049274447032. They control false inference about the encountered service histories. They do not turn this negative finding into a positive lower confidence bound. Of 140 requests in each launch order, 139 qualified with the completed service starting first and 138 with the reference first.

* In group 29 both wall-clock readings exceeded the monotone durations by about 1,035 seconds. The monotone values of 139.541 and 171.586 s would hide this failure. No cause is assigned to the discrepancy.
* In [group 31](delivery-interruptions.md) both services had pending certificates but no checked delivery. Both retained results remain unknown even after successful offline verification.
* In group 270 the candidate was published at 141.722067833 s. Receipt came at 164.168866125 s on the monotone clock and 164.172989 s on UTC. Using publication or stopping at the acquisition deadline would have hidden this failure.

## Retrospective sensitivity analysis of conditional delivery

Counts below include all 280 assignments. An interval such as 277–279 means 277 certain receipts and at most 279 possible receipts by that second. The [supplementary bands](march-supplement.md) are rounded outward in millionths and cover the specified family for fixed rules. This secondary calculation was written after observing this workload and confers no new confirmatory status.

| Second | Completed count | Stopped count | Completed band | Stopped band |
|---:|---:|---:|---:|---:|
| 140 | 109–117 | 0–1 | [0.232959, 0.594067] | [0, 0.057177] |
| 150 | 274–276 | 0–1 | [0.900363, 1] | [0, 0.057177] |
| 160 | 277–279 | 0–1 | [0.923027, 1] | [0, 0.057177] |
| 170 | 278–280 | 104–107 | [0.932876, 1] | [0.218720, 0.557815] |
| 180 | 278–280 | 274–276 | [0.932876, 1] | [0.900363, 1] |
| 300 | 278–280 | 278–280 | [0.932876, 1] | [0.932876, 1] |

## Cost attribution

The entries are descriptive means over 279 delivered pairs, in monotone seconds. They exclude the interruption and use no clock correction. Separately rounded components need not sum to the rounded total. Qualifying requests were never selected for these means.

| Nonoverlapping interval | Completed | Stopped |
|---|---:|---:|
| Request to first calibration read request | 5.134 | 5.323 |
| Calibration waits | 13.188 | 12.952 |
| Calibration I/O | 0.454 | 0.430 |
| Calibration decoding | 1.401 | 1.459 |
| Fit | 1.523 | 1.467 |
| Registration | 0.591 | 0.629 |
| Test waits | 83.620 | 132.529 |
| Test I/O | 1.433 | 1.575 |
| Test decoding | 4.993 | 5.723 |
| Other streaming work and gaps through publication | 26.577 | 6.832 |
| Publication to checked receipt | 1.861 | 1.966 |
| **Request to receipt** | **140.775** | **170.885** |

The stopped service compiled its counter in 2.629 s on average, including 0.918 s overlapping calibration. These times already lie within the request. Checking, communication and scheduler delays can overlap reads. The residual cannot be interpreted as pure verification CPU time. The completed service uses a separate integer implementation. Any advantage beyond the scheduled release gap need not arise from the score. The earlier [cold, history-ready and unrestricted comparisons](march-delivery.md) cover different policies. No amortized completed-score benchmark is inferred from them.

## Recheck

Use Python 3.10+ in a checkout. Both commands work offline. The second reader imports only the Python standard library. It compares all timeline sums, exact decision identities, the full last packet gate, all acceptance counts, marginal ranks, paired intervals, the closure rule and error bounds. The CSV path must be new.

~~~sh
python3 -I scripts/delivery_calendar.py
python3 -I scripts/lost_pipe.py paired
python3 -I scripts/march_ledger.py --study paired-delivery --csv completed-second.csv
~~~

The [original released clock records](../results/paired-delivery.json.gz) and [full nanosecond steps](../results/paired-delivery.json) contain no raw optical inputs. For the original-file and stopping checks see the [recorded-input guide](paired-service.md#commands).
