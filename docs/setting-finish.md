# A single early decision using the final settings

The [full length optimization](rank-budget.md) extends this calculation to every fixed number of final setting pairs. This page gives the smaller three-pair case and the original certificate format.

The ordinary fixed average has a proven 97.725% deadline of 145 seconds with whole-second looks under the [explicit honest law](../paper/power.tex). A single look with that score alone falls short even through 144.90 seconds. The following rule reaches the same target by **143.438856 nominal seconds** with one early decision, three reserved setting pairs and a possible later continuation. The calculation concerns acquisition only. It is a new mathematical design after the earlier studies. It uses no outcomes from the running timing studies to choose the rule. No empirical comparison or hardware saving follows from it.

At 250,000 slots per second use the same 60 million scheduled slots, nominal position region, window, fresh independent X,U,V, return assignments, one attempt, total conditional standard robustness B = 480 and risk 2⁻⁶⁴ as for the [fixed average](deadlines.md). Write Y = U xor V. Use the 16 integer entries in [the average table](../math/deadline.json) and the same directed ticks. Denote 10¹⁵ ticks by Q. Every scored slot uses the arithmetic mean of the two port factors, including disagreement. The maximum coefficient in ticks is 53,037,797,200,000. The charged gate is g = 69,819,562,211,836,544 ticks. Pay it in full at both looks.

## The first qualifying slot

Fix b in {0,1,2,3}, a deterministic early look N, the preceding N−b ordinary increments and the one-eighth reserve. Only the b fresh pairs may supply the final rank. These are the first possible target deadlines in this class under P. The earlier upper bounds allow exact log arithmetic. The achieved lower bounds include downward rounding of the increments and upward rounding of the gate.

| b | First total slots | Nominal acquisition, s | Power at any earlier look, upper | Power here, lower |
|---:|---:|---:|---:|---:|
| 0 | 36,232,677 | 144.930708 | 0.977249989265 | 0.977250001717 |
| 1 | 35,995,319 | 143.981276 | 0.977249998048 | 0.977250010522 |
| 2 | 35,893,774 | 143.575096 | 0.977249990313 | 0.977250002787 |
| 3 | 35,859,714 | 143.438856 | 0.977249996213 | 0.977250008683 |

The construction saves 372,963 scheduled slots or **1.491852 nominal seconds** against the otherwise identical single-look score. A system taking more than that difference in extra processing can lose the gain. The probabilities are close to the target by design. Drift, a changed honest law, errors in the acquisition rate, an earlier eligibility choice or missing packets invalidate this exact power comparison.

Run `python3 -I scripts/scalar_cdf.py` to verify the [slot certificate](../results/scalar-deadlines.json). The verifier divides the exact characteristic function by the matching Gaussian and keeps 39 Taylor degrees of the resulting multiplier. Cauchy's estimate bounds the analytic remainder. A modular phase check covers all 38,704 intervals from frequency 8 to 96 billion. Smoothing shifts the two cuts by 2×10⁻⁹ nats in each direction. The CDF error after those shifts, including evaluation, is bounded by 10⁻¹³. The two analytical envelopes are monotone by a derivative bound over the required range. The lattice CDF itself need not be monotone across lengths. The earlier calibrated-class result excludes all deadlines through 139 seconds. The upper comparison concedes 36,500,064 ticks for all possible ordinary-log and gate rounding losses before testing the preceding slot. Independent numerical quadrature of the characteristic function corroborated the adjacent values. Truncated quadrature alone does not justify the certificate.

## Rule

1. Accumulate the ordinary lower log ticks S on exactly 35,859,711 consecutive slots for the earliest three-pair design, or 35,874,997 for the 143.50 s illustration. The next three slots are scheduled and retained. Use only their three setting pairs (X,Y) as base-four digits X+2Y in arrival order, most significant first. This gives a rank R from 0 to 63. The choice of these positions and the complete betting function are fixed before starting. Missing challenges or gaps invalidate the attempt. Fix the function of S before any of the three digits is revealed.
2. Set M = 64 and ρ = 1/8. For j from 1 through M compute w(j) = ρ + (1−ρ) M/j. Find the largest j with S + lower(Q log w(j)) ≥ g, or zero if none qualifies. With j = 0 use factor one. Otherwise use w(j) if R < j, and ρ on the remaining ranks. Add the directed lower log ticks of this single factor. Accept on reaching g.
3. On a miss, keep the realized factor including any loss. Resume the same ordinary average through slot 60,000,000. Check once more against the same gate. There are no replacements, retries, or decisions inside the three reserved slots. No calibration, feedback from the source, external random beacon or extra clock window is required. A practical system needs to handle this boundary and verify all fields. Any different source behavior requires new acquisition.

