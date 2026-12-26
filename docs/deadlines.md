# What can be guaranteed by a deadline?

Fix one registered attempt, total conditional standard robustness 480, risk 2⁻⁶⁴, target 97.725%, 60 million scheduled slots, 250,000 slots per second, and the same survey and timing assumptions. Count acquisition only. The results below use a specified model for honest outputs. Soundness against adaptive null behavior follows separately from the [stopping proof](soundness.md).

## Independent active slots

| Question under the specified law | Deadline | Outward success bound |
|---|---:|---:|
| Can the new fixed average attain the target with whole-second looks? | 145 s | ≥ 97.7436760% |
| What if the original 65% shrinkage factor is retained? | 146 s | ≥ 98.0173459% |
| Can any calibrated score with a common value for all disagreements attain it? | 165 s | ≤ 97.6523237% |
| Can any calibrated score in the larger five-bit class attain it? | 139 s | ≤ 97.7191759% |
| Can prior looks at 50 ms spacing and ten final setting pairs reach it? | 143 s | ≥ 97.7397713% |

With whole-second looks the ordinary fixed average attains the target by 145 seconds, giving at least 21 seconds of separation. The fine grid below gives more than 20.60 seconds. A [single decision](rank-budget.md) reserving one pair at 144 seconds achieves a lower bound of 0.977277154439 from the [checked 144-second calculation](../results/setting-finish.json).

Combining [earlier checks with ten reserved pairs](late-grid.md) narrows the earliest integer deadline for the larger class to **140–143 seconds**. The common-disagreement class needs at least 166. This gives **at least 23 seconds** of separation for integer deadlines, and more than 22 seconds for arbitrary deadlines. The 143-second schedule permits checks within a second. The optimum over the full adaptive class remains open.

These are statements about the classes defined in the [paper](../output/pdf/bell-position.pdf). A table is chosen before each trial, may change arbitrarily using prior observations, and must have expected value between 1 − c and 1 for every deterministic local assignment under uniform settings. The procedure may accept only after crossing the threshold with the full 480 times the largest slope used so far deducted. The larger class permits a distinct score for each measured five-bit symbol. The restricted class assigns a single score to all disagreements within the current trial. The comparison covers arbitrary predictable calibration, private randomness and stopping within those requirements. It makes no assertion about protocols outside these classes.

The original [Berry–Esseen argument](power.md) used a smaller set of numerical tools and provided the 147 versus 164 second comparison. Both proofs remain reproducible. The second row of the table shows the improvement in the sufficient deadline from a sharper calculation alone. No such comparison proves that the original factor fails at 145 seconds.

## Changing only the decision times

Keep the same fixed averaged table, threshold and full allowance at every look. A crossing persists as a decision even if the score later falls back. On the specified independent honest law, counting these earlier hits makes a provable difference.

| Registered plan or schedule | Looks by deadline | Acquisition deadline | Bound on success |
|---|---:|---:|---:|
| [20 ms](../math/deadline-20ms.plan) | 7,220 | 144.40 s | ≥ 97.7371297% |
| [800 ms](../math/looks-800ms.plan) | 181 | 144.80 s | ≥ 97.7360836% |
| [1 second](../math/deadline-1s.plan) | 144 | 144.00 s | ≤ 97.7038513% |
| Same one-second plan | 145 | 145.00 s | ≥ 97.7436760% |
| [2,415 ms](../math/looks-2415ms.plan) | 60 | 144.90 s | ≥ 97.7330912% |
| Any one preannounced endpoint | 1 | At or before 144.90 s | ≤ 97.7184746% |

The 20 ms schedule certifies at least a 0.60 s acquisition saving against whole-second monitoring of this score. Its proof counts only the last 101 looks in the tabled interval. At 144.40 seconds the probability of a fine-grid crossing followed by an endpoint below the gate is at least 0.000186551. This is a bound on a probability difference, separate from a time difference.

**Two checks suffice and one cannot suffice by 144.80 s.** Two looks at 144.00 and 144.80 seconds attain the second row. A pair at 142.485 and 144.900 seconds suffices for the fifth. These are acceptance opportunities on cumulative prefixes of a single run. They require all intervening slots. The supplied plans are uniform calendars containing the two opportunities and continuing to 240 seconds if necessary. The two-look minimum concerns this fixed score and calendars announced before acquisition, including independent randomization. It does not identify an optimal interval, the earliest feasible pair, or an optimal mean time.

