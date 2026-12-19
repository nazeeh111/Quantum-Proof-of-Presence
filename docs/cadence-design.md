# Timing a change in decision interval

This is a new, post-evaluation systems experiment. It leaves the original fit, adaptive calibration, recorded observations and evaluation freeze intact. The question is whether more frequent looks translate into earlier delivery on this host. Even a positive result on these tapes cannot establish the 97.725% quantile or a gain on optical hardware.

## Fixed before the timed runs

Use the analytical average in [the design matrix](../math/deadline.json), inspection every [250,000](../math/deadline-1s.plan) or [5,000](../math/deadline-20ms.plan) slots, and no new fit. Use the same survey and gate envelopes, 250 kHz, 60 million slots, one attempt, risk 2⁻⁶⁴ and a 480-unit standard-robustness allowance charged in full at every look. Each launch is a separate hypothetical deployment. Do not combine acceptances across them. Sensor input is synthetic throughout. The laboratory tag format exercises actual byte parsing, gate handling, ordering and hashing. The job and source fields explicitly identify the simulation.

Use the following three 240-second tapes in order. Each is shared by both policies. No tape is used in factor design. A separate two-second all-zero input with seed 67291004 is reserved for a smoke test.

| Tape | PCG64 seed | Condition |
|---|---:|---|
| clean | 67291001 | Independent slots from the exact analytical output model |
| feedback | 67291002 | The same active law with at most 75 seconds of common all-zero responses |
| timeout | 67291003 | All 240 seconds in outage, outside the theorem's 75-second class |

Start the feedback tape active. For subsequent seconds in the first 180 seconds, enter outage if the previous active second earned a positive gross increment and the preceding second was active. Otherwise remain active. From second 181, assign an outage whenever enough seconds remain to fit only the unused allowance, or the previous second was active with positive gross increment. Apply the same hard cap of 75 seconds throughout. Compute this schedule along a full continuation even if one policy would have stopped earlier. Only past completed seconds enter. Treat the all-zero mode as a distribution on recorded responses with fresh settings. Missing trusted records still invalidate a run.

Generate the active four-row law of the paper with integer draws. In outage only the three responses are forced to zero. Use a distinct stream to set the timing tags, with valid early sends, local measurements and a mix of absent, gate-edge and one-picosecond-late responses for zeroes. Preserve every slot. The delays and time tags have no metrological meaning.

## Measurements and order

Run both a shared-host series while the four-worker numerical replay is active, and a series after that replay ends. The latter condition controls only our own jobs. Do not claim exclusive access to a quiet machine. Within each series run all three tapes. For each, run one pair in each order. Start with one-second looks for the first and third tapes, 20 ms for the second. Reverse the starting order in the second series. Keep all completed measurements and identify any interrupted launches. Never replace a completed slow sample or timeout. These are paired repeats on three deliberately chosen inputs. There is no claim of independent sampling across launches or of statistical significance.

For each launch start the timer before a fresh Python process loads its modules, registers the fixed plan and allocates a local attempt. At time zero of acquisition, start the concurrent independent checker and give the producer access to a read gate. A block of 38-byte records is available at its final slot time plus a modeled 27 ms pipeline delay. The channel must sustain 9.5 MB/s and can have multiple blocks in flight. This exercises a monotone-clock replay with buffering and real local I/O. No live network, physical detector setup, survey, fresh calibration or quantum operation is timed. Generating the synthetic file and a redundant retrospective JavaScript audit are outside the timer.

Record each read request, gate opening for access and completion relative to the acquisition origin, the first stopping decision, source length and digest, plan and certificate hashes, parent wall time through the checked process exit, start cost and final delay beyond the last scheduled release. Check release order, every raw prefix and exact equality between repeated certificates for the same plan. A second retrospective calculation must reconstruct both cadences from identical records and confirm that the more frequent decision grid never first crosses later in acquisition. Each plan still has its own registration and hash chain. If a timing gap survives, describe its scope on the tested tapes only.

Report signed paired savings (one-second minus 20-ms), median and range by tape and load condition. Report both hits and timeouts. A timeout has no finite acceptance time. Its measured process duration remains useful for resource planning. Quantify backlog using the fraction of requests already late at call time and the upper empirical 99th percentile of lateness. Disclose any negative or inconclusive finding. Do not transfer these results into the original acceptance curves.
