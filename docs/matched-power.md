# Matched finite acceptance times

**In an explicit honest model, five fixed procedures have exact whole-second acceptance quantiles.** Each has 240 s of acquisition, one attempt at 2⁻⁶⁴, total conditional standard robustness 480, the same clock, region, input and loss assumptions, and 250,000-slot blocks. The target is 97.725% unconditional acceptance. Bounds on both sides of each quantile still hold under the [conditional divergence budget](law-link.md). These are post-evaluation mathematical witnesses. They do not change the timed adaptive procedures or assert the same power for them.

| Procedure and executable plan | Success by previous second at most | Success by stated second at least | First sufficient second |
|---|---:|---:|---:|
| [Reference endpoint](../math/matched-endpoint.plan) | 0 | 0.994443240 | 240 |
| [Reference with stopping](../math/matched-reference.plan) | 0.977093360 | 0.978752156 | 216 |
| [New common score, cellwise lower bound](../math/matched-same_score.plan) | 0.975742843 | 0.977422547 | 215 |
| [Identical score, coupling bound](../math/matched-coupled.plan) | 0.976958956 | 0.978571309 | 173 |
| [Fixed average](../math/deadline-1s.plan) | 0.977064456 | 0.977411037 | 145 |

The stopped reference saves **24 s** against its own endpoint. The two middle common-score plans have identical 32 raw log increments. Changing only the certified lower mean in the robustness penalty saves **42 s**. The fixed average saves **28 s** against the coupled comparator. This last difference includes a different optimized diagonal and extension. The [class converse](deadlines.md) rules out any qualifying calibrated common-disagreement score through 165 s. This puts the earliest achievable whole-second deadline for that class between 166 and 173 s inclusive. Optimality remains open.

## Provenance

The reference interpolates the printed diagonal toward one at strength 583/1000 in integer arithmetic and computes the admissible disagreement value from that rounded table. This is the existing bounded reconstruction's scalar at its reference prior. It does not reproduce the laboratory's day-specific calibrations. The [scoring proof](soundness.md) applies to all supplied plans. The same-score and coupled plans replace the agreement table with the [numerical witness](../math/coupled.proposal.json) in units of 10⁻¹⁰. All use the original peak-slope charge.

Search used the exact honest model with one merged disagreement symbol. It sought a large expected log product over 170 s minus 2.003 standard deviations and the full robustness charge. The agreement upper, admissible disagreement and coupling lower constraints are linear before taking logs. A logarithmic barrier and Newton steps supplied a proposal rounded to ten decimal places. The [proof program](../scripts/matched_power.py) checks that the producer and the independent checker agree on directed log ticks and slope ceilings. With NumPy installed, run `python3 -I scripts/search_common.py` for the [proposal search](../scripts/search_common.py). The final diagnostic compares the proposed integers with the frozen witness. Floating-point libraries can give slightly different proposals. No search convergence or optimality is assumed. The [result](../results/matched-power.json) records the exact threshold, CDF witnesses and service sensitivity.

## Earlier crossings

Extend an independent honest tape beyond any hit. Use the finite-frequency CDF enclosure and the periodic triangle from the [first-passage argument](../paper/passage.tex). For lower success by second t use the better of the terminal event and hits at t−1 or t. For the mandatory 240 s endpoint use the exact mean, variance and third absolute central moment with the existing Berry–Esseen bound, reducing standardized arguments above three to three. For upper success by second t−1 use a terminal hit, an early hit undone by the end and a union over the last hit in the final b seconds. The respective b values for the reference, same-score and coupled rows are 35, 34 and 30.

Write Y for a j-second suffix sum, W=(−Y)₊ and d for the positive gap to the largest later score, or zero if the starting look is not strictly the largest. The cyclic identity bounds E d and E d² by E W/j and E W²/j. Positive d requires Y<0. In the CDF remainder term use the smaller of the exponential bound and, through j=10, the Berry–Esseen bound at zero.

Let T(y) be distance to 8π times the integers. For the first eight suffix lengths use the triangle sum also with one extra factor of Y. With one-slot increment X, φ(u)=E exp(iuX) and n=j×250,000,

    E[Y exp(iuY)] = n φ(u)^(n−1) E[X exp(iuX)].

