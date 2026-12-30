# Paired visibility test and analysis plan

The [new pairs](visibility-reservation.md) were reserved after observing the [frozen simulation](broadcast.md). This is a follow-up selected on theoretical grounds. There are two prespecified, fully known possible laws. Their identity is hidden from the rule. The fixed rule and analytic inequalities are independent of the new paired outputs.

## The question

A pilot can count disagreements, yet miss the quantity most relevant for choosing a Bell score. Here the entire process of challenges and two receivers has **exactly the same law** at both visibilities. No function of that pilot record can learn which visibility is present. The isolated outcome is available in the same record and breaks this equivalence.

Use the primary and low-visibility conditions from the [earlier design](memory-design.md), called normal and faint. Both have stronger and weaker efficiencies 63/64 and 1173/2048, independent link innovations, persistence 9/16, analyzer cosine 12/13 and sine 5/13. Visibility is fixed at 63/64 or 15/16 throughout the pilot and test. Keep the entire 12,500-slot pilot neutral, reset the predictor at its end, and use a nontrivial score only after a sole click, labeling that port first. All current settings and replies, including losses, are retained. The schedule, trust, region, 4 microsecond slot period, 12,500-slot looks, 60 million horizon, single attempt, full 480-unit conditional standard robustness allowance and false acceptance bound $2^{-64}$ are unchanged. A pilot-based choice is fixed before any test slot. Thus the [same proof](soundness.md) applies even to a contaminated pilot. The honest calculations below need the specified laws.

## Fixed menu and choice

Use the exact [tables and witnesses](../data/visibility.json) at SHA-256 `4ffe2eb655377eb945d765ee3e0867233d558a5f470cab54d09a849fbc9ed8a8`. D is the earlier directed score, P the earlier plain score, F a separate ordered table compiled for independent links at the lower visibility. The three slopes are 0.033, 0.0125, 0.00627. The original selector uses P if the pilot has 2,907 or more disagreements and D otherwise. The new selector uses the following rule.

1. In chronological order take the first 5,900 neutral pilot positions with parity $y=0$.
2. At those positions count $a\ne (b\lor c)$, where a is the isolated outcome. If fewer than 5,900 qualify, use F.
3. With a complete count, use D for at most 340 errors and F for 341 or more.

The pilot restriction to one setting is for fitting. Every pilot factor is one. It changes no source or gate. It is never a test-phase postselection. The primary deadlines including the pilot are **600,000 slots (2.40 s)** for normal and **16,700,000 slots (66.80 s)** for faint. A miss by that deadline remains a miss even if a subsequent look crosses. The actual program continues to the first crossing or timeout.

## Why the receiver-only choice fails

This statement concerns a rule committing at the end of the pilot to one member of this specific menu. It can use the entire pilot history of challenges and ordered gated receiver bits, plus independent randomization. It cannot use a, additional labels, a prior identifying the law, a mixture or mid-test switching. The plan field `comparison_class` names only the restricted competitor. The new selector reads the isolated outcome. The two possible laws differ only in the isolated error roll. Every such selector therefore chooses D with the same probability $q$ under both. The first neutral test slot and equivariance of the scores under swapping both old and new labels make all the following bounds valid from either orientation at the end of the pilot.

Use the three-state matrix construction with states 0, + and − denoting agreement, lone strong click and lone weak click. Start from 0 at the end of the pilot. If $p_j$ is the law in true strong-first order, put $\pi_t=\sum_{L(j)=t}p_j$. With mask swap $\bar j$, $a_s=(1+s\rho)/2$, the tilted matrix is

$$
 K_{0t}=\pi_t,\qquad K_{st}=\sum_{L(j)=t}p_j(a_s W_j+(1-a_s)W_{\bar j}),\quad s=\pm1.
$$

For a bound on the probability of any crossing take the **positive tilt** $W_j=\sqrt{G(j)}$. A vector $u>0$ with $Ku\le r u$ gives the supermartingale consisting of the square root of the cumulative ideal product times the current state weight, divided by $\max(1,r)^n$ after n scored slots. Its starting value is $u_0$. At a first crossing the ideal log sum is at least T, the rounded 64-bit level plus full debit. The first scored slot is neutral and a hit necessarily includes an active slot. Thus by any horizon of n test slots,

