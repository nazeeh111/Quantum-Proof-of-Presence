# A measured gain for the archived circuit service

On one shared arm64 computer, both early checks delivered independently checked answers earlier than the mandatory endpoint at the 97.725% target. Changing the charge between the two early checks gave **no resolved timing advantage** at that target. A shorter required prefix in [the scheduler calculation](grouped-results.md) and a faster actual receipt are separate findings.

The [preregistered experiment](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/4d452b2d944d6ca16c8deeae80b5047b510238df) uses four prerecorded setting lists, a reproducible hypothetical order and a copied return. Only the computer service is timed. It includes request setup, challenge construction, fetching the required responses from memory, recording the raw prefix, publishing, independent checking and reading the certificate back. The stored run inserts no waits. The paced run enforces a 27 ms link and 500-slot packet releases every 2 ms on the real clock. Work overlaps those waits. No rate, distance, fresh random choices or two-return behavior of the original device was measured. The [frozen scoring comparison](grouped-design.md) fixes the nominal spacetime gates, test slots, factor on every agreement, one attempt at 2⁻⁶⁴ and the full 480-unit budget. The two setting-wise services differ only in when a hit can be declared.

## Time in milliseconds

The first interval in each row brackets the empirical acceptance quantile at rank 2,002 of all 2,048 warm requests. Endpoints are rounded outward. The second covers the quantile of the average conditional receipt distributions on the registered workload. Its left endpoint is open. All six latter intervals use the [same 95% simultaneous guarantee](conditional-monitors.md), conditional on valid timing enclosures and complete enrollment. The third column of intervals uses the [stricter common budget](family-check.md) for the five study families. None is a prediction for the next machine.

| Warm service | Empirical | Conditional, registered | Conditional, stricter | Median CPU, complete requests |
|---|---:|---:|---:|---:|
| Stored, averaged | [564.65, 574.15] | (455, 924] | (455, 924] | 9.79 |
| Stored, setting-wise | [635.38, 649.47] | (512, 1,040] | (512, 1,040] | 11.74 |
| Stored, endpoint | [1,782.53, 1,812.45] | (1,317, 2,376] | (1,317, 2,376] | 34.00 |
| Paced, averaged | [744.23, 751.96] | (576, 1,040] | (576, 1,040] | 11.33 |
| Paced, setting-wise | [851.07, 854.18] | (648, 1,170] | (648, 1,170] | 13.60 |
| Paced, endpoint | [1,941.86, 1,944.41] | (1,482, 2,376] | (1,482, 2,673] | 37.50 |

For example, the stored averaged upper endpoint is 924 ms and the stored endpoint's strict lower limit is 1,317 ms. The saved time therefore exceeds 393 ms. On the paced service the analogous strict lead is 442 ms. Holding the score and charge unchanged, allowing the setting-wise rule to stop early saves more than **277 ms stored and 312 ms paced**. Every contrast includes the cost of checking the actual consumed prefix. There is no timing claim about a new physical experiment.

## Paired observations

The following medians of the within-request lead use only the 2,047 complete warm requests, all successful. Each row of three counts partitions the complete cases according to the direction after accounting for both clock bounds. This is a description of the paired records, with no confidence guarantee. It has a different meaning from a difference of marginal quantiles.

| Candidate relative to comparator | Certainly earlier | Unresolved direction | Certainly later | Median lead, ms |
|---|---:|---:|---:|---:|
| Stored average vs endpoint | 1,916 | 3 | 128 | [313.18, 317.26] |
| Stored setting-wise vs endpoint | 1,868 | 6 | 173 | [284.44, 288.52] |
| Stored average vs setting-wise | 1,099 | 283 | 665 | [0.71, 4.73] |
| Paced average vs endpoint | 1,930 | 3 | 114 | [305.17, 309.27] |
| Paced setting-wise vs endpoint | 1,887 | 4 | 156 | [273.42, 277.54] |
| Paced average vs setting-wise | 1,282 | 17 | 748 | [18.94, 23.01] |

Median consumption was 12,500, 15,500 and 60,000 slots for the average, setting-wise and mandatory endpoint. Triggering sooner sometimes led to a later receipt. Clock disagreement reached about 94 ms for one warm service. Every observation uses both readings with additional outward padding, including these large discrepancies. The 1 ms plus 100 ppm padding is an assumption, not an independent measurement of drift.

## Cold starts, interruptions and workload

Process interruption retired warm index 1,443 and cold index 4 (global 2,052, zero-based). Each contributes [0,∞] to acceptance on every arm. Neither was reassigned. Complete groups had zero timeouts. A full recheck reconstructed 12,324 prefixes, including both clocks for each of the three services. The [saved report](../results/grouped-stats.json) includes the three controller sessions. The two warm preloads took 1.139221667 s together, or at most 556,261 ns per warm request if shared over all 2,048 uses of one implementation. No preparation cost is subtracted from the measured service.

Cold delivery includes process launch, reading all files and exit. In the seven complete groups, median stored times were 6.757, 9.521 and 7.758 s in the same arm order. Median paced times were 9.412, 9.031 and 9.797 s. The eighth group's absence leaves **every cold target upper bound infinite** at rank eight. No cold comparison qualifies. OS caches were uncontrolled.

Times varied sharply between sessions. In a descriptive split at the two warm session starts, stored average empirical quantiles were [384.97, 389.14] and [889.22, 891.40] ms. For the corresponding endpoint they were [769.70, 773.61] and [2,266.60, 2,269.07] ms. The ordering also survived separate splits by which service was dispatched first. Scheduling and process contention affect the size of a difference. The design cannot isolate their causal contributions.

## Recheck

Run `./group-check` for the pinned arithmetic and clock checks. Run `./group-check --fetch --examples-only --export build/first` for the twelve source examples with an export of the first three. Run `./group-check --fetch --full --workers 3` for complete recomputation. The latter requires a C11 compiler and Node. Use `python3 -I scripts/grouped_audit.py --csv build/group-steps.csv` for every empirical step. The first-hit analysis in [the numerical refinement](grouped-joint.md) is conditional on a hypothetical random scheduler. Its collective probability bounds are distinct from the clock intervals.
