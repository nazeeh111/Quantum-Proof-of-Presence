# How often is the same tape accepted earlier?

**The largest whole-second paired lead at 97.725% is 25 seconds if both procedures must accept by 240 seconds.** It becomes 26 seconds if acceptance of the faster procedure alone suffices when the slower one times out. This is an acquisition result under an explicit model. The difference between the two marginal acceptance quantiles is 42 seconds.

On one stream under P, both procedures accept with a lead of at least 42 seconds with probability in **[0.321340248, 0.321341035]**. After the change of law the interval is [0.321259362, 0.321421921]. A stream that reaches the first gate late has less time left to cross the second. The second gate uses the same history, including the overshoot.

| Probability requirement with law changes | Both accept | Credit a reference timeout |
|---|---:|---:|
| 50% | 38 s | 38 s |
| 95% | 27 s | 27 s |
| 97.725% | 25 s | 26 s |
| 99% | 24 s | 24 s |

| Required lead | Both accept by 240 s under P | Both accept, allowing law changes | Credit a reference timeout, allowing law changes |
|---|---:|---:|---:|
| 25 s | [0.986121741, 0.986121852] | [0.986101478, 0.986142115] | [0.986768339, 0.986808003] |
| 26 s | [0.977223969, 0.977224130] | [0.977198128, **0.977249971**] | [0.977864875, 0.977915973] |
| 27 s | [0.964421808, 0.964422032] | [0.964389724, 0.964454116] | [0.965056390, 0.965120199] |

Both comparisons hold for every law in the [conditional divergence budget](law-link.md). The weaker expression for the 26-second upper bound in the initial analysis missed the decision by 46 parts per billion. Accounting for late first crossings as well as early ones resolves it **29 parts per billion below the target**. The final 29 ppb inequality has a separate [Lean check](../formal/PairedHit.lean). In ppb let p be at most 10⁹−22,109,407−666,463 and let r satisfy 99,999,997(r−p)² ≤ 3p(10⁹−p). Adding suitable multiples of (r−p−25,841)² ≥ 0 and (p−977,224,130)² ≥ 0 gives r+29 ≤ 977,250,000. The recurrence and the likelihood argument supply the premises.

The [stored bounds](../results/paired-lead.json) apply the numerical error allowance before the law change. Monotonicity in the required lead settles all larger integer leads. Run `python3 -I scripts/paired_lead.py` to recompute them with the standard library. No data download or compiler is needed.

Compare the two [fixed one-second plans](matched-power.md) with **identical** increments and different certified lower means. The 42 s difference between their 97.725th percentiles does not answer this paired question. Here the two tests read the same tape under the specified honest law. No observed service time enters the calculation. The comparison fixes the 240 s horizon, the same geometry and trust, risk 2⁻⁶⁴ and the entire allowance of 480 conditional standard robustness units. The question and the analysis are post-evaluation. They do not change a service or select a timed contrast.

## Which event?

Use the same integer increments divided by 10¹⁵ as in the executable plans. Continue an independent tape through the horizon even if one test stops. Let T and R be the first whole-second crossings of a = 79.117806467836544 and b = 100.933528427836544 nats respectively. The first uses the coupling bound. The second uses the setting-wise lower bound. Always T ≤ R on a common input. Equality is possible. For example every slot can be the same largest positive symbol in the first second, an event of positive model probability. On a timed service even the ordering of receipts can differ.

Our primary event is **both accept by N = 240 and R − T ≥ k**. A timeout on either side is a failure. A second convention asks only for successful candidate acceptance and regards a missing reference acceptance as infinitely late. The latter can describe time-to-acceptance, but a reference timeout is no finite observed saving. We report the distinction.

Let S be the sum after each complete packet. Set d = k − 1. First calculate the probability V of R ≤ N and R ≤ T+d. Then the desired probability is 1 − P(R>N) − V. Under the second convention it is 1 − P(T>N) − V. All upper and lower decisions use integer probabilities with outward rounding. Subtracting two unpaired marginal quantiles would not compute either event.

## Smoothing one shared walk

Use the independent honest model P of the [acquisition theorem](../paper/power.tex). Each packet of 250,000 iid slot increments gives one increment Y. For the calculation only add independent noise to each packet equal to the sum of 32 independent uniforms on [−w/32,w/32], w = 10⁻⁸ nats. At every look through N, the change of the cumulative score is at most e = Nw. This deterministic coupling handles the discrete ticks, including exact ties at an inclusive boundary. Denote first hits of a pair of levels on the smoothed walk by T′,R′.

* For a **lower** bound on V use levels a−e,b+e. Count R′ ≤ N and R′ ≤ T′+d. These imply R ≤ R′ ≤ N and T ≥ T′.
* For an **upper** bound use a+e,b−e. Again count R′ ≤ N and R′ ≤ T′+d. On the original event the higher smoothed level has been hit by R. The lower smoothed level is reached no earlier than T.
* For each marginal survival probability use its own threshold minus e and plus e. Lowering a barrier decreases survival.

