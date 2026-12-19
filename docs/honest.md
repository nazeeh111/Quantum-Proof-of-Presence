# Can a sequence of jobs support an earlier delivery claim?

Use this optional monitor to compare two strategies under a fixed study protocol. Each enrolled pair contributes an elapsed time for each method, including unsuccessful jobs. The monitor can stop as soon as the same prefix supports all three claims. It allows dependence within a pair, memory between jobs, time-varying performance and repeated inspection. The quantity being estimated is the **average of the conditional delivery distributions over the enrolled prefix**. Condition on every earlier resolved pair, including both outcomes and timing intervals, in registered enrollment order. The statement does not forecast the next job.

**Overlapping pairs need particular care.** The conditioning sequence is the growing history of resolved rows. It can differ from the information available at physical launch. If all 332 candidates succeed exactly when a single shared event of probability 0.95 occurs, a favorable first row implies success probability one on all later rows in this example. The average conditional success then exceeds the target, even though every simultaneous prelaunch probability was only 0.95. For a prelaunch interpretation, resolve each pair before launching the next and ensure the recorded history contains the relevant information. Startup, acquisition and checking within one job can still overlap.

This evidence concerns honest performance. It cannot issue a position certificate, establish a physical premise or change the 2⁻⁶⁴ security target.

~~~sh
./honest-check
./honest-check --demo
~~~

The first command checks the sample-size calculations and shows a retrospective assessment of the known Figure 4 totals. The second processes a manufactured control with 400 pairs and stops on pair 332. The control has fixed artificial times. It supplies no hardware evidence.

## Before the first job

1. Register the comparison, calendars, calibration policy, target population, job order, matched geometry, device trust, risk, resource allowance and acceptance rule. Define the start and end of the measured clock, the handling of outages and the pairing of workloads. Include data access, processing, witness and communication costs. Choose credible timing intervals and independent custody. Commit these details to an external protocol document and record its SHA-256.
2. Fix absolute elapsed-time deadlines A < B < C. They must be chosen before collecting the evaluated pairs. Commit a one-line canonical ASCII JSON registration with the fields below. Keep its SHA-256 with a trusted witness.
3. Include every pair by its enrollment index. Do not select jobs based on success or remove timeouts. Pairing requires an unbiased way to observe both outcomes. Causal playback is appropriate only when decisions do not change the observed data collection. If a method changes settings, acquisition, calibration interactions or instrument load, use a new prospective design. Make the full matched pair the sampling unit.

| Registration field | Value |
|---|---|
| `version` | `bell-performance/1` |
| `campaign` | Unique registered study name |
| `conditioning` | `prior-resolved-pairs`, including all earlier complete rows in enrollment order |
| `scope` | `recorded`, `simulation` or `control` |
| `candidate`, `reference` | Distinct method names. The protocol identifies their templates. |
| `protocol_sha256` | Lowercase hexadecimal digest of the external protocol |
| `deadlines_ps` | Three increasing integer elapsed-time deadlines, in picoseconds |

Use JSON with lexicographically sorted keys, no optional whitespace and one final LF for the registration and for every pair. Use letters, digits, underscore, dash or dot in names, up to 96 characters. Each observation has exactly four fields.

| Observation field | Value |
|---|---|
| `ordinal` | Consecutive index beginning at one |
| `pair_sha256` | Unique SHA-256 digest of the original paired evidence record including the ordinal |
| `candidate_ps`, `reference_ps` | Inclusive interval [earliest, latest] for checked delivery, or null for a documented job without acceptance |

Use equal endpoints for an exact elapsed time. A null must describe a known nonacceptance, including a documented timeout or abandonment. A missing or unclassifiable record is a study defect. It cannot be silently skipped or relabeled. The monitor checks ordinals and duplicate digests and binds the input prefix to the plan. It cannot verify the external protocol, raw records, true enrollment, clock bounds or matching using these summaries alone. A growing set of seen digests costs memory proportional to the number of pairs.

~~~sh
./honest-check raw/campaign.json raw/jobs.jsonl --pin "$approved_plan_digest"
~~~

Replace `raw/jobs.jsonl` with `-` for a stream. Treat only the consumed prefix as assessed. Each additional campaign, data-dependent protocol or repeated attempt to qualify with a new log needs a justified allocation of the performance error budget. The program does not coordinate independent campaigns.

## Reading the decision

At each step the monitor asks whether all three statements hold for the same prefix.

* The candidate exceeds 97.725% acceptance by A.
* The reference remains below 97.725% by B.
* The reference exceeds 97.725% by C.

For a lower claim count an interval only when its upper end is at or before the deadline. For the upper claim count every interval that could have arrived by the deadline. Never condition on eventual acceptance. A report of `EARLIER-ON-PREFIX` places the candidate's target quantile at or before A and the reference's strictly after B and at or before C. A report of `INCONCLUSIVE` supplies no ordering. The simultaneous chance of ever making a false report in a prespecified study is at most 5% under the stated recording assumptions. This guarantee does not require independence between observation errors and success when the intervals always enclose the actual times. An unaccounted probability of interval failure can invalidate it.

The [proof](../paper/honest.tex) applies five fixed bets per direction to the observable conservative indicators. Their conditional expectations bound the true conditional probabilities in the required directions under valid clock enclosures. The true exact times can remain latent. For a timely delivery probability p, the mean of a factor paying one on success and z otherwise is p + (1−p)z. Divide by the conditional mean at each step. The resulting conceptual martingale is bounded below using the arithmetic–geometric mean inequality. The program tests the published target using conservative log intervals. All three comparisons must qualify together. The 15 martingales share the 5% allowance. The [tests](../tests/test_honest.py) compare exact powers, a history-dependent probability tree, interval ambiguity, repeated records and exhaustion of the supplied prefix.

## Why the original totals are insufficient

Under a one-sided 5% calculation for a single prespecified question, 131 perfect jobs is the shortest perfect prefix that can establish a success rate above the 97.725% target. At the boundary success probability, 130 successes in a row still have probability above 5% under independent sampling. Even the published bounded series has only 103 jobs, one of which failed. This check is separate from the 15-bet rule above.

The [example service envelope](delivery.md) allows a breach probability of 50 parts per million per job. Even for one directly observable breach indicator, the analogous 5% perfect-prefix threshold would be 59,914 jobs without a breach. Passing such a test for a history-average rate would not imply the required service coupling for every future job. Some parts of that coupling cannot be tested from elapsed times at all.

Applying the illustrative two-sided procedure after seeing the workbook gives sensitivity ranges of 90.54–99.26% for basic and 90.78–100% for bounded. Neither identifies the side of the target. The [exact figures](../results/honest.json) are retrospective. No prospective coverage claim, early stopping time or deployment gain follows for these historical observations.
