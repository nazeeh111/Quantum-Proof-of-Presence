# Adaptive stakes with the complete early allowance

This calculation uses the [same honest routing example](finish.md), uniform fresh triples and charged threshold H = 64 log 2. It changes no earlier measurement, plan or projection. One physical attempt gets no more risk and the cut is the one in the [physical reduction](soundness.md). The comparator credits a first hit at any slot. A larger claim about all position protocols or apparatus times would need different evidence.

## Two valid charges

For a predictable nonnegative score with mean in [1−cᵢ,1] on the separable-cut relaxation, conditional mean at the true cut is at most 1+cᵢRᵢ. Here Rᵢ is the conditional **standard** robustness. For the proof alone, divide each chosen factor by this predictable bound. The verifier cannot observe Rᵢ. It uses a deterministic bound on the whole log denominator. The observable charged product need not itself be a supermartingale. On a path with total at most B = 480 up to the stop, let C be the largest stake so far. For the ordered win score use 1+cᵢ/2 on a win and 1−3cᵢ/2 on a loss. Each factor is at most 1+cᵢ/2. Thus a still valid denominator is 1+cᵢ min(Rᵢ,1/2). For t scored slots its log product is at most

$$
 D_t(C)=t\log(1+C\min\{1/2,B/t\})\le
 D_n(C)\le BC\qquad(t\le n).
$$

Use zero at t=0. Concavity bounds the sum by its value at the average resource. Monotonicity follows from padding with zeros and optimizing again. This is [the earlier capped construction](prefix-cost.md) specialized to a common sensitivity bound. For a fixed stake it is the exact maximum of the one-step majorants. It is unnecessary to assume their joint physical attainability. Computing 480/n and silently multiplying it by a shorter t could invalidate the premise. The **entire** D_n is a valid, slightly conservative flat charge even at earlier looks.

Nonnegative test supermartingales bound risk by 2⁻⁶⁴ jointly with the prefix allowance. This remains valid for previous fitting, predictable choice and any stopped prefix, under the original physical premises. Any late or absent answer still maps to the prescribed symbol. Losing a bet, skipping a record or receiving no receipt grants no extra attempt. One irrevocable switch, chosen before any of the new settings, can replace the rest of the score by a wager on the first k of 8^d setting strings, yielding 8^d/k on a success and zero otherwise. Its successive conditional expectations extend the process. Only the scored prefix supplies position evidence. The setting observations consume slots.

## Fixed-stake converses with D_t

For t≤960 the charge absorbs even all wins. For t>960 let q=3/4+240/t, a=1+c/2 and b=1−3c/2. Then qa+(1−q)b=1+480c/t. The charged factors form a Bernoulli likelihood ratio with reference probability q and alternative z(c)=qa/(1+480c/t). As c ranges over [0,2/3], z increases from q to one. For w=t−j wins, the best constant stake has charged log score zero if w/t≤q, and t KL(w/t || q) otherwise. Zero factors use the endpoint limit. This is a pointwise upper envelope for constant stakes. It cannot license a different choice on every path after looking.

For computation take c₀=77/500 and z=z(c₀). At u=w/t>q the difference between optimal and realized charged log score is t KL(u || z). Bound it above by t(u−z)²/(z(1−z)). When u<1 use also the smaller of that bound and

$$
 \frac{t(u-z)^2}{2}\max\left\{\frac1{z(1-z)},\frac1{u(1-u)}\right\}.
$$

These follow from log x≤x−1 and a second-order Taylor estimate with the maximum of the second derivative at an endpoint. The estimate is directed outwards. The exact envelope is nonincreasing with losses and nondecreasing with time at fixed losses. Indeed one more win adds log a and D can increase by at most log a. The numerical majorant itself need not be monotone.

Use the [switch recursion](finish.md) with these margins. If the remaining time is d and the deficit is y>0, a single final setting wager succeeds with conditional probability at most floor(8^d exp(−y))/8^d. The upper recursion permits every such immediate choice and all earlier stops, even allowing real conditional payment probability exp(−y) when 3d≥84. It bounds any additional randomization among permitted actions, with arbitrary previous observations. An extra random seed to implement fractional terminal payment is outside this definition. The lower witness uses only the stated fixed stake and d≤6. It subtracts another 40 log ticks before down-rounding the leaf count. The ordinary class has no suffix payment.

[Integer verification](../scripts/stake_bounds.py) uses 10⁻¹⁵ log ticks and 2⁻⁸⁴ probability units, adjacent 64-bit win enclosures and an n·2⁻⁶⁴ coupling cost. Exponential bounds use dyadic squaring with outward rounding. Values below a certified upper log margin of −18 may lose a single terminal action. A uniform exp(−18) charge bounds this loss over disjoint first switches, including paths with 950 or more losses. The ordinary test has no such truncation cost. A lower calculation may always abandon a branch.

