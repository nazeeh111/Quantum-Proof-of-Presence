# Reply width and the last task

Under the [shared-setting assumptions](task-limits.md), consider every nonnegative predictable factor bounded above by an envelope with local expectation in [1−c,1], 0≤c≤1. The condition here need only hold on the identical-return slice for the power limit. A position test must separately be sound on the full outcome alphabet under the physical null. Use the same fixed conditional robustness budget 480 and the product debit, allowing true pointwise caps, or any larger charge. Keep one attempt, risk 2⁻⁶⁴ and target 3909/4000. At every task and conditional on every prior history and the complete current challenge triple, the honest output law is the product of ideal CHSH coordinates for X and Y. Every challenge triple X,U,V is fresh and uniform. Reusing an old error pattern across tasks violates this hypothesis. This work uses no archive outcomes.

**Claim.** For widths 231 through 236 inclusive, exactly 1,616 tasks are needed. At width 259, 1,615 tasks suffice and the [width-independent lower bound](task-limits.md) is sharp. We make no assertion that 259 is the smallest width attaining 1,615.

## An obstruction for every width up to 236

Work first at m=236. Let Tⱼ be the conditional box with exactly j errors, uniformly placed, and a fair uniform string at A′. Both returns agree and differ from the required parity at just those positions. The four error strings on the square of settings have XOR equal to the all-ones string for any deterministic local assignment. Conversely, any four such strings admit a local assignment by solving three equations and using the fourth as a consistency check. Permute the four strings uniformly before solving, permute coordinate positions and add a common uniform mask to both outputs. Thus any quadruple of error counts adding to 236 gives a local mixture of the four Tⱼ with equal weights. Use four disjoint sets partitioning the coordinates.

For every 59≤j≤177 the box Tⱼ itself is local. In each of 59 four-column blocks realize row weights 1, 2 or 3, equal in all four rows, with every column odd. Use the identity, its complement, or two triples missing rows 1 and 2 followed by singletons at rows 1 and 2. Sum the block weights to j.

For the honest law P the Tⱼ weights πⱼ are Bin(236,(2−√2)/4). Extract the following local mixture. The coefficient is in billionths of total probability. Each row contributes one quarter of its weight to each of its entries, with repetitions.

| Error counts | Weight |
|---|---:|
| 59,59,59,59 | 7,772 |
| 60,60,58,58 | 10,500 |
| 61,59,58,58 | 10,392 |
| 62,58,58,58 | 5,032 |
| 63,57,58,58 | 2,384 |
| 64,57,57,58 | 1,104 |
| 65,57,57,57 | 500 |

Their total η is 37,684 × 10⁻⁹. Every withdrawal fits below its binomial mass. Assign all remaining weights from 59 through 177 to their local boxes. For j>177 group every remaining unit at j with a unit at 236−j and two at zero. The opposite tail dominates term by term. The mass at zero covers even three times this tiny entire tail.

The remaining mass r≤1−η has counts j≤58. For each unit at j<20 put it in a triple with two units at 35. There are enough such units since π₃₅ exceeds twice the entire original lower tail through 19. Group the rest into equal-count triples. For each triple the sum S is between 59 and 177. Complete it by count 236−S, also in that interval. The resulting equal-weight quadruple is local and the fourth entry alone is local. The uniform mixture of the three original boxes is thus (4/3)L−Q/3 for local boxes L,Q.

Conditional on any honest history the mean of the envelope is at most 1+rc/3≤1+(1−η)c/3. This argument uses behavior mixtures only for honest power. No deduction about physical entanglement follows. A smaller width embeds by ignoring extra coordinates and using the same stakes and history.

Set n=1615. At each prefix the allocation 480/n per task is feasible. Use the [stopped mean-ratio argument](task-proof.md) with the improved slope. The ratio increases up to c=1. Capping at the same certified maximum on both sides can only move a ratio above one toward one. The hit probability by n is at most

    2⁻⁶⁴ [(1+(1−η)/3)/(1+480/n)]ⁿ < 3909/4000.

