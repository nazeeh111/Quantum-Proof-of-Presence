# Read only as much of the pilot as needed

A receiver can close a 12,500-slot pilot before it has obtained all the isolated outcomes. The question is which of those outcomes it needs to retrieve before committing to a score. The following command designs a schedule, checks its error bounds and runs a small simulated case. It writes no files.

~~~sh
./pilot-bits adaptive --price 50 --simulate normal
~~~

Here one request costs as much as retrieving 50 individual outcomes. That is an **input to a cost model**. The reader can query groups of outcomes, with the same cost per group regardless of size. It never sends a request to an external party. All the scored observations are still required.

Read the [eight-page note](../output/pdf/pilot-access.pdf) or its [LaTeX source](../output/pilot-access-source.zip). The offline command `python3 -IBS scripts/query_paper.py` rederives the numerical witnesses, every point in the figure and all rows below.

## What is fixed

This follow-up uses the [two visibility laws](visibility-design.md), the same neutral pilot, a maximum of [1,803 individual outcomes](pilot-bits.md), the same D and F score tables and the same 3.2 s and 120 s acquisition deadlines. The goal is at least 97.725% honest acceptance in each case. The settings, illustrative survey, loss convention, 50 ms looks, 240 s cap, one attempt, risk $2^{-64}$ and 480 units of conditional standard robustness do not change. Scoring starts from a neutral state. None of the pilot outcomes earns evidence.

The rule can make a different choice from the earlier fixed-count selector. It keeps the earlier **error budgets**. Under the normal law the chance of picking F must be at most 0.022743844232286. Under the faint law the chance of picking D must be at most 0.022749996214798. Adding the corresponding correct-rule miss bound in [the fixed design](pilot-bits.md) gives at most 0.02275 for each acquisition miss. This is a sufficient allocation. The two deadlines alone allow looser selector errors.

## Individual access

Use the larger of the two expected numbers of isolated pilot outcomes as the performance measure. The worst possible number stays 1,803. Both expectations include the possibility of a shortage.

| Procedure or bound | Higher expected count |
|---|---:|
| Fixed-size request when enough slots exist | 1,803 conditional on availability |
| Stop as soon as the old answer cannot change | 1,782.850200 conditional on availability |
| New adaptive policy | ≤1,341.824653368368 |
| Lower bound with the two error budgets above | ≥1,341.824653368359 |
| Lower bound from deadline success alone | ≥1,319.261961 |

The adaptive policy saves **24.74%** compared with the earliest evaluation that always preserves the original answer, conditional on availability. The latter compares all completions of a given sequence of requested bits. For a tie cutoff $h$ and current count $j$ after $i$ answers, it stops when $j>h$ or when $i-j$ reaches $1803-h$. Every earlier state has continuations giving both possible decisions. Conditioning on the total number of errors gives an exact mean by the expected position of the decisive error or nonerror in a uniformly ordered subset. The old cutoff is 100 or 101 with probabilities 1003/1024 and 21/1024.

The gap between a rigorous lower bound and a feasible upper bound for the new policy is **less than eight trillionths of one query**, under the explicit two selector limits. That is a numerical optimality statement for this decision problem. It gives no comparable precision about any device. A different choice of scores, additional information, unrestricted aggregates, different timing requirements or a different query cap changes the problem.

## Planning grouped requests

Set `--price` to the fixed cost of one request divided by the cost of one additional outcome. The input accepts thousandths. Set `--normal-ppm` to the intended normal fraction of the workload in millionths. This fraction affects cost optimization only. The two honest-success statements still hold separately. With equal weights the exact calculations give the following examples, rounded for display.

| Overhead | Maximum requests | Expected requests | Expected reads | Weighted cost |
|---:|---:|---:|---:|---:|
| 0 | 1,803 | 1,341.825 | 1,341.825 | 1,341.825 |
| 10 | 13 | 5.166 | 1,393.103 | 1,444.761 |
| 50 | 5 | 2.463 | 1,459.337 | 1,582.466 |
| 100 | 4 | 1.980 | 1,494.574 | 1,692.586 |
| 200 | 3 | 1.540 | 1,555.401 | 1,863.399 |
| 500 | 2 | 1.234 | 1,642.951 | 2,260.058 |
| 787 | 1 | 1 | 1,803 | 2,590 |

At price 50 the cumulative endpoints are **1,175, 1,423, 1,594, 1,717 and 1,803**. The first decisive bit selects the rule. Every outcome in its batch is charged, including those after the decision. There is no further request. With equal weights one batch becomes optimal at a price of about **786.700108**. Inspect the switch with prices 786.700 and 786.701. At the boundary the best second option splits at 1,706.

These results condition on having enough eligible positions. The schedule is common to all four policies and all possible answer strings. The controller can finish at an earlier endpoint. It cannot change where the next endpoint would be. A controller allowed to choose the next size from the current count solves a different problem. The cost excludes payload format, setup, routing, contention, overlap with ongoing acquisition and the time to score or issue a certificate. No optical or host delivery advantage follows from this table.

## When the workload mix is unknown

