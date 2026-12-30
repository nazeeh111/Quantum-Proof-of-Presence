# Paired visibility results

On **64 fresh simulated pairs**, the visibility-sensitive pilot met both of its assigned deadlines on 64 pairs. The original pilot met the normal deadline on 64 and the faint deadline on none. The lost signal was in the relation between the isolated outcome and the returns. Even the entire ordered receiver record is identical between the members of a pair.

This is a post-study remedy, evaluated on a [new reservation](visibility-reservation.md) with the [implementation frozen before generation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/9df7283410678ee73bf6b89545ff0737f60cd0d9). The initial 0/32 failure remains part of the [earlier result](broadcast.md). No hardware delivery time was measured in this follow-up.

## All assignments

Each cell in the first two numeric columns counts successes by the prespecified deadline or timeouts by 240 seconds, respectively. Rank 63 includes all 64 assignments. A missing rank means fewer than 63 acceptances by the cap. The mean charges 240 seconds to a timeout. Time includes the entire neutral pilot. The fixed D, P and F scores are separate comparisons. One cannot authorize a crossing by choosing between their results afterward.

| Visibility and rule | In time | Timeouts | Rank 63 in s | Restricted mean in s |
|---|---:|---:|---:|---:|
| Normal, new pilot | 64 | 0 | 2.30 | 1.69453125 |
| Normal, original pilot | 64 | 0 | 2.30 | 1.69453125 |
| Normal, D | 64 | 0 | 2.30 | 1.69453125 |
| Normal, P | 1 | 0 | 3.50 | 2.91328125 |
| Normal, F | 0 | 0 | 5.40 | 4.95859375 |
| Faint, new pilot | 64 | 0 | 60.95 | 43.875 |
| Faint, original pilot | 0 | 64 | Unreached | 240 |
| Faint, D | 0 | 64 | Unreached | 240 |
| Faint, P | 10 | 8 | Unreached | 141.43828125 |
| Faint, F | 64 | 0 | 60.95 | 43.875 |

The deadlines are 2.4 seconds for normal and 66.8 seconds for faint. The new rule chose D on every normal pilot and F on every faint pilot. The counts of errors among the first 5,900 parity-zero positions ranged from 255 to 320 and 368 to 474, respectively. The cutoff was 341, fixed before these observations. Original pilot disagreements were identical within each pair.

The 95% equal-tailed binomial interval for the joint fraction, rounded outward in millionths, is **[0.943990, 1]**, under independence of complete pairs. There are 64 units, not 128 independent samples. The sample alone cannot demonstrate the 97.725% target. The [proof](visibility-design.md) guarantees that target **separately** for each specified law under its assumptions. Its statistical soundness proof remains valid independently of the honest model.

## Reproduce

~~~sh
./broadcast-check
python3 -IBS scripts/visibility_study.py
python3 -IB scripts/visibility_study.py --verify results/visibility-pairs.json.gz
~~~

The first two commands are offline standard-library checks. The last repeats the full paired computation with NumPy 2.3.5 and a C compiler. The [archive](../results/visibility-pairs.json.gz) contains no measured optical data. The full verification generated all 7.68 billion slots again with a different buffer size. The two uncompressed records matched byte for byte at SHA-256 `8766dfdfc0227b6373fa9d15107ea3c61c7b79ccffcb29fe81c58c8531c5e865`. The release audit pins this digest and the [frozen dependencies](../data/visibility.sha256), independently recounts the deadlines and checks the interval. It does not infer the ordering of raw events from counts. Three designated pairs also have independent raw controls through the exact stop.

Use `./channel contrast --simulate normal` for a new demonstration. For a recording, replace `--simulate normal` with `--use data/visibility.json --pin DIGEST --replay FILE --export NEW_DIRECTORY`. Obtain the expected pin before replay. Add `--timed` for the [time-tag layout](laboratory.md#canonical-json-and-stream-formats). The checker accepts the exact prefix only.

~~~sh
python3 -IBS visibility_check.py data/visibility.json \
  --pin 4ffe2eb655377eb945d765ee3e0867233d558a5f470cab54d09a849fbc9ed8a8 \
  --prefix NEW_DIRECTORY/prefix.bin --certificate NEW_DIRECTORY/certificate.json \
  --require-crossing
~~~

This last check verifies a crossing within the full cap. Check its printed slot against the appropriate deadline when assessing performance. For a different question about **minimum individual pilot queries** with different deadlines, see the [separate information bound](pilot-bits.md).
