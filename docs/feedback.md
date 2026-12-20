# Matching an outcome-dependent interruption process

What if a detector stops delivering clicks precisely when its preceding second scored well? The [earlier outage result](deadlines.md#a-controller-that-reacts-to-earlier-trials) covers a broad class of interruptions. It proves a worst-case separation. The following calculation compares the policies under **each common law** in a smaller family. The lower and upper bounds apply to the same distribution of settings, interruptions and responses.

~~~sh
./feedback-check
./feedback-check --cap 45
./feedback-check --profile math/delivery-example.json --json
~~~

Python 3.10+ suffices. The commands recompute the prerequisite probability bounds, including the local comparisons and short-sum corrections. JSON includes all 76 caps. Compare it with the [checked numerical results](../results/feedback.json). This is a post-evaluation theorem. The [paced replay](host-measurements.md) prompted the question. No throughput sample, detector timestamp, fitted trigger probability or simulated success indicator enters the proof.

## The controller

Choose an integer b between 0 and 75 before acquisition. In each second, choose the mode before the fresh settings. The choice may depend on the entire earlier record.

* An active second contains 250,000 independent draws from the [specified law](../paper/power.tex), conditionally on the past.
* An interrupted second has fresh settings and three zero responses in every slot. Score every one of them.
* Use at most b interrupted seconds. Until they are spent, a positive **gross** increment on the preceding active second forces the next second to be interrupted. The trigger requires the immediately preceding second to have been active. Other predictable interruptions are allowed.
* The trigger uses the fixed reference average, whichever test is evaluated. Apply the same rule to the same potential observations. It can be run to completion even on paths where a verifier has already stopped.

The [timing generator](../scripts/cadence.py) implements one such controller with b = 75, under a pseudorandom generator for the software test. Its last-minute guard alone does not force 75 interrupted seconds. If no positive second occurs it uses 60. The theorem assumes ideal draws. One generated file has one realization.

## Acquisition at matched success

Keep one attempt, conditional standard robustness 480, false acceptance at most 2⁻⁶⁴, target 97.725%, the same region and gates and the 240-second scheduled horizon. Add b seconds to the base deadlines below. The probability bounds round outwards and work simultaneously as inequalities for each parameter choice. Distinct deployments cannot all be tried under one risk allocation.

| Rule | Base deadline | At b = 75 | Success bound |
|---|---:|---:|---:|
| [Fixed average, 20 ms](../math/deadline-20ms.plan) | 144.40 | 219.40 | ≥ 97.7322279% |
| [Same average, one second](../math/deadline-1s.plan) | 144 | 219 | ≤ 97.7134108% |
| Same average, one second | 145 | 220 | ≥ 97.7422164% |
| Fixed average at 144 + b and 144.8 + b | 144.8 | 219.8 | ≥ 97.7337309% |
| Fixed average at any one preannounced endpoint | through 144.9 | through 219.9 | ≤ 97.7193741% |
| Any calibrated five-bit score | 139 | 214 | ≤ 97.7193741% |
| Any calibrated score with one disagreement value | 165 | 240 | ≤ 97.6523238% |

For this fixed average, whole-second looks need exactly 145 + b seconds. A 20 ms grid saves at least 0.60 s. Two preannounced opportunities suffice by 144.8 + b and a single opportunity cannot suffice. A shifted pair describes a calendar chosen in advance. It belongs to an 800 ms grid from zero only when aligned. The two executable comparison plans use 20 ms and 1 s throughout.

The classes impose both local expectation bounds, predictable choices and the full largest-slope debit as [defined in the paper](../paper/power.tex). They allow adaptive calibration. For b = 75 the constant-disagreement class misses the target through the entire 240 seconds. Its model acceptance quantile is infinite with that horizon. There is no finite speed ratio in that case. The more general [arbitrary-slot outage model](outages.md) requires no trigger. It gives sufficient deadlines of 219.84 and 221 s at b = 75, with a worst-case separation of at least 0.16 s.

## Avoiding selection on outcomes

Consider the first n active seconds on the underlying full tape. A one-second Berry–Esseen bound gives probability at least 0.720419936 of a strictly positive score increment. Use 0.72 for the calculation. If there are more than n active seconds by time n + b, all positive ones among the first n forced interruptions. There must be fewer than b positives. Bound the probability by a binomial lower tail at 74 for all b ≤ 75. It is below four parts in ten million at n = 142. Conditioning on using all b interruptions could change the law of the active observations.

1. For the class upper bound stop the comparison experiment just before it requests an extra active draw. Use the signed comparison on exactly n seconds of potential active draws, retaining even those never read. All fillers have a local law. The likelihood ratio on the enlarged space depends only on the full active tape. Pay for the probability of needing extra active draws separately.
2. For late sufficient looks, keep the full sum of b interrupted seconds and the indicated active observations on independent tapes. Apart from the shortage probability at 142 + b the required sums coincide with the actual ones. Apply the quadratic CDF bound to the independent variables before charging the exception.
3. For earlier one-second hits, adding the greatest positive prefix of the interruption tape to every active look can only increase success. The last-hit bound and a sharper negative-suffix bound control this larger event. For a single endpoint, use the signed sum of interruptions and convexity of the corrected lower CDF.

See the [typeset argument](../paper/feedback.tex), [rational calculation](../scripts/feedback.py) and [small-history and timing tests](../tests/test_feedback.py). The tests include examples where an otherwise fair first sign is certain after conditioning on exhaustion.

## Checked delivery under a specified service envelope

The [hypothetical profile](../math/delivery-example.json) assumes a joint probability of timing exceptions at most 50 parts per million per deployment. The probability comparisons tolerate at most 72,279 parts per billion under the displayed bounds. This exception applies to honest performance only. The security risk does not permit failed physical premises.

At b = 75, the assumed cold 20 ms delivery quantile is at most 224.514549 s. The reference quantile lies between 225.026995 and 225.190499 s. Across the 76 caps the guaranteed margins under these service assumptions are at least 512.447 ms cold and 557.447 ms warm. Startup overlaps reservation and loading as described in the [service model](delivery.md). The fixed design needs no online fit. The [measured host variability](host-measurements.md) does not establish these assumptions.

For the registered grids, block spacing including drift is an integer Δ in picoseconds. If A is the first upper arrival, p and q bound each producer and checker service, and P and C bound their readiness, the last checked block among K arrives at the end of a pipeline bounded by

~~~text
max(C + Kq,
    P + p + q + (K−1) max(p,q),
    A + p + q + (K−1) max(Δ,p,q)).
~~~

Add closure once. The three terms come from propagating checker readiness, producer readiness and the releases, respectively. After the first block each further interval can be spent on the slowest remaining stage. Unrolling both recurrences gives this expression even with backlog. The tests compare it with every individual arrival for each cap, plus cases dominated by a stage or by loading. A user profile with long service, large exception probability or uncertainty can lose the comparison. This cannot establish a physical deadline without independent timing and success evidence.
