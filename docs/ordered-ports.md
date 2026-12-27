# Keeping the two return ports distinct

An ordered test can certify some inputs on which every **exchange-symmetric** score calibrated on the tripartite relaxation has success at most its false-acceptance level. This remains possible with the same measured bit sent to both ends and unequal, fixed channel efficiencies. Conversely small disagreements cannot rescue every weak signal. These are [law-specific results](../results/ordered-power.json), separate from [timed service](paired-service.md).

| Ideal law and analysis | Finding at target 97.725% |
|---|---|
| One return chosen by the setting | 5,459 slots suffice and are necessary for the family of fixed CHSH win factors with arbitrary valid stopping. The stated stake reaches at least 97.7335232691%. Looking only at that endpoint gives at most 97.6120662587%. |
| Same law, arbitrary predictable calibrated factors | With the peak charge [5,406 slots are insufficient](peak-tail.md). A [four-stake policy](adaptive-stakes.md) reaches the target by 5,431. The optimum remains open. |
| Fixed 99% and 41% return efficiencies | At least 97.8310604067% by 100,000 slots, or 0.4 nominal seconds. Both ports receive the same intended answer. |
| One mismatch per million in a nearly local example | Even ordered factors cannot reach the target over 60 million slots with the full 480 allowance. |

[Check a raw certificate](ports.md) or run `./port-check` to recompute the extension witnesses, three finite bounds, timing-tag controls and tests.

This mathematical study uses the same [space-time and resource premise](soundness.md). It changes neither a recording nor any previously registered decision. It is useful when one reply is more reliable for some inputs. There is **no selection of trials**. The verifier records both gated returns including every loss, on every trial. Which label contributes to a particular score is public before the settings are chosen.

## Exactly which distributions can occur in the relaxation?

Let $A,B,C$ denote signs corresponding to the three binary outcomes, conditional on measured inputs $(x,y,y)$. Define two labels $D,E$ by $(D,E)=(B,C)$ for $y=0$ and $(D,E)=(C,B)$ for $y=1$. Define $S_s(D)=\sum_{xy}s_{xy}\mathbb E(AD\mid x,y)$ for a sign array $s$ with product $-1$. Use the same definition with $E$.

**Projection.** A nonnegative normalized conditional measured table extends to a tripartite nonsignaling box exactly when the following conditions hold.

1. The $A$ marginal is independent of $y$. The joint $(B,C)$ marginal is independent of $x$.
2. The two binary boxes $(A,D)$ and $(A,E)$ are local, or equivalently satisfy all eight CHSH bounds each.

Indeed at distinct end settings $(0,1)$ the joint pair $(B_0,C_1)$ is independent of $x$. Draw it and condition $A$ on it and $x$. This gives a joint local model of $(A,D)$. The other off-diagonal setting gives the model of $(A,E)$. Conversely use those two local models for the two off-diagonal contexts, in their respective port orders. The joint pair at each such context is independent of $x$ by construction. Each marginal joining $A$ to one port agrees at both settings of the other port. Together with condition 1 this checks every nonsignaling constraint. There is no requirement of one global local model for all three parties.

For completeness the binary equivalence is Fine's theorem. For fixed $x$ write $p_i(a)=P(A=a,D=1\mid x,i)$ and $p(a)=P(A=a\mid x)$. Coupling the two responses conditional on $A$ gives exactly the interval

$$
 \sum_a |p_0(a)-p_1(a)|\ \le P(D_0\ne D_1)
 \le\ 1-\sum_a|p_0(a)+p_1(a)-p(a)|.
$$

The two intervals must intersect, since the one-port marginals already fix the remaining parameters of the joint pair. Intersection also suffices by conditioning on the common pair. Expand both cross-inequalities using all signs for the absolute values. If either sign choice is constant in $a$, its term depends only on the end marginals and the inequality follows from the corresponding single interval. Opposite signs in both sums give exactly the eight CHSH bounds.

## All maximal ordered scores

