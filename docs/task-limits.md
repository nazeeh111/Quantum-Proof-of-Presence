# Deadlines with one setting for a whole string

These are finite, analytical results for a vector experiment. A task has one fresh uniform setting at each side, m scored coordinates and common vector gates. All compared policies use the same number of coordinates, the same timing and trust assumptions, one attempt at 2⁻⁶⁴ and the same total conditional standard robustness allowance B. Each may inspect after whole tasks. The honest model supplies independent optimal CHSH pairs, producing a win per coordinate with probability w = (2+√2)/4 conditional on every setting. The remote replies agree. A task may take longer than a scalar trial. Conversion to elapsed time requires new gates, sources, response links and measurements of delivery.

At m=100 with B=480, one rule reaches 97.725% honest success by **1,648 tasks**. Every rule in the binary class below needs at least 1,755, and every additive competitor needs at least 2,681. These are separate comparisons with the same model and the same product charge. The bounds allow adaptive calibration and changes in stakes. They do not count arbitrary scores outside those classes as competitors.

## What may be chosen

As in the [base argument](task-proof.md), let G be a nonnegative factor and c ∈ [0,1] the coefficient chosen before the challenge. Each deployed rule must separately verify the conditional mean inequality under the position null. Arbitrary nonlinear functions are allowed when their local lower and upper means on entire strings are 1−c and 1 or tighter, with the same score applied to both ports and averaged. Local conditions on two simultaneous replies alone cannot justify an asymmetric position test.

For the power comparison use a pointwise upper envelope for G with these local bounds under identical replies. An **additive** envelope sums functions, one of each coordinate and the setting pair. A **binary** envelope is just a function of H, the bit indicating strictly more than 3/4 wins. Its two values may depend on earlier observations, including all prior strings. A score depending separately on the current settings need not be binary in this sense. Neither class is required to contain the other. Calibration, reveals, predictive feedback, arbitrary stopping dates up to the limit and all unused tasks are included. Earlier calibration is given the same law under both test measures. A stopped branch virtually continues with unused outcomes when comparing measures.

Both the original debit B max c and the exact product envelope in the base argument apply. Their power limits also hold if the latter takes account of a certified upper cap mᵢ≥1 on each factor. The one-step ratio of the capped means at the uniform feasible allocation is at most the larger of one and the original ratio, because the same pointwise cap applies under the honest law. In the binary comparison the auxiliary distribution below also respects the cap. No score-dependent restriction on resources beyond the specified simplex is assumed.

## A clipped score

For m=100, let k be the number of wins. Use the factor

    F(k) = 1 + d max{−3, min{1,(k−75)/h}},       c = 3d.