| Class or witness | Slots | Certified honest probability |
|---|---:|---:|
| Any constant stake, ordinary | 5,438 | ≤ 0.976891044860 |
| Specified constant, ordinary | 5,439 | ≥ 0.977494197984 |
| Any constant, one predictable switch | 5,411 | ≤ 0.977173157348 |
| Specified constant, one predictable switch | 5,412 | ≥ 0.977291956424 |

Hence the first qualifying horizons in these classes are 5,439 and 5,412. A shorter experiment can be padded by allowing unobserved final slots, or ignoring extra settings in the last wager. The ordinary result and the switch result save 20 and 21 slots against the corresponding [peak-charge tests](finish.md). These are mathematical deadlines.

## A smaller stake during the run

The following policy is a constructive lower bound. It keeps the fixed initial stake until a final window and then uses a finite menu no larger than that stake. It permits one predictable setting wager in the last six slots. One variant pays BC. The other pays the full D_n(C), even for an earlier hit. In both cases C is the first stake. The calibration is fixed in advance and carries no information about future outcomes.

Let a and b now denote lower log ticks on an initial win and loss. For mesh L, maintain an integer I, initially zero. After a chosen table yields lower log gain g, increment I by

$$
      \left\lceil L(a-g)/(a-b)\right\rceil .
$$

The conservative log score in ticks is ta−I(a−b)/L. This never exceeds the sum of the lower ticks actually earned. Initial stakes update I by either zero or L. Let H′ include the entire debit and upper threshold in ticks. The last affordable index is F(t)=floor(L(ta−H′)/(a−b)). The test stops as soon as I≤F(t) and otherwise chooses the next action from the pair (n−t,I−F(t)), before seeing a setting or response. The grid affects the conservative crossing as well as the decision. It cannot create an unpaid hit.

Use the four stakes in millionths 152800, 117153, 86445, 34837 on the first schedule with n=5431, L=160. On the second schedule use 153840, 143956, 122926, 113183, 106251, 92455, 73293, 61067, 57008, 40851, 19505 with n=5409, L=512. The window has 400 slots and the retained width is 80L on each schedule. These are tuned theoretical examples. No held-out empirical schedule was used to select them.

At each positive deficit index use backward induction. Compare the two-child value of each stake with the immediate setting payoff if available. Round every continuation down to a multiple of 2⁻⁸⁴. Select the first stake in ties and prefer any tied continuation over a switch. The conditional chance of a win is p=(2+√2)/4 even after observing all past labels. As in the fixed calculation use the adjacent lower neighbor, charging at most n·2⁻⁶⁴ for all changes of law. Outside the retained width the running policy defaults to the initial stake. The lower calculation may discard that entire path. The index cannot decrease in absolute value. In the initial prefix the discarded loss boundary is just beyond the largest loss count retained at entry. A discarded path cannot make an earlier ordinary hit since F(t) is nondecreasing and the index only grows.

The pointwise charge inequality and the genuine setting filtration prove validity for any precommitted action table with properly funded payouts. The Bellman calculation is needed only for power. No global optimality is asserted for predictable stakes.

## Two finite separations

| Charge | Adaptive horizon | Certified lower | Fixed upper at a later deadline | Gap in slots to first qualifying fixed test |
|---|---:|---:|---:|---:|
| BC | 5,431 | 0.977261758514 | 0.977130535935 at 5,432 | 2 |
| Dₙ(C) | 5,409 | 0.977258076118 | 0.977173157348 at 5,411 | 3 |

The fixed class can choose any one stake and wait for an early crossing or a predictable switch. In the second row even the **smaller** Dₜ(c) at every look is allowed to the fixed comparator. Under this law, changing the stake sometimes helps. This does not imply that changing the score improves the stop on the [2017 tape](march2017-results.md) or the [20-block archive](eth-results.md). At 250 kHz the finite-charge difference is only 12 microseconds of acquisition. Loading the table and executing the control logic could cost more.

## Independent check and evidence

Use Python 3.10 or later. These commands regenerate the two fixed-stake converses and the constructive calculations, then check one decision. Use a fresh output path.

~~~sh
./stake-check --full --export build/stakes
run=build/stakes/joint-last/issued
python3 -I stake_check.py "$run/plan" "$run/trace.bin" "$run/certificate.json" \
  --raw "$run/prefix.bin" --table results/stake-joint.bin.gz \
  --pin 9554fc35126a058539d80cbb4c86f5d2942fbf4640f66ca72de3a01528507f99 \
  --require-crossing
