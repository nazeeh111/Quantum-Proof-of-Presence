# Supplemental check of delivery times on the March tape

This is a **secondary, descriptive analysis**. The [completed-score comparison](paired-delivery-design.md) had already closed with three misses. The [100 kHz](native-rate-design.md) and [three-service](triple-design.md) calendars had begun and had known interruptions. No durations from either open calendar were used. There will be no extra look, combined qualification, change to the primary inference or adaptive choice of thresholds. The original statistical claims stand or fall on their respective protocols.

## What to check

Independently check the released timelines against the original statistical commitments, releases, dispatch order, final stop, consecutive enrollments, policy and clock restrictions. Use both clocks and widen them by one millisecond plus 100 ppm of the larger value, rounding out in nanoseconds. Charge a missing receipt on any service as a miss for the whole joint event. For the marginal elapsed curves a wholly unresolved group contributes [0, infinity] on every arm. A timeout contributes [infinity, infinity]. The fixed identities on this particular replay require crossing. Treat any other returned decision as an error. Report delivered and possible counts, including the empirical 3909/4000 rank, for all assigned groups.

The 250 kHz calendars charge 20 complete calibration packets and at least 118, 119 or 148 test packets. The completed rule pays for the full last packet. The native-rate calendar waits for 2.5 s per packet plus a 27 ms one-way delay on each release. Use one request clock including dispatch, startup, instrument-read scheduling, calibration, registration, independent verification, publication and return. Time in the compiler can overlap input handling and cannot be added twice. Use measured clocks for the host. Remote transport is unmeasured. Quantile differences and within-request differences will be reported separately.

## Simultaneous sensitivity calculation

For a fixed design, time and service let $X_i$ be the binary indicator of delivery by that time and $p_i$ its conditional expectation given all previous requests. Use the actual shared-host filtration. One can apply the same proof to an underlying delivery time bracketed by the assumed clock envelopes. No clock error probability or failure of a trust premise is included. The target is the average of these conditional probabilities on the observed history, without any independence, mixing or constant-rate premise.

One can avoid conditioning on inaccessible true receipt times. Use two observable indicators at every time, delivery certain and delivery possible. Both take values in $\{0,1\}$. Missing pairs have values zero and one respectively. Conditional on the same recorded history, their expectations bracket the success probability under the hard clock premise. Apply the increasing factors below only to the certain indicator and the decreasing ones only to the possible indicator. This uses the same four factors per service and time. If working directly with a latent time, the history in the martingale argument must also contain previous latent indicators.

For each $r$ in $\{1/16,1/3,3,16\}$ the product with factors

$$
\frac{r^{X_i}}{1+(r-1)p_i}
$$

has mean one, by conditioning one factor at a time. Write $S=\sum_i X_i$. For each fixed look $n$ Markov's inequality and the arithmetic-geometric mean inequality give, except on an event of probability at most $\delta$,

$$
 [1+(r-1)\bar p]^n \ge \delta r^S.
$$

For $r>1$ substitute the certain count for $S$ to obtain a lower endpoint. For $r<1$ use the possible count for the upper endpoint. Use integer comparisons and round outward in millionths. Include every integer second from zero through 300 for each 250 kHz method, and through 600 for each native-rate method. Charge every potential look (180, 280, 348 for the pair, 140 native and 396 for the triple). With

$$
 \delta^{-1}=20\cdot4\cdot(3\cdot2\cdot301+2\cdot601+3\cdot301)=312880,
$$

a union bound covers this full list with probability at least 0.95 for fixed rules. There is no penalty for reporting a subset. If a launch would have stopped earlier, the proof for a later look may extend the process with arbitrary observations after closure. On paths reaching that look the observations are unchanged. Between seconds one may use the lower endpoint on the left and upper endpoint on the right by monotonicity. The reported count curves themselves use exact nanoseconds.

These intervals are a sensitivity check under a stated finite family. Their definition follows observation of earlier calendars. They do not authorize a retrospective confirmatory test or replace any registered joint error allocation. Separate tests at the probability target use their original, generally tighter bounds. All curves refer to requests on a known recording. Optical success, new-input generalization and the adversarial risk bound require separate evidence.