Under any deterministic assignment of the four possible output strings, the four counts sum to at most 300. If any centered term hits −3, the other three contribute at most three. Otherwise the upper truncation can only decrease the sum. In either case the four centered terms sum to at most zero. The factor is positive for 0<d<1/3 and bounded below by 1−3d. This gives the required local range. On two independently logged replies, apply this identical function on each and then average. Never threshold an average across ports. The [distance-based Bell framework](https://arxiv.org/pdf/1409.7732) already uses clipping and nonlinear scores.

| B | Debit | h | d | Exact first q task | Binary lower bound | Additive lower bound |
|---:|---|---:|---:|---:|---:|---:|
| 0 | either | 3 | .333 | 160 | 191 | 343 |
| 480 | B max c | 2 | .255 | 1,842 | 1,899 | 2,818 |
| 480 | product | 3 | .333 | 1,648 | 1,755 | 2,681 |

The choices came from a post-evaluation mean and variance search under the analytic law. The final table uses [directed finite calculations](../results/task-clip.json). No archive outcomes enter them. No claim of optimality at m=100 is made. At d=1/4 with the original charge, the simpler threshold rule takes 221 and 1,921 tasks. The frequency rule has finite deadlines in [450,473] and [2,886,2,952]. On the same input, with both required to accept by 4,000 tasks, the threshold leads that particular frequency rule by at least 210 and 926 tasks with probability at least 0.978530440409 and 0.978396602944. These latter numbers concern a paired event, distinct from the table's marginal deadlines.

## A comparison distribution for every binary strategy

The local case with all outputs zero passes with probability 3/4, and a balanced string against constant returns always fails. Choose a number u in [0,1/3] and under an auxiliary law give H success probability 3(1+u)/4, independently over tasks. Fill the remaining data from the honest conditional distribution given H. Because the envelope uses only H at this task, its mean is bounded by (1+u) times the first local mean minus u times the second, hence by 1+u c. Thus under the auxiliary law the probability of acceptance A by n is at most α for the product debit if n u≤B. For B max c it is at most

    β = α exp max_{0≤c≤1} { n log(1+u c) − B c }.

This follows from the same stopping argument, including all authorized looks. The law is auxiliary and need not be a physical experiment.

Write P for the honest law and Q for this auxiliary law. With k failures, the likelihood ratio Lₖ of the entire n-task path depends only on k. It decreases with k for the selected u. Integrating the positive part of the likelihood ratio minus Lⱼ for any j gives

    P(A) ≤ P(k<j) + Lⱼ [β−Q(k<j)].

For (n,B,u,j) equal to (190,0,0,3), (1898,480,241/800,15) and (1754,480,240/877,14), the upper bounds are respectively 0.974660107345, 0.976330416502 and 0.976874194589. All are below 0.97725. This is the familiar [Neyman–Pearson comparison](https://doi.org/10.1098/rsta.1933.0009), applied to only the scalarized rules. It is never used to test physical insecurity.

## Numerical audit of first passage

Lower and upper the ideal probability using integer bounds on √2 at scale 2¹⁰⁰. Form each binomial mass by a product of nonnegative lower probabilities and truncate down. One minus the sum bounds all mass omitted at that task. The [primary implementation](../scripts/task_clip.py) uses integer log ticks, flooring every increment. For a constant coefficient the charge at t is rounded up from t log(1+Bc/t) in product mode. Bound each log independently by scaling its argument into [1,2] and using the odd-power expansion of twice atanh with a geometric tail.

Make the largest increment the new origin. A task now adds only a nonnegative deficiency. Round each deficiency up for a subset of hit paths and down for a superset. A hit occurs exactly when total deficiency does not exceed t times the largest increment minus the actual integer gate. At any time discard states above the largest such cutoff anywhere in the study. They can never hit in that rounded calculation. Before the first possible crossing, condition on the count j of positive deficiencies. The coefficient for j positives is binomial, with the two unnormalized masses for zero and positive deficiency. Among the positives use the conditional distribution normalized by their own total. Restrict j by the cap divided by the smallest positive step. From the first possible crossing, convolve at every task, removing and accumulating new hits. Prefixes that subsequently fall below the threshold still count.

Let D=2¹⁰⁰, g the number of retained grid cells, t₀ the number of tasks skipped, J the maximum retained positive count and N the final task. The omitted one-step mass is δ. Positive convolution contracts total mass of nonnegative errors. For a conservative upper probability add

    N δ + [(2J+1)g + J+1 + (N−t₀)g] / D.

There are at most J conditional convolutions and J+1 weighted mixtures of g cells, J+1 scalar binomial floors and N−t₀ ordinary convolutions. A single discarded cell cannot reach a future success. Rounding down within the subset calculation gives the lower bound directly.

A [second calculation](../scripts/task_verify.py) and [dense C program](../native/task_direct.c) independently regenerate log ticks and use a different grid, 10⁻⁴ nats, scale 2⁶² and a fresh convolution from the first task. Each sum is bounded by the product of the two input total masses ≤2¹²⁴ and uses an unsigned 128-bit accumulator. This cross-check relies on high-precision decimal transcendentals. It validates agreement. The directed rational proof remains the source of the quoted guarantees.

## Exact model optima with 512 simultaneous coordinates

Use [the three-edge construction](task-proof.md#stronger-analytic-checks) with the same omitted edge for every coordinate. For any whole-string score meeting the local bounds its conditional mean is at most 1+c/3. It also applies to the larger class of nonnegative factors pointwise dominated by such a score. Apply the two-sided argument to the envelope first, then use domination under the actual law. The true over-3/4 indicator fails with probability below 569 × 10⁻¹². The following optimality is for the specified test classes, ideal law and **number of tasks**. Increasing the number of coordinates from 100 to 512 changes the workload. Do not compare their elapsed times without new measurements.

| B | Debit | Earliest possible q task | Upper probability one task earlier | Construction |
|---:|---|---:|---:|---|
| 0 | either | 155 | 0.943291052903 | H with d=.333 |
| 480 | B max c | 1,812 | 0.806617844782 | H with d=31/120 |
| 480 | product | 1,615 | 0.767612388272 | Predictable setting score below |

For the constant constructions, require all H indicators to pass. The remaining log margins are greater than 0.19 and 0.0146 nats respectively. The union bound on task failures suffices. For the product case the constant choice d=.333 suffices at 1,616. The following construction attains the adjacent lower limit. It was proposed during independent specialist review.

Let b=0.999999999 and A=1+(b/3)(4H−3). Until the first nonzero setting score, use

    Gᵢ = (1−sᵢ) A + sᵢ Wᵢ,       cᵢ = b(1−sᵢ)
    s = (12,25,53,119,332,346,754)/1000.

At tasks 1 to 5 use W=2 if X=0 and zero otherwise. At 6 and 7 use W=4 if X=Y=0 and zero otherwise. After the first positive W or after task 7 use A alone. The rule for the current pair of settings is committed in advance. Do not choose s after reading them. Under the null W has exact conditional mean one. Thus c remains valid. Both replies use the same rule. The probability of no positive W across the seven tasks equals (1/2)⁵(3/4)² = 9/512.

Set λ=1615/2095. An upper bound on the exact log product charge through **every** prefix is

    480 λ + Σ φ(cᵢ),
    φ(c)=0 for c≤λ, otherwise log(c/λ)−1+λ/c.

Maximize log(1+cr)−λr over nonnegative r for each individual term. Add the price of the whole allowance at the start, even if only one task has been requested. This dual bound may exceed the exact maximum. Crossing it suffices. The [arithmetic record](../results/task-power.json) rounds each φ upward and each individual score log down. On each of the seven first-positive branches, all H successes yield a positive margin above the integer gate through task 1,615. The smallest is 189,827,544,677 ticks at branch four. No positive W is required after the first. The unconditional probability is at least 503/512 − 1615 × 569 × 10⁻¹², above 98.24%. No payment is made conditional on reporting the favorable branches. The full risk allocation applies.

The [Lean proof](../formal/TaskPower.lean) covers local clipping, the two affine mean arguments, a general stopped history tree and its uniform allocation, the ratio and tangent bounds, the 1,614-task exclusion and the final union bound conditional on a one-task miss probability. It takes the model decompositions and numerical premises as hypotheses. The rational calculation and a second reader establish additional quantitative checks. None of these programs confirms a physical trial.

## A reversal and a hedge

Four independent optimal pairs, each copied 25 times, have identical one-coordinate marginals to the 100 independent pairs. H passes only with probability about 0.530790043. Its threshold factor now has mean below one. For the frequency rule at d=1/4 the inverse half moment gives q success by 696 and 3,912 tasks in the two budgets. This reversal occurs with the same settings and single-coordinate win rate. A high rate alone cannot justify treating the coordinates as independent.

There is also a conservative common procedure for these two specified laws. Allocate 2⁻⁶⁵ each to the fixed threshold and frequency comparisons on the same tasks. Stop when either hits its own higher gate, charging the **entire** B for each branch. The union bound on false acceptance gives at most 2⁻⁶⁴ without independence. Under the original ideal model the threshold branch gives a sufficient time. Under the four-group model the frequency branch by 4,000 gives the target with the higher gate. Both statements use the corresponding entries of `two_half_risks` in the analytical report. This does not guarantee target power at every possible dependence structure.

## Fewer return bits

The [finite-width analysis](vector-width.md) obtains a second 1,615-task construction at 259 coordinates, and a 1,616-task result at 231 coordinates. The [local fraction and robustness formulas](shared-robustness.md) quantify one source of the one-task difference. A change in width requires a new physical acquisition and potentially a different link. The task counts have no direct wall-clock interpretation.