Each omitted numerator E[Y(1−cos(rY/4))] is at least −2 E W. The inverse squares sum over odd r beyond the first K is at most 1/(2(2K−1)). Thus subtract E W/(2K−1) inside the 16/π multiplier to obtain a lower bound on E[Y T(Y)]. With A=12.5, wrapping the triangle contributes at most

    exp(−A) (A/exp(1)+4/exp(2)) E exp(−Y)

to an upper bound on E W². Indeed W²=(Y²−Y|Y|)/2. Replacing |Y| by T(Y) can underestimate this only on the negative tail. The lost term there is at most W(W−A)₊. Use separate maxima for u exp(−u) and u² exp(−u). Take the smaller of the resulting bound and the exponential second-moment bound.

Use K=600 positive odd frequencies. Both complex sums use fixed-point scale 10³⁰ with rational masses and actual tick values. At 1/128 of the phase, the degree-32 Taylor approximation and Horner floors cost less than five units. Each multiplication needs fewer than three additional units including the product of errors. Both one-slot transforms have magnitude at most one since |X|<1. Allow 1,032 units for each transformed leaf including averaging. An n-leaf product costs less than 1,032n units. Multiplication by n raises the accumulated error to at most 1,032n² units. For n≤2,000,000 use pads 10⁻¹⁸ and 10⁻¹² respectively. Round every term and the π multiplier outward, preserving the sign of the mixed lower sum. Decisions use exact rational or integer comparisons.

## From a quantile in slots to receipt

For each t call the [same pipeline](delivery.md) with t whole blocks. Receiving a valid certificate strictly before the earliest possible delivery of block t implies a hit by block t−1. A hit by t forces delivery by the closure cap on a valid execution. If the entire service envelope can fail with probability e, add e to the early upper bound and subtract e from the late lower bound without conditioning on the outcome or clock quality. These inequalities enclose each delivery quantile. Subtract opposite ends. All five bracket the target under the supplied 50,000 ppb illustration. The largest common integer allowance here is 156,639 ppb. It may never pay for failure of a security assumption.

| Reference minus candidate | Cold difference in seconds | Warm difference in seconds |
|---|---:|---:|
| Mandatory endpoint minus stopped reference | [23.836, 24.164] | [23.881, 24.119] |
| Same factors, cellwise minus coupling penalty | [41.836, 42.164] | [41.881, 42.119] |
| Coupled minus averaged | [27.836, 28.164] | [27.881, 28.119] |
| Stopped reference minus averaged | [70.836, 71.164] | [70.881, 71.119] |
| Mandatory endpoint minus averaged | [94.836, 95.164] | [94.881, 95.119] |

This is a conditional service projection. Each time profile needs a justified whole-job bound for each service including setup, waiting, links, backpressure, validation and delivery. The host measurements cannot establish those rare-event rates. The field `all_probability_conditions_met` covers only the five probability margins. For a time claim require `strict_lead_under_profile` for that pair and setup. This flag requires the probability margins of **both** procedures and a strictly positive lower difference.

For a checker costing h per block, let C₀ be its ready time and Pᵢ the producer completion cap. Unrolling Cᵢ = max(Cᵢ₋₁,Pᵢ) + h gives Cₙ = max(C₀+nh, maxᵢ[Pᵢ+(n−i+1)h]). To beat the baseline floor by at least one picosecond, set R equal to that floor less final delivery cost and one tick. The maximum h yielding strict separation is the smaller of floor((R−C₀)/n) and all floor((R−Pᵢ)/(n−i+1)). A negative value rules out separation by this envelope even with a free checker.

For the 42-second contrast this gives **1.236335245319 s** cold and **1.236595360926 s** warm per 250,000 slots. With a 1.25 s checker all probability margins still pass but the lower differences become −2.3640025598 and −2.3190025598 s respectively. This removes the guarantee. It does not prove a slowdown. The [tests](../tests/test_matched_power.py) cover the last admissible picosecond and the next one.

Recompute with `python3 -I scripts/matched_power.py`, optionally adding `--profile FILE` for an alternate [cost profile](../math/delivery-example.json). Generate a fresh plan directory with `--templates build/new-plans`. The project audit separately checks the input probability bounds and [terminal reference](../results/first_passage.json).
