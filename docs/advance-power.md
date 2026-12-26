# Paired delivery after completing a Bell score

**A lead of at least 43.733 s in cold delivery, with probability at least 97.7539261%**, follows under the specified honest input law, permissible change of law and example service assumptions. Both procedures must accept. This is a probability bound on a joint event for a common input. It is a projection. It uses no measured host time. It does not establish an optical rate, a real service guarantee or optimality.

Use `./advance-power-check` to check the numerical commitments, tilt, terminal marginal, error budgets, clock envelopes and arithmetic. `./advance-power-check --full` regenerates all absorbing walks. It requires Python 3.10+ only. See the [base curves](../results/advance-power.json), [gain calculation](../results/advance-credit.json) and [exhaustive reduced tests](../tests/test_advance_power.py).

## Keep the comparisons separate

Take the [fixed analytical reference](../math/matched-reference.plan), its original scoring and its [pointwise completion](pointwise.md). Both use the same region, window, 60 million available slots, 480 total conditional standard robustness, one attempt, and a $2^{-64}$ gate. The template is marked simulation. The [executable control](advance.md) uses an explicitly registered raw plan. Calibration time for fitted alternatives does not enter these fixed-score plans. Different fitted tables or an interactive laboratory require a new calculation.

| Comparison | Earlier procedure | Original reference | Difference supported |
|---|---:|---:|---:|
| Statistical marginal, whole-second packet index | By 147 | 216 | At least 69 s |
| Projected cold marginal at target | By 152.294 s | At or after 221.026 s | At least 68.733 s using unrounded limits |
| Projected warm marginal at target | By 147.349 s | At or after 216.126 s | At least 68.778 s using unrounded limits |
| Joint event on one input, both crossings required | Earlier by at least 44 packets | By packet 240 | At least 43.733 s cold or 43.778 s warm |

The marginal target is 0.97725. A separation of quantiles cannot be interpreted as the gain on one input. The [earlier same-increment comparison](paired-lead.md) compared two other plans with identical log increments. Completion here also changes some increments, in particular on disagreements.

## Crossings and a delayed comparison process

Work first with the independent 32-atom law $P$ in the [law certificate](law-link.md). All slots in a packet are grouped without discarding zeros. Let $S_n$ be the old cumulative log in units of nats after packet $n$, using the executable lower ticks. Let $G_n$ be the excess of new over old cumulative log. Then $G_n$ is nonnegative and nondecreasing on every common tape. Each packet has 250,000 slots. Let $T_c$ be the first packet with $S_n\ge c$ by $N=240$, with an infinite value on timeout.

Write $b=98.784923939836544$ and $a=66.457479047836544$ for the old and new charged thresholds. They include the full budget and rounded upper logarithm of two. The original hit is $R=T_b$. Let $A$ be the index of the packet **containing** the new first crossing, including a crossing on a fragment. Then $A\le T_a\le R$. These comparisons extend both calculations over a common continuation even if one implementation has already stopped. **Never use $T_a$ to issue a certificate.** The reduced threshold is lawful only with the transformed scores. Here it is a conservative comparison for power.

The direct one-look lower bound for $S_{147}+G_{147}\ge a$ is 0.978740286 by the [finite Fourier inequality](deadlines.md). Allowing the law change gives 0.978715301. The absorbing calculation puts the original hit probability by 215 in [0.976714324, 0.976714602], and by 216 in [0.979412112, 0.979412362]. The two inequalities still straddle the target after the law and service charges.

For the joint event $R\le N,\ R-T_a\ge d$, the [two-barrier method](paired-lead.md) yields the following nominal intervals.

| Lead in packets | Lower | Upper |
|---:|---:|---:|
| 42 | 0.984207580 | 0.984208474 |
| 43 | 0.977217773 | 0.977218985 |
| 44 | 0.967963085 | 0.967964679 |

Only the first row suffices. The third row is also checked by direct forward propagation to the cut, separately from the reflected recurrence. The interval for 43 describes the comparison process. It cannot exclude a larger lead for the actual test.

