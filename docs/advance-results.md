# How much of an advance did the original order give?

With the corrected early-stopped reference unchanged as predictor, the [completed score](pointwise.md) crossed 7,500,598 slots earlier on the March tape. Of those slots, **7,500,000** come from scoring and charging at the original block boundaries. The additional look inside the block saved **598**. On the two Colorado tapes those additional looks saved 592 and 566 slots. A recorder releasing only whole packets erases these small within-packet gains.

These are new decisions on **known, two-party data**. The [secondary design](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/88f1e94e2e5efc3295828a4d755d4819ccb32174) and [implementation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/ce4a386be017d9213c99117fff0e5b872fab62ff) preceded this subpacket comparison. The original crossed lengths were already known. The later methods keep the five earlier calibrations and predictors unchanged. They consume ordered packets with an additional predictable boundary when the paid score allows it. All 15 returned a checked crossing, with zero timeouts. Each separate decision retained one attempt, risk 2⁻⁶⁴, 480 units of conditional standard robustness and the corresponding original geometry. Selection of a favorable result from several alternatives has no single-attempt guarantee.

## All five procedures on each recording

The third column uses the same completed scores and decisions at ordinary boundaries. The final column gives sharp bounds using just the original counts and permitting **all** orders inside each block. For every score the raw decision lies inside that interval. No reordered input was used for the observed column.

| Original procedure | Original slots | Completed, whole blocks | Completed, ordered slots | Range if only counts survive |
|---|---:|---:|---:|---:|
| **[March 2017](march2017-results.md)** | | | | |
| Endpoint | 55,110,210 | 29,500,000 | 29,499,402 | [25,999,402, 29,500,000] |
| Stopped | 37,000,000 | 29,500,000 | 29,499,402 | [25,999,402, 29,500,000] |
| Tuned common score | 35,000,000 | 33,250,000 | 33,249,778 | [28,749,778, 33,250,000] |
| Adaptive average | 29,750,000 | 29,750,000 | 29,750,000 | [29,750,000, 29,750,000] |
| Locked average | 29,750,000 | 29,750,000 | 29,750,000 | [29,750,000, 29,750,000] |
| **[Signed Colorado](beacon.md)** | | | | |
| Endpoint | 60,000,000 | 5,750,000 | 5,749,408 | [2,999,408, 5,750,000] |
| Stopped | 7,750,000 | 5,750,000 | 5,749,408 | [2,999,408, 5,750,000] |
| Tuned common score | 6,500,000 | 6,000,000 | 5,999,790 | [4,499,790, 6,000,000] |
| Adaptive average | 5,750,000 | 5,750,000 | 5,750,000 | [5,750,000, 5,750,000] |
| Locked average | 5,750,000 | 5,750,000 | 5,750,000 | [5,750,000, 5,750,000] |
| **[Separated Colorado](reserved-results.md)** | | | | |
| Endpoint | 60,000,000 | 3,750,000 | 3,749,434 | [1,749,434, 3,750,000] |
| Stopped | 5,000,000 | 3,750,000 | 3,749,434 | [1,749,434, 3,750,000] |
| Tuned common score | 4,250,000 | 3,750,000 | 3,749,792 | [2,999,792, 3,750,000] |
| Adaptive average | 3,750,000 | 3,750,000 | 3,750,000 | [3,750,000, 3,750,000] |
| Locked average | 3,750,000 | 3,750,000 | 3,750,000 | [3,750,000, 3,750,000] |

The endpoint alternative permits early stopping on transformation, so the stopped row is the appropriate baseline for the score comparison. No average policy gained a slot on any recording. The generic advance can vanish when the old charge is already tight. The 614-slot witness in the [constructed example](advance.md) uses the fixed analytical reference. An empirical fit has its own table and guarantee.

## Availability

On March the two stopped methods need files numbered 6 and 5 respectively at their final test observation. Calendar times cannot be inferred from the filenames. At the source's reported 100 kHz the ordered difference represents 75.00598 s of nominal test exposures. A 250 kHz illustrative protocol would assign 30.002392 s. Those clocks are alternative conversions of the same count. The [five-arm pilot](march-delivery.md) measured the earlier procedures. A [later paired study](paired-delivery-results.md) also timed the completed score against the stopped reference at 250 kHz. It kept the full packet release schedule. Its 598-slot head start within the last packet saved no release time. The observed 25.95–33.53 s difference between empirical 97.725% delivery times includes all processing through receipt. That study missed its registered probability criterion.

On either Colorado tape, the original stopped reference and the improved rule require the first test file. If only the full file is offered, the earliest available data time is unchanged. A second physical return was never observed in these recordings. The repeated copy suppresses disagreements, so reproducing these decisions cannot validate the mismatch theorem empirically. A fresh location experiment would need independently timed signals, physical calibration, authenticated scheduling and a new acquisition if the earlier decision affects the optics or alters the input.

## Reproduce

```sh
./advance-check
./advance-check --source raw --node --export build/advanced
```

The first command runs the constructed witness and checks [prior decisions, commitments and order ranges](../results/advance-archive.json) from released numbers. Its count-only mode cannot reconstruct the actual order. The second requires all three original input directories and rechecks raw bytes. The [guide](advance.md) describes prerequisites. In the original comparison we used complete, previously regenerated tapes whose per-block and full-file digests matched. A host interruption during an offline calculation left a completed endpoint result and 500,000 slots of the ensuing stopped replay. Those bytes were preserved. Recomputing in a new directory returned an identical endpoint result and identical initial prefix. No new measured request or laboratory attempt was made.