## Recovering from a near miss at width 231

Let b=.999999999, use the price λ=1615/2095 and pay the entire dual charge 480λ+Σφ(c) at every look as in the [wider comparison](task-limits.md). For k wins out of 231 use

    F(k) = 1 + (b/3) max{−3, min{1,(4k−693)/3}}.

On both return ports apply the same function and average. The clipping proof gives a local interval [1−b,1]. The top level starts at k=174. The next value, at 173, is 1−b/9. After the first task with either port below the top, and only then, make up to three preannounced setting bets. Use G=(1−s)F+sW and c=b(1−s) with (s,W) in order

* (.28, 2 times the indicator of X=0),
* (.27, 4 times the indicator of X=Y=0),
* (.56, 4 times the indicator of X=Y=0).

Stop mixing on the first positive W or after the third bet. Continue with F alone. Never reset the slate or the resource. Every choice is made before the next task, and W has conditional mean one. A true null guarantee still needs the two-port physical reduction.

Through 1,616 tasks, the all-top branch clears the gate. So does exactly one task with 173 wins among the first 1,613 tasks, all others at the top, and at least one favorable setting in the three subsequent tasks. The cost and net score on these branches depend only on the first successful bet. Let p be the top probability, u the 173 probability. The disjoint events give power at least

    p¹⁶¹⁶ + 1613 u p¹⁶¹⁵ (23/32).

This uses conditional independence of the honest errors and settings. Early hits can only increase success. For widths 232 to 236, ignoring a fixed suffix gives the same power.

## Reaching 1,615 with 259 bits

Here F=1+(b/3)(4H−3), with H indicating strictly over three quarters of the wins. Use W=8 times the indicator X=U=V=0. The ordinary three independently uniform challenge bits already have this distribution, with Y=U XOR V. This is a separate setting-only summand. It needs no independence between the returns and the settings under the null. Until the first positive W use the following deterministic sequence of stakes s in millionths. Then revert to F, and always use F after task 34.

    1522 1748 2009 2309 2654 3052 3510 4039 4650 5355
    6171 7117 8213 9486 10969 12698 14721 17095 19891 23198
    27130 31835 37505 44403 52887 63473 76919 94407
    117893 150926 200903 286332 460585 987130

Use G=(1−s)F+sW, c=b(1−s), the same price and the same dual charge. By task 1,615 the downward log ticks exceed the upward gate on every first-positive branch with all H successes. The chance of missing every bet is (7/8)³⁴. Subtract this and 1,615 times a binomial upper bound on one H failure from one. This is a sufficient bound even without conditioning the bet process on all H events.

## Independent checks

The [integer calculation](../scripts/vector_width.py) gives a 1,615-task power upper bound of 0.977144044254 at every width through 236. The 231- and 259-bit constructions give lower bounds of 0.978577158501 and 0.977815891796. The least branch margins in units of 10⁻¹⁵ nats are 5,338,977,366,504 and 19,977,789,063. A [more general decomposition](shared-robustness.md) proves the exact one-task local-noise coefficient for all widths divisible by four.

## Link assumptions

For the [example installation](vector-lab.md) at light speed with the same survey and clock gates, 1 Gbit/s of payload per return, 25 ns turnaround and two 2 ns guards, width 231 has projected margin 1.711 ns. The optimistic upper bound even at the shortest baseline does not fit 239 bits on this link. At the long baseline no width above 232 fits these processing and guard assumptions. With different electronics allowing 1 ns turnaround and two 0.5 ns guards the same projection permits width 259. Changing hardware, guards or width requires fresh verification of all physical premises. This argument assumes direct simultaneous serial return of whole strings with the first bit free. There is no link compression, coded transmission or parallel bus. It is a model for experimental planning. No measured end-to-end gain follows.