The rank need not arrive in a separate packet. A verifier can precommit the rule and process disjoint fields of a single sealed packet in this order. The instrument must still generate fresh settings sequentially. A post hoc subdivision chosen on the same data would be a different procedure.

## Soundness

Given any prefix, the three successive setting pairs are uniform conditional on the entire earlier history, including hidden systems and resource use. Induction gives a conditional uniform rank. For positive j the conditional expectation of the multiplier is [j w(j) + (M−j)ρ]/M = 1. The same holds when j = 0. At the digit level take the conditional expected final wealth for each possible leading string. The ratio of consecutive conditional expectations is a positive predictable function of the next settings alone with mean one for every local assignment. The ratios telescope. Their coefficients are zero and we round the product's log only once. This explains membership in the [calibrated class](../paper/power.tex) and does not assume independent device outputs.

Insert this step between the ordinary factors of the [stopping proof](soundness.md). The unobserved log charge on an ordinary step is bounded by its sensitivity times the conditional resource usage. The charged gate still covers the entire cumulative cost, including any allocation concentrated before the first look. The two possible hits are crossings of one process. The debit remains unchanged after a losing rank. A second free draw or restarting the score at zero would invalidate this argument.

## Why the count is optimal for this last step

Fix the ordinary prefix and allow one fair terminal multiplier on M equiprobable ranks, with no value below ρ. The same calculation applies when its mean is at most one. If S is below g and j ranks reach the charged gate then each needs a factor of at least exp((g−S)/Q). Since all other ranks cost at least ρ, summation forces exp((g−S)/Q) ≤ w(j). Paying all j winners equally and the other ranks exactly ρ attains the bound in real arithmetic. For S ≥ g all ranks can win. This is a finite-rank version of randomized Markov testing. See [Ramdas and Manole](https://doi.org/10.1214/24-STS952). The comparator fixes the ordinary score, the ordinary prefix length, the one early look and the allowed last-step information. There is no claim of global optimality among adaptive Bell procedures.

For v > 1 write v = 2ᵃ u with 1 < u ≤ 2. Use a floor(Q log 2) + floor(Q log u). For v < 1 negate the corresponding sum of upper ticks for 1/v. The lower log of one is zero. A discrete tie can change the hit count. With zero replies in all 35,859,711 ordinary slots and setting counts (93, 29,022,937, 604,495, 6,232,186), S is 65,791,980,865,774,127. The first directed threshold is one tick higher. The combined real logarithm would allow one winning rank. The [regression](../tests/test_setting_finish.py) checks this case. Only the ideal rule is pointwise optimal for early hits.

The payout is [stochastic rounding](https://arxiv.org/abs/2305.11126v4) of one onto the two levels. With u = (R+1)/M, the ideal rejection threshold on exp((S−g)/Q) becomes u/(1−ρ+ρu), a superuniform variable. The rank calculation is related to [finite bold play](https://doi.org/10.1239/jap/1175267173). One could sometimes pay less on a win and leave more on a loss, as in [overshoot corrections](https://arxiv.org/abs/2410.16076v4). We do not claim optimal continuation power. No general randomization principle is new here.

The rank is independent of S under the specified honest law P. Summing the conditional winning fractions gives

    Pr(early hit) = (1/M) sum_{j=1}^M Pr(S ≥ g − lower(Q log w(j))).

For an upper bound on any such terminal rule replace the lower log ticks by upper ticks. In both directions a tie passes. The complementary CDF argument is the displayed integer threshold minus one tick. Use the [finite-frequency bound](../paper/deadline.tex) independently at each argument. Rounding log w uses positive dyadic range reduction and the same rational odd series as the base proof. The error bounds are deterministic.

| Reserved pairs at 143.50 s | Lower power of construction | Upper for any terminal rule in that row |
|---:|---:|---:|
| 0 | 0.972251245980 | 0.972324515873 |
| 1 | 0.975640269470 | 0.975707736369 |
| 2 | 0.976977659468 | 0.977042775227 |
| 3 | 0.977411342991 | 0.977475669910 |

Here b pairs mean 35,875,000−b ordinary slots and a rank on 4ᵇ outcomes. Thus three pairs are necessary and sufficient with this reserve. With the smaller floor 1/128 even two suffice. At 144 s a single final pair with floor 1/8 suffices. In an extension beyond the five-bit table class, if the redundant split bit is available, two final triples provide six fresh bits. With two reserved slots and floor 1/8, five uniform bits suffice while four fail. Fewer bits can be embedded by ignoring bits of a larger uniform rank. The mean-one condition for that extension is over fresh triples. Conditioning on a favorable split bit before choosing the function can fail. These comparisons never use trial outputs to make a fresh uniform rank.

For a rule reserving exactly three positions, 143.50 s is also sharp on the half-second grid. Up to 139 s the previous calibrated-class converse applies. For a subfair terminal rule distribute unused mean uniformly across ranks and express the result by consecutive conditional ratios, using one after a zero parent. For each of the eight remaining shorter deadlines, any terminal rank rule has success bounded above by E min(1, exp((S−g)/Q)), even with no positive reserve. Integrate the event exp((S−g)/Q) ≥ u for u uniform in (0,1). The integrand is nonincreasing. Bound it above by one on the first interval and use the left endpoints j/128 for j from 1 to 127 on the others. Apply the same directed CDF bound. The largest resulting upper bound is 0.976525323154, at 143 s. We check all eight cases without assuming monotonicity across different procedures.

## What happens after a loss

For a hypothetical continuation sample all 60,000,000−3 ordinary slots under P. Let X be an ordinary increment in nats including downward rounding and let a be the directed lower log tick count at ρ. Missing both looks implies their sum in nats is below (g−a)/Q. Markov's inequality at tilt −1/2 and log u ≤ u−1 bound the miss probability by

    exp((g−a)/(2Q) + 59,999,997 (E exp(−X/2)−1)) < 2⁻²⁷.

This is an unconditional bound on missing both looks. It is not a conditional guarantee after observing a particular loss. It requires the same continuing honest law. Input-dependent outages, prediction errors, late physical packets or slow checker delivery can change it.

Run `python3 -I scripts/setting_finish.py` to check the [integer report](../results/setting-finish.json). The earlier acquisition theorem, simulation splits and measured studies stay unchanged.

## Replay and check

```sh
./replay --settings --export build/xy-example
./replay --settings --control recover
./replay --settings --control timeout
python3 -I setting_check.py build/xy-example/checked/plan \
  build/xy-example/checked/trace.jsonl build/xy-example/checked/certificate.json \
  --raw build/xy-example/checked/prefix.slots --exact-size --require-crossing \
  --pin 469d061efc7bee584a0152bbe3d0f7f0c93a642e7060614f1e1f43f99700654b
```

The first control deliberately biases the settings and puts the prefix about 0.69 nats below the gate. Exactly 29 ranks qualify. Rank zero wins. The other controls use rank 63 and retain its loss. After the loss the lower score is 67,050,093,299,786,316 ticks. Both continuations have exactly 24,140,286 remaining slots. One reaches the gate exactly. The other ends one tick below it and times out. Ignoring the loss would wrongly accept the second. Every control is manufactured and tests the reader only. With NumPy 2.3.5 use `./replay --settings --sample 0` to try a pseudo-random stream from the independent law. Two examples selected for branch coverage are indices 124 (rank 43, cutoff 5, later recovery) and 153 (rank 24, cutoff 29, early crossing). We inspected indices starting at zero until seeing both outcomes with a nontrivial cutoff. These examples do not estimate power. With [the original five signed files](beacon.md) and cryptography use `./replay --settings --source raw`. On this one transfer, the ordinary prefix already meets the gate. All 64 ranks work and the signed-source example therefore exercises no randomization gain. Its precomputed plan pin is `f945ee1284017d40a26824be4b33d4c9a872f66514b13ba4c945d2ddc6f30b53`.

Each replay retains a fresh checked prefix under build, about 36 or 60 MB for the default packed format. Use --export with a new path for an explicit location.

The [streaming issuer](../scripts/setting.py) requires a registered plan, independent plan pin and persistent SQLite ledger. It spends the only attempt before opening the input. Use `python3 -m qpv.setting PLAN INPUT NEW_DIRECTORY --ledger LEDGER --pin SHA256` with a real ledger under trusted custody. Use `-` for an unbuffered standard input. Ordinary packets end exactly at the precommitted boundary. A short read leaves the attempt spent. Only after a separate process checks the preserved prefix is the certificate published. The [independent program](../setting_check.py) imports only [the stand-alone reader](../check.py) from this project and reconstructs the choices and first crossing. A packed replay needs Python 3.10+. The time-tagged format uses the [laboratory contract](laboratory.md) with NumPy for independent decoding, including the three reserved slots. The input label and calibration hash identify the registered design. They do not authenticate a source. The host, local storage, clock truth, complete registration, fresh settings and all circuit assumptions still require outside evidence. No trial is physically repeated by any of the replay commands.
