# Measured delivery at a 100 kHz release rate

**All 137 completed pairs favored the tuned average by at least 49.005 seconds. The registered test failed.** Three interrupted pairs remained among the 140 assignments, and the [design](native-rate-design.md) required all 140 to qualify. This is measured software delivery on one known Bell recording. A successful rerun of a statistical decision cannot earn delivery credit for a missing receipt.

## What was held fixed

Two fresh services ran together on a shared arm64 Mac. Both used the same ten files from [8 March 2017](march2017-results.md), preceding five million calibration slots, refit, deadlines for each trial, loss convention and survey. Each counterfactual deployment uses one attempt, false acceptance at most 2⁻⁶⁴ and up to 480 total units of conditional standard robustness. The independently checked [plans](../data/native-plans.json) commit to the same geometry and 600-second test window. This comparison retains the raw input order. The tape has two parties. Splitting a setting synthetically and copying one remote reply cannot demonstrate a physical position claim.

The [measurement revision](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/231953e577d58f8df7dee49554977908ebecfd11) was fixed before enrollment. The statistical crossings were already known. The test compares the tuned average with a reconstruction of the published score allowed to **stop early**. Neither arm has to wait for the full horizon. The adaptive rule never changes its first choice on this input. The timing difference cannot be credited to repeated adaptation.

A packet of 250,000 slots is readable no sooner than 2.5 seconds per packet plus 27 ms of modeled one-way delay. This imposes the source's nominal rate. It cannot recover the original acquisition gaps. The final imposed releases are 347.527 s and 420.027 s, including 50 s of calibration. The clock starts before either worker launches. It ends on the controller after independent checking, publication, exit and validation. Files and a committed packet index are present before the request. System caches and competing work were uncontrolled.

## All assignments

For each receipt, take the span between the monotone and UTC elapsed readings. Expand both ends by 1 ms plus 100 parts per million of the larger reading, rounded out to nanoseconds. An interrupted group gets [0, ∞] for both services, and a statistical timeout would get [∞, ∞]. There were no observed statistical timeouts. The empirical target is rank 137 of 140 at 97.725%. The earlier endpoint of a rank uses all lower endpoints and the later endpoint uses all upper endpoints. This includes every assignment.

| Service | Scored slots | Delivered | Median on return (s) | Empirical 97.725% time (s) |
|---|---:|---:|---:|---:|
| Tuned average | 29,750,000 | 137 | 351.202 | [366.290095232, 377.194697599] |
| Stopped reference | 37,000,000 | 137 | 423.239 | [426.748731982, 453.679276292] |

The rank difference is **[49.554034383, 87.389181060] seconds**, a reduction of 11.61% to 19.27% rounded outwards. Separately, taking differences *within* completed pairs gives an envelope of **[49.005502428, 102.153070554] seconds**. The common input clock makes a stronger diagnostic possible. Even with free computation and no 27 ms link delay the reference cannot read its last packet before the conservative 419.957 s floor. All 137 completed candidate upper times precede that floor. At rank 137 the margin over the floor is at least **42.762302401 s**. These are empirical comparisons conditional on the release and clock premises.

The primary event required the candidate by 390 s and the reference inside [419.95, 600] s. It held in 68 of 70 assignments launching the average first and 69 of 70 launching the reference first. The three [interruptions](delivery-interruptions.md) were indices 46, 52 and 89, counted from zero. Index 46 had two partial captures. Index 52 had two candidates without delivery. Index 89 had partial spools and no receipt. None was repeated. The interrupted records alone prevent the primary conclusion.

The chance of all 140 events jointly with a mean conditional event probability at most 3909/4000 is bounded by 0.039883666362. This follows by multiplying each success indicator divided by its predictable success probability and applying the arithmetic–geometric mean inequality. The mean is taken over the histories encountered, allowing arbitrary dependence on earlier requests. The [completed-score study](paired-delivery-results.md) has a separate error budget. Their sum is at most 0.089158113394, increasing to 0.117783870328 with the [three-service test](triple-design.md). This does not support a 95% claim selected across experiments.

## Elapsed time and uncertainty

The count intervals below are certain through possible deliveries out of 140. The final two columns are the [secondary dependence-aware bands](march-supplement.md) for the mean conditional probabilities. Their simultaneous construction covers the listed family for fixed rules. They cannot replace the primary decision.

| Second | Tuned | Stopped | Tuned band | Stopped band |
|---:|---:|---:|---|---|
| 350 | 36–43 | 0–3 | [0.105906, 0.522101] | [0, 0.148391] |
| 360 | 131–134 | 0–3 | [0.776928, 0.998077] | [0, 0.148391] |
| 380 | 137–140 | 0–3 | [0.851609, 1] | [0, 0.148391] |
| 390 | 137–140 | 0–3 | [0.851609, 1] | [0, 0.148391] |
| 420 | 137–140 | 0–3 | [0.851609, 1] | [0, 0.148391] |
| 430 | 137–140 | 135–138 | [0.851609, 1] | [0.817645, 1] |
| 450 | 137–140 | 136–139 | [0.851609, 1] | [0.833602, 1] |
| 500 | 137–140 | 137–140 | [0.851609, 1] | [0.851609, 1] |
| 600 | 137–140 | 137–140 | [0.851609, 1] | [0.851609, 1] |

## What used the time

Means below are monotone seconds for the 137 complete pairs, rounded individually. Waits include scheduler delays. Other streaming work includes computation, checking and gaps that cannot be individually attributed. Parts sum to the full request before rounding.

| Disjoint interval | Tuned | Stopped |
|---|---:|---:|
| Startup | 6.456 | 6.603 |
| Calibration waits | 41.796 | 41.627 |
| Calibration reads and hashes | 0.373 | 0.381 |
| Calibration decoding | 1.500 | 1.484 |
| Fit | 1.693 | 1.771 |
| Registration | 0.730 | 0.788 |
| Test waits | 274.215 | 341.367 |
| Test reads and hashes | 2.254 | 3.063 |
| Test decoding | 11.066 | 13.821 |
| Other streaming work and gaps through publication | 9.433 | 10.418 |
| Publication through receipt | 2.527 | 2.265 |
| **Full request** | 352.044 | 423.589 |

Compilation took 2.642 s and 2.637 s on average, of which 0.874 s and 0.733 s intersected calibration. Both are already included. Rechecking the input files and generating the index took 12.277885125 monotone seconds and 12.277952000 UTC seconds before registration of the series. Charging the full monotone amount once to a single request, or about 0.088 seconds per request over 140, is a cost allocation. Neither replaces a new measurement. A fresh optical run would also need real preparation, challenge generation, independent returns, calibrated site clocks and a new chronology. The [250 kHz comparison](march-delivery.md) uses a different imposed schedule.

## Recheck

Run from the project root. The following commands read the [released timeline](../results/native-rate.json.gz) and [summary](../results/native-rate.json) without launching another request. Use fresh paths for the two CSVs. The first gives all 550 inclusive steps in nanoseconds. The last gives the 1,202 one-second rows with uncertainty.

~~~sh
python3 -I scripts/native_rate.py
python3 -I scripts/native_calendar.py --csv native-steps.csv
python3 -I scripts/retired.py native
python3 -I scripts/undelivered.py native
python3 -I scripts/march_ledger.py --study native-rate --csv native-bands.csv
~~~

With the original local binaries, add `--source raw/midas-2017` to the calendar command to regenerate the packet commitments. The original-file check passed on this host. The public readers cannot authenticate local clocks, completeness of the operator's history or the physical assumptions.