The inclusion proof uses the finite sentinel N+1 for a timeout. There is no extension beyond the registered horizon.

## One-dimensional recurrence

For a chosen pair of smoothed levels l<h let K(I) send a finite measure to its convolution with the independent noisy packet law restricted to I. Write |A| for the mass of A. Start A₀ at zero with unit mass, and set

    Aⱼ = K([−32,l)) Aⱼ₋₁,
    Bₘ = K([l,h)) (A₀ + … + Aₘ₋₁)/m,
    H  = K([−32,h)).

The sum inside B represents all possible times of a **first** lower hit. Its retained part is below the upper level. The factor 1/m controls the numerical scale. A jump reaching h on the first lower hit is already an upper hit. With no lower truncation, take m=N−d. The desired smoothed probability of R′ ≤ N and R′ ≤ T′+d is exactly

    1 − |Hᵈ (Aₘ + m Bₘ)|.

The two contributions to the subtracted mass are disjoint. When T′ ≤ m, avoiding the short lag requires survival below h for d steps after that first lower hit. The immediate jump to or above h fails this condition. When T′ > m, every upper hit through N is close enough to the lower one. Avoiding the event then means surviving below h for the last d steps after m. Future increments in either case are independent copies. Each history contributes once. The program divides the combined measure by m+1 before the d steps and rescales the final mass. This keeps the represented measures small. The finite [Lean argument](../formal/PairedHit.lean) checks the crossing order, both inclusions, the event split at m and the two timeout conventions. For the marginal at h just compute Hᴺ on a unit atom at zero. The [implementation](../scripts/paired_lead.py) never subtracts two dependent first-hit distributions as if they were independent.

For the artificial left boundary, the code proves E exp(−Y−noise) ≤ 1 from the one-slot expectation via log v ≤ v−1. A visit below −32 has probability at most exp(−32) by the maximal inequality. This single exceptional event covers every truncation in the decomposition on the same path. It suffices to charge it once per computed quantity.

## Controlling the Fourier tail