~~~

The shorter command `./stake-check` checks the controls and tests without rebuilding both large tables. The pin above belongs only to a constructed control.

* [Backward calculation](../scripts/stake_math.py) generates both integer tables. Its [decision summary](../results/stake-policy.json) binds their bytes. [Forward verification](../scripts/stake_forward.py) uses only reader-side logic and a second arithmetic scale. It enforces the funding inequality at all 10,681 and 32,859 switching states. It propagates probability in units of 2⁻¹¹² under the lower 80-bit win neighbor, charging n·2⁻⁸⁰ once. The two [independent lower bounds](../results/stake-forward.json) agree with the backward results through the displayed 12 decimals.
* [Registration and issuance](../scripts/stake_issue.py) and the [separate checker](../stake_check.py) use the [raw slot contract](laboratory.md). For a lab choose `timed-lab` and a fresh job ID. Use the independently surveyed geometry, preserve the required trust fields and have a separate authority register the canonical plan and acquisition digest. Pass the known SHA-256 separately. Retain the original table and attempt registry. The application loads the table before the stream and reserves the one attempt before opening the source. An aborted read spends that attempt.

~~~sh
./stream PLAN INPUT NEW_OUTPUT \
  --table results/stake-joint.bin.gz --ledger REGISTRY --pin EXPECTED_SHA256
~~~

Use `-` as INPUT for standard input. This interface does not arm a source, synchronize sites or attest to what the instrument sent. Trusted release control must keep the settings fresh given the prior decisions. A controller cannot release settings early and later claim to have chosen its wager beforehand.

### Binary contract

The plan binds the hash of the uncompressed table. There are 400 rows with d increasing from one. The column is the positive one-based distance from the last affordable index. Rows 1 to 6 use little-endian unsigned 32-bit integers, the others unsigned bytes. An ordinary code is the zero-based menu index. Adding the positive favorable string count to the menu size identifies a switch. There is no code for a zero-size switch. The raw transcript includes all consumed slots. The trace has one byte per slot, twice the menu index plus the win bit for an ordinary slot, or 128 plus X+2U+4V for a setting slot. The earliest digit is the most significant. The checker requires the first paid rounded hit and an exact extent. Supply `--require-crossing` for a positive result. A well-formed timeout otherwise verifies as a timeout.

### Controls

The two neighbors for each policy share the identical Bell prefix and select a six-slot setting tree. The peak pair uses all four stakes and sets k=261,805. The finite pair uses ten of its eleven and sets k=50. In both cases rank k−1 crosses and k times out. The respective ordinary all-win controls stop after 1,599 and 1,589 trials. The all-loss controls time out. In a transfer test on the [previously studied NIST recording](march2017-results.md), both policies time out without switching. Use `./stake-check --march FILE` with the previously regenerated March packed tape. Its complete digest and each packet must match before this comparison. The `--export` output for that mode contains private prefixes. These [ten decision records](../results/stake-controls.json) are software checks. No new holdout, live claim or source-matched quantum success bound follows.

## Relationship to existing methods

* [Kavuri et al.](https://arxiv.org/html/2601.16892v2) already permit predictable testing and early stopping and use the conditional robustness majorant. The present question is how soon one can cross when the entire allowance follows the run.
* [Mannalath et al., equations 2–5](https://arxiv.org/pdf/2607.17690v2#page=2) give the related exponential normalization and KL calculation. For the loss indicator take exp(−λ)=b/a and q=min(1,3/4+240/t). Divide exp(−λj) by [1−(1−exp(−λ))(1−q)]^t. This gives precisely a^(t−j)b^j exp(−D_t(c)). At a zero loss factor use a limit. The conditional cut reduction supplies the bound on the average loss parameter on the relevant paths here.
* Betting to reach a target by a deadline has direct precedents in [Taga, Oymak and Shekhar](https://proceedings.mlr.press/v306/taga26a.html) and [Clerico et al.](https://arxiv.org/abs/2605.06521v1). [Baas, ter Schure and van Rosmalen, Appendix A.1](https://arxiv.org/pdf/2605.28653v1#page=15) use the equivalent binary factor with null parameter 3/4 and bet 3c/2. Their lower calculation already uses downward rounding.

The result here concerns the finite separations, with this Bell law, exact accounting for the full resource bound, a grid preserving the initial stake, and a final wager restricted to future setting triples. We claim no priority for the ingredients or for an unrestricted fastest policy.
