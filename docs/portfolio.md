# One stop across several possible channels

Two receivers can have strongly correlated losses. The useful return can alternate, and a hidden change in contrast can defeat a pilot based on disagreement alone. The [registered study](broadcast.md) had **0/32 successes at low visibility** with its frozen selector. This follow-up asks how much extra data must be budgeted to handle all these conditions without first identifying the right model.

~~~sh
./channel portfolio --demo
./channel portfolio --demo --simulate 1 --periodic
python3 -IBS portfolio_check.py data/portfolio.json
~~~

The [included plan](../data/portfolio.json) achieves the 97.725% target within **seven extra 50 ms packets** of the separate sufficient deadlines. Six cannot suffice for these fixed power witnesses, rounded thresholds and static risk allocations, even with real-valued risk shares. Equal shares cost up to 54 extra packets. This is an optimum for an explicit upper-bound calculation. Better scores, other simultaneous tests or sharper proofs could require fewer observations.

A family is fixed at the start, possibly as a latent variable. Conditional on it and the blackout decision, the normal law for that family must hold on every nonblack slot. Selecting a family in hindsight from a realized parameter trajectory is insufficient. Its identity need never be learned. The monitor uses the first packet as neutral startup, then scores every packet in parallel. It stops on the first crossing of a registered boundary and records ties in input order. The crossing index does not identify the model. This is a **new analytic design** motivated by the previous failure. It has no role in the frozen results and no measured service time.

## Results

For every row allow arbitrary dependence of the two loss indicators within a normal slot. Also allow complete predictable blackouts covering at most 5% of scored slots in at most four runs per million scored slots by the corresponding deadline. Neither limit is rounded up. For example, every twentieth scored packet can be blank. Losses are never censored.

| Model family | Alone, s | Equal shares, s | Optimized, s | Allocated units |
|---|---:|---:|---:|---:|
| 1. Primary through stable persistence | 2.75 | 2.80 | 2.90 | 185,776 |
| 2. Weak second link | 12.20 | 12.55 | 12.55 | 2,691,562 |
| 3. Reduced visibility | 98.15 | 100.85 | 98.50 | 13,535,822 |
| 4. Reversed persistence | 1.60 | 1.60 | 1.65 | 230,555 |
| 5. Moving efficiencies and visibility | 4.55 | 4.65 | 4.85 | 133,501 |

All times include an initial neutral packet and exclude host costs. Allocation uses 16,777,216 units of an overall risk of $2^{-64}$. Every rule pays the full 480-unit conditional standard robustness charge. Most of the risk goes to row 3 because its bound is expensive to improve. Giving more risk to an already fast rule would increase the worst additional delay. The analytic comparison holds for the specified law whether or not the example simulation happens to stop quickly.

