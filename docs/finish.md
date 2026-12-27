# An exact deadline for one predictable switch

This page treats the linear charge 480c. The [finite-horizon extension](adaptive-stakes.md) gives the corresponding sharp deadlines for a smaller valid charge and verifies two policies with predictable stakes. Both extensions keep the entire resource allowance.

## Scope

Use the ideal routing example and [prefix inequality](../paper/ports/model.tex) of the [ordered-port study](ordered-ports.md). Calibration may precede the attempt, with no information about future inputs. One independent honest win W has probability p=(2+√2)/4. The same symbol law holds conditional on the complete past, with three fresh independent verifier bits (X,U,V) in each slot. Put Y=U xor V. Use A xor D = XY as the win predicate with D the first response at Y=0 and the second at Y=1. The branch order is important. The first part uses one fixed c in [0,2/3] with factors 1+c/2 for a win and 1−3c/2 for a loss, at one-attempt level 2⁻⁶⁴ and full total standard robustness 480. A zero factor cannot reach a subsequent positive threshold. Inspection is free in this mathematical model and may follow every complete observation.

Once, after an arbitrary prefix and before any of its new bits, the policy may switch irrevocably to using the remaining fresh verifier settings alone. Conditional on the prefix, the nonnegative multiplier on those settings must have mean at most one. Early termination within this phase is allowed when covered by a conditional test supermartingale. This class uses no additional randomization to smooth a terminal threshold, no response-dependent suffix multiplier, no return to CHSH scoring and no second chance after failure. A fixed switch time is mandatory if no ordinary crossing has occurred. It is determined before any scored data. A predictable switch may use the entire observed past, including the current score. The power claim does not cover a further uncharged source of continuous randomness. It includes ignoring some of the remaining settings. Before any switch one may also accept on an ordinary paid crossing.

## Conditional risk

The underlying quantum reduction, physical facts, loss mapping and charge are [unchanged](soundness.md). Under the null let R_i be the conditional standard robustness at the cut. On the Bell prefix divide each factor by 1+cR_i to get a nonnegative test supermartingale. Freeze this process on the switch. Across the remaining settings multiply by the conditional-mean-one factor on the chosen set. For k>0 a fixed set of k of the 8^d possible setting strings for d slots uses 8^d/k on the selected leaves and zero elsewhere. A choice of k=0 means failure and multiplier zero. Equivalently the partial conditional expectations give martingale factors along the suffix tree, with zero continuation after zero. Each node sees fresh uniform settings no matter how devices react. No quantum outcome, loss flag or later eligibility choice enters the leaf selection. All required raw symbols and gate checks remain mandatory. Failure of a trusted premise voids the physical interpretation. The maximal inequality with the full debit 480c proves the same risk bound. The switch, including a loss or missing attempt, never grants a restart. No security bound is derived from an honest-law calculation.

## Exact deadlines and recurrence

Write H=64 log 2. At t complete prefix trials with j losses, put

$$
f(t,j,c)=(t-j)\log(1+c/2)+j\log(1-3c/2)-480c-H .
$$

On a prefix with score f<0 the largest conditional chance of getting a witnessing hit on d fresh setting triples is at most

$$
 8^{-d}\lfloor 8^d \exp(f)\rfloor.
$$

Indeed every successful leaf must have a multiplier at least exp(−f). For early suffix hits, retain the first hit and freeze that wealth on all its descendants. Budget one can support at most the stated number of leaves. A fixed set of precisely that size with a single final payout attains the conditional bound in exact arithmetic. At f≥0 take one. With zero observations and no debit use the same statement at f=−H.

Backward induction takes the maximum between switching now and the expectation after one more Bernoulli trial. A mandatory switch after t0 scores instead pays the conditional leaf probability there. States after the commitment are irrelevant. History contains other labels, but the next win law is fixed conditional on all of it. Hence a bound uniform at this state extends to any such history. The upper calculation even allows a different optimizing c at each node in estimating the present payoff from t and j. This is an envelope over constant-stake histories. It is not an upper bound for a product of different stakes.

For the executable lower rule use c=191/1250. Replace the positive and negative log increments by their lower ticks, log 2 by its upper tick, and charge 480c exactly. Prefer a continuation in a tie, except for an ordinary crossing, which stops immediately. The predictable witness considers switches with at most six remaining slots. It commits to the lexicographically first k strings, representing a triple by the digit X+2U+4V, earliest digit most significant. There is no look inside this final fixed set. The fixed-schedule witness always commits at its stated terminal look, including failure when k is zero. In the lower recursion a zero-payoff switch that ties a zero continuation has no effect.

For an upper bound use the tangent at c0=191/1250 with a quadratic correction. For w=t−j wins, the curvature of −f is at least m=9w/64+9j/4. The upper log is therefore at most

$$
 f(t,j,c_0)+\frac{(w/(2+c_0)-3j/(2-3c_0)-480)^2}{2m}.
$$

When the derivative at zero is nonpositive simply use −H. The maximum is nonincreasing with losses at fixed t, and nondecreasing with t at fixed losses. A proved upper value at or below −18 allows the rest of that row to omit the immediate switching alternative. Likewise 930 losses at the longest horizon allow all continuations there or beyond to be dropped. This omits no possible ordinary hit in that region. Charge exp(−18) once for the whole path. A procedure can switch at most once, so the probability mass of first switches at discarded cells, weighted by their conditional success probabilities, is at most this charge. The quadratic upper estimate need not itself be monotone. Only one cell certifies each cut. If a mandatory switch is overestimated by allowing continuation on such a cell, this is harmless for the upper bound.

## Arithmetic and independent tests