$$
 \Pr(\mathrm{hit})\le
 \exp\{-T/2+n\max(0,r-1)+u_0/\min u-1\}.
$$

For D under faint the verified upper r is 0.999999981503542867, below one. Its probability of ever crossing is at most $8.5\cdot10^{-14}$ under that law and fixed charge. For P and F under normal by 600,000 slots the bounds are 0.054128948554030 and 0.000006218290402. Write $A=0.055$ and $B=10^{-13}$ for conservative limits. Normal success is at most $q+(1-q)A$ and faint success at most $1-q+qB$. The smaller is at most $(1-AB)/(2-A-B)<0.515$ by intersecting these lines.

For the original pilot, $q$ is especially close to one. The disagreement count is binomial with parameters 12,500 and $28149/131072$. Its upper tail from 2,907 is below $8.307\cdot10^{-7}$. Adding the D crossing bound gives **faint success below 0.000000831**, including the possibility that P would always succeed.

## Why the new pilot works

At parity zero, $a\ne (b\lor c)$ has probability

$$
 e(V)=\frac{1-V(12/13)(h+l-hl)}{2}.
$$

If the intended bit is zero, both returns are zero. If it is one, the OR sees it with probability $h+l-hl$. The intended bit is fair. The result is invariant under exchanging the current stronger link. Conditional on the parity tape, the selected errors are therefore independent Bernoulli trials under each model, even with correlated orientations. The [arithmetic reader](../visibility_check.py) bounds the normal error by the chance of too few parity-zero draws plus the binomial tail from 341, in total below 0.001. Faint error is bounded by its lower tail through 340, below 0.00007. It uses exact binomial masses and a final geometric remainder, since successive upper-tail ratios decrease.

For the selected correct table use instead $W_j=G(j)^{-1/3}$. If $U=10^{15}$ and $n$ excludes the pilot, a miss is bounded by

$$
 \exp\{(T+n/U)/3+n(r-1)+u_0/\min u-1\}.
$$

This bound is at most 0.021183964980284 for normal D and 0.022638946289333 for faint F. Adding the respective selection errors stays below 0.02275 in each case. At the preceding packet each displayed bound without pilot error already exceeds 0.02275. **No additional packet** is needed relative to the first sufficient packets of these two fixed witnesses. The calculation does not exclude a better witness, a weighted portfolio or other adaptive tests. All powers are rounded outward. For each matrix a separate reader evaluates the cell law, charge, entries, positive vector inequalities and tail arithmetic without calling the optimizer.

## Paired evaluation

Use the reserved identities 70000 through 70063 with one pair as the experimental unit. Every PCG64 word, including rejected words, is identical within a pair. Use the frozen [native decoder](../native/memory.c) with parameters as registered in the earlier design, generating all slots and retaining packet histograms and the complete pilot in volatile memory. The two generated records are identical apart from bit a by the decoder equations. Check that the masked pilots, every corresponding histogram after aggregating over a, and the final orientation and loss counters agree. A change in visibility that changes the challenges or returns is an implementation failure.

For each tape compute the first crossing for each fixed choice D, P and F using only the cumulative order-sensitive histograms through that look. Stop updating each score after it crosses. The two selectors choose from these first hits using only the first packet. Full tapes supply the counterfactuals, with no feedback to acquisition. On the first two and last pair, regenerate the selected prefix with the separate vector decoder and check the exact selected table, stopping point and accumulated score independently from raw packed bytes.

The primary descriptive result is the number of pairs on which the new selector meets **both** deadlines. For each law report both selectors and fixed choices by its own deadline, timeouts, rank 63 of 64 with infinity for a miss by the cap, and the restricted mean through 240 s. Give the exact equal-tailed 95% binomial interval for the joint count conditional on independent whole pairs. Marginal 97.725% guarantees need not imply that same joint probability. No acceptance criterion or additional experiment will be selected based on observed outcomes. No early exit, extension or replacement of assigned identities. Incomplete outputs are not reported as complete. Recalculate from scratch with another word buffer size and require complete equality. Fresh computation can resume after interruption on the identical fixed inputs. Do not rerun any host calendar.

This is an acquisition simulation. It measures no computation deadline, no device and no site. The new rule is retrospective with respect to the earlier failure and prospective only for these reserved controls. Receiver-only pilot failure and the repair are conditional analytic claims. They do not come from the observed proportion.
