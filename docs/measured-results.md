# When did the checked answer arrive?

[Open the offline comparison](../output/delivery.html) · [Check the records](checking-times.md) · [Inspect the exact totals](../results/measured.json)

**The strongest result is a speedup in replay software.** Starting with five signed Colorado files on disk, the concurrent services returned the same checked answer. For the 97.725% delivery target the simultaneous time intervals were (5, 8] seconds for on-demand conversion and (12, 18] seconds for full staging. Both services imported their dependencies, verified the source, compiled a counter, calibrated, registered, scored, checked and returned. This conclusion survives a single 5% error budget across seven studies.

**The comparison with valid early stopping is harder.** In that same workload the stopped reconstruction and the tuned stream both had target times in (5, 8] seconds. The data support a majority of paired wins and leave the target-time ordering unresolved. Neither repeating an old tape nor waiting for a modeled release creates new quantum trials.

## What was held fixed?

Each within-study comparison uses a common input and setting order, geometry, example window, timing assumptions and alternative one-attempt deployments at risk 2⁻⁶⁴ with 480 units of conditional standard robustness. The controls differ in their permitted looks, scoring or implementation as specified. No certificate is chosen by racing several tests. The position claim would need separately established timing, geometry, acquisition and resource facts.

The study target is the inverse at 3909/4000 of the average of conditional delivery probabilities, in the prescribed observation order. This is a property of that workload. Times include measured host delays. A timeout never accepts. Interrupted assignments count as unknown for every alternative. The [observable-history proof](conditional-monitors.md) allows dependence and drift. A paired lead, a difference of marginal quantiles and a majority of wins are three different questions.

| Study and workload | Enrolled | Outcome with one 5% budget across all seven |
|---|---:|---|
| [Calibration already available](paired-results.md), simulated | 144 | Inconclusive. Retuning and locking tied on all 142 complete stopping decisions. |
| [Fixed scores](fixed-design.md), simulated | 304 | Neither comparison passed. Six interruptions and one timeout remain. |
| [Stored endpoint](packed-results.md), two-party | 608 | The one-pass checker kept its paired majority. Its registered 20% target-time finding did not survive this correction. |
| [Grouped shots](grouped-timing.md), replay | 2,048 warm | With paced or stored input, both early rules beat the mandatory endpoint. No supported ordering of the two early rules. |
| [Fresh calibration](cold-design.md), simulated | 544 | Inconclusive even with the original allowance. The empirical target has no finite upper endpoint. |
| [Signed files](ingest-results.md), concurrent replay | 512 | Streaming beat full staging. Early stopping also beat the mandatory endpoint. |
| [Signed files](serial-results.md), sequential replay | 1,152 | Overlap beat waiting by at least 100 ms on 1,096 assignments. Versus the stopped reference it did so on 709. Both majorities passed. Neither paired target passed. |

The grouped shots have separate setting lists. Their common chronological order is unobserved. The Colorado transfers split one setting in software and copy one return into two fields. Neither format supplies the two physical replies and independent spacetime evidence of a position trial.

