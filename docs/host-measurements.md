# Does a shorter decision interval deliver evidence sooner?

These measurements use **synthetic time tags on one shared host**. The [design and seeds](cadence-design.md) were [committed before the full runs](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/79ce68b3d971fe2a764edef0c765527e44d2e193). All timing gates run against a monotone clock. The optical path, detector events and transport delay are modeled. Each pair reuses the same bytes, gates, fixed score, risk and full allowance. The verifier examines the fine grid every 5,000 slots and the coarse grid every 250,000 slots.

The [shared series](../results/cadence-shared.json.gz) ran during the four-worker numerical reproduction. The second series is separate and is not included in this table.
This comparison has three distinct tapes. Repeating a tape measures software variability and cannot estimate honest success, an independent confidence interval or the 97.725% deadline.

## Paired differences in seconds

Each signed value subtracts the 20 ms duration from the one-second duration. Positive values favor more frequent looks. Two pairs per tape give the displayed range and median. For the all-zero control the duration ends in a timeout. Its acceptance time is infinite. A pass in either of these synthetic profiles has no physical meaning.

| Host | Tape | Result | Acquisition difference | First pair | Second pair | Median | Range |
|---|---|---|---:|---:|---:|---:|---:|
| Shared | Active | CROSSING | 1.360 | 2.126 | 1.896 | 2.011 | 1.896 to 2.126 |
| Shared | Feedback | CROSSING | 0.140 | 1.304 | -12.371 | -5.533 | -12.371 to 1.304 |
| Shared | All zero | TIMEOUT | 0.000 | 21.959 | 0.491 | 11.225 | 0.491 to 21.959 |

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

Every synthetic tape schedules 60 million 38-byte records. The feedback controller produced 75 seconds of common zero responses using past scores. The all-zero control lies outside the outage guarantee. A fresh trial on laboratory hardware would need independent timing, calibrated equipment, authenticated records and matched success. These software timings do not replace the [earlier empirical comparisons](results.md).

Run `python3 -I scripts/host_tables.py --check` to rederive the tables. Use `python3 -I scripts/cadence.py --check results/cadence-*.json.gz --replay` with NumPy 2.3.5 and Node 18+ to regenerate the tag recordings and all distinct decisions without clock delays. Fresh wall-clock observations will vary. Original inputs and histories are checked for consistency, without claiming independent authentication of the host clock.
