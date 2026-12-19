# Does faster decoding shorten a checked job?

This [paired study](native-design.md) used synthetic time tags on one loaded host. The [measurement plan](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/4ce5dd7c06b2191245b24b2ff2daa433bc47cbfb) preceded the full runs. The choice of 20 ms blocks followed the first series of [clocked measurements](host-measurements.md). Both decoders processed the same bytes in order, with the same fixed score, 480-unit allowance, risk and independent checker. This experiment reads a file as quickly as possible. It measures neither a physical acquisition nor a change in honest success.

## Paired deployment costs

Each row reports NumPy minus native in seconds. Positive values favor the native producer. Both launches in a pair use a new registration and fresh processes. Wall time ends after the independent checker has finished and the collector has exited. Child CPU time includes both paths of the pipeline. An additional check against the original tape is outside the deployment interval.

| Tape | Decision | Slots | Clock | Pair 1 | Pair 2 | Median | Range |
|---|---|---:|---|---:|---:|---:|---:|
| Active | CROSSING | 32,655,000 | Wall | 4.876 | 84.926 | 44.901 | 4.876 to 84.926 |
| Active | CROSSING | 32,655,000 | CPU | 3.617 | 6.511 | 5.064 | 3.617 to 6.511 |
| All zero | TIMEOUT | 60,000,000 | Wall | 92.318 | 12.296 | 52.307 | 12.296 to 92.318 |
| All zero | TIMEOUT | 60,000,000 | CPU | 9.174 | 7.061 | 8.117 | 7.061 to 9.174 |

A timeout has infinite acceptance time. Its measured duration counts only the cost of reaching the end of the recording. These are two pairs for each of two fixed recordings. They describe run-to-run variation on this host and do not support a significance test or a population estimate.

## Fresh processes in launch order

All entries are seconds. Collection includes compiling and loading the C library on each native launch, the producer, the unmodified concurrent NumPy checker, closure and exit. Total includes the gaps between commands as well. The last column times a subsequent fresh job audit against the original recording.

| Tape | Launch | Producer | Register | Reserve | Collect | Total wall | Child CPU | Later audit |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Active | 1 | NumPy | 2.295 | 1.173 | 102.387 | 105.856 | 13.264 | 96.804 |
| Active | 2 | Native | 0.705 | 1.320 | 98.954 | 100.980 | 9.647 | 125.533 |
| Active | 3 | Native | 0.572 | 1.204 | 86.438 | 88.215 | 8.702 | 117.407 |
| Active | 4 | NumPy | 1.293 | 1.239 | 170.608 | 173.141 | 15.213 | 133.574 |
| All zero | 1 | Native | 1.240 | 1.746 | 311.913 | 314.900 | 21.025 | 304.896 |
| All zero | 2 | NumPy | 3.319 | 8.906 | 394.974 | 407.219 | 30.199 | 341.818 |
| All zero | 3 | NumPy | 3.440 | 0.909 | 281.832 | 286.183 | 28.783 | 272.893 |
| All zero | 4 | Native | 1.099 | 1.172 | 271.614 | 273.887 | 21.722 | 280.505 |

## Prepared decoding and hashing

The first twelve seconds of each recording give twelve within-second pairs per block size. For each input second both producers validate 250,000 slots, apply the gates, count outcomes and hash the bytes in memory. They process either one large block or 50 short blocks. The first block size and the second reverse the order of the two implementations. All matched block counts and hashes must agree.

Durations are medians in milliseconds per second of input. The ratio column takes the median of twelve NumPy/native ratios. A value above one favors native. The last column counts the pairs with strictly lower native cost.

| Tape | Slots per block | Clock | NumPy ms | Native ms | Ratio | Ratio range | Lower in 12 |
|---|---:|---|---:|---:|---:|---:|---:|
| Active | 250,000 | CPU | 27.941 | 7.684 | 3.48 | 2.63 to 4.25 | 12 |
| Active | 250,000 | Wall | 636.404 | 10.268 | 60.25 | 1.50 to 132.40 | 12 |
| Active | 5,000 | CPU | 32.601 | 8.813 | 3.75 | 3.34 to 4.28 | 12 |
| Active | 5,000 | Wall | 658.711 | 164.479 | 4.31 | 0.73 to 162.90 | 11 |
| All zero | 250,000 | CPU | 29.768 | 8.184 | 3.64 | 3.23 to 4.78 | 12 |
| All zero | 250,000 | Wall | 922.366 | 18.997 | 44.02 | 0.07 to 97.41 | 11 |
| All zero | 5,000 | CPU | 38.416 | 10.880 | 3.64 | 3.31 to 4.52 | 12 |
| All zero | 5,000 | Wall | 1214.597 | 333.062 | 3.73 | 1.77 to 26.67 | 12 |

The initial prepared build and load took 0.924 s. It is excluded from the per-second measurements. Preloading the library for a persistent collector would require a separate deployment measurement.

The host ran darwin on arm64, Python 3.12.16, NumPy 2.3.5 and Apple clang version 21.0.0 (clang-2100.4.1.1). The four-worker numerical reproduction was running. Process competition, operating system scheduling and filesystem caches were uncontrolled.

## Reproduction

The [run summaries](../results/decoder.json) contain the ordered samples, tape digests, prefix decisions, trace commitments and certificate hashes. Rebuild this table with the first command. The second regenerates all input bytes, compares the prepared digests and replays a checked job per decoder on each tape. It uses NumPy 2.3.5, a POSIX host, a C11 compiler and at least 5 GB of free scratch space. The original clocks are observations.

~~~sh
python3 -I scripts/decoder_tables.py --check
python3 -I scripts/decoder_study.py --check results/decoder.json --replay
~~~