The [first-passage calculation](../scripts/first_passage.py) bounds the largest suffix score for the fine schedule and the probability of earlier crossings missed by the endpoint for the one-second schedule. It verifies a common frequency cover starting at 30 million slots. For the single endpoint, the older 137-second upper bound of 0.974302 covers shorter runs. A monotone lower CDF bound then covers the rest through 144.90 seconds. The [two-look calculation](../scripts/two_looks.py) retains the variance reduction when a negative last increment cannot undo an earlier crossing.

Run `./power-check` to regenerate the [first-passage](../results/first_passage.json) and [two-look](../results/two_looks.json) numerical witnesses. Tests include exact ties, cyclic permutations, the frequency cover, a fine hit missed by every whole-second check and independent verification of both new uniform plans. Run `./delivery-check` for a [separate conditional translation to checked time](delivery.md). A [post-evaluation two-party replay](look-replay.md) exercises the calendars on the same ordered source.

## A controller that reacts to earlier trials

Before each fresh setting, let a controller choose an active slot or a common outage. The choice can use all previous settings, outputs, scores and independent randomization. An active draw has the specified conditional law. During an outage the settings remain fresh and the local outcome and both returns are zero. For an integer b from 0 through 75 there are at most 250,000 b outage slots per attempt. The controller may cluster them or distribute them across the stream. The verifier receives no outage flag.

| Uniform result | Acquisition deadline | Bound |
|---|---:|---:|
| [Fixed average with one-second looks](../math/deadline-1s.plan) | 147 + b seconds | Success ≥ 97.8801216% |
| [Same score with 20 ms looks](../math/deadline-20ms.plan) | 146 + b seconds | Success ≥ 97.8097477% |
| Common disagreement score, any look times | 165 + b seconds | Uniform target impossible |
| Larger calibrated class, any look times | 139 + b seconds | Uniform target impossible |

At the maximum budget these first sufficient deadlines are 222 and 221 seconds. A [sharper analysis of missed peaks](outages.md) improves them to 221 and 219.84 seconds respectively and proves a difference of at least 0.16 s in the worst-case deadlines. No member of the restricted class can guarantee the target throughout the allowed schedules by the 240-second horizon. The converse uses an allowed schedule with all outages first. Other schedules may be easier.

All-zero responses remain charged trials. The four log ticks on these slots sum to −376,199, giving a negative mean of −9.404975 × 10⁻¹¹ nats under fresh settings. Treating them as neutral or discarding them changes the statistic. Missing trusted records invalidate a run. The guarantee excludes state-dependent changes to the active law, single-detector outages, faults chosen using current outcomes and unbounded loss durations.

## How to verify the result

Run `./power-check` with Python 3.10+. The [design search](../scripts/seek.py) uses the stated law and a deterministic Newton iteration on the eight-dimensional affine slice with unit mean on the three-win CHSH assignments. For the second comparison witness it uses finite differences of binary64 probabilities, five information-matrix updates and integer rounding. The separate proof starts from the [rounded entries](../math/deadline.json). No claim of search optimality enters the bounds. The empirical holdouts are never inputs to this calculation.

1. [Reconstruct the two local laws](../scripts/local_response.py) and the [likelihood reductions](../scripts/deadline.py) from the exact rational active law. The model uses the published probabilities with the [two specified final-unit adjustments](../math/power.json) and independent disagreement probability 1/500,000. Both members of each signed comparison are mixtures of deterministic assignments. The resulting positive comparison is a probability calculation and need not be a physical device.
2. [Verify the finite-frequency enclosure](../scripts/edgeworth.py). Log scores are rounded down, log likelihoods up. A compact smoothing kernel, exact fourth moments and three pairs of separated atoms control the CDF error by 9 × 10⁻⁶ with an additional 0.004-nat shift in the conservative direction. The calculation refuses an uncovered frequency interval. A two-point lattice is used as a negative control.
3. The acceptance upper bounds integrate lower bounds on the tilted likelihood CDF over 128 intervals. Each interval uses a conditional Jensen bound with the sign and domain checked. Upper bounds on failure for the fixed score instead use the CDF at the full gate.
4. For outages, construct independent sequences of active and all-zero draws. Look in the proof at the first scheduled boundary with enough active slots. At most one block less one extra active slot has arrived. The first fixed number of active draws is independent of the two worst subsequent score losses used in the bound. This avoids conditioning on a success-dependent observed sample size. The verifier itself inspects every authorized boundary.
5. Compare [all six receipts](../results/deadline.json), the implementation and the [independent tests](../tests/test_deadline.py). Tests reconstruct the full score from both engines, recompute log and exponential bounds with high-precision decimal arithmetic, check each frequency interval and enumerate short feedback sequences.