## Credit earned on the observed part of the input

Use $h=0.72$, $\theta=0.202$, $\lambda=11.8$, and $\tau=T_{a-h}$. The nominal joint event $R\le N,\ R-\tau\ge44$ has probability at least 0.978042981. On its intersection with failure of the desired lead we have

$$
  \tau < A\le T_a\le R\le A+43\le T_a+43,\qquad
  a-h\le S_\tau<a,\qquad G_\tau<h .
$$

For a single slot let $s$ be the old log and $g$ the gain. The 32-term sum $\mathbb E_P e^{\theta s-\lambda g}$ is at most 0.999999999511271 using directed exponential bounds. Hence $\exp(\theta S_n-\lambda G_n)$ is a nonnegative supermartingale under the **honest nominal law**. At $\tau$ on the shortfall event it exceeds $\exp(\theta(a-h)-\lambda h)$. The probability of this shortfall at a finite crossing is at most 0.008371094. This calculation has no role in cryptographic soundness.

One more restriction matters. Conditional on the stopped history, the fresh old-score walk $W$ has the original law. Extend it by unused independent packets only for this comparison. Let $F$ be its first time reaching $h$ and $J$ its first time reaching $b-a$ in 240 fresh packets. Then on the lost event,

$$
  J\le R-\tau\le T_a-\tau+43\le F+43.
$$

Indeed the remaining distance to $b$ exceeds $b-a$ and the remaining distance to $a$ is at most $h$. Both walks use the **same** future draws. If $J$ is finite then $F\le J$. The nominal conditional probability of $J\le240,\ J-F\le43$ is at most 0.045170277, from the identical cut recurrence with these two smaller barriers. The loss is bounded by the product, rounded up to 0.000378125. We did not condition the future on the reference eventually hitting. Only the necessary shortfall event up to $\tau$ enters the conditioning.

For an ablation, one could instead take the union of $F>5$ and $J\le48$. The two upper bounds 0.053946331 and 0.099760906 give only **0.976630185** for the final delivered probability. This misses the target. Charging the joint suffix event gives 0.977664856 nominally. Apply the conditional divergence allowance once to the original finite-tape event. The auxiliary continuation has disappeared from that event. The lower bound becomes 0.977639261 before the service charge.

## Numerical and clock allowances

The [kernel proof](paired-lead.md) uses a 192-nat period, 640 positive modes, spatial cutoff −32, fixed point $10^{21}$ and a three-part-per-billion pad. For the reference here the smoothing support is $10^{-7}$ per step and the checked frequency band ends at 90,000,000,000. The [script](../scripts/lag_kernel.py) covers the integers after mode 640 in 2,298 intervals and bounds the discarded coefficient sum by $214\cdot10^{-18}$. Move each comparison barrier by 240 times the smoothing radius in the adverse direction. The greatest forward versus reverse survival discrepancy is at most $682\cdot10^{-21}$. A direct check on the cut law uses 197 steps to the cut and 43 more through the common upper barrier. The integer proof budgets cover that entire sum. An unresolved frequency or budget violation aborts. The numerical settings are specific to this law.

In the [service example](../math/delivery-example.json) startup overlaps preparation, loading and detector readiness. Bound reference arrival below by earliest registered start, earliest last slot and minimum transport. Bound the other service above by delaying both fragments until the full packet arrives. Pay two fixed costs and a full packet of per-slot work at each stage even if the first fragment crosses. Process production and independent checking in separate serial queues and add close plus another 100 ms to that receipt. Both release bounds include geometric gate, offset and drift uncertainty as appropriate. For every earlier hit packet $j\le196$ subtract its latest receipt from the earliest reference arrival at $j+44$. The minimum over these differences is 43.7334972202 s cold and 43.7784972202 s warm. No independence of service exceptions is required. Charge 0.00005 for each, giving **0.977539261**.

An unverified timing profile is an assumption. The paired comparison on [one known input](paired-service.md) separately includes empirical fitting, waits for full packets and measures actual local receipt. No probability derived here is an estimate from those clocks.
