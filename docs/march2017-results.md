# A held-out replay on NIST Bell recordings from March 2017

**One fewer file and 7,250,000 fewer trials than the early-stopped reference.** On the one reserved test sequence, the averaged score crossed after 29,750,000 trials. The stopped reference needed 37,000,000. Locking the first averaged score gave exactly the same stopping count and charged score as the adaptive rule. The reduction of 19.59% on this path is real in slot count. It gives no estimate of 97.725% success, live service latency or geographic verification.

These are the 2017 measurements of the National Institute of Standards and Technology, associated with [Bierhorst et al.](https://doi.org/10.1038/s41586-018-0019-0) and the [NIST deposit](https://doi.org/10.18434/T4/1425490). The source is a two-party Bell experiment for randomness generation. The 2024 position trial sequence is [still missing here](nist-2024.md).

## Registered comparison

The [original reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/7c447c97f9c2d5aa1b48a2d080fcbc4e4e27e457) separates development, calibration and evaluation. We checked file identities, implemented the parser on earlier observations and verified the training counts. We then [froze all five plans and readers](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/583aab40fc786c970c4505760bfc5614a264b7dc) before using the held-out outcomes. A clean checkout at that revision produced the [released decision record](../results/march2017.json) on its first evaluation. Every arm stopped or timed out under its own schedule. No row was selected by its result.

| Procedure | Packets | Test slots | Last run, zero-based | Rows used in last run | Nominal test seconds | Surplus in bits |
|---|---:|---:|---:|---:|---:|---:|
| Reference endpoint | 221 | 55,110,210 | 9 | 6,051,433 | 551.1021 | 41.22459 |
| Same reference with stopping | 148 | 37,000,000 | 6 | 5,955,558 | 370 | 0.00659 |
| Tuned common score with coupling | 140 | 35,000,000 | 6 | 3,955,558 | 350 | 0.08753 |
| Adaptive average | 119 | 29,750,000 | 5 | 4,732,181 | 297.5 | 0.93353 |
| Locked initial average | 119 | 29,750,000 | 5 | 4,732,181 | 297.5 | 0.93353 |

All five crossed. Surplus is the lower log score less both upper debits for risk and robustness, converted to bits and rounded for display. The decisions use the integer ticks. Each is a separate deployment with one attempt, risk 2⁻⁶⁴ and the full 480 units of conditional standard robustness. Every trial remains in order. This is the [corrected QPV reconstruction](results.md) on another source. There is no comparison here with the performance of NIST's randomness extractor.

Both adaptive menus stayed at candidate index 2 throughout. The fixed average had only that candidate. On this path, the new score and its price matter. Changing candidates contributed no gain. The average and stopped reference both used 250,000-slot looks. Keeping every ordinary zero matters since no-click slots dominate. All replies agreed by construction because we copied B, which suppresses an entire source of failure.

## Where time enters

The paper reports 100,000 trials/s. Dividing the counts by that rate yields the **nominal** durations in the table. Add 50 s of nominal calibration if the first five million trials must be acquired afresh. Then the average and stopped reference need 347.5 and 420 nominal seconds through the last required row. If the complete calibration is already available, that equal charge is absent. Under whole-file release the last required inputs have filenames starting at 16_04 and 16_05. Clock times of the actual starts, gaps, releases, transport and checked receipt are unavailable. No elapsed savings can be read from those minute labels. One stop used run 6 with only 27,483 rows of that file left.

The geometry and gates within the replay plans are illustrative at 250 kHz. Substituting a different physical cadence would require a new measurement schedule, synchronization checks, survey and trust argument. New data would be necessary for independently measured X, U, V, local result and two timed returns, feedback into acquisition or a change in the treatment of losses. These files cannot test the soundness theorem. They do not show that any quantum operation occurred in the illustrative region.

## File custody and decoding

The [federal catalogue](https://catalog.data.gov/dataset/experimentally-generated-randomness-certified-by-the-impossibility-of-superluminal-signals) linked all 14 original binaries and their SHA-256 sidecars. The first download route timed out for a checksum. The catalogue's regular download controls yielded all 14 digests. We received 1,435,610,248 bytes of measurement data with all 14 hashes matching the [manifest](../data/march2017-pins.json). This checks the published copies under trusted transport. Data and instrument clocks have no verified electronic signature here. We credit the National Institute of Standards and Technology. New processing on 26 December 2026 UTC consists of layout checks, aggregation, synthetic input construction and a decision replay. No original recording is bundled and no endorsement is implied.

* **Development.** The four whole 7 March files have 29,865,320, 29,809,970, 29,818,959 and 29,846,822 trials. Their combined 119,341,071 rows informed the format checks only. Adding five million to each test length in Table S4 of the [supplement](https://arxiv.org/pdf/1803.06219#page=32) gives these exact lengths and 60,110,210 for the fifth data set.
* **Calibration.** The first 5,000,000 rows of the ten 8 March files independently reproduce all 16 cells of [Table S2](https://arxiv.org/pdf/1803.06219#page=30). The [permutation check](../tests/test_march2017.py) finds only one match among 384 permutations and binary relabellings after thresholding. See the [design](march2017-design.md) for the assumptions and preflight parser correction. The fit used no numerical fallback. The adaptive priors total 15,000,003 after component rounding. These are weights derived from five million measured trials, with no additional observations.
* **Test.** The remaining 55,110,210 rows comprise 220 full packets and the planned final packet of 110,210. The first packet starts in run 0. There are 981,058 test rows in that run. Packets cross file boundaries without a reset. The 55,110,210-slot field sets availability and the endpoint. The original nominal 60-million-slot scale remains in the adaptive utility and survey validation. This is a shortened available record with the original budget. It is not an experimental run of the published position protocol.

Two separate implementations checked all 179,451,281 source rows. In the [JavaScript reader](../scripts/check_march2017.cjs), a direct byte test compares every packed X, U xor V, A, B and second copy of B with the measured fields. Neither the XOR nor the Bell score distinguishes flipping both simulated shares. Python checks every regenerated packet digest against the [record](../results/march2017.json). A subsequent [independent C check](../native/split_audit.c) also regenerates U from the public seed without NumPy. Combining the XOR check and that regeneration fixes both shares.

The C program implements only the two registered scalar seeds and packet format, using unsigned 128-bit arithmetic. The [NumPy 2.3.5 seed expansion](https://github.com/numpy/numpy/blob/v2.3.5/numpy/random/bit_generator.pyx) initializes four pool words and expands them into the state and stream. We use the [PCG64 initialization](https://github.com/numpy/numpy/blob/v2.3.5/numpy/random/src/pcg64/pcg64.c), [state transition](https://github.com/numpy/numpy/blob/v2.3.5/numpy/random/src/pcg64/pcg64.h) and [bounded unsigned-byte convention](https://github.com/numpy/numpy/blob/v2.3.5/numpy/random/src/distributions/distributions.c). Each full packet takes exactly 31,250 words. For range two, the high bit of each successive byte gives the sample. The last March word supplies just two used bytes. The check detected paired changes at indices 0, 250,000 and 55,110,209 and rejected truncation and trailing bytes. It also recovered all 60,000,000 synthetic U values on the [second Colorado recording](reserved-results.md). The public generator serves reproducibility only. Live challenge freshness and privacy require independent trusted physical inputs.

## Reproduction

With local copies, run `./audit --recordings --march raw/midas-2017 --node` to [check all packets and decisions](reproduce.md#check-original-recordings-without-expanded-slot-files) without writing the 55,110,210-byte slot file.

In the block below, the first command needs Python 3.10+ and Node 18+. It checks the released counts only. The second downloads about 1.44 GB to a local directory and needs Python 3.12 with NumPy 2.3.5. Omit `--fetch` when all 14 binaries and sidecars are present. Use an unused export directory.

```sh
python3 -I scripts/march2017.py --node
python3 -I scripts/march2017.py --source raw/midas-2017 --fetch --node --export build/march
cc -std=c11 -O2 native/split_audit.c -o build/march/split
build/march/split march build/march/march.slots
python3 -I check.py build/march/range_adapt/plan build/march/range_adapt/trace.jsonl \
  build/march/range_adapt/certificate.json --raw build/march/march.slots \
  --pin e19472e850c4d74b32782c8409476fddab111647db380da30f0876cdd92e5a7d --require-crossing
```

The released certificate commits to the consumed prefix. The archive audit additionally checks the complete source sequence and its packet digests. The 14 source identities and seeded mapping are committed by the inventory and protocol files in the [freeze](../data/march2017.sha256). The software cannot attest to detector health or geographic facts.
