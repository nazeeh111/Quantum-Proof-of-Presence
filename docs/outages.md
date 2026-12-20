# Deadlines when interruptions can split a block

At a cap of 75 interrupted seconds, 20 ms checks reach **97.725% by 219.84 s of acquisition** in the specified honest model, even if each outage decision depends on every earlier trial. A one-second calendar cannot guarantee the target before 220 s. Its sufficient time is 221 s. There is still one second of uncertainty about the best uniform deadline for that calendar.

~~~sh
./outage-check --cap 75
./outage-check --profile math/delivery-example.json --json
~~~

Python 3.10+ suffices. Both runs recalculate the [mathematical bounds](../paper/outage.tex) using the [score](../math/deadline.json) and [earlier probability checks](feedback.md). JSON covers all 76 caps and includes 178 short-sum bounds, moments, frequency checks, plan digests and service limits. The [distributed result](../results/outage.json) is compared byte for byte by `./power-check`.

## Meaning of the guarantee

Keep the gate, geometry, slot rate, 240-second horizon, one attempt at false acceptance 2⁻⁶⁴ and the full 480 units of conditional standard robustness. This is a post-evaluation theorem about the [honest law](../paper/power.tex). Its use of independent potential draws is separate from the [adaptive soundness argument](soundness.md).

Before the fresh settings of each slot the controller chooses one of two modes. In active mode the specified conditional law holds given everything so far. In interrupted mode the settings remain fresh and all three responses are zero. The score still includes the slot. Up to 250,000 b slots can be interrupted, where b is an integer from 0 to 75. No trigger forces a particular pattern.

Checks occur at positive integer multiples of 20 ms or one second from the acquisition origin. For a given checking schedule, the **uniform deadline** is the earliest time at which the success probability meets the target under every allowed controller. A timeout has infinite acceptance time. Add b seconds to the following acquisition deadlines.

| Mode may change | Checks | Sufficient deadline before adding b | Uniform success lower bound |
|---|---:|---:|---:|
| Each whole second | 20 ms | 144.40 s | 97.7316198% |
| Each whole second | 1 s | 145 s | 97.7707634% |
| Every slot | 20 ms | 144.84 s | 97.7308347% |
| Every slot | 1 s | 146 s | 97.7412633% |

The controller that interrupts the first b seconds supplies a converse. It obeys the [earlier feedback rule](feedback.md). Under this controller, one-second checks reach at most 97.7134108% through 144 + b. The next check is at 145 + b. The same controller precludes a uniform target through 165 + b for the [calibrated common-disagreement class](deadlines.md).

The guaranteed reduction in the worst-case deadline is therefore at least 0.60 s for whole-second changes or 0.16 s for arbitrary-slot changes. The worst cases for two calendars may differ. The separate [trigger result](feedback.md) compares both calendars under each common law in its smaller family.

## Where a peak can disappear

Imagine drawing from two independent ordered sequences, one active and one interrupted. Choosing the next sequence can use earlier outcomes. Conditioning on how many interruptions actually occurred could then bias the active data. The proof works directly on the two full sequences, including unused entries.

