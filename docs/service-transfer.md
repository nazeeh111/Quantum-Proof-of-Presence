# Can earlier acquisition pay for delayed verification?

**Yes in the reference simulation. The paired target fails with drift and stress.** With a cold start, the completed score led the stopped reconstruction by at least **25.446983203 seconds** at 97.725% success under the specified delay model. The reference received free processing. This allows the most unfavorable pairing between input difficulty and the assigned service delay.

The projection combines fresh synthetic histories with costs from one earlier [280-request software replay](paired-delivery-results.md). That replay missed its registered criterion. No new photons, station timings or operating-system runtimes entered these projections. The simultaneous 95% limits cover Monte Carlo error. They cannot validate the transfer of costs to a new workload.

## What was frozen

We [specified the comparison](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/3a13f89) and [froze the implementation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/7f5e36e532be4215dc46209fcc4b513287f0a976) before generating the 6,144 days. The [registration](service-transfer-design.md) identifies the earlier tuning data, the known results and the 52 ms link. All [23 pinned inputs](../data/service-transfer.sha256) matched. Each method is a separate deployment at 2⁻⁶⁴ risk with 480 total units of conditional standard robustness and the same survey, settings, loss and timing assumptions. A verifier cannot try all six and accept whichever wins.

The primary comparison uses the completed score, the reference input law, cold setup and recorded costs at full scale. Both services must deliver checked crossings. The lead compares times on the *same request*. Subtracting two marginal target times would answer a different question.

The [completed score](advance.md) raises eligible payoffs and preserves the reference fitting rule. A look partway through a packet still pays for its full release. Across 2,048 reference days the completed service left 1,306,541 final slots unscored within its last packets. Those slots saved **zero** release time. The service saved whole packets earlier, charging 118.884 per day on average against 181.107 for the stopped reference.

## Statistical crossings before service delay

Use the first bounded job on 2,048 independent simulated days per regime. Refit on the preceding ten detector-clean minutes, equivalent to 150 million slots. Rejected history costs time. Every test minute counts even if a detector fails. A certificate may arrive after the 240-second operation window. Every method sees the same input on a day. Each factor choice precedes the packet it scores. Conditional sampling of a fragment from the one-second totals relies on exchangeability within a simulated second. It cannot recover hidden experimental order.

| Source law | Mean calibration span (s) | Days with a test detector error | Both primary scores crossed |
|---|---:|---:|---:|
| Reference | 600 | 0 | 2,048 |
| Drift | 600.908 | 17 | 1,898 |
| Stress | 611.455 | 143 | 862 |

The [generator](../qpv/models.py) evolves a two-state noise process each minute in the last two regimes. The degraded states add 1.2% and 5.5% local loss respectively. An outage maps detector outcomes to zero. These are hypothetical perturbations. Their frequencies on a real apparatus are unknown.

Each denominator below is 2,048. The remaining days timed out and count as infinite time to acceptance. No day used the calibration fallback.

| Method | Reference | Drift | Stress |
|---|---:|---:|---:|
| Reconstructed endpoint | 2,048 | 1,897 | 841 |
| Same score with stopping | 2,048 | 1,898 | 862 |
| Completed score | 2,048 | 2,047 | 1,105 |
| Tuned common score | 2,048 | 2,038 | 1,092 |
| Tuned average | 2,048 | 2,047 | 1,210 |
| Average locked after calibration | 2,048 | 2,047 | 1,207 |

**Repeated adaptation did not explain the main gain.** The tuned average never switched under reference or drift. Under stress it switched on 631 days. Relative to locking the initial choice, it finished earlier on six and later on eight. The 2,034 ties comprised **1,196 equal finite stops and 838 joint timeouts**. A timeout ranks after a finite crossing. The common score changed on 666 stress days.

## Projected elapsed time

At 250 kHz each packet corresponds to one second. Cold startup charges 30 seconds of readiness overlapping five seconds of link setup, then the full history and all packets through completion. Ready history removes this offset. The 32-job column allocates one thirty-second of the offset as an accounting share. Add 25 ms of serialization and 27 ms of propagation to the final release. Earlier transmission is assumed hidden. Widen each scheduled clock by 1 ms plus 100 parts per million.