Take uniform $x,y$, an upper mean $U>0$ on the projection, and arbitrary nonnegative scores on all 32 ordered cells. Maximal means that increasing any entries without decreasing others is impossible at this bound. Modulo functions whose expectation is identically zero under condition 1, the maximal scores are exactly

$$
 U+u(s_{xy}AD-1/2)+v(t_{xy}AE-1/2)
$$

where $u,v\ge0$. Each nonzero direction has odd sign product. If both are nonzero then $s_{xy}t_{xy}$ must be **independent of $x$ at each $y$**. The actual table including zero-mean terms must be nonnegative. Its exact lower mean is $U-u-v$. A score with only one direction may assign the unused direction the same signs. There are 32 compatible ordered sign pairs before allowing zero coefficients.

Zero-mean terms are simple in the Walsh expansion at each $(x,y)$. Constant coefficients must sum to zero over the four settings. Coefficients of $A$ must sum to zero over $y$ at each $x$. Coefficients of $D,E,DE$ must sum to zero over $x$ at each $y$. No other coefficients occur in this null space. Indeed the uniform interior point permits arbitrary small variations in exactly the conditional moments not fixed by these equalities.

**Proof.** The polytope is finite-dimensional with finitely many vertices. A maximal score must attain $U$. Every cell must have positive probability at some maximizer. Otherwise it could be increased slightly, using the least available slack over the finitely many other vertices charging it. Mix the maximizers to get one with full support. Conversely a full-support maximizer forbids domination. Every feasible score is dominated by a maximal one by maximizing the sum of entries subject to dominance and the same upper bound. The uniform law gives compactness.

At a full-support maximizer, no nonnegativity constraint is tight. For either label at most one CHSH inequality can be tight. Opposite arrays cannot both attain 2 and any other distinct arrays share just two signs, with both corresponding absolute correlators strictly below one. By the normal cone description of a polytope, the score modulo the affine equalities is therefore a nonnegative combination of at most these two constraints. Equivalently use finite linear programming duality with the full-support optimizing distribution. Uniform sampling gives the factor $1/2$ shown in the formula.

If a column contains one match and one mismatch between the two sign arrays, both columns do, by parity. In each such column the sum of the two signed CHSH contributions at the matching $x$ is strictly less than $2P(D=E\mid y)$, and at the other $x$ strictly less than $2P(D\ne E\mid y)$. This contradicts joint equality at four.

Conversely, for compatible columns align the second label by multiplying $E$ by the column sign $s_{xy}t_{xy}$. Give both aligned binary marginals the uniform mixture of the eight deterministic assignments attaining $S_s=2$. At each setting each winning $(A,D)$ cell has probability $3/8$ and each losing one $1/8$. Subtract $1/16$ from each such cell and put the residual on agreeing aligned responses. Give each of the four ordered disagreeing triples probability $1/16$. Undo the column alignment. This is a full-support distribution with the two local marginals, a return pair independent of $x$ and mean $U$. In fact this witness is local. Draw independent fair predetermined $A_0,A_1$. At the unique $y$ where $s_{0y}A_0=s_{1y}A_1$ set both aligned outputs equal to that sign. At the other $y$ use two further independent fair signs. Undo the column alignment. This is a mixture of 16 deterministic assignments. Negating both sign arrays yields mean $U-u-v$. These bounds follow for every distribution since CHSH lies between $-2$ and $2$. For constant mean, uniform mass suffices.

For a nonconstant functional ($u+v$ positive), this maximizing witness puts at least $1/16$ on every measured output at every setting. No maximizer can do better. On any active CHSH face the eight losing binary cells have total probability one across the four settings, and each sums two ordered cells. In particular a pointwise increase by nonnegative entries of total $h$ raises the upper mean by at least $h/64$. This also certifies maximality against arbitrary asymmetric increases.

The charged slope after normalizing a maximal score is $(u+v)/U$. Pointwise domination at fixed $U$ can only improve the lower extremum, so the previous [predictor and prefix comparison](pointwise.md) apply. This is a characterization on the full nonsignaling projection. It does not identify the optimum in a smaller physical model.

