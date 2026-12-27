# An upper bound for general predictable scores

At 5,372 slots, honest success is at most **0.977148044806** for the entire predictable class with the peak charge below. This excludes every earlier deadline by padding. The [four-stake construction](adaptive-stakes.md) attains the 0.97725 target by 5,431. This argument places the deadline in [5,373, 5,431]. A [stronger comparison](peak-tail.md) narrows it to **[5,407, 5,431]**. The exact optimum remains unknown.

## Question

In the [ideal ordered-return comparison](ordered-ports.md), how soon can **any** predictable sequence of calibrated scores reach the 0.97725 honest target? Keep the original peak charge 480 times the maximum slope, risk 2⁻⁶⁴, all earlier looks and the same honest model, including all labels conditional on a win or loss. This argument bounds honest power. It uses a family of auxiliary probability laws. There is no claim those laws are physically attainable.

The [previous calculation](../paper/ports/all.tex) used one fixed number of hidden marks. Here the number in the last part of a trial sequence can depend on the earlier observations. We also allow randomized mixtures of comparison laws. The procedure being evaluated never sees the marks.

## A charge for each realized count

Let P_z be the single-trial law with win probability z, retaining all conditional label probabilities given the bit. Add the uniform verifier share independently in every law. The laws P₃⁄₄ and P₁⁄₄ belong to the projected relaxation in this example. A nonnegative score with conditional mean in [1−cᵢ,1] on that relaxation has mean at most 1+cᵢ/2 on P₁, by the signed identity P₁=(3P₃⁄₄−P₁⁄₄)/2. Pretrial calibration and private randomization carry no information about the next symbol, and have the same kernels in every law.

Let Q be an auxiliary experiment that, before each trial, decides to mark or leave unmarked using previous observations, past marks and its own independent randomization. Draw a sure win with law P₁ on a mark and otherwise use P₃⁄₄. Conditional on the enlarged history before drawing a new symbol, divide the marks' factors by 1+cᵢ/2. This gives a nonnegative supermartingale. Pad after the stop to the common horizon with data, without changing the acceptance event A. If M marks occur over the entire sequence, set

$$
 \Gamma_m = \sup_{c\ge0}(1+c/2)^m e^{-480c}
 =\begin{cases}1&m\le960,\\
 (m/960)^m e^{960-m}&m>960.\end{cases}
$$

At the **first witnessing** prefix take c equal to its peak. Its corrected product is at least 1/(αΓ_M). The number of marks up to that time is no greater than M. Stop that corrected process at the witness or at the horizon. Nonnegativity and the expectation bound give

$$
 \mathbb E_Q[1_A/\Gamma_M]\le\alpha.
$$

This is a weighted bound even for a random final count. One cannot condition on that count and claim a new level-α test.

## Common mass

Let P use independent wins at a rational neighbor p of (2+√2)/4, with the same conditional law including every other label. Put R(E)=E_Q[1_E/Γ_M] on **observable** records, summing out the auxiliary variables. For s>0,

$$
 P(A)\le s + 1 - \int\min\{dP,(s/\alpha)dR\}.
$$

Indeed integrate the positive part of dP−(s/α)dR and use R(A)≤α. The inequality holds on the full padded space. If a conditional kernel for the other labels agrees, the overlap computed on win sequences is still attainable on that full space. The choices below use only win histories and hidden marks. In particular the acceptance event need not be a function of the win count.

With d remaining symbols and m past marks, define V(d,m,w) as the supremum of the overlap of a fresh honest d-step sequence with w times the following measure. Run a future comparison using only wins, marks and independent coins to choose further marks, and weight its outcome by Γ_m/Γ_final. At d=0 this gives min(1,w). For fixed (d,m), V is nondecreasing and concave in w. To mix w₁,w₂ with coefficients θ and 1−θ, choose the corresponding comparison experiments with probabilities θw₁/w and (1−θ)w₂/w, where w=θw₁+(1−θ)w₂>0. Pointwise concavity of the overlap gives the desired inequality, with approximation of suprema if necessary. At zero the value is zero.

At the next slot choose mark probability f. Let a≤Γ_m/Γ_{m+1} be nonnegative. Of the honest win mass p, allocate p(1−h) for comparison against unmarked wins and ph against marked wins. This allocation is for the proof only. The next comparison uses separate future laws for the three outcomes. Since min(x+x′,y+y′)≥min(x,y)+min(x′,y′), one valid lower bound on V(d,m,w) is

$$
\begin{aligned}
 &p(1-h)V(d-1,m,w(1-f)3/[4p(1-h)])\\
 &+ph V(d-1,m+1,wfa/[ph])\\
 &+(1-p)V(d-1,m,w(1-f)/[4(1-p)]).
\end{aligned}
$$