Subtract the imposed final packet time from each previous upper receipt endpoint and truncate below at zero. Retain the missing pair at infinity. Costs include fitting, compilation, registration, queueing, verification, publication and controller work beyond the final release. The previous calibration had **five million** slots. The simulation uses **150 million**. Extra work must fit the assigned costs or be charged separately. The other tuned and locked alternatives borrow completion's delay law. The endpoint borrows the stopped law. Only the primary comparison uses both corresponding service implementations.

Each entry shows the empirical worst-pairing target in seconds, then simultaneous limits rounded outwards. The extrema may use different pairings. Infinity means no finite deadline attains the target. All stress rows are infinite in every column.

### Reference law

| Method | Cold | Ready | Share across 32 |
|---|---:|---:|---:|
| Fixed endpoint | 880.720 [880.720, 892.330] | 250.657 [250.657, 262.267] | 270.347 [270.346, 281.957] |
| Stopped reference | 871.248 [865.247, 884.666] | 241.185 [235.184, 254.603] | 260.875 [254.874, 274.292] |
| Completed score | 796.531 [791.530, 803.533] | 166.468 [161.467, 173.470] | 186.158 [181.157, 193.159] |
| Tuned common score | 824.534 [820.533, 833.541] | 194.471 [190.470, 203.478] | 214.161 [210.160, 223.167] |
| Tuned average | 795.531 [789.530, 802.533] | 165.468 [159.467, 172.470] | 185.158 [179.157, 192.159] |
| Locked average | 795.531 [789.530, 802.533] | 165.468 [159.467, 172.470] | 185.158 [179.157, 192.159] |

### Drift

| Method | Cold | Ready | Share across 32 |
|---|---:|---:|---:|
| Fixed endpoint | ∞ | ∞ | ∞ |
| Stopped reference | ∞ | ∞ | ∞ |
| Completed score | 836.541 [829.539, 850.543] | 203.477 [195.476, 218.479] | 223.167 [215.165, 238.169] |
| Tuned common score | 870.544 [863.538, 902.332] | 238.481 [231.474, 260.267] | 258.170 [251.164, 279.957] |
| Tuned average | 832.540 [827.539, 849.542] | 200.472 [193.476, 214.479] | 220.161 [213.165, 234.168] |
| Locked average | 832.540 [827.539, 849.542] | 200.472 [193.476, 214.479] | 220.161 [213.165, 234.168] |

Completion has a finite time under drift. The stopped reference timed out 150 times, so the required paired success is unattainable even at zero processing cost.

## Paired lead on the reference law

Subtract the candidate's latest arrival including delay from the earliest stopped release with free processing. Missing crossings or receipts prevent a lead. Positive values favor the candidate. The zero-cost column retains the interruption.

| Alternative | Suppress finite costs | Recorded costs | Double finite costs |
|---|---:|---:|---:|
| Completed score | 43.847 [41.844, 45.842] | 28.591 [25.446, 30.590] | 16.337 [12.046, 18.337] |
| Tuned common score | 22.842 [21.839, 24.838] | 9.582 [6.439, 10.584] | -2.672 [-6.961, -1.454] |
| Tuned average | 46.843 [44.846, 47.847] | 31.590 [27.447, 33.591] | 19.337 [14.047, 21.338] |
| Locked average | 46.843 [44.846, 47.847] | 31.590 [27.447, 33.591] | 19.337 [14.047, 21.338] |

The empirical lead is 28.590896823 s with simultaneous limits **[25.446983203, 30.589896823] s**. Assuming independent assignment instead gives 39.749319753 s. Doubling finite costs leaves at least 12.046876806 s. For the common score the sign reverses at double cost. The [delay budget](service-budget.md) guarantees at least one second of primary lead through a multiplier of 37847089600/13400106397, about 2.824, on all finite residual costs.

## Why one nanosecond matters