## Exact comparison coefficient for a prescribed law

For a normalized nonnegative table $P$ satisfying condition 1, let $\mathcal N$ be the projection above. Put

$
 r(P)=\min\{r\ge0:P=(1+r)Q-rT,\ Q,T\in\mathcal N\}.
$

Then the following formula uses only two sets of eight correlators.

$
 r(P)=\tfrac14 \max\{0,\ \max_s S_s(D)-2,\ \max_t S_t(E)-2\}.
$

Each CHSH expression on the right is between $-2$ and $2$ on the two comparison laws, giving necessity. For sufficiency each label has at most one strict violation, by the two-shared-sign argument with weak inequalities. Two strict violations must be compatible since the mixed-column argument gives sum at most four. Take the simultaneous local minimum witness for the violated directions, filling in an absent direction with the active one. Use it as $T$. At the displayed $r$, $Q=(P+rT)/(1+r)$ has every required marginal and all violated inequalities have been brought down to two or below. Previously satisfied inequalities are preserved by convexity. If there is no violation, take $Q=P$. This proves the formula with attainment.

For a single binary marginal this recovers the local-noise calculation in [Goh et al., Appendix E, Eq. (E2)](https://arxiv.org/pdf/1710.05892#page=17) under $r=\lambda/(1-\lambda)$. The extra assertion is that the **same** subtraction works for the two crossed marginals while retaining the prescribed joint reply distribution in the signed combination. The [exact extension program](../scripts/port_geometry.py) constructs both eight-context distributions as rational tables and checks their full nonsignaling constraints.

This coefficient concerns observable probabilities. The adversarial resource in the [soundness theorem](soundness.md) is still standard robustness of the conditional **quantum state** at the cut. Never use $r(P)$ as an upper bound on that resource. In an honest-performance argument, if the exact conditional laws $P_i$ satisfy condition 1 and $\sum_i r(P_i)\le B$ pathwise, every normalized score with declared interval $[1-c_i,1]$ on $\mathcal N$ has conditional mean at most $1+r(P_i)c_i$. The same compensated product as in the soundness theorem then bounds the chance of a charged crossing by $\alpha$, now under this honest law. For a fixed law and $n r(P)>B$ the maximizing single direction has derivative $n r(P)-B>0$ at zero stake in expected paid log. A positive derivative alone gives no finite crossing guarantee.

### What small mismatch can and cannot do

Let $\bar P$ average $P$ with its port exchange. Write $d=\Pr(B\ne C)$ under uniform inputs, using $B,C$ as port labels here. Then

$
 r(\bar P)\le r(P)\le r(\bar P)+d .
$

The first inequality follows from convexity and swap invariance. For the second, any one signed sum changes by at most $\sum_{xy}\Pr(B\ne C\mid x,y)=4d$ on averaging. In particular when the symmetric law is in the projection, $nd\le480$ blocks a charged crossing above the risk level in the independent model. This does not imply failure at small $d$ if the symmetric signal is already strong.

There is also a pathwise log comparison. Preserve the original ordered predictor and its charge and average only the current factor with its port exchange. The averaged score is still calibrated. It equals the original on agreement and is at least half as large elsewhere. Through any prefix with $m$ mismatches and positive original product the log loss is at most $m\log2$, with less than an additional tick per mismatch for downward rounding. There is no assumed gain from asymmetric scoring on a tape with a copied reply.

## A separation under asymmetric loss

Use $s_{xy}=(-1)^{xy}$. Map bit zero to sign $+1$. An honest pair in state $(|00\rangle+|11\rangle)/\sqrt2$ is measured in the $Z,X$ bases on one side and along $(Z+X)/\sqrt2,(Z-X)/\sqrt2$ on the other. The operation computes $y$ in the target and sends the binary result to port 1 when $y=0$ and port 2 when $y=1$. The other port records zero, for instance by the fixed absence rule. Thus $D$ carries the measurement and $E$ is constant. All bits are retained. The win event $s_{xy}AD=1$ has probability $(2+\sqrt2)/4$ independently per trial. This is an ideal changed acquisition, not a transformation of the measured data. Use of the two ports needs the same authenticated timing and separation premises.

Exchange the two returns with probability one half for analysis only. Both crossed marginals now have correlators $s_{xy}/(2\sqrt2)$ because $A$ is fair. Their CHSH sums are at most $\sqrt2$. The joint return marginal is independent of $x$. By the projection theorem the symmetrized law is in the relaxation. For every symmetric predictable score of upper mean one, even selected using the earlier ordered outcomes, the current mean under the honest model is therefore at most one. The product is a supermartingale. No procedure requiring a crossing of this product at risk $2^{-64}$ with a nonnegative debit can have honest success above $2^{-64}$ in this model. This statement concerns scores symmetric in the two ports *on each trial* and calibrated on this relaxation. It makes no assertion about every conceivable physical protocol.

An ordered factor $1+c(s_{xy}AD-1/2)$ instead pays $1+c/2$ on a win and $1-3c/2$ on a loss. Its exact range of means is $[1-c,1]$. Here $0\le c\le2/3$ and the entire allowance of 480 enters the log threshold. The fresh settings, calibration, loss rule, cut and risk accounting do not change. The acceptance calculation uses the order of the two labels without any trial selection.

### Broadcast with static erasure channels

Use the same maximally entangled state and let $A$ measure $\cos\theta\,Z\pm\sin\theta\,X$ for its two settings. The prover measures $Z$ or $X$ according to $y$ and sends the **same bit** to both ports. Each independently keeps it with fixed probability $\eta_B$ or $\eta_C$, otherwise locking zero. Losses are independent of outcomes and settings in this honest model only. The two-port joint law is independent of $x$ and

$$
 S_s(D)=2(\eta_B\cos\theta+\eta_C\sin\theta),\qquad
 S_s(\bar D)=(\eta_B+\eta_C)(\cos\theta+\sin\theta).
$$

Here $\bar D$ denotes the crossed label after random exchange. With ordered efficiencies $\eta_B\ge\eta_C$ and angles between zero and $\pi/4$, there is a direction with $S_s(D)>2$ but symmetric CHSH maximum at most two for **some** angle exactly when $\eta_B>\eta_C$ and $\eta_B^2+\eta_C^2>1$. The maximum ordered half-sum is the Euclidean norm of the two efficiencies. If the norm exceeds one and the efficiencies differ, at the first angle reaching one the ordered half-sum exceeds the symmetric one by $(\eta_B-\eta_C)(\cos\theta-\sin\theta)/2>0$. A small increase in angle gives the claim. Equal efficiencies leave the two crossed values identical. This criterion is for the stated analyzer family.

For $(\eta_B,\eta_C)=(0.99,0.41)$ and $(\cos\theta,\sin\theta)=(12/13,5/13)$ the win probability is $3993/5200$ and $r(P)=93/2600$. Even on optimizing unbiased qubit directions on this state, each symmetrized CHSH sum is bounded by $\sqrt2(\eta_B+\eta_C)<2$. Indeed the underlying sum is at most the sum of the norms of the sum and difference of two unit directions, at most $2\sqrt2$. Symmetrization and the loss convention multiply it by the mean efficiency. For stake $167/5000$ and 100,000 slots, 76,519 wins suffice. Compute the mass just below that cutoff, descend by 1,500 exact binomial ratios with outward rounding and bound the omitted terms by a geometric series with the next, decreasing ratio. The endpoint acceptance lies in $[0.978310604067,0.978310604068]$. Monitoring earlier can only help.

### Low-mismatch negative control

In the first analyzer model set $q=1/\sqrt2$. Transmit the measured bit to both ports, to $D$ only or to neither with probabilities $q-\epsilon,2\epsilon,1-q-\epsilon$. Set every missing bit to zero. The measured bit is fair and the mismatch probability is $\epsilon$. For $0<\epsilon\le1-q$ the two crossed signed sums are $2\pm2\sqrt2\,\epsilon$. Averaging puts the law on the local face, while $r(P)=\epsilon/\sqrt2$. At $\epsilon=10^{-6}$ the total over 60 million trials is below 43, hence below 480. Every charged test in the stated class has success at most $2^{-64}$ despite the strict CHSH violation. This describes an explicit honest control, with no inference about the unavailable experiment.

## Timing question and proof obligations

All numbers below refer to an ideal changed source, with no setup or processing time included. They hold the original 60 million nominal slots and $B=480$ fixed. Observe every slot at 250 kHz. The threshold is $64\log 2+480c$ for a constant slope $c$. A success before a deadline counts and a timeout never does. The model and bounds were developed together, outside every recorded-data study.

**A sharp deadline for the fixed win score.** Consider any fixed $c\in[0,2/3]$. Write

$$
 f_{t,k}(c)=k\log(1+c/2)+(t-k)\log(1-3c/2)-480c
$$

for $k$ wins by slot $t$. A valid crossing requires $f_{t,k}\ge64\log 2$. The endpoint $c=2/3$ is interpreted by a one-sided limit. Smaller $k$ never improves this expression. Through 960 slots the derivative at zero is nonpositive. Through 999 slots the elementary upper bound $f\le c(t/2-480)$ still precludes a hit.

Use $c_*=31/200$ both as an executable stake and as a reference for bounding every fixed stake. For the latter bound use

$$
 -f''_{t,k}(c)\ge m_{t,k}=9k/64+9(t-k)/4,\qquad
 \sup_c f_{t,k}(c)\le f_{t,k}(c_*)+
 \frac{f'_{t,k}(c_*)^2}{2m_{t,k}} .
$$

At each time find an integer number of wins excluded even by this upper bound. Excluding $k$ at all stakes excludes every smaller count as well, regardless of the monotonicity of the quadratic bound itself. Giving an analyst the best stake in hindsight at each prefix is a relaxation only for bounding honest power. It cannot be used to accept a claim.

The win probability lies between consecutive rational numbers bracketing $(2+\sqrt2)/4$. Compute first-passage mass by convolving surviving masses at each number of losses with the one-slot Bernoulli law and removing every crossing state. Retain the removed mass for all later times. Thresholds depend only on time and win count, so the event is increasing in the individual win bits. Use the higher win probability and upward rounding for the all-stake upper bound and the lower probability and downward rounding for the executable test. States unable to reach even a future boundary may be dropped. In particular this approach tests all possible look times, even for the excluded class.

**A lower limit for arbitrary predictable calibrated scoring.** For any predictable nonnegative score let $c_i\ge0$ be a declared charge with mean in $[1-c_i,1]$ on every projected nonsignaling distribution. Require acceptance by a deadline to imply some prefix log score at least $64\log 2+480\max_{j\le i} c_j$. This class permits arbitrary changes of the tables and slopes, with no advance information about the next honest symbol. Its observations are $x,y,a,b,c$ with fixed names for the two ports, plus the same independent external randomization and prior information in the laws below.

Use $P_z$ for the law with CHSH win probability $z$, sampling everything else as in the honest protocol conditional on the win bit. The distributions $P_{3/4}$ and $P_{1/4}$ are both in the relaxation by the projection theorem. Their $D$ marginals are uniform mixtures on the two local CHSH faces and $E$ is constant. As probability vectors on measured cells, $P_1=(3P_{3/4}-P_{1/4})/2$. Hence the mean under $P_1$ is at most $1+c_i/2$. These are comparison measures for a performance inequality. No physical realization of a nonlocal comparison is assumed.

On $n$ slots fix $m$ marked places and draw independently from $P_1$ there, $P_{3/4}$ elsewhere. Divide each score on a marked place by $1+c_i/2$. The product is a nonnegative supermartingale. At acceptance its correction factor is at worst

$$
 \Gamma_m=\sup_{c\ge0} (1+c/2)^m e^{-480c}
 = (m/960)^m e^{960-m}\quad(m\ge960).
$$

This follows by bounding all marked factors up to the witnessing prefix using its peak charge. The probability of any acceptance by $n$ is at most $2^{-64}\Gamma_m$. Average over a uniform subset of exactly $m$ positions. Keep the marks hidden and pad the mathematical experiment to $n$ irrespective of stopping. Under this mixture $Q$ the total number $K$ of wins is $m+\mathrm{Bin}(n-m,3/4)$. Conditional on $K$ the entire history has the same law as under independent honest draws with any strictly interior win probability, on counts supported by $Q$. Uniformity of the locations follows from permutation invariance. Thus a test using the full labels receives no extra likelihood information at fixed count.

Take $n=5340,m=1033,k=4506$. Replace the honest win probability by a rational lower neighbor $p$ and charge at most $n$ times the one-slot difference by coupling. Let $P$ denote this product and $L=P(K=k)/Q(K=k)$. At supported counts $j$ the ratio of consecutive likelihoods from $j-1$ to $j$ for $j>m$ is $p(1-m/j)/(3(1-p))$. It exceeds one for $j\ge2200$. Allow all outcomes below 2200 for free. For the remaining outcomes bound the positive part of $P-LQ$ directly. With $\mathcal C$ denoting acceptance by slot $n$ this gives

$$
 P(\mathcal C)\le P(K<2200)+P(K>k)+L[2^{-64}\Gamma_m-Q(K>k)].
$$

The first term is at most $2^{2200}(1-p/2)^n$. Directed rational arithmetic on the tails leaves the result strictly below 0.97725 including the coupling charge. The bound covers all calibrated scores above, with any predictable changes and stopping times. It is narrower in scope than all physically secure tests. The [subsequent switch result](finish.md) improves on the best fixed win factor by a terminal bet on fresh settings. With adaptive stakes and [conditional comparisons](conditional-marks.md), the interval for the original peak charge narrows to 5,373 through 5,431. [Keeping the peak observed at a fixed split](peak-tail.md) further narrows it to 5,407 through 5,431.

## What was checked

At the executable stake $31/200$ the two per-slot lower log ticks are 74,643,542,995,765 and −264,616,799,520,785. The full gate is 118,761,419,555,836,544 ticks. Through slot 5,458 the simultaneous all-constant-stakes upper bound is 0.976649537608. At 5,459 the specified stopped test has lower bound 0.977335232691 while its endpoint-only probability is at most 0.976120662587. The necessary win count at each of those two last looks is 4,608. For arbitrary predictable calibrated scores by 5,340 slots the upper bound is 0.977129325295. The [integer calculation](../scripts/ordered_power.py) uses consecutive $2^{-64}$ probability neighbors and propagates masses in units $2^{-112}$. The likelihood calculation separately sums integer binomial masses, bounds the exponential denominator by positive terms and charges the rational approximation once. A second analysis using high-precision thresholds and a separate numerical recursion agreed at both adjacent times. Neither software latency nor a live apparatus enters these inequalities.

[Selecting a recipient by the setting](https://arxiv.org/pdf/0810.1175#page=2) already appears in Pawłowski and Brukner, Eqs. (3)–(10). The [original position analysis](https://arxiv.org/html/2601.16892v2) considers an ordered optimization before its symmetry restriction. The equivalence with CHSH is [Fine's theorem](https://arxiv.org/pdf/1403.7136#page=2). General results on maximal factors appear in [Clerico](https://arxiv.org/pdf/2606.06769v2#page=12). [Causey](https://www.census.gov/content/dam/Census/library/working-papers/1985/adrm/rr8501.pdf#page=3) gives a Bernoulli survival recurrence. [Elkouss and Wehner](https://arxiv.org/pdf/1510.07233#page=4) analyze fixed-time win counts and [Bancal and Sekatski](https://arxiv.org/pdf/2212.12558#page=2) discuss shifted binomial laws. The more specific questions here are extension of a prescribed full table, simultaneous active directions, joint subtraction and finite charged performance. Priority is unverified.