Recursive Fourier evaluation at discrete barriers is well established, for example in [Feng and Linetsky](https://doi.org/10.1111/j.1467-9965.2008.00338.x) and [Fang and Oosterlee](https://doi.org/10.1007/s00211-009-0252-4). The [proof kernel](../scripts/lag_kernel.py) uses a finite trigonometric polynomial with a uniform error bound. Its coefficients and repeated products use integers. No asymptotic normal approximation or unverified floating-point transform enters the decision.

Periodize the smoothed density with period P₀ = 192. For x,y in [−32,101] an extra periodic image requires a packet of absolute size at least 59. The spurious mass in any integration interval is at most 2 exp(−58) since both signed exponential moments of the noisy packet are at most exp(1). The spatial intervals have width below the period so images do not multiply that bound. Let νⱼ = 2πj/P₀. The Fourier multiplier is

    A(j) = (Σ pᵣ exp(−iνⱼ xᵣ))^250000 sinc(νⱼ w/32)^32,

with sinc(u) = sin(u)/u and value one at zero. Keep frequencies |j| ≤ 640. Above J = 10¹² the sum of the absolute coefficients is at most

    (2J/31) (32 P₀/(2πwJ))^32.

This follows by integrating x⁻³² beyond J. For 640 < j ≤ J, put φ = Σ pᵣ exp(−iνⱼ xᵣ). Then

    |φ|^250000 ≤ exp{−250000 Σ_{r<s} pᵣ pₛ [1−cos(νⱼ(xᵣ−xₛ))]}.

Expand |φ|² and use 1−v ≤ exp(−v). The program covers that entire integer band by successive inclusive intervals. Within [c,d] take the integer tick difference D for each pair and set U₀ = P₀ × 10¹⁵. Start the phase at r = (cD) mod U₀. If positive, min(r, U₀−r−(d−c)D)/U₀ lower-bounds distance in turns to the nearest integer over the interval. Otherwise omit that pair. Multiply by 6.282 and round down to 10⁻⁴ radians. As 1−cos is increasing through π, its degree-eight Taylor lower polynomial at this argument suffices. The program checks an exponent magnitude of at least 62 on each interval. Summing 2J exp(−62) and the last tail above gives less than 10⁻¹⁴. The resulting density error in L¹ on any interval of length at most P₀ is at most that sum, by Fourier inversion. Absolute convergence also gives uniqueness of this continuous representation.

## Numerical propagation

Use N₀ = 1,281 retained frequencies including both signs and zero. For a measure with coefficients cⱼ = ∫exp(−iνⱼ x) dμ(x), first form dⱼ = cⱼ A(j). The new density on I is the trigonometric polynomial Σ dⱼ exp(iνⱼ y)/P₀ restricted to I. Its retained coefficients are

    c′ᵣ = Σⱼ hᵣ₋ⱼ dⱼ,     hₛ = (1/P₀) ∫_I exp(−iνₛ y) dy.

These are the coefficients of the **restricted density**, without assuming that restriction preserves the finite band. Only the following smoothing convolution truncates frequencies. The following numerical bounds are for complex modulus.

1. Use scale V = 10³⁰. Machin's formula with 24 terms of each alternating series brackets π in an interval of width 1/V. Reduce a turn to [−1/2,1/2] and divide the angle by eight. The Taylor polynomial through degree 32 evaluated by Horner with coordinate floors costs under five units of 1/V, by the contraction 1/2 and the exponential remainder. Eight leaves, multiplication rounding and the π displacement cost less than 100 units. A complex product adds less than 3 units to the sum of the input errors. Indeed the product of errors over the whole tree is bounded by (128 × 250000)²/V² < 1/V and rounding costs at most √2/V. These estimates apply to products of exact values of modulus at most one.
2. Average with the exact probabilities and raise to 250,000 by a binary product tree. Allow 128 × 250000 units in total. Compute the smoothing multiplier as 1−νⱼ² w²/(6 × 32) with error at most (νⱼ w)⁴/24 by Taylor's theorem and the variance of the noise. Here |νⱼ| < 21. For hₛ use the difference of endpoint phases divided by i2πs for s ≠ 0, with the interval length divided by P₀ at zero. Including final conversion to scale Q = 10²¹ gives errors less than 2/Q for each multiplier and each restriction coefficient.
3. Each step stores coefficients with integer coordinates at scale Q. Form dⱼ with coordinate floors. After projection compute the finite convolution exactly before a final floor. The kernel checks norms of the stored input and dⱼ at most two. The difference between each stored c′ᵣ and the actual moment of the represented restricted polynomial is at most (4N₀+2)/Q. Averaging previously stored coefficients before injection adds less than 2/Q. In either case the next input has error at most 5N₀/Q relative to its represented measure. This is a local representation error, distinct from the accumulated error relative to the true law.
4. Relative to applying the exact restricted transition to that same represented measure, the coefficient multiplications and truncations therefore cost at most N₀(5N₀+8)/Q in L¹. Add twice the spatial and Fourier tails for represented measures of total variation norm at most two. The sum is below s = 4 × 10⁻¹⁴ per step. The exact restricted Markov operator contracts total variation norm on signed measures. Induction bounds accumulated errors by the sum of local errors. Every target submeasure has mass at most one, closing the assumed bound of two. The same argument works for the **average** of pre-hit measures.
5. Through the cut, the errors for Aₘ and Bₘ are at most ms and (m+1)s respectively. The input moment rounding of their weighted average is covered by the same 5N₀/Q bound. Both are submeasures, and the underlying sets for Aₘ and m Bₘ are disjoint. After d further steps, including the final moment error and the scale correction, the error is below (m+1)(m+1+d+2)s. For m ≤ 240 and d ≤ 26, together with the left-boundary error this fits inside a 3 × 10⁻⁹ allowance per probability. The smaller marginal recurrence uses the same allowance. Only after applying these allowances are probabilities rounded out to integer parts per billion.

The exact convolution packs integer coefficients shifted by 5Q into decimal fields of width 48. Each operand after the shift lies in [Q,9Q]. No product coefficient exceeds 1,281(9Q)² < 10⁴⁸. Each required middle coefficient contains all input terms once. Subtract the two shift cross terms and the square offset using a rolling sum. Multiplication uses Python Decimal on **integers only** with sufficient precision, exponent checks and traps for rounding. Three real convolutions give the complex product. The tests include direct signed summation, symmetry, extremal field widths and small paths with atoms on both barriers.

The [independent checker](../check.py) and the streaming producer agree on the common integer increments and thresholds before the calculation. The paired argument is about the probability of two outcomes on one honest tape. It cannot authorize an extra attempt, change the evidence debit or make simulation a position proof.

## From a paired lead to delivery

Use the common service assumptions of the [matched comparison](matched-power.md). Use a common tape and a common request-time origin. Require crossing by block 240 for each procedure. The checked receipts may arrive later. Let l(t) be the earliest possible receipt after t blocks and u(t) the conservative upper cap obtained by propagating startup, release, links, processing, checking and delivery. Both are nondecreasing. On a good execution with both tests crossing by N, the following bounds hold.

* For R−T ≥ k the receipt lead is at least min over 1 ≤ t ≤ N−k of l(t+k)−u(t).
* For R−T < k it is at most max over 1 ≤ t ≤ N of u(min(N,t+k−1))−l(t).

The [service calculation](../scripts/lag_delivery.py) debits twice the per-service exception probability in the unfavorable direction. It needs no independence between either time and the observations. These envelopes have to hold **under the actual joint workload**. Timing exceptions cannot cover an unsound verifier or violations of the physical assumptions.

With the [illustrative profile](../math/delivery-example.json), including 50,000 ppb of possible delivery failure per service, both procedures return and the receipt lead reaches at least **24.8364972012 s cold** or **24.8814972012 s warm** with probability at least 0.986001478 under the stated law budget. The largest receipt lead supported at the target probability is bracketed by [24.8364972012, 26.1635027978] s cold and [24.8814972012, 26.1185027978] s warm. The upper end uses the 27 s row. The 26 s row would yield a stronger upper end only if the per-arm failure allowance were at most 14 ppb. The lower endpoint still holds at an allowance as high as 4,425,739 ppb. A slow checker can erase even that lead.

Run `python3 -I scripts/lag_delivery.py` to check the [conditional calculation](../results/lead-delivery.json). Use `--profile FILE` for sensitivity to another cost profile. This changes no measured result. A missing endpoint is unresolved. A nonpositive lower endpoint cannot certify a strict advantage.

## All leads in one reverse pass

There is no need for 240 separate first-passage studies to get the full curve. The [curve program](../scripts/lead_curve.py) retains the normalized measures Cₘ=(Aₘ+mBₘ)/(m+1) for all cuts. Put I=[−32,h) and let gⱼ(x) on I be the probability, starting at x, of staying in I for the next j packets. Use zero off I. Then g₀ is the indicator of I. If f is the noisy packet density,

    gⱼ₊₁(x) = 1_I(x) ∫_I f(y−x) gⱼ(y) dy.

Represent the measure gⱼ(x) dx/P₀. Its initial coefficients are the restriction coefficients of I. Its update is the same restricted convolution with the **reflected** packet law. Conjugate the multipliers. The reversal acts on increments and leaves both barriers in place.

For d>0, the mass |Hᵈ Cₘ| is the integral of Cₘ against g_d. Use one connecting packet and write cⱼ and rⱼ for the stored Fourier moments of Cₘ and g_{d−1}(x) dx/P₀. The finite calculation is the sum of A(j) cⱼ conjugate(rⱼ) over all retained frequencies. At d=0 just use the mass. With m=N−d the complementary event on the smoothed walk has probability (m+1)|Hᵈ Cₘ|. A unit atom at zero in place of Cₘ gives the upper-barrier survival curve. Every duration uses the same table, not a refit at that duration.

For completeness, the reverse update also contracts the supremum norm on functions. Its local error bound is s for g itself. Multiplying the represented density by P₀ cancels the Fourier normalization. The same omitted sum controls the uniform error on I and the same spatial tail applies with the input and output interchanged. Thus the reverse supremum error after d−1 steps is at most (d−1)s. Its normalized measure has total variation norm at most two because |I|<P₀.

For the connecting packet, the two moment errors are each at most 5N₀/Q and the multiplier error at most 2/Q. The finite sum therefore costs at most N₀(20N₀+8)/Q, plus four times the Fourier and spatial tails, less than 2s. Compare first to the exact survival function against the represented forward measure of norm at most 1+(m+1)s. This costs at most ds in addition to the connecting step. Then use the forward measure error (m+1)s and the unit bound on the exact survival function. The final rescaling costs at most (N+1)(N+8)s including these errors, since m+d=N. The same absolute allowance of 3 × 10⁻⁹ suffices. All these bounds precede probability rounding.

The integer sequence of survival probabilities is independently computed by the forward-only method for both barriers. The direct calculation of the three critical leads uses no reverse step. A separate test compares the reverse recursion with enumeration of every word of a small asymmetric walk, as well as signed Fourier products and the direct finite projection. The tests use no timing data.

The largest absolute discrepancy across both shifts of the upper gate and 240 looks was at most 640 × 10⁻²¹ before rounding. The lower survival bounds at seconds 3, 80 and 81 differ by one part per billion between directions after rounding. The two outward intervals overlap at every look. The code compares all direct marginal bounds to the original digest, verifies the unrounded differences and checks overlap. Only then does it tighten each interval using the nesting of the events. Two finite hits in 1 through 240 cannot be 240 seconds apart.

Run `python3 -I scripts/lead_curve.py` to regenerate the [complete bands and discrepancy report](../results/lead-curve.json). The default checks byte identity without reusing earlier numerical state. Every interval in the 240 rows is under P. For any row apply the [law change](law-link.md) separately to the desired event, as in `transport_band`. These are deterministic probability enclosures under a specified law. The separate timing studies estimate conditional success with sampling uncertainty.