Use units 2⁻⁸⁴, adjacent dyadic win probabilities with denominator 2⁶⁴ and a total coupling allowance of N·2⁻⁶⁴. The adjacent probabilities follow by integer squaring. Each Bellman update rounds outwards by integer division. For −18≤x≤0 use

$$
 (1+x/2^{20})^{2^{20}}\le e^x\le (1-x/2^{20})^{-2^{20}}
$$

and round the initial ratio and every squaring in the specified direction. In the upper calculation even the unquantized probability is allowed when the setting tree is too deep. A more generous calculation through 5,430 prefix slots always grants the continuous relaxation. It covers every shorter prefix followed by a deterministic number of settings at deadline 5,433. The only remaining prefix lengths there are 5,431, 5,432 and 5,433, covered by the two-setting-slot, one-setting-slot and no-switch bounds. A rule finishing earlier may be padded with ignored settings. For the predictable class the full backward bound at 5,432 likewise excludes all earlier deadlines. No inversion of a rounded power estimate is needed.

## Results

At target 0.97725 the first feasible deadline is **5,433 slots** for a predictable switch and **5,434** for a fixed switch. The best constant win score allowed ordinary early looks and needed 5,459 slots. Thus the main change is using terminal settings, with a one-slot benefit from choosing when to switch. At the illustrative rate the 26-slot statistical reduction is 104 μs. Additional control or verification overhead could erase this gain.

| Deadline or prefix | Allowed rule | Bound |
|---|---|---:|
| 5,432 | Any one predictable switch, any constant prefix stake | ≤ 0.977130535935 |
| 5,433 | Specified predictable rule, c = 0.1528 | ≥ 0.977262992171 |
| At most 5,430 prefix slots | Even a continuous terminal probability | ≤ 0.977224464524 |
| 5,433 | Fixed commitment after 5,431 scores | ≤ 0.977224186925 |
| 5,433 | Fixed commitment after 5,432 scores | ≤ 0.976643483420 |
| 5,433 | Ordinary crossing alone | ≤ 0.973214478046 |
| 5,434 | Fixed commitment after 5,432 scores, c = 0.1528 | ≥ 0.977279012966 |

For the two witnesses the [independent forward propagation](../scripts/finish_forward.py) gives the same lower endpoints to twelve decimal places. It sends mass through a 1,000-loss array in units of 2⁻¹¹² using a separate 80-bit approximation, removes first hits and every committed switch, discards excess losses and charges the difference in the honest law. The predictable table contains 70 switching states. Its ordinary contribution in the rational walk is at least 0.972385255423 and the remaining successes come from the final leaves. The fixed table contains 12 positive payouts. A separately implemented continuous optimization used direct differentiation in double precision as an independent diagnostic. Its relaxed upper value of 0.97711724 at 5,432 was below the certified conservative upper bound.

The [earlier converse](ordered-ports.md) rules out 5,340 slots even for arbitrary predictable calibrated factors under its precise observation model. The null comparison there permits pretrial auxiliary randomness with unchanged conditional law, including the extra independent share in the present ideal control. Zero-slope final conditional factors are compatible with that comparison. The [stronger converse](conditional-marks.md) and [four-stake construction](adaptive-stakes.md) put the earliest deadline for that larger class between 5,373 and 5,431. No priority, hardware or global optimality claim follows. Related principles include [finite betting](https://doi.org/10.1239/jap/1175267173), [randomized Markov testing](https://doi.org/10.1214/24-STS952), [randomized rounding](https://arxiv.org/abs/2305.11126v4) and [overshoot avoidance](https://arxiv.org/abs/2410.16076v4). The computed comparison concerns the specific full-budget position score and eight-label suffix.

## Command and certificate

~~~sh
./finish-check --full --export build/terminal-example
python3 -I finish_check.py build/terminal-example/switch/issued/plan \
  build/terminal-example/switch/issued/trace.bin \
  build/terminal-example/switch/issued/certificate.json \
  --raw build/terminal-example/switch/issued/prefix.bin --require-crossing \
  --pin e4f7e2515fbe73456c521b6e9b116e567ffcfc4fb3f65ac10c5e7e85d4da50a9
~~~

Use a new directory. Omit --full for fast checks on the stored table and all five [constructed controls](../results/finish-controls.json). The two neighboring examples have the same 5,427 scored slots. The six-slot setting rank on one is the last eligible rank, and on the other it is the first ineligible rank. The fixed control uses two setting slots. The ordinary control needs 1,599 Bell trials and reads no subsequent slot. The fifth times out. These deterministic credibility checks are synthetic and never enter any honest performance estimate.

The [streaming command](../scripts/finish.py) takes PLAN RAW NEW_DIRECTORY --ledger DATABASE --pin HEX. It requires a fresh output path, checks the schedule against the exact charged deficit, and consumes the registered attempt before opening the source. Use a tagged record from the [laboratory interface](laboratory.md) for timing checks. A plan with timed-replay evidence is a replay only. A laboratory installation must authenticate the precommitted plan, clock, complete records and durable allocation externally. Every switching state is keyed by remaining slots and past losses. At a selected switch no suffix data have been requested. No continuation takes place on an unfavorable leaf. Choice of a different table requires a new plan and its power must be evaluated separately.

The exact raw prefix and the one-byte transcript of wins, losses and final digits are bound with the plan. A trace byte 0 or 1 records a Bell loss or win. A terminal digit is offset by eight. The [separate checker](../finish_check.py) reads no producer or optimizer module. It redoes tag and geometry checks, validates every allowed leaf count with a rational logarithm bound, requires exact lengths, replays the earliest stop and reconstructs the certificate. The field enclosure covers the **scored Bell prefix** only. The larger observed_enclosure includes all retained settings. No fresh Bell measurement in the suffix is needed to infer a nonremovable operation on a scored trial. Neither the console message nor the commitment establishes that the physical premises held.
