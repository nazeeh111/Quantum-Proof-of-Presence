# A prospective delivery test on a known input

The [earlier clock results](march-delivery.md) and [ordered crossing slots](advance-results.md) are already known. The new observations will be **prospective paired host deliveries**. Register this comparison before engineering a paired service. Keep its evidence and chronology separate from all previous calendars. Commit the final implementation and checks before the first inferential launch. No engineering observation may enter the calendar.

## Question

On an authenticated replay of the ten 8 March 2017 NIST files, does the following joint event have average conditional probability greater than 3909/4000 over the enrolled requests?

* Both fresh services return a correct, independently checked crossing. The completed score delivers by **160 seconds**. The corrected reference with valid stopping delivers **no earlier than 167.98 seconds and by 300 seconds**. Use inclusive comparisons after widening the clocks. A success guarantees a 7.98 s lead and puts both services within the same 300 s deadline. It beats even an ideal causal reference bound. At 168 s its last packet has a lower release of 167.9822 s under the assumed clock error.
* Use the original stopped score and its [completed version](pointwise.md), including its prescribed additional looks. Retain the fitted plans, prior obligations, source, geometry and timing assumptions, 480-unit pathwise total standard robustness and one attempt at risk 2⁻⁶⁴. These are alternative deployments. Their results cannot be combined into an attempt. The old plan tests all 250,000-slot boundaries and needs 37,000,000 slots on this tape. Completion needs 29,499,402 slots. Charge it the whole 29,500,000-slot delivery. The 598-slot difference has no release-time advantage.
* Use the [cold calendar](march-arrival-design.md) only. Begin before launch, end after receipt of approval, matching the bytes and successful exit. No cached decision. Use the same startup barrier, on-demand reading of authenticated original files, calibration and refit, separate durable attempt registries and publication. Retain the 5 million calibration slots, 55,110,210 test slots and imposed 250 kHz packet clock. Hold every application read until the entire corresponding packet is available. Preverified packet index provisioning and the local recording are shared prerequisites. Include all on-request CPU, storage and local communication costs. No emulated link latency. The independent checkers may use different counting routines. The original service retains its fast implementation and may compile concurrently. Any benefit beyond the conservative release floor need not be attributable to the score.
* Use the lesser and greater of monotone and UTC elapsed readings, widened by 1 ms plus 100 ppm of the greater, rounded outward. Either service giving a different result is a fault. Any valid timeout is infinite for acceptance. Missing receipts, interruption or an unqualified time on either side mean **failure**. Retain partial records and charge both sides as unknown after an interruption.

## Order and stopping

Run one pair at a time, zero based, starting with the completed service first for even indices and reversing for odd indices. Both run concurrently with a common release barrier after dispatch. No next enrollment before settlement. The design permits arbitrary interference between concurrent processes, dependence through caches or previous launches and background workloads. Report timing as a property of this shared-host workload. Store the group before any candidate work and preserve the original ordinal. Never reenroll a failed request. Use the existing 1,500 s watchdog and exclusive lease. Reconcile interruptions only after verifying termination. A diagnostic, inconsistent receipt, failed identity, clock inconsistency or watchdog requires investigation and prevents automatic reporting.

There are three possible looks. At 180 pairs qualify with zero failures. At 280 pairs qualify with at most one failure. At 348 pairs qualify with at most two failures. Close at the first qualifying look. Also close at the first look with at least three failures, or at 348 regardless. No other stopping, time grid search, inspection of outcomes before a specified look, replacement or retry is allowed. Report a negative finding if qualification fails. A resource interruption preventing completion is inconclusive. Retain all assignments for a closing audit. Empirical delivery curves, worst margins, stage costs, order effects and quantiles are descriptive. No second chance at significance is provided by these summaries.

## A dependence-robust three-look guarantee

For the failure indicator $X_i$ let $p_i$ be its conditional mean given the complete past just before enrollment. At a fixed look of size $n$ put $q=91n/4000$. We bound the joint event

$$
  \sum_{i=1}^{n} X_i\le k,\qquad \sum_{i=1}^{n}p_i\ge q.
$$

For each deterministic look extend the filtered process beyond earlier closure by deterministic failures. Only probabilities on paths reaching that look are used.

On an enlarged space thin each failure given the past and outcome, with retention probability $u_i/p_i$ where $u_i=\min(p_i,q-\sum_{j<i}u_j)$, using zero at zero. Use independent external uniforms that have no effect on the original process. The conditional means of the retained Bernoulli variables are $u_i$. At the end append independent Bernoulli draws given the history, with means at most one chosen to fill any remaining deficit exactly. At most $\lceil q\rceil$ additional draws suffice, padding with zeros. On the joint event there is no deficit and the resulting count $W$ is at most $k$.

For convex $f$ put $V(s,r)=\mathbb E f(s+\mathrm{Pois}(r))$. Starting at $(0,q)$ update by one Bernoulli draw of conditional mean $u$ and subtract $u$ from the remaining $r$. The next expected value is at most $V(s,r)$ since a Bernoulli of mean $u$ is dominated in convex order by a Poisson of mean $u$, and independent Poisson variables add. Indeed the line through the values of a convex function at zero and one minorizes the function on the nonnegative integers. The argument is conditional and the allocated means may be predictable. At the end $r=0$ pathwise. Taking $f(s)=(k+1-s)_+$ gives

$$
  \Pr(\text{joint event})\le \mathbb E f(W)
   \le e^{-q}\sum_{j=0}^{k}(k+1-j)\frac{q^j}{j!}.
$$

Use a positive Taylor lower bound for $e^q$ in each denominator. For $(n,k)=(180,0),(280,1),(348,2)$ the sum of the three upper bounds is below 0.05. Addition controls the chance of qualifying while the mean conditional paired success probability at the chosen look is at most 3909/4000. The joint indicator is bounded by each marginal deadline indicator and the paired-lead indicator. Thus a qualification supports all three statements and a difference in marginal target deadlines on these requests without an independence assumption or further selection. This is a standalone 95% confidence statement conditional on the prior design history. It is separate from earlier families of measurements.

## Evidence boundary

The probability describes stochastic host service on one known recording. It cannot estimate the chance of an honest laboratory passing on new observations, the stability of the service on another host or the availability of future requests. The recording has two parties, one copied remote bit, synthetic shares and no position geometry. The imposed clock differs from its reported 100 kHz source. The [pathwise ordering](pointwise.md) of statistical acceptance is separate and assumes the same immutable input process with no feedback. The physical premises, clock bounds, access to the same input and correct capture remain external assumptions.