These are post-evaluation mathematical results. The [paired simulation](../results/validation.json), [publisher endpoints](../results/endpoints.json) and [time-tag timing design](cadence-design.md) answer different questions. A time map common to both policies can transport an acquisition bound. For the earlier illustrative ready, serial-check map it places 145 and 165 seconds at 197.1 and 224.0 seconds through checking. A physical speed claim would require instrument timings, observed loss behavior, correct causal geometry and a measured acceptance curve at matched success.

## Check a different honest-performance assumption

The following query uses a 240-second deadline, 20 ms decision intervals, up to 75 seconds of all-zero slots, a one-sided conditional CDF tolerance of 500 parts per billion and up to 48 additional incorrect return bits before trusted logging.

```sh
./power-check --deadline-s 240 --look-ms 20 --outage-s 75 \
  --cdf-ppb 500 --reply-errors 48
```

The lower bound is **97.8109413%**. The calculator also reports the minimum active sample size and the extra margin in log ticks. It runs locally with the standard library. Nothing is written into the plan. A result below target is inconclusive. The statistical test itself uses the original gate. A power calculation cannot authorize a crossing.

### Varying active outputs

Let F be the nominal distribution function of the one-slot rounded log score. For every active trial and every cutoff x, the actual conditional chance of a score at most x must be no greater than F(x) + ξ. Condition on the full history and the mode choice. Fresh settings are still required. An ordinary total variation distance bound on the conditional law implies this one-sided condition. Matching the marginal histogram over an entire day is insufficient.

The [rational comparison](../scripts/variation.py) moves mass ξ from the best to the worst score. Using a fresh uniform to draw from both inverse distribution functions bounds each actual increment below by a draw from the fixed comparison. That comparison sequence and the outage tape are independent. The verifier need not see either. We bound the worst extra active and outage losses by separate shifted exponentials, then integrate the exact survival distribution of their sum. Full values and interval checks are in the [eight numerical certificates](../results/variation.json).

| Tolerance in parts per billion | One-second sufficient deadline | 20 ms sufficient deadline |
|---:|---:|---:|
| 250 | 151 + b | 150 + b |
| 500 | 156 + b | 155 + b |
| 750 | 161 + b | 160 + b |
| 1,000 | 166 + b | 165 + b |

All times here are acquisition seconds with no extra port errors. Use b ≤ 75 and enforce the 240-second horizon. For 166 active seconds the maximum is b = 74. The unchanged independent law is in the uncertainty class. Its converse still precludes a uniform success guarantee in the common-disagreement class through 165 + b seconds. None of these tolerances is estimated from the experimental records.

### Extra return errors

The optional [calculator](../scripts/power_at.py) also permits a bounded number of incorrect response bits on either end. Faults can depend on the current outcome as well as the past. They occur before trusted recording. They cannot change settings, local outcomes, timestamps, ordering or availability. The underlying conditional model must remain valid given the enlarged past. Each extra altered port costs at most 110,224,650,989,815 ticks in the power bound. This is the largest difference along a one-bit edge of the two-port score table. The score is fixed throughout, so a change cannot alter the choice of future factors.

With 20 ms looks, b = 75, no active-law deviation and the full horizon, 97 additional port errors give a lower bound of 97.7500470%. At 98 errors the lower bound is 97.6899032%, which no longer certifies the target. Both are in addition to the modeled disagreement probability. With a tolerance of 1,000 parts per billion and one extra error the lower bound is 97.7548491%. The [regression cases](../tests/test_power_at.py) independently enumerate all two-port changes with the Python checker.

For other queries the calculator accepts whole-second deadlines from 1 through 240 and ξ from 0 through 1,000 parts per billion. It uses a Berry–Esseen bound below 140 guaranteed active seconds. The sharper bound uses its checked frequency range. A conservative cutoff or a trivial upper CDF bound handles extreme tails. The resulting step between methods reflects precision of the bound. It is not a discontinuity in detector behavior.
