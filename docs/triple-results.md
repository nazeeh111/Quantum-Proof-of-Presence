# Checked delivery with three concurrent services

**The registered test failed by one group.** Of 396 requests, 392 met the joint deadlines. At least 393 were required. Both averages reached the controller before the stopped reference in every complete group. Neither a 97.725% reliability claim nor a gain from changing the score during a run follows.

These are end-to-end **software replay** times on a shared arm64 Mac. They cover process launch, fresh calibration, simultaneous execution, independent checking, publication, exit and controller receipt. They cannot establish live position verification. The earlier [completed score](paired-delivery-results.md) is a separate method and does not enter this comparison.

## Matched comparison

The [design](triple-design.md) and [implementation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/7519fd24348647fa380abdc1fac76020bfcec9e3) preceded enrollment. The decisions on the [ten NIST files from 8 March 2017](march2017-results.md) were known. The new observations are delivery times. All services refit on the same five million preceding slots. The tuned average can switch scores. Its locked control keeps its initial score. The stopped reference reconstructs the published approach and can stop at each full packet. The two averages made the same choices on this input. The methods are alternative deployments. No client can use the earliest of three certificates under the risk budget of one.

The plans share the surveyed geometry, test window of 240 seconds, timing and loss assumptions, 2⁻⁶⁴ risk per job and 480 total units of conditional standard robustness. Each arm starts a fresh process with its own compiler, attempt register, stream and checker. The controller starts the clock before dispatch. A common barrier releases the three workers. Local calls and communication are timed. The authentic files and packet index precede the request. There is no simulated remote latency in this comparison. Operating-system caches and unrelated workload are uncontrolled.

Read each 250,000-slot packet only after its scheduled release. At the imposed 250 kHz, calibration takes 20 seconds. The averages score 29.75 million slots and can read their last packet at 139 seconds. The reference scores 37 million and can read its last packet at 168 seconds. The [100 kHz study](native-rate-results.md) uses a different period and window. Neither schedule recovers the original acquisition gaps. The two-party tape has a synthetic challenge split and a copied return. Independent physical replies, fresh settings and surveyed clocks would require new acquisition.

## Where the test failed

Widen the span of the monotone and UTC elapsed times on both sides by 1 ms plus 100 parts per million of the larger reading. A qualifying group requires both average upper times at or before **160 s** and the entire reference interval in **[167.98, 300] s**. One late service costs the whole group. An interrupted group assigns [0, ∞] to every service, even where one return survived. A verified statistical timeout would have infinite acceptance time. There were no observed statistical timeouts.

| Zero-based group | What survived | Disposition |
|---:|---|---|
| 6 | Three candidates without controller receipt | Interrupted |
| 95 | Both averages, incomplete reference | Interrupted |
| 158 | All three checked returns | Both averages late |
| 266 | Both averages, incomplete reference | Interrupted |

All [interruptions](delivery-interruptions.md) remained spent. The archive contains 1,183 receipts, of which 1,179 belong to complete groups. No interruption was replaced. No interim inspection of clock outcomes was used.

### Publication would have hidden the fourth miss

In group 158 the two average certificates were public to their local workers before 156 s. More than six seconds passed between publication and controller receipt. Both clocks put both returns beyond 160 s even before widening. The full timings identify the missed milestone, with no attribution to a particular operating-system cause.

| Service | Last decode (s) | Publication (s) | Receipt (s) | Widened receipt interval (s) |
|---|---:|---:|---:|---:|
| Tuned | 151.110 | 155.223 | 161.679 | [161.661493994, 161.696381922] |
| Locked | 151.109 | 155.377 | 161.657 | [161.639917506, 161.677929077] |
| Stopped | 168.072 | 169.966 | 172.892 | [172.873402478, 172.910588230] |

The first three numerical columns use monotone elapsed time with separate rounding. Group 158 still had a certain paired lead for each average. The largest absolute clock discrepancy among complete groups was 34.287584 ms. That statement excludes partial returns. Two survived in group 95, with a discrepancy as large as 35.691904250 seconds.

## Honest delivery on the known input

Use empirical rank 387 of 396. The three unknowns mean its lower endpoint uses the 384th lower time among the 393 completions, and its upper endpoint uses the 387th upper time. The median is for complete groups only.

| Service | Completed | Median (s) | Empirical 97.725% time (s) |
|---|---:|---:|---:|
| Tuned average | 393 | 141.241 | [145.578539151, 146.217418180] |
| Locked average | 393 | 141.013 | [145.064373944, 145.595950040] |
| Stopped reference | 393 | 169.880 | [178.011335240, 179.063751485] |

Comparing marginal ranks, the tuned average saved **31.793917060–33.485212334 s** and the locked average saved **32.415385200–33.999377541 s** against the stopped reference. This corresponds to 17.86–18.71% and 18.20–18.99%, rounded outward. Both empirical ranks beat even the conservative 167.9822 s reference release floor, with margins of at least 21.764781820 s and 22.386249960 s respectively. This floor gives the reference free computation.

Separately, within complete requests the smallest certified leads over the stopped reference were **11.177020556 s** and **11.195473401 s**, both in group 158. These are time differences under the clock assumptions. They are descriptive. The tuned rule beat the locked one on 94 assignments, lost on 185, had overlapping time intervals on 114, and was unresolved on three. The locked rank minus the tuned rank is in [−1.153044236, 0.017410889] s. The data cannot attribute the lead over the reference to repeated adaptation.

