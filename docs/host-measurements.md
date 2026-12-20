# Does a shorter decision interval deliver evidence sooner?

These measurements use **synthetic time tags on one shared host**. The [design and seeds](cadence-design.md) were [committed before the full runs](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/79ce68b3d971fe2a764edef0c765527e44d2e193). All timing gates run against a monotone clock. The optical path, detector events and transport delay are modeled. Each pair reuses the same bytes, gates, fixed score, risk and full allowance. The verifier examines the fine grid every 5,000 slots and the coarse grid every 250,000 slots.

The [shared series](../results/cadence-shared.json.gz) ran during the four-worker numerical reproduction. The [second series](../results/cadence-after.json.gz) began after that background run finished. Other system workloads were uncontrolled.
This comparison has three distinct tapes. Repeating a tape measures software variability and cannot estimate honest success, an independent confidence interval or the 97.725% deadline.

The [retained launch summary](../results/launch-order.json) uses local file modification times relative to the completion of the offline reproduction. The 24 start markers and completed rows agreed byte for byte with the two archives' input and result fields. From 6 to 15 offline batch files were written inside each first-series marker-to-row interval, and none inside the second-series intervals. These intervals include the retrospective audit and differ from the measured delivery intervals. The load labels are operator observations. File times cannot prove continuous contention or exclude unrecorded starts outside the retained directories.

