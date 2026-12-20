# From the exact honest law to the sampling targets

The [power theorem](power.md) uses a rational nonsignaling distribution P. The original simulations first normalized each printed row. The [simulated paired delivery study](paired-design.md) used a sparse sampler. These probability laws differ. We give a certificate for carrying specific event bounds between *ideal* draws at these probabilities. A pseudo-random stream is deterministic given its seed. No test of physical drift or generator accuracy is inferred.

## Conditional change of law

P and Q use the same predictable experiment, including calibration and stopping. Only the conditional observation kernels may change. Include any auxiliary information used by the policy. At every history require Qᵢ absolutely continuous with respect to Pᵢ and let

    dᵢ = Σₓ (qᵢ(x)−pᵢ(x))² / pᵢ(x)

summing over every x with pᵢ(x)>0, **including** qᵢ(x)=0. Omitting such terms can understate the divergence. For P=(0.9,0.1) and Q=(1,0) the sum is 1/9, while the first term alone is 1/90. Extend stopped branches by identical neutral draws. Allow the dᵢ to change arbitrarily with the past, but require their sum on every path to be at most e < 1. Identical calibration kernels cost zero. A changed calibration law must be covered as well, for example by counting its individual draws before reducing to a histogram.

Write Lₜ for the product of qᵢ/pᵢ. Under P it has mean one, and Lₜ² divided by the product of (1+dᵢ) is also a mean-one martingale by one-step conditioning. Pointwise, that product is at most exp(e) ≤ 1/(1−e). Hence Var under P of Lₙ is at most e/(1−e). Apply Cauchy–Schwarz to Lₙ−1 and the centered indicator of an arbitrary event A. For p=P(A),

    |Q(A)−p|² ≤ p(1−p) e/(1−e).

This is the ordinary binary data-processing inequality for chi-square divergence with a conditional product estimate. The event may be a crossing at *any* authorized earlier time.

If p ≤ a, an upper bound is a + √(a(1−a)e/(1−e)), capped at one. Indeed for any candidate b > a the function (b−p)²/[p(1−p)] decreases on 0 < p < b. Its derivative has the sign of (p−b)(p+b−2pb). For a lower bound take the complement. Use continuity or absolute continuity at zero and one. [The calculation](../scripts/law_link.py) rounds corrections up with integer square roots.

## Size of the difference

Use the [two one-unit adjustments](../math/power.json) for P. Treat U as an independent fair bit conditional on X,Y and the three outcomes. Then V=U xor Y. Since this auxiliary kernel is common it cancels from the likelihood ratio. The following calculations on 32 symbols cover all six packed bits. The target of the multinomial uses the [documented final-category remainder convention](https://numpy.org/doc/2.3/reference/random/generated/numpy.random.Generator.multinomial.html). The sparse law is defined by the [seven cumulative edges per setting](paired-design.md).

Each of the exact row-normalized, binary64-with-remainder and sparse-grid laws has one-slot divergence less than 1.30 × 10⁻¹⁶. For 150 million ideal calibration draws at the second law and 60 million at the third, the sum rounds up to 2.727 × 10⁻⁸. Use e=3 × 10⁻⁸. The bound also permits other dependent changes satisfying the same pathwise budget. The computation uses rational representations of the actual binary64 inputs, assumes exact draws at those masses and does not assert physical realizability of every perturbed kernel.

All 20 [transported statements](../results/law-link.json) still resolve the 0.97725 target. The closest margin is 4,568 parts per billion. Selected bounds follow.

| Acquisition event | Direction | Original | Under the budget |
|---|---|---:|---:|
| Fixed average by 144.40 s, 20 ms looks | Lower | 0.977371297 | 0.977345538 |
| Fixed average through 144 s, 1 s looks | Upper | 0.977038513 | 0.977064456 |
| Fixed average by 145 s, 1 s looks | Lower | 0.977436760 | 0.977411037 |
| Calibrated common disagreement through 165 s | Upper | 0.976523237 | 0.976549463 |
| General calibrated scores through 139 s | Upper | 0.977191759 | 0.977217618 |
| Arbitrary outages, 20 ms looks at the stated deadline | Lower | 0.977308347 | 0.977282553 |

For feedback use the same controller kernel at each history under both laws. Different histories may induce different outages. Identical filler kernels consume none of the change budget. The result preserves the quantifiers of each original bound. It cannot replace the fixed averaged table with the tuned adaptive policy, flip a sufficient deadline to a necessary one, establish an honest laboratory law or establish security. Null validity is proved separately.

Run `python3 -I scripts/law_link.py`. Tests check equality to the independent exact model after merging disagreement orientations, equality of all sampling edges, an adaptive two-step tree on all its nontrivial events, and outward rounding.
