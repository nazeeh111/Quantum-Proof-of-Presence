# A finer chronological replay of the two-party transfer

This is a post-evaluation software check. The original reservation and tuning study are closed. We already know the one-second histograms, the published endpoints, earlier transfer results and two clocked simulations. No new blinded trial, new fit or estimate of success frequency is intended. The purpose is to see how different authorized look times affect the first crossing on one real ordered input. Fix the following choices before extracting any finer histograms for this comparison.

## Input and exclusions

Use the [pinned Colorado rounds](../data/curby.json) already obtained for the [two-party diagnostic](provenance.md). Leave the original calibration round 28293 out of the new replay. Use exactly the first 15 million slots of each of 28294, 28295, 28296 and 28297 in that order. Model a single bounded attempt of 60 million slots. Include every setting and zero in this concatenation. Do not wrap around to another round after a stop. Keep the excluded tails and the request gaps out of the virtual clock.

Read the existing aggregate record format with two settings and two outputs. Convert the settings from one-based to zero-based. Positive outputs are clicks. Duplicate the one recorded remote reply in both return fields. As before, this projection lacks the two delayed returns, the separate XOR challenges, physical gates and position geometry. New acquisition would be needed to change that. The projection is neither a Bell position experiment nor a measurement of the independent law used for the mathematical bounds.

## Calendar and score

Use the following fixed synthetic templates. Replace the evidence label by `two-party-surrogate`, set identifiers for this transfer and bind the derived counts to the plan. Keep the original survey example, gate limits, nominal horizon, constant score menu, 480-unit full-prefix penalty, one attempt, 2⁻⁶⁴ risk formula and 250 kHz virtual clock. Treat the four replays as alternative policies on one input. Never combine their acceptances as a test.

| Interval | Slots | Template |
|---:|---:|---|
| 20 ms | 5,000 | [Fine](../math/deadline-20ms.plan) |
| 800 ms | 200,000 | [Intermediate](../math/looks-800ms.plan) |
| 1,000 ms | 250,000 | [Reference](../math/deadline-1s.plan) |
| 2,415 ms | 603,750 | [Sparse](../math/looks-2415ms.plan) |

Preserve order at the union of the four grids, including all original second boundaries and the final short scheduled block. Store only aggregate setting and output counts between those boundaries. Check all 240 original one-second bins. Independently reconstruct the aggregates from the public files in a second language. No individual source records or hardware identifiers will be added.

## Outcome

For each calendar, read through its first authorized crossing or the end of the recording, saving a certificate and the exact prefix of block counts. Check it independently under the pinned plan. Report the result, slot count, number of looks and the virtual duration in seconds. A timeout has infinite acceptance time. Distinguish the first crossing from the score at the last scheduled slot. The fine grid contains the 800 ms and one-second grids, so it cannot cross after either on an identical continuation. The 2,415 ms grid need not be nested. Record reversals and ties. Report no significance test, uncertainty interval, physical time gain or new security inference from this single stream.