The [seven-family adjustment](serial-design.md#inference) allocates 1/140 to each study, dividing each original test allocation by seven. The 1,348 tests include all prespecified directions, deadline grids and looks covered by the monitors. The original [five and six study analyses](family-check.md) remain available. This sensitivity comparison was planned after earlier studies began. It gives no license to choose a favorable family or enlarge it repeatedly. Reading all seven original 95% reports together gives only a 65% coverage guarantee by addition. Other timing experiments, including the March recording and the ETH archive, are outside this adjustment.

## What changed with a new ten-minute history?

The [frozen procedure](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/8a5ef0884950c3eb459141e0e346e83615af4526) used separate pseudorandom streams by index and phase. Eight lanes shared one arm64 machine. Each request waited for 600 one-second calibration packets before fitting. Three workers could begin importing during the last ten seconds. The history earned zero evidence. Every scored packet was selected predictably and released no earlier than its authorization plus the scheduled acquisition time and a 27 ms link delay. All three services used the streaming checker.

There were **511 complete requests**, all with three checked crossings and no calibration fallback. The other 33 remain unknown. The empirical target needs rank 532, so none of the three upper times is finite. Lower bounds are 753.764 s for the tuned average, 819.492 s for the stopped reconstruction and 859.361 s for its mandatory endpoint. Subtracting those three lower bounds cannot establish any gain.

| Elapsed seconds | Tuned average | Stopped reference | Mandatory endpoint |
|---:|---:|---:|---:|
| 690 | 4–37 | 0–33 | 0–33 |
| 720 | 259–300 | 0–33 | 0–33 |
| 750 | 483–526 | 5–38 | 0–33 |
| 773 | 502–543 | 138–174 | 0–33 |
| 805 | 509–544 | 434–478 | 0–33 |
| 835 | 509–544 | 498–541 | 0–33 |
| 901 | 509–544 | 508–544 | 499–543 |

Entries are certain through possible acceptances out of 544, inclusive. The registered conjunction asks for the average by 773 s and both references by 901 s. It has 498 certain successes. The disjunction of possible stopped receipt by 805 s or endpoint receipt by 835 s holds 478 times. The within-family simultaneous bounds are 0.858866 from below and 0.924732 from above respectively. Only the latter clears its criterion. Under the seven-study adjustment the requirements are at least 542 and at most 517 respectively.

### Cost accounting

All entries below are means in seconds over the 511 complete assignments. The receipt column includes the wait for the history and all subsequent service through receipt. The last columns describe concurrent work and subsequent exit. They must not be added to the total.

| Policy | To checked receipt, monotone | Scheduled test wait including link | Launch overlap with history | CPU including collector | Exit after receipt |
|---|---:|---:|---:|---:|---:|
| Tuned average | 720.126 | 116.894 | 4.253 | 1.395 | 1.444 |
| Stopped | 784.288 | 181.546 | 4.216 | 1.593 | 1.396 |
| Endpoint | 842.892 | 240.027 | 4.322 | 1.792 | 1.428 |

The shared calibration budget includes 600 s of release time and 27 ms of imposed communication. Measured completion ran another 34 ms late on average. The CPU column charges each alternative the full shared collector cost of 0.575 CPU seconds. The test-tape generator is experimental infrastructure and ran before the clock. The campaign counter build cost 0.667 s once, or at most 1.226 ms per enrolled request if shared equally. Replacing the calibrated history on the earlier 144-input clock with a 600-second delay is a separate [projection](checking-times.md). That projection cannot predict the interruptions or workload of fresh service.

## How fragile are the clock intervals?

Run `python3 -I scripts/receipt_clocks.py --sensitivity`. This reader uses the Python standard library and the compressed records directly. It independently reproduces all 44,971 time steps in 15 panels, including every timeout and partial group. It also reports a retrospective check in which **any difference exceeding one second between UTC and monotone elapsed readings makes the entire group unknown**. It keeps the original denominator. This extra diagnostic has no separate confidence allocation.

* In the fixed study, request 177 had discrepancies near 72.4 s. After widening, no arm has a finite empirical upper target time.
* In fresh calibration the affected indices were 193–200, 476, 482 and 483. The largest absolute difference exceeded 1,035 s. The three empirical upper times were already unbounded.
* In sequential signed replay the affected groups were 206 and 463. After widening, the tuned overlap interval becomes [56.540, 61.826] s. Waiting gives [73.783, 78.421] s. The stopped reference gives [60.345, 65.355] s. The empirical lead over waiting survives, while the small lead over the reference vanishes.
* The concurrent signed comparison had no such discrepancy. Its observed clock differences were below 1 ms.

The original analysis always spans both clocks with a further 1 ms plus 100 ppm allowance on each side. The diagnostic does not establish a cause, an error bound on either clock, or protection from a shared clock error. A laboratory must authenticate the event clocks separately.
