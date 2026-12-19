# When does an earlier look lead to earlier delivery?

A check that runs long enough to build a queue can consume all the acquisition saving. This calculator compares the time to **97.725% honest acceptance** with whole-second looks, keeping a fixed score, registered opportunity, geometry, allowance and false-acceptance formula. Time runs from a job request through closure after independent checking. All times in the [example](../math/delivery-example.json) are **assumptions**. The [clocked replays](host-measurements.md) do not establish them.

~~~sh
./delivery-check
./delivery-check math/delivery-example.json --json
~~~

The commands recompute the [first-passage bounds](../scripts/first_passage.py) and [two-look bounds](../scripts/two_looks.py) before propagating the service times. The [integer result](../results/delivery.json) binds the input bytes and the four template digests. This calculation cannot issue a position certificate.

## Worked example

The one-second reference needs a 145th second of acquisition in the specified independent model. Its delivery quantile lies between 150.026995 and 150.190499 s cold, or between 145.126995 and 145.245499 s warm under this profile. The table rounds the finish cap up and the signed difference down. Positive differences imply a strict improvement only when the probability conditions hold.

| Startup | Look interval | Checks by deadline | Candidate finish cap | Reference floor minus cap | Strict lead established |
|---|---:|---:|---:|---:|---|
| Cold | 20 ms | 7,220 | 149.514549 s | 512.447 ms | Yes |
| Cold | 800 ms | 181 | 149.974999 s | 51.997 ms | Yes |
| Cold | 2,415 ms | 60 | 150.200161 s | −173.166 ms | No |
| Warm | 20 ms | 7,220 | 144.569549 s | 557.447 ms | Yes |
| Warm | 800 ms | 181 | 145.029999 s | 96.997 ms | Yes |
| Warm | 2,415 ms | 60 | 145.255161 s | −128.166 ms | No |

These are separate deployments. The fewer checks of the 2,415 ms grid leave larger blocks to process at the end. Here that calendar cannot establish a strict lead even with zero checker time under the remaining service caps. A negative margin does not show that the calendar will be slower in a given run. The median, average time and target quantile are different metrics.

## How to specify a service envelope

Use a copy of the example. Every duration is an integer in **picoseconds**. A pair denotes inclusive lower and upper bounds. Values pertain to the same stationary frame as the registered clock envelope. Relative time zero is the request. Absolute slot-zero time, the declared spacetime region and the optical window remain in the registered plan. Establish the mapping from the request to the first sync externally.

| Field | Assumption |
|---|---|
| `detector_ready.cold`, `detector_ready.warm` | Intervals from request to detector readiness for a cold start and an already commissioned instrument. They run in parallel with preparation. |
| `prepare_fixed_score`, `reserve` | Sequential intervals for loading and checking the frozen calibration or table, then allocating the attempt. No refitting or data-dependent calendar changes are allowed. Acquisition starts when both this path and detector preparation finish. Include additional trigger or scheduling waits in the intervals. |
| `producer_load`, `checker_load` | Upper times to become ready after reservation. These loaders may run concurrently with each other and acquisition. |
| `transport` | The lower bound is a necessary delay after the last slot sync before a block could be delivered. Use zero when there is no justified minimum. The upper bound is additional delay after the final allowed gate until the complete block is available. Include buffering, serialization, retransmission and network queueing. |
| `producer`, `checker` | Each stage has a fixed upper cost per block plus an upper cost per slot. Assume separate FIFO stages. Include waking, waiting for shared resources, validation, hashing, handoff and I/O. A throughput average cannot serve as a cap. Include any blocking between stages, or use another service model if the pipeline lacks buffering. |
| `close` | An upper bound on publication, delivery, independent verdict and process exit after the final block check. Include any required history audit or authenticated witness round trip. |
| `bad_ppb` | Upper probability in parts per billion of a breach anywhere in one job, for each deployment. This includes timeouts or data faults that break the coupling to ideal honest draws, resource contention outside the envelope and missing trusted records. It is not a per-block tail probability. |

The example assigns 5.00–5.05 s for cold readiness, 100–105 ms warm, 20–40 ms for preparation and 30–40 ms for reservation. It allows 250 ms for producer loading and 500 ms for checker loading after reservation. Transport is 27–30 ms and closure can take 30 ms. The producer has 1 ms plus 120 ns per slot and the checker has 2 ms plus 190 ns per slot. These choices illustrate pipeline overlap and backlog. They were not estimated from the recorded clocks. Charging a shared startup expense per job is a separate economic model. The [original comparison](results.md) includes shared costs over 32 jobs.

## What is proved

Use a common independent-law continuation for each alternative and a coupling of each honest deployment to its ideal experiment. On the good event all assumptions must hold together, with the same choices, observations, scoring and physical registration. The bad event may depend arbitrarily on outcomes, clock errors and the stopping time. No assertion of independence between the timing event and the ideal law is needed. Do not fit a conditional honest model only to successful or timely traces.

For any look, round clock drift out at the **last slot's zero-based index** and add the absolute clock offset. The upper availability time includes the latest permitted gate and upper transport. The lower bound uses the earliest possible last sync and minimum transport. At each stage service starts by the later of input availability and previous completion. The [manuscript](../paper/delivery.tex) proves the recurrence and solves exactly for the largest checker time per block allowing a strict lead in this upper-bound calculation. A null capacity means even a zero-time checker cannot certify the lead with the other bounds held fixed. Index zero in `binding_block` means initial checker readiness binds.

For the 20 ms example, the exact per-block checker limits are 20,068,614,613 ps cold and 20,016,204,411 ps warm. At the cold limit only 5,320 ps of total slack remains. Rounding the limit up to 20.069 ms exceeds the reference floor by 2,782,488,820 ps. The guarantee depends on the entire sequence of blocks.

Let e denote the whole-job bad probability. The probability of timely delivery is at least the ideal success bound minus e, since at most e probability can be lost. A reference delivery before the lower time for its 145th block requires a hit by 144 seconds or a bad event. Its probability is at most 0.977038513 + e. Its own timely success by its upper cap is at least 0.977436760 − e. Requiring the two success lower bounds to reach 0.97725 and the early upper bound to be strictly smaller gives the following largest common allowances.

| Look interval | Largest e in parts per billion |
|---|---:|
| 20 ms | 121,297 |
| 800 ms | 110,836 |
| 2,415 ms | 80,912 |

The example uses 50,000 ppb. Neither a few repeated recordings nor a favorable 99th percentile of block times can validate such a tail for a complete deployment. Use separate commissioning evidence and preserve the test stream. The probability budget above belongs exclusively to honest performance. It cannot be spent on insecure clock assumptions, failures of authentication, discarded trials, extra attempts or numerical mistakes under the null. A missed trusted record must still fail closed.