* Subtract the maximum cumulative interruption loss from the active score as a lower bound. This protects every look on that path. The verifier continues to use the ordinary observed sum.
* With whole-second interruptions, every active boundary needed for either schedule is seen. A cyclic permutation identity sharpens the variance of the active maximum.
* With arbitrary interruptions, two successive checks advance by at most 5,000 active indices on the fine grid. A single peak can disappear. A run of 5,000 scores above the same level guarantees a check there, provided the record brackets the run. This is a [discrete Parisian barrier event](https://arxiv.org/pdf/2001.10311#page=5).
* Missing a candidate peak by more than x requires drops of at least x on both sides within a **combined** distance of 5,000. The independent stopped exponentials at that fixed index cost at most 3.683013905 in the exponent. Only then take a union over the 101 candidates. Integrating gives an expected loss of at most 0.216235685 nats. Selecting the largest peak first would not justify the independent-walk calculation.
* For the one-second grid, at the first actual look reaching 146 active seconds the overshoot is bounded by the greatest loss on the next 250,000 potential active draws. Those draws start at a fixed index, independent of the active prefix. Simultaneous outages remain charged.

The [tests](../tests/test_outage.py) exhaust small interleavings, threshold profiles and asymmetric random walks with ties. They compare the two descriptions of a missed peak, the exact covariance, independent complex sums and service calculations. The proof uses directed bounds in the [numerical checker](../scripts/outage.py).

## Translating the result into service requirements

Use the [hypothetical service envelope](delivery.md), with a 50 ppm job-level probability of an exception for every controller. Without any independence assumption this reduces the arbitrary-slot fine lower bound to 97.7258347%, leaving only **8.347 ppm** of success probability above target. For a strict lead the coarse lower arrival is evaluated at 145 + b, including when the sufficient coarse completion is evaluated at 146 + b.

| Mode can change | Startup | Smallest time margin across all b | Maximum total checker service per 5,000 slots across all b | Limiting b for service |
|---|---|---:|---:|---:|
| Each second | Cold | 512.447216800 ms | 20.045159292 ms | 75 |
| Each second | Warm | 557.447216800 ms | 20.010665066 ms | 75 |
| Each slot | Cold | 72.447216360 ms | 20.005039795 ms | 75 |
| Each slot | Warm | 117.447216360 ms | 19.955398488 ms | 0 |

The limit changes only the checker service while holding the other bounds fixed. It is the largest integer picosecond duration per block for which the upper completion is strictly earlier than the coarse lower arrival. The code checks the limiting time and the next picosecond for every cap. JSON uses `null` where even zero service cannot suffice. The timing calculation alone leaves the separate probability condition to check.

The warm start can put the checker behind the stream at launch. The tightest service limit can therefore occur at zero interruptions even though the smallest time margin occurs at the largest cap under the original profile. Assuming that the checker can handle one block every 20 ms would miss this distinction.

These are conditional model requirements. The time estimates in the [paired replay](host-measurements.md) neither supply uniform timing guarantees nor measure a live optical prover. The argument excludes outages that choose the current response after seeing the current input, changes to the active conditional law and single-port faults. A lost or late reply is still gated to zero. Missing trusted records invalidate the run.

## Testing the example against recorded reads

The [24 timed launches](host-measurements.md) allow a retrospective test of a necessary condition. Every frame requires the corresponding read to have returned. The clock mark after a read therefore cannot exceed the model's upper producer completion for that block if the envelope applies to this implementation on that clock.

Subtract the measured acquisition origin and give the producer and checker their full request-relative readiness allowances again, 330 ms and 580 ms. Add the entire 50 ms origin interval to every upper arrival, in addition to the last sync, clock uncertainty, gate and upper transport time. These relaxations favor compatibility. For constant producer cap p, equally spaced upper arrivals aᵢ and H the later of producer readiness and the first upper arrival, the latest producer time for block i is max(H + i p, aᵢ + p). Extra waits count toward the cap.

For recorded read return rᵢ the least compatible nonnegative p in integer picoseconds is the positive part of min(ceil((rᵢ − H)/i), rᵢ − aᵢ). Take the maximum over reads. This necessary bound leaves publication and checking costs out. It measures neither CPU time nor individual decoder service.

| Tape | Checks | Read marks beyond the example bound | Smallest required cap over four launches |
|---|---:|---:|---:|
| Active | 20 ms | 8,081 / 25,328 | 28.038943 ms |
| Feedback | 20 ms | 29,554 / 39,972 | 31.058107 ms |
| All zero | 20 ms | 31,076 / 48,000 | 329.062979 ms |
| Active | 1 s | 113 / 512 | 0 ms |
| Feedback | 1 s | 412 / 800 | 137.094703 ms |
| All zero | 1 s | 410 / 960 | 360.653618 ms |

Minima are rounded down. In 23 of 24 launches at least one mark missed the relaxed producer bound. All 24 join marks and all later exits exceeded the corresponding relaxed completion bound. The join mark follows certificate publication. The exit also includes writing the clock file and teardown. Neither mark alone establishes the exact publication instant.

Even if checking and closure were free, K serialized producer steps would need K p < (145 + b) seconds + 27 ms to satisfy the paper's strict timing comparison. Both 20 ms schedules need K ≥ 7,220 + 50 b through the proposed deadlines. This caps p at 20.086842105 ms even in the most generous of the 152 cases. **All eight fine-grid crossings fail this compatibility test.** Each crossing occurred by the corresponding studied deadline. The all-zero timeout is outside the allowed honest interruption models.

The conclusion depends on readiness. All eight first binding reads were within the first 19 blocks. In the least demanding case, read 19 returned at 862.739917 ms. With readiness at 330 ms, that mark alone requires (862.739917 − 330)/19 = 28.038943 ms. If readiness is relaxed to 481.089917005 ms, all reads in that one launch fit the optimistic cap. Changing readiness would also require recomputing the delivery bound. This sensitivity does not restore the comparison.

Run `python3 -I scripts/host_limit.py --check` to rederive the [per-launch results](../results/host-limit.json) from the original archives. [Tests](../tests/test_host_limit.py) check the recurrence directly and take one picosecond off each positive minimum. These 24 measurements cannot determine a deployment exception probability or exclude faster service on another configuration.