The analyzer has cosine 12/13 and sine 5/13. Row 1 uses efficiencies 63/64 and 1173/2048, visibility 63/64 and persistence in [9/16,1]. Row 2 uses the same high efficiency and visibility with low efficiency 1/2 and persistence 9/16. Row 3 changes visibility to 15/16 in the primary case at persistence 9/16. Row 4 instead uses persistence from −9/10 to −3/4. Row 5 allows high efficiency from 0.98 to 0.995, low from 0.54 to 0.56, visibility from 0.98 to 0.99 and persistence from 0.65 to 0.85. Within each row parameters can vary as in the [conditional model](channel.md#exact-honest-law). This includes the primary, stable, cutoff, low-visibility and periodic-outage laws from the earlier simulation. The no-memory cutoff law is outside this set. Its calibrated products face an information obstruction. Arbitrary jumps between rows are outside the theorem.

In two development examples, the primary-range midpoint crossed after 300,000 slots and the reduced-visibility midpoint after 9,837,500. Each had every twentieth scored packet blank. These illustrate the code paths and do not estimate probabilities. Reconstruct the latter with `./channel portfolio --demo --simulate 3 --periodic`. A long replay can take appreciable CPU time. Simulation uses independent loss coins within the allowed class and fresh deterministic seed labels 5240 plus the scenario number.

## Supply your own scenarios

~~~sh
./channel --case cutoff --coupled --save weak.json
./channel --case drift --coupled --save moving.json
./channel portfolio --designs weak.json moving.json \
  --outage-ppm 30000 --bursts 8 --save both.json
python3 -IBS portfolio_check.py both.json
./channel portfolio --use both.json --pin DIGEST --replay input.bin --export decision
python3 -IBS portfolio_check.py decision/plan.json --pin DIGEST \
  --prefix decision/prefix.bin --certificate decision/certificate.json
~~~

Use a new path for each output. Replace DIGEST with the SHA-256 from the independent registration. Add `--timed` to the replay command for the [38-byte laboratory format](laboratory.md#canonical-json-and-stream-formats). Add `--require-crossing` to the reader when checking an acceptance. An exact prefix contains no suffix. The reader recomputes the first valid decision, cumulative scores, thresholds, debits, plan, trace digest, enclosure and physical trust statements. It cannot establish input authenticity or allocate attempts. This is offline software.

Use one through eight positive **lag-one predictive** [channel designs](channel.md) with the same packet, horizon and geometry. Their nontrivial factors must all be calibrated under the shared assumptions. The fallback is to report that a proposed proof does not fit. Such a failure need not mean that an honest apparatus will fail. The command `./channel portfolio --rebuild` reruns proposal search and allocation for the examples. The exact checked plan is the portable reference if near-ties rank differently.

## Why one budget suffices

Fix all rules and risk weights before the fresh settings. Group identical score processes. The reader compares the actual table after every possible four-symbol history of past click signs, padding shorter histories with agreements. Reversing both the table convention and the forecast sign for a one-slot rule spends the same share only once. For distinct group j let the weight be $a_j>0$, with sum at most one. Use the [one-trial reduction and peak charge](soundness.md) for each at level $a_j2^{-64}$. A union bound proves overall false acceptance at most $2^{-64}$ for one session. This needs no independence between scores or between observations. The full allowance applies to every component on the same physical history. It is never divided, added up across copies of the computation or prorated by the stopping fraction. Choosing another plan after seeing a failure is a new attempt. The guarantee does not cover uncharged retries.

## Charging a burst once

For the honest analysis of one rule let n count scored slots after the neutral packet. On a normal slot the [positive-vector checker](../channel_check.py) verifies

$$
\mathbb E[G_i^{-1/m}u_{S_i}\mid\mathcal F_{i-1}]
\le r\,u_{S_{i-1}}.
$$

Here S is the signed streak relative to the stronger port, m the certified inverse exponent, $r<1$ and u a strictly positive vector. The test uses only the recorded labels. Put $R=u_0/\min u$, $h=R-1$. A blackout is determined in the honest process **before** the fresh transition and emission at that slot. Both physical replies are zero. The link state can be arbitrary during a blackout, and the normal bound must resume conditionally afterward. A blackout cannot be declared retrospectively because a measurement happened to be unfavorable.

Write $L=\max(0,\max_{x,y,a}-\log G(x,y,a,0,0))$, rounded upward. A first black slot resets every streak to zero. Its weighted ratio is at most $R e^{L/m}$. Every consecutive black slot has factor one and ratio one. Dividing each step by its predictable bound gives a nonnegative supermartingale. At most fn black slots in at most bn runs imply a moment bound

$$
R\,r^{n(1-f)} (R e^{L/m})^{bn}.
$$

The factors on the right bound the product of the normalizers **pathwise**. The schedule need not be independent of earlier outcomes. Apply this to the hypothetical continuation through the specified deadline. With $U=10^{15}$ ticks per natural log, let T be the outward-rounded 64-bit threshold plus full debit in natural units. Charge $\lambda(a)=\lceil U\log(1/a)\rceil/U$. A sufficient condition for the single-rule miss probability to be at most 0.02275 is

$$
\frac{T+\lambda(a)+n/U}{m}+h+
n(1-f)(r-1)+bn(h+L/m)\ \le\ -3.7833 .
$$

Indeed a miss bounds the terminal ideal log score by the threshold plus one tick per scored slot. Markov's inequality, $\log x\le x-1$ and $e^{-3.7833}<0.02275$ give the result. The entire portfolio can only stop earlier. The proof requires the true family and blackout envelope at its own deadline. It does not condition on success of an empirical outage test.

## Why six extra packets are impossible for this allocation problem

For each designated witness compute the first eligible look satisfying the displayed inequality at weight one. For an integer slack k in packets, cap the proposed deadline at the horizon. The required risk weight is monotone. Each distinct rule needs at least the maximum of the weights required by the scenarios assigned to that exact rule. On a grid of Q units, feasibility is equivalent to the sum of those integer minima being at most Q. The [planner](../scripts/portfolio.py) searches for the smallest feasible k and uses remaining units to improve deadlines in input order.

The [independent reader](../portfolio_check.py) checks adjacent looks for each deadline. At k−1 it checks the fee on either side of each claimed minimum. For the included five distinct rules and k=7 the minima at six extra packets are 3,464, 3,476,648, 13,943,548, 1 and 103,803. Each real-valued weight must be strictly greater than the failed grid point immediately below its minimum. Those failed numerators already sum to **17,527,459**, exceeding Q=16,777,216. This certifies the continuous lower bound. For a different instance with a smaller sum the checker confines the optimality claim to the grid. No global optimality over all possible sequential tests is asserted.