### Conditional uncertainty

The counts give certain through possible deliveries out of all 396. The [secondary bands](march-supplement.md) concern mean conditional probabilities, allowing arbitrary effects of earlier requests. Whole-second coverage is a retrospective sensitivity analysis. It is separate from the registered decision.

| Second | Tuned | Locked | Stopped | Tuned band | Locked band | Stopped band |
|---:|---:|---:|---:|---|---|---|
| 140 | 18–24 | 28–34 | 0–3 | [0.009073, 0.140756] | [0.023393, 0.177947] | [0, 0.055019] |
| 145 | 375–379 | 383–386 | 0–3 | [0.870604, 0.992338] | [0.901364, 0.997414] | [0, 0.055019] |
| 150 | 391–394 | 391–394 | 0–3 | [0.932813, 1] | [0.932813, 1] | [0, 0.055019] |
| 160 | 392–395 | 392–395 | 0–3 | [0.937922, 1] | [0.937922, 1] | [0, 0.055019] |
| 168 | 393–396 | 393–396 | 0–3 | [0.944981, 1] | [0.944981, 1] | [0, 0.055019] |
| 170 | 393–396 | 393–396 | 210–219 | [0.944981, 1] | [0.944981, 1] | [0.367184, 0.708682] |
| 180 | 393–396 | 393–396 | 389–392 | [0.944981, 1] | [0.944981, 1] | [0.924885, 1] |
| 200 | 393–396 | 393–396 | 393–396 | [0.944981, 1] | [0.944981, 1] | [0.944981, 1] |
| 300 | 393–396 | 393–396 | 393–396 | [0.944981, 1] | [0.944981, 1] | [0.944981, 1] |

The registered error bound 0.028625756934 controls qualification with **at most three** misses when the sum of conditional failure probabilities is at least 9.009. It is not an error bound for four misses. At the boundary, four or fewer misses have probability 0.052748576277… even with independent trials. A [verified feedback example](calendar-risk.md) raises this to at least 0.068723950620. A count-only 5% test cannot rescue this result. The three March experiments together have an error ceiling of 0.117783870328 by addition. None passed its primary criterion.

The quantile implication in the registration refers to the quantile of the **averaged conditional distribution functions**. Form the distribution by giving each encountered conditional law equal weight, then find its 97.725% quantile. Averaging the individual conditional quantiles would be invalid. For example, one arbitrarily slow request among 396 could inflate that average while 395 requests qualify. Even a successful decision here would concern the encountered host workload. The conditional position bound is a separate theorem.

### Launch order

Every ordering occurred 66 times. The entries show the number qualifying. T denotes tuned, L locked and S stopped.

| Order | S T L | S L T | T S L | T L S | L S T | L T S |
|---|---:|---:|---:|---:|---:|---:|
| Qualified | 65 | 66 | 64 | 66 | 66 | 65 |

### Costs with overlap counted once

These are monotone means in seconds on all 393 complete requests. Components add exactly before rounding. Waits include scheduling delays. The streaming remainder includes local handoffs, score updates, checking and gaps through publication. It is not a pure CPU measurement.

| Disjoint interval | Tuned | Locked | Stopped |
|---|---:|---:|---:|
| Startup | 5.158 | 5.106 | 5.135 |
| Calibration waits | 13.078 | 13.219 | 13.178 |
| Calibration reads and hashes | 0.454 | 0.435 | 0.470 |
| Calibration decoding | 1.428 | 1.375 | 1.431 |
| Fit | 1.321 | 1.368 | 1.408 |
| Registration | 0.556 | 0.570 | 0.550 |
| Test waits | 106.034 | 105.942 | 132.435 |
| Test reads and hashes | 1.600 | 1.606 | 2.018 |
| Test decoding | 5.004 | 5.045 | 6.235 |
| Other streaming work and gaps through publication | 5.507 | 5.183 | 6.102 |
| Publication through receipt | 1.518 | 1.523 | 1.534 |
| **Full request** | 141.658 | 141.371 | 170.496 |

Compilation took 2.642, 2.625 and 2.594 s on average. Of these, 1.246, 1.276 and 1.243 s overlapped calibration. All compilation already lies inside the full request times. Separate shared input verification and index preparation took 10.489839584 s by the monotone clock and 10.489885000 s by UTC. Charging it serially would add about 10.490 s to a one-off request or 0.0265 s per group over 396. This is a cost allocation. A service with ready calibration or unrestricted disk access is a different comparison. See the [earlier ablations](march-delivery.md).

## Recheck without dispatching a service

The [summary](../results/triples.json) has 2,361 exact cumulative timing steps. The [compressed timeline](../results/triples.json.gz) holds the registered order, stages and receipt commitments. The following offline commands require fresh CSV paths.

~~~sh
python3 -I scripts/triples.py --csv three-services.csv
python3 -I scripts/undelivered.py triple
python3 -I scripts/march_ledger.py --all --csv march-seconds.csv
~~~

The last command reconstructs the clocks, all 2,707 observed one-second rows across the three studies and the combined risk. Its secondary uncertainty allocation allows all 3,911 potential rows, including unreached looks. Supply `--source raw/midas-2017` to the first command to validate the original recordings. The original-file check passed here. Neither implementation authenticates the physical clocks or excludes unlogged activity.