~~~sh
./pilot-bits adaptive --minimax --price 50 --simulate normal
./pilot-bits adaptive --minimax --price 700
~~~

Use `--minimax` when no normal fraction is defensible. It minimizes the **larger** of the two expected costs, allowing a random choice of predeclared schedules. Every schedule has the same pilot decision rule. Neither the schedule nor its random choice can depend on the visibility, answers, eligibility pattern or choice of stopping rule. A device whose visibility depends on the scheduling coins lies outside the two honest laws.

The distinction matters at price **700**. Equal weighting chooses a split at 1,683 reads and an average cost of about 2,493.04. Under normal visibility it costs 2,518.91. A single request costs 2,503 in either case and is minimax. In fact a single request becomes minimax at **618.227842…**. Below that point the split at 1,633 beats one request under both laws. This split witnesses an improvement. Other schedules can do better.

At price **50** there are two schedules. Use endpoints (1,175, 1,423, 1,594, 1,717, 1,803) with probability $55681469886905/2^{48}$ and (1,127, 1,378, 1,566, 1,706, 1,803) otherwise. The worst expected cost is below 1,583.149370. The plan digest is `3607901617806498b1c1180e4b63aa053618dacfb7780be9e1568bf2bb7caadf`. Model-specific expected read counts can differ even when the total costs coincide.

The checker derives the exact optimum among independent lotteries on the shared grids. For two schedules it finds a workload fraction at which they tie, then proves no other grid is cheaper there. A mixture that equalizes the two conditional costs attains that lower bound. The implementation rounds its probability to the nearest multiple of $2^{-48}$, with a checked loss below two billionths of a cost unit. The first 48 pilot shares choose the individual stopping policy. The next 48, from zero-based indices 48 through 95, choose the schedule. Both integers use the u shares in little-endian order. These groups are independent under the stated laws. A receipt records which schedule ran. This comparison holds the individual selector fixed and does not optimize over answer-dependent batch sizes.

## Reproduce a decision

~~~sh
./pilot-bits adaptive --price 50 --simulate normal --export sample
python3 -IBS query_check.py sample/plan.json --evidence sample \
  --pin c14e8412f93938fb58418a41a18ecc0267b65485af511b099647d3999b9535e8 \
  --require-deadline normal
~~~

The normal synthetic demonstration uses seed 9613 from the [individual query example](pilot-bits.md). The decision comes at answer 1,646 and closes the fourth request with 1,717 outcomes. The test crosses at 425,000 slots counting the pilot. The scored bytes match the old example. This is an integration test on a known fixture. No timing measurement, parameter selection on held-out data or new estimate of power is involved.

With `--simulate faint` and the same seed, the decision comes at answer 1,247. The second request brings the total to 1,423. The scored stream crosses at 10,812,500 slots, within the assigned 30,000,000. These examples are separate from the 64 reserved pairs.

Try a different workload with `./pilot-bits adaptive --price 100 --normal-ppm 800000`. Use `--save NEW_FILE` to retain a plan. The standalone verifier accepts a plan alone to rederive the analytical bounds, as in `python3 -IBS query_check.py data/adaptive-pilot.json`. When a receipt is supplied it also requires the externally registered plan digest.

## Use a recorded pilot

Before opening any outcomes register the plan and digest, the operation, the time window, complete slot order, loss gates and the external attempt allocation. Use a deterministic source of authenticated archived bits. Seal the pilot before any query and pass no feedback to a device that can change the measurement. Preserving this causal order requires laboratory controls.

1. Use the masked `receiver.bin` format in [individual access](pilot-bits.md). No isolated outcomes may be included in that file.
2. For the first group use `./pilot-bits adaptive --use PLAN --pin DIGEST --next INPUT --answered 0`. With no earlier answers the input directory needs only the receiver file. The JSON output includes zero-based chronological indices and the next cumulative bit count.
3. Append the responses to the logical bit string in that order. Pack least significant bit first with zero high padding only at the very end. Partial bytes are shared across consecutive groups. Store the current total in `answers.bin`. Repeat with the exact number of answers received. The reader rejects incomplete batches and extra groups. Stop when a selection is returned. In a single process, [collect](../scripts/adaptive_pilot.py) calls a supplied local reader once per group after verifying the plan.
4. Provide the subsequent complete ordered six-bit slots in `test.bin`. Run `./pilot-bits adaptive --use PLAN --pin DIGEST --replay INPUT --export NEW`. Check the emitted prefix with `python3 -IBS query_check.py PLAN --pin DIGEST --evidence NEW`. Add `--require-deadline normal` or `--require-deadline faint` only with an independent model label. A crossing after the chosen deadline is a miss for that criterion.

The shortfall rule issues no requests and selects F if the pilot has fewer than 1,803 eligible slots. A missing answer to an issued query is a malformed record. Do not retry a failed physical attempt outside the ledger. The producer reads the scored stream only through the stopping packet. The independent reader rejects trailing evidence. A receipt binds the reported indices, answers including charged surplus, count, choice, ordered scored prefix, risk, resource debit, geometry, window and assumptions. It cannot prove absence of unrecorded reads, authentic timing or compliance with the physical assumptions.
