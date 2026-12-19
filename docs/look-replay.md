# Same score, different opportunities to stop

Run the checked replay with Python 3.10 or newer. Add `--node` to require the independent JavaScript implementation as well.

~~~sh
./look-replay --node
~~~

The command creates a new directory under `build/looks-*`. Each subdirectory contains a plan, consumed prefix and certificate. These plans bind a **two-party transfer**. No quantum position conclusion follows from them.

| Interval | First crossing | Blocks | Virtual time | Difference from 1 s |
|---|---:|---:|---:|---:|
| 20 ms | 6,100,000 | 1,220 | 24.400 s | −0.600 s |
| 800 ms | 6,200,000 | 31 | 24.800 s | −0.200 s |
| 1 s | 6,250,000 | 25 | 25.000 s | 0 |
| 2,415 ms | 6,641,250 | 11 | 26.565 s | +1.565 s |

All crossings occur within the first retained pulse. The retrospective endpoint also crosses, at 735.372229434457836 gross nats against a gate of 69.819562211836544. It contributes no further evidence to a stopped certificate. Every policy gets one hypothetical attempt and the full 480-unit charge. The 20 ms grid contains the 800 ms and 1 s grids. The 2,415 ms grid does not. The 20 ms calendar can capture some crossings earlier, but it executes many more checks.

These four replays use a single input. They give neither a confidence interval nor an estimate of the honest time quantile. The [mathematical result](deadlines.md) concerns a different, specified distribution. In particular the 2,415 ms grid meets the analytical success target by 144.9 seconds despite finishing last on this recording.

## What the original counts alone could establish

Preserve the recorded 240 whole seconds but suppose the order inside each second is lost. These are sharp extremes over all within-second permutations of the counts. There is no assertion that every intermediate time is possible, equally likely or consistent with the instrument's unrecorded physics.

| Look interval | Earliest possible | Recorded order | Latest possible |
|---|---:|---:|---:|
| 20 ms | 4.420 s | 24.400 s | 25.000 s |
| 800 ms | 4.800 s | 24.800 s | 28.000 s |
| 1 s | 25.000 s | 25.000 s | 25.000 s |
| 2,415 ms | 4.830 s | 26.565 s | 48.300 s |

For this fixed score every complete bin contributes its exact total. Inside the bin every prefix sum is at most the sum of that many largest log increments. One descending order attains all those upper bounds simultaneously. Ascending order gives the simultaneous lower bounds. The first authorized crossing therefore lies between the two corresponding stopping indices, with noncrossing treated as infinity. Once we have the counts between successive authorized boundaries the two indices agree in every row. This argument assumes fixed increments and gate. An adaptive choice that changes with intermediate outcomes needs a different calculation.

The [calculation](../scripts/bin_bounds.py) emits only [extreme indices](../results/bin-bounds.json). It never supplies reordered data to the verifier or issues a certificate. It is checked against exhaustive small examples, including exact ties, a final short scheduled block and possible noncrossing. Run `python3 -I scripts/bin_bounds.py --check`.

## What was available when

The [published design](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/222236f2d92ee6c08a2870387f282f86a52a606b) fixes the four calendars, the analytical factor, the chronological source selection and the endpoint check. The earlier one-second analyses were already known. This finer replay is post-evaluation. There was no calibration or refit on these bins. The original Colorado replay at 5.75 million slots uses a different plan and calibration.

The [manifest](../data/curby.json) identifies the four compressed inputs as public CURBy-Q rounds 28294–28297, after the original calibration round 28293. Their [signed provenance](beacon.md) is checked separately. Take the first 15 million slots per retained pulse. Keep all zeros and both original settings. Mark positive outputs as clicks and copy the single remote bit to both return fields. The chronological order and settings are real. The second reply, the necessary XOR challenges and the QPV spacetime measurements are unavailable. The 250 kHz virtual clock discards gaps between requests. Using a real detector time scale, changing gates or testing a genuine two-return setup would require additional evidence or acquisition.

## How the check works

The [12,075 split histograms](../data/look-counts.json.gz) retain counts between successive boundaries in the union of the four calendars. A row contains 16 integers indexed by x + 2y + 4a + 8b. Widths run from 1,250 to 5,000 slots. No individual source records are included. The [reader](../scripts/look_replay.py) verifies the uncompressed digest, each width, all 240 original one-second histograms and each calendar template. Earlier testing uses the original 300 histograms including calibration. The plan binds the design commit, file manifest digest, new histogram digest and ordered input digests.

Archive validation is outside the decision process. The verifier receives only the next requested block. Separate tests stop the source with an error if it asks for any bin after a crossing. The [independent checker](../check.py) evaluates the actual prefix. The alternative JavaScript checker reads the same files. Each plan pin in the [result](../results/look-transfer.json) belongs to a reproducible fixture, without an independently witnessed physical registration.

For a specific example, set `run` to the directory printed by the command and run

~~~sh
python3 -I check.py "$run/20/plan.json" "$run/20/trace.jsonl" \
  "$run/20/certificate.json" --require-crossing \
  --pin cdfc5f9fe675814420d2e0b6a254754d419a810c5e9998caa594d2cce8e4858d
~~~

With the [source inventory](provenance.md) under `DIR/curby`, `./look-replay --source DIR --node` rederives the new counts with NumPy. To decode all five original binaries independently run `node scripts/check_beacon.cjs DIR/curby`. The second decoder compares the original file checksums, signed data commitments, the 300 whole seconds and every finer split. Use `./audit --source DIR` for these checks and the optional signature audit when the other inputs are present.
