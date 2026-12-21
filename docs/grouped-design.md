# A hypothetical scheduler on fixed Bell records

This study uses the [reserved setting strata](grouped-reservation.md). The authors report CHSH data from four circuits on a single computer. All shot records remain private to the local replay. We have seen the published aggregate table but no individual outcomes at design time. Neither order across the four jobs nor the physical chronology of a shot is supplied. The order of rows in each file is fixed. Test the exact Git objects and lengths. Read two ASCII bits per line, separated by one space and terminated by LF. Compare every cell with the setting-specific probabilities in the notebook, fixed in advance as described below. Report any discrepancy and, in that case, treat the files strictly as software fixtures of uncertain provenance. Do not swap labels or substitute other data.

There is a source discrepancy already visible without opening the files. The [README headings](https://github.com/dorahacksglobal/quantum-randomness-generator/blob/d45624616a57a8b98da2ad85b4aa254855ce1202/README.md#L126-L135) make each column a setting. That gives totals of 129,185, 77,015, 61,096 and 132,704 and 228,036 wins. The [notebook](https://github.com/dorahacksglobal/quantum-randomness-generator/blob/d45624616a57a8b98da2ad85b4aa254855ce1202/Rigetti_CHSH_pub.ipynb) makes each row a setting. Each row then totals 100,000 with 321,455 aggregate wins, a frequency of 0.8036375 consistent with the reported 0.8036. We compare against the notebook's four displayed probabilities per circuit. The README's displayed unnormalized sum does not define this frequency. The task submission cell has no execution count, result retrieval uses separate literal references and the filename spelling differs. Agreement cannot attest the origin or order of the rows.

The first 10,000 rows of each list are excluded from testing. The remaining four consecutive batches each contain 22,500 rows per setting. Test them all. The design, numerical method, timing alternative, number of requests and decision rules are the same in every batch. This is a post-publication transfer study. It cannot establish a position or estimate the honest success of a live experiment.

## Fixed, matched tests

For a scheduled slot draw the three hypothetical fair independent bits X,U,V. Let Y=U xor V. Take the next outcome pair (A,B) of the file indexed by X+2Y and copy B into both returns. The simulated split has no bearing on the order within any file. A CHSH win means A xor B=XY. Do not drop any outcome. If a requested queue is empty, fail that request at the attempted read, without a retry. The certificate covers exactly the complete observations actually received. The comparison is a demonstration of the software conditional on those lists, without any model for the shots within or between lists.

Use the plans in [grouped.py](../scripts/grouped.py) as mutually exclusive alternatives for one request. Keep the existing position contract, risk 2⁻⁶⁴ for one start and 480 units of conditional standard robustness. Use 60,000 scheduled slots and 500-slot looks, with the template's nominal maximum of 60 million, 4 μs spacing, [geometry and window](../math/matched-coupled.plan). The certificate gives the actual prefix enclosure. No fit or training cost applies to these preselected scores. Each hypothetical arm starts with the full debit. Accepting the union of their results is unauthorized.

Use the diagonal weights 1 on a win and 3/4 on a loss. Every deterministic CHSH assignment wins either one or three of four inputs, so the maximum and minimum of the separable comparison mean for the average are 15/16 and 13/16. The constant disagreement factor k* equals 7/8, exactly the average over the two replies. Normalization gives 16/15, 4/5 and 14/15 on a win, loss or split respectively. All 32 increment ticks therefore agree between the procedures, including outcomes absent here.

* **Averaged.** Use the existing range bound for the averaged score. Its charge per unit is 2/15 rounded upward. The gate is 108,361,419,555,836,864 ticks.
* **Setting-wise.** Keep the same increments and charge the constant extension using its pointwise minimum of 3/4. Its slope is 1/5 and gate is 140,361,419,555,836,544 ticks. Both tests stop at the first eligible crossing.
* **Endpoint.** Use the setting-wise rule with just one look at 60,000. This isolates the effect of stopping.

The constants are a CHSH specialization, distinct from the reconstructed optical fits. The generic coupling lower bound for the constant extension changes nothing here. In the two-setting relaxation, the center marginals allow A₀=A₁ for y=0 and A₀≠A₁ for y=1, with fair individual marginals in both cases. Choose the common end bit to lose on both settings in each coupling. The setting-wise floor is attained in the relaxation. The program checks the resulting identical gates for the constant, coupled-constant and pointwise-average lower bounds. The tighter charge uses the additional averaged structure. A comparison of the first two constant rules alone must give zero acquisition gain, independent of the files.

## One event covering every look

Fix each batch and let Wᵣ(j) count its wins in the first j rows of list r. Assume an ideal independent uniform scheduler only for this analysis. For each of the 120 looks at t slots let Cᵣ(t) be the corresponding counts of the hypothetical full setting sequence through the horizon, even after a stop. The total wins at that look are exactly Σ Wᵣ(Cᵣ(t)). Each use takes the next unused row. The scheduler may continue in the analysis even if an operational request would have failed earlier.

Use the simultaneous integer bands |4Cᵣ(t)−t| ≤ floor(√(96t)). At any one look each count is binomial with mean t/4 and variance 3t/16. For either sign of a centered Bernoulli variable Z with |Z| ≤ 1, the exponential series and k! ≥ 2·3^(k−2) for k≥2 give

    log E exp(λZ) ≤ λ² Var(Z) / [2(1−λ/3)]     for 0 ≤ λ < 3.

Multiply over t independent draws. In the exponential Markov bound for x=√(6t), take λ=x/(3t/16 + x/3), giving a one-sided failure probability at most

    exp(−3 / [3/16 + √(6t)/(3t)]).

The code increases the square root in the denominator to floor(√(6t))+1, lower bounds the positive exponential by terms 0 through 59, sums the eight tail bounds and rounds up to parts per billion per look. The sum through all looks is **196,368 ppb**. Every final queue count on this event is at most 15,600, below the available 22,500. The counts never decrease. This excludes exhaustion even between looks. With one common schedule the same event suffices for all batches. Even a union over four separate fair schedules costs at most 785,472 ppb. These are model probabilities. The deterministic example schedules and actual clock trials are separate.

For any integer slope q and admissible interval I, total wins are bounded above by

    floor{ [ qt + Σᵣ max_{j∈I}(1000 Wᵣ(j) − qj) ] / 1000 }.

The proof substitutes the actual counts and uses their sum. The lower bound uses minima and an upward ceiling. Binary search over q from 0 to 1000 minimizes the upper bound before rounding, or the negative of the lower. Each objective is convex as a sum of maxima of affine functions. Every slope is independently sufficient. Accuracy of this optimization has no role in the verifier's security.

## Refine ambiguous looks by exact counting with directed error

At an unresolved look split the four counts into two pairs. The sum s of the first pair is binomial (t,1/2). Conditional on s the first count in each pair is separately binomial (s,1/2) or (t−s,1/2), independently of the other pair. At every feasible s tabulate each pair's conditional masses by total wins while keeping both counts in the allowed interval. Multiply the two small histograms and the probability of s, summing every term meeting the inclusive gate. The resulting event is crossing **at that look** and all four counts being in range at that look.

At scale D=10²⁷ the central binomial probability at n equals the previous center times n/(2⌈n/2⌉). Start with D at zero, rounding down after each multiplication. Move from j=floor(n/2) toward zero with ratio j/(n−j+1) and reflect. Every ratio is at most one. The error per entry is bounded by (n+1)/D, since the center has at most ⌈n/2⌉ nontrivial divisions. A product of three such lower numbers errs by at most 3(t+1)/D by telescoping. Multiply by the number of eligible sum values times the square of the width in integer counts before rounding out. All other mass arithmetic is exact.

For a first hit by look t take the maximum of the individual lower bounds through t. For the upper bound add the sum of individual joint upper bounds to the probability of any earlier or current count-band violation, capped at one. Outside the boxes we allow any outcome, including an earlier hit before possible exhaustion. The mandatory endpoint has just one event with the final count-band exception for its upper bound. The two edges of the quantile interval are the earliest possible and earliest certain attainment of 3909/4000 given these bounds. Use infinity if never attained. Quantile differences are bracketed by opposite edges. This computation uses no cross-look independence.

## A bound for paired inputs

Let a<b be the two gates. At a possible first hit of a at u, the score at u−500 is strictly below a. For each later look v, starting at u itself, a hit at b requires an increase strictly greater than b−a from that earlier point. Bound the wins on this segment of length l by

    floor{ [ql + Σᵣ max_{i≤j}(1000 [Wᵣ(j)−Wᵣ(i)] − q(j−i))] / 1000 }.

Use the bands at the two ends, the trivial cap l and the minimum over q=780,800,820. For each end index j the running minimum over allowed starts i≤j suffices. Combine this necessary condition with the ordinary upper bound at v. Check all intervening looks, since a score can fall. Stop the list of possible u at the first forced low hit. The minimum delay passing both necessary conditions is a lower bound on the paired lead. The first forced high hit minus the earliest possible low hit is an upper bound. If the higher gate is never forced by the horizon, withhold the paired claim. This is a deterministic interval on the simultaneous count event. It does not use a difference between marginal percentiles.

[The calculation](../scripts/grouped_bounds.py) reports the intervals for every batch even if there is no positive margin. Any change after opening the test files is a disclosed follow-up. The summary-only audit checks the derived arithmetic conditional on the reported count supports and masses. Regeneration with the original source files is needed to verify the inputs, those bounds, the witnesses and the receipt examples. All clock decisions are governed by [the separate specification](grouped-service.md).