Represent each day by 35 equal units and each delay by 256. Of 71,680 units at least 70,050 must satisfy the target. For the primary empirical comparison, an unfavorable assignment gives only **70,015** at a candidate-minus-reference cutoff of −28.590896824 s. One nanosecond later the minimum is 70,050. The [independent checker](../scripts/transport_check.py) uses clock distribution steps and integer assignments to check all 270 adverse quantiles. This is the resolution of an integer calculation. Clock accuracy is much coarser.

## If the delay distribution is too optimistic

This is a **post-evaluation sensitivity analysis**. The primary estimate and frozen decision above are unchanged. We ask how much the assumed service distribution could overstate delivery at any deadline.

For scale $s$ let $G_s(t)$ be the fraction of the 280 service costs at or below time $t$ after multiplying finite delays by $s$. One cost is already infinite. Suppose the true service distribution in a new scenario has cumulative probability at least

$
 \max(0,G_s(t)-h/280)
$

for every finite threshold $t$. Here $h$ is a nonnegative integer. This assumption permits up to $h$ additional missing receipts per 280 assignments. It also covers any other redistribution respecting this one-sided bound. It applies to the marginal delay distribution, with no independence from the day. Absorb any failure of either service into an infinite delay for the pair.

**The least favorable distribution is attained.** Replace the $h$ fastest scaled assignments by infinity. At each $t$ exactly the lesser of $h$ and the previous count at $t$ disappears. Thus this replacement realizes the displayed lower envelope, even if several delays tie or $s=0$. Every admissible distribution has weakly smaller ordered quantiles. Coupling by the same uniform rank, randomizing inside atoms if needed, enlarges any admissible delay to one from this worst distribution while keeping the day's marginal unchanged. Consequently the previous adverse pairing calculation is sharp here too.

The following entries give conservative lower bounds on the primary paired lead in seconds, rounded down. A dash means the simultaneous upper limit on candidate minus reference time is nonnegative or infinite. An empty guarantee does not establish that the candidate is slower.

| Additional shortfall per 280 | Zero finite cost | Recorded finite cost | Double finite cost |
|---:|---:|---:|---:|
| 0 | 41.844 | 25.446 | 12.046 |
| 1 | 40.844 | 23.441 | 8.036 |
| 2 | 40.839 | 12.656 | — |
| 3 | 38.847 | — | — |
| 4–6 | — | — | — |

The large change at three extra losses reflects a recorded clock discrepancy. The largest finite residual exceeds 1,036 seconds. The last two of the seven order limits already have infinite upper endpoints. At six extra losses the worst distribution puts 7/280 at infinity. Its maximum finite success probability is 97.5%, below the 97.725% target even for an instantaneous candidate.

Run `./transfer-check --delay-stress` for the exact bounds and empirical estimates. The CSV uses candidate time **minus** reference floor in nanoseconds. Negative is favorable. For example, with $h=1$ and doubled finite costs, the upper endpoint is −8,036,067,764 ns. An additional deterministic candidate-only delay of eight seconds would still leave 36,067,764 ns under these assumptions. This calculation reuses the simultaneous order limits. It supplies no probability that a future service meets the assumed delay envelope.

## Reproduce

The first command requires only the Python standard library. It rechecks the [simulated days](../results/service-transfer.json.gz), [summary](../results/service-transfer.json), registration, cost profiles, ranks and delay assignments. Use fresh paths for outputs.

~~~sh
./transfer-check
./transfer-check --curve reference cold completed > curve.csv
./transfer-check --budget 1000000000
./transfer-check --assignment new-pairing.json
~~~

Use Python 3.12 and NumPy 2.3.5 for `./transfer-check --full` to regenerate all days or `./transfer-check --example example` for the first reference day with ordered prefix. The first evaluation checked 60 binned decisions and three ordered prefixes with separate verifiers.

The uncompressed simulation SHA-256 is `91699f2b6ef2f3004ff36b12e11dfd32d575c389d3b00a44756a1b998d3ed083`. The ordered example's registered plan digest is `ad78a0470c261f31c5d30b1ee7ee4390f3b6d00820d1b8659fe1efce8141b7ef`. These identify public reproducibility controls. No simulation proves a physical position.