The gate controlled what reached the decoder. Python file buffering could fetch part of a later block into the input buffer. No later byte entered a scoring frame early. These records contain no descriptor positions. The [separate startup experiment](readiness-design.md) uses unbuffered reads and checks the descriptor at every block. The [retrospective read-time check](outages.md#testing-the-example-against-recorded-reads) examines what the older return timestamps imply.

## Paired differences in seconds

Each signed value subtracts the 20 ms duration from the one-second duration. Positive values favor more frequent looks. Two pairs per tape give the displayed range and median. For the all-zero control the duration ends in a timeout. Its acceptance time is infinite. A pass in either of these synthetic profiles has no physical meaning.

| Host | Tape | Result | Acquisition difference | First pair | Second pair | Median | Range |
|---|---|---|---:|---:|---:|---:|---:|
| Shared | Active | CROSSING | 1.360 | 2.126 | 1.896 | 2.011 | 1.896 to 2.126 |
| Shared | Feedback | CROSSING | 0.140 | 1.304 | -12.371 | -5.533 | -12.371 to 1.304 |
| Shared | All zero | TIMEOUT | 0.000 | 21.959 | 0.491 | 11.225 | 0.491 to 21.959 |
| After | Active | CROSSING | 1.360 | 3.405 | 16.419 | 9.912 | 3.405 to 16.419 |
| After | Feedback | CROSSING | 0.140 | 39.000 | 88.948 | 63.974 | 39.000 to 88.948 |
| After | All zero | TIMEOUT | 0.000 | -87.115 | 39.460 | -23.827 | -87.115 to 39.460 |

## From launch to process exit

Entries are median seconds. Start covers process launch, loading, registration and allocation. This uses a precomputed fixed score with no new calibration. From the acquisition origin the concurrent checker overlaps the stream. Each block becomes available after its last nominal slot plus 0.027 s of transit. Tail includes any accumulated backlog beyond this final release, completion of independent Python checking and process exit. Total equals start plus nominal acquisition plus transit plus tail up to rounding. JS is a separate retrospective check against the original generated file and is excluded from total.

| Host | Tape | Look | Start | Nominal | Tail | Total | Total range | JS |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Shared | Active | 1s | 0.816 | 128.000 | 1.613 | 130.456 | 129.989 to 130.924 | 19.984 |
| Shared | Active | 20ms | 0.427 | 126.640 | 1.352 | 128.446 | 128.093 to 128.799 | 56.910 |
| Shared | Feedback | 1s | 0.894 | 200.000 | 1.643 | 202.564 | 201.772 to 203.356 | 56.240 |
| Shared | Feedback | 20ms | 0.417 | 199.860 | 7.794 | 208.098 | 200.468 to 215.728 | 79.276 |
| Shared | All zero | 1s | 4.916 | 240.000 | 19.163 | 264.105 | 241.853 to 286.358 | 49.249 |
| Shared | All zero | 20ms | 0.921 | 240.000 | 11.932 | 252.880 | 241.362 to 264.399 | 143.528 |
| After | Active | 1s | 1.024 | 128.000 | 9.242 | 138.293 | 131.626 to 144.960 | 22.510 |
| After | Active | 20ms | 0.658 | 126.640 | 1.056 | 128.381 | 128.221 to 128.541 | 50.486 |
| After | Feedback | 1s | 2.385 | 200.000 | 96.998 | 299.411 | 289.034 to 309.787 | 124.289 |
| After | Feedback | 20ms | 3.152 | 199.860 | 32.398 | 235.437 | 220.839 to 250.034 | 244.518 |
| After | All zero | 1s | 1.448 | 240.000 | 32.937 | 274.411 | 253.426 to 295.397 | 85.908 |
| After | All zero | 20ms | 1.652 | 240.000 | 56.560 | 298.239 | 255.937 to 340.541 | 207.089 |

## Queueing and reads

This is another decomposition of the same elapsed times. From the acquisition origin, wait covers the interval between asking for a block and accessing it. Read covers the file read itself. Other includes Python work, concurrent checking, scheduling delays and exit. These are wall intervals. No CPU attribution follows from them. The late fraction pools both runs at that interval. A read request is late if it starts after the programmed release. P99 is the median of the two within-run nearest-rank 99th percentiles of nonnegative request lateness.

| Host | Tape | Look | Wait, s | Read, s | Other, s | Late requests | P99, ms |
|---|---|---|---:|---:|---:|---:|---:|
| Shared | Active | 1s | 77.193 | 0.455 | 51.992 | 7.42% | 1602.36 |
| Shared | Active | 20ms | 69.769 | 4.853 | 53.397 | 56.24% | 516.87 |
| Shared | Feedback | 1s | 107.931 | 0.730 | 93.009 | 4.25% | 326.91 |
| Shared | Feedback | 20ms | 65.976 | 6.421 | 135.283 | 70.76% | 4457.14 |
| Shared | All zero | 1s | 93.620 | 1.022 | 164.548 | 35.62% | 23867.90 |
| Shared | All zero | 20ms | 125.237 | 10.357 | 116.365 | 49.37% | 6501.36 |
| After | Active | 1s | 51.832 | 1.052 | 84.385 | 38.28% | 10453.03 |
| After | Active | 20ms | 86.056 | 5.097 | 36.570 | 43.16% | 437.96 |
| After | Feedback | 1s | 0.882 | 1.134 | 295.010 | 99.50% | 33677.39 |
| After | Feedback | 20ms | 28.468 | 12.421 | 191.396 | 92.18% | 22771.27 |
| After | All zero | 1s | 50.611 | 1.213 | 221.140 | 51.67% | 6443.99 |
| After | All zero | 20ms | 30.306 | 19.861 | 246.420 | 92.69% | 51074.89 |

Every synthetic tape schedules 60 million 38-byte records. The feedback controller produced 75 seconds of common zero responses using past scores. The all-zero control lies outside the outage guarantee. A fresh trial on laboratory hardware would need independent timing, calibrated equipment, authenticated records and matched success. These software timings do not replace the [earlier empirical comparisons](results.md).

Run `python3 -I scripts/host_tables.py --check` to rederive the tables. Use `python3 -I scripts/cadence.py --check results/cadence-*.json.gz --replay` with NumPy 2.3.5 and Node 18+ to regenerate the tag recordings and all distinct decisions without clock delays. Fresh wall-clock observations will vary. Original inputs and histories are checked for consistency, without claiming independent authentication of the host clock.