Zero-coefficient terms are omitted. In the marked branch a smaller a gives a lower bound by monotonicity. All choices of f and h in [0,1) in this construction are permitted. Take the largest of any finite list of lower bounds. No assumption about the unobserved labels of a physical system or about future marks is needed.

## The finite calculation

* Start with exactly 960 hidden marks, uniformly permuted within the first 4,967 slots. Given j losses the order is uniform under both laws. The loss count is binomial with 4,967 trials and probability 1−p for the honest law, and with 4,007 trials and probability 1/4 under the comparison. The first 960 marks have Γ equal to one. Denote the two masses by uⱼ and vⱼ. Set s=1/160. The lower overlap is a sum of uⱼ V(405,960,s vⱼ/(α uⱼ)), using the table lower bounds. Both masses may be rounded down before this substitution. The perspective is nondecreasing in each unnormalized input because it is a supremum of integrals of their pointwise minimum. Drop zeros and disjoint counts.
* Use p equal to the lower 64-bit neighbor. Add 5,372·2⁻⁶⁴ by coupling. Binomial masses are rounded down in units of 2⁻¹⁹² from one interior atom outward. Take m from 960 through 1,100. For a use the exact expression e·960·m^m/(m+1)^(m+1), replacing e by its degree-24 positive Taylor partial sum at one and flooring to 80 bits. At m=1,100 stop adding marks.
* Use f=0 and h=0, or take f equal to i/7 times (p−3/4)/(p−3/4+(1−p)a), i=1,…,7. Set H=fa/((1−f)3/4+fa) and h=H+bH(1−H) for b in {0,1/20,−1/25}. Only the resulting finite lower bounds matter.
* Grid points are wⱼ=(49/48)^j, −864≤j≤864. Interpolate the lower table linearly **in w**, justified by concavity of the exact supremum. Use zero at all exterior knots below the first point. In the cell immediately below the grid retain the chord from the fictitious zero value to the first knot. This is a lower bound by nonnegativity at the exterior knot and concavity. More distant cells contribute zero. Beyond the last point use its value. At a grid input a multiplicative argument shift always interpolates between the same two integer offsets. Round each branch probability times its two interpolation weights down separately in units of 2⁻³¹. The sum of six weights is at most one. Store values at the same precision, rounding every nonnegative sum down. Every unshifted integer sum fits within 2⁶². This needs no statistical or floating-point error allowance.

The [coefficient generator](../scripts/conditional_marks.py) uses rationals and the [integer propagation](../native/mark_overlap.c) uses unsigned 64-bit sums with a checked row budget. The result is an upper bound for the peak gate. It cannot be used to exclude success at the smaller finite charge from [the other comparison](adaptive-stakes.md).

## Independent checks

To verify the integer transitions directly, put $L=2^{31}$ and $r=49/48$. For each branch the row supplies an integer offset $k$ and weights $l,u$. Define

$$
 x=(l+u)/L,\qquad y=r^k(l+ru)/L.
$$

These are the honest and the comparison masses needed for two separate future laws. Indeed the two pieces of honest mass are $l/L$ and $u/L$, and the corresponding comparison masses are $r^k l/L$ and $r^{k+1}u/L$ before multiplying by the incoming ratio. Each pair of pieces can use its own independent mixture. For the three branches in order, the [second checker](../scripts/mark_check.py) verifies

$$
 x_0+x_1\le p,\qquad x_2\le1-p,\qquad
 \max\{4y_0/3,4y_2\}+y_1/a\le1 .
$$

Take the mark probability $f=y_1/a$. Then the unmarked probability covers the other two requirements simultaneously. All excess honest or comparison mass may be left unused in a lower bound. The same test at the mark cap requires zero mass on the marked branch. The reader uses its own lower enclosure for $e$ obtained by squaring a degree-24 partial sum at $1/2$.

Run `./mark-check` with Python 3.10+ and a C11 compiler. It regenerates the rational rows, verifies a small scalar control, recomputes the overlap and checks all 3,081 actions independently. The [saved rows](../results/mark-rows.txt.gz) contain the initial knots and transitions. The [result](../results/conditional-marks.json) binds the input and final row by SHA-256.

Add `--full` to repeat all 405 steps with separate code, using 64-bit lanes in unbounded Python integers. It checks the final row digest, then computes the initial loss masses directly from integer binomial atoms with denominator $2^{224}$ and omits loss counts outside 500 through 1,050. The full run matched the SHA-256 of all 1,729 final values and independently gave 977,148,044,806 trillionths. This slower verification needs no floating-point calculation of a probability. A reduced regression exercises the lower edge where a zero-padded interpolation cell still contributes through its upper neighbor.

At $s=1/160$ the common mass lower bound rounded down is 0.029101955194. The final upper bound of 0.977148044806 uses the **unrounded** integer sum and includes the coupling allowance before upward rounding. Rounding the intermediate decimal first can change the last digit.
