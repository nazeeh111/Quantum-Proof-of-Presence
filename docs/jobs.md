# A registered job with multiple attempts

The optional POSIX [station controller](../station.py) separates reservation from collection. The [job checker](../check_job.py) reads a closed history and independently checks each completed attempt, including earlier timeouts. It imports [the standalone verifier](../check.py) and no producer code. These two Python files suffice for the original Bell-XOR/2 format. The [new formats](#ordered-replies-and-earlier-fragment-checks) use additional independent modules, also with the standard library.

A machine can manufacture a plausible complete file set. The two external digests are essential to the interpretation. Before collection, authenticate the registration and each reservation with a trusted witness. On closure, obtain the latest externally authenticated history digest. A digest copied from the same directory cannot establish chronology, uniqueness or completeness. The controller has no remote witness, hardware clock or signing keys.

## Exercise the entire workflow

```sh
python3 -I scripts/job_demo.py
```

The demonstration deliberately uses fixed, artificial patterns. The first attempt is abandoned, the second exhausts 4,000 time tags, and the third stops after the first 2,000 of 4,000 tags. The checker reads separately saved originals. These patterns have no physical significance. The example shows why authentic RNG, timing and acquisition evidence are indispensable.

Set `run` to the printed artifact directory, `pin` to the example pin and `head` to the printed closing digest. The fresh monotone timings change the closing digest on every run.

```sh
python3 -I check_job.py "$run/registration.json" "$run/events" \
  --pin "$pin" --head "$head" --raw "$run/originals" --require-crossing
```

## Commission a station

Use the [instrument contract](laboratory.md) for the actual source, custody, gate and metrology requirements. Keep all working material under a private path such as `raw/`. The examples below assume a separately prepared first-attempt plan and an initialized parent directory.

1. **Register the job.** The first template must use the `timed-lab` or `laboratory` grammar, a unique job ID, `attempt=1` and a power of two K from 1 to 64 for `slots`. The controller supports a common arm, prior, menu, decision rule, coordinate frame, gates, region and window. Only the attempt ordinal and slot-zero time vary. Within a run the registered menu may adapt predictably. All planned epochs use the same clock frame. The illustrative two-attempt command uses an origin separation of 300 seconds and a 270-second collection limit. Choose physically justified values for a real registration.

```sh
python3 -I station.py register raw/first.plan raw/job.json \
  --starts-ps 0 300000000000000 --duration-ms 270000
```

The first origin must match the template. Each full nominal enclosure must fit in the common window. A bounded-arm example at these origins needs a larger window than the single-attempt fixture. The controller rejects overlap from each slot sync through its latest gate, both between slots and across attempts. Even a return tagged at zero can count. The drift-adjusted period must strictly exceed the latest gate. Across attempts the earliest next sync must be later than the latest preceding gate after offset and accumulated drift. For timed inputs the mandatory lower tags for the two sends and the local measurement must fit signed 32-bit picoseconds. Larger upper limits are allowed when representable tags lie inside the allowed intervals. The physical lower bound at sync and correct slot attribution require trusted gating. A tag is an upper bound and cannot by itself establish that a pulse originated after sync. This is a conservative operating profile. It carries no assurance that the external clocks agree.

2. **Allocate before arming.** Register the job digest externally. Set `pin` to that verified value. Set `head` initially to the same value and subsequently to the trusted last closure digest. The same protected log directory must be used for all attempts.

```sh
python3 -I station.py reserve raw/job.json raw/events \
  --pin "$pin" --head "$head" --attempt 1
```

The controller spends the ordinal by creating an exclusive directory under a writer lock. It records the exact instantiated plan and the digest of the previous closure. The reservation digest binds the plan, registration and ordinal. The external register must serialize the job across machines and prevent rollback or an alias job. Have the logger authenticate the reservation before the first test input. Set `reservation` to that authenticated digest.

3. **Collect one attempt.** Supply little-endian records or packed bytes on standard input. For a file-based commissioning replay use

```sh
python3 -I station.py collect raw/job.json raw/events \
  --pin "$pin" --reservation "$reservation" --attempt 1 \
  < raw/originals/attempt-01.raw
```

A single owner must read the descriptor. Input begins only after the start record has been flushed. The producer mirrors the prefix and streams committed frames to a separate Python process. No next block is requested after a crossing. The timer covers reading, decoding and waiting for that process, starting after setup. It excludes registration, launching the controller, arming and final receipt publication. A missed input or checking deadline cannot produce an accepted job event. The read guard uses a monotone clock and POSIX readiness checks. A blocked filesystem, scheduler stall or hung checker can delay return. Use an independent external watchdog and record incomplete launches. This timer supplies no physical time bounds. For vectorized timing-tag decoding use `--arrays` with NumPy.

4. **Seal the result.** The controller prints a JSON object with the closure digest. Authenticate this value externally before any further reservation. The closure commits to its reservation, elapsed time, outcome and any admitted certificate. A completed `TIMEOUT` spends the attempt. A controlled `ABORT` returns code 2 and spends the attempt. An unclosed, torn or conflicting record never authorizes a crossing. A crossing ends the job, even if more slots were allocated.

5. **Handle interruption.** If a complete reservation exists and collection cannot finish, first verify the last effect and make sure the active process has stopped. Retain all originals. Seal the attempt as abandoned without reading any more input.

```sh
python3 -I station.py abandon raw/job.json raw/events \
  --pin "$pin" --reservation "$reservation" --attempt 1
```

The command refuses a busy writer or existing closure. An abandoned start never becomes scoreable. A new attempt, if allowed, requires the next ordinal, the sealed head and a new authorization. A damaged reservation or partially written closure needs resolution by the external registrar. Keep the attempt spent and fail closed. Never edit, reset or reuse a physical record. Research checkpoints are unrelated.

6. **Check the entire history.** Take the plan pin and current head from the trusted registry. On a stable, read-only snapshot provide the original independently retained bytes named `attempt-01.raw`, `attempt-02.raw` and so on for every non-aborted attempt. Use the command at the top with the appropriate paths. `--local-spool` is a separate diagnostic option with no independent custody. Passing `--require-crossing` rejects an otherwise valid history with no crossing. For abandoned attempts the checker verifies the recorded disposition and spent ordinal only.

## What is proved

For a predeclared K, attempt i may start only on a past-measurable decision. Conditional on its start history the one-attempt [stopping argument](soundness.md) gives false-crossing probability at most 2⁻⁶⁴/K under its null and resource premise. Each scored attempt retains the full per-attempt allowance, including any stopped prefix. Prior calibration, source memory, aborts and the decision to retry are in the history. Multiplying the conditional bound by the start indicator, taking expectations and summing over i gives at most 2⁻⁶⁴ for any crossing. This uses no independence between attempts. Additional restrictions on release, such as the collection deadline or external witness validation, can only shrink the crossing event.

The job checker recomputes every plan, ordinal, link, certificate, risk denominator, first hit and enclosure. It rejects a suffix after a crossing. It cannot infer secret retries, physical completion times, unlogged gaps, detector truth, source entanglement or correct registry operation from those bytes. Any probability of failure of the trusted envelope or the registrar must be assessed separately. The result is a conditional claim for the accepted attempt's scored union inside the registered region and window.

## Ordered replies and earlier fragment checks

Use the same externally protected registration process, event grammar and [witness](witness.md) for all supported formats. Use the controller and audit reader matching the pinned template.

| Plan version | Register, reserve, collect and abandon | Replay every admission |
|---|---|---|
| Original Bell-XOR/2 | [station.py](../station.py) | [check_job.py](../check_job.py) |
| [Completed score](advance.md) or [ordered ports](ports.md) | [stream_station.py](../stream_station.py) | [check_stream_job.py](../check_stream_job.py) |
| [Reserved setting pairs](setting-finish.md), [one switch](finish.md) or [variable stakes](adaptive-stakes.md) | [stream_station.py](../stream_station.py) | [check_stream_job.py](../check_stream_job.py) |

For the extended formats substitute these filenames in the commands above. Use the standard decoder and omit both optional acceleration flags. The original controller and reader remain byte-identical to the files in the [decoder study](decoder-results.md). The extended reader checks the exact new score and version, then applies the original job spacing checks to the common geometry and schedule. Each registration fixes one version and menu for all attempts. It already allocates the ordinal before arming, so collection does not need a second ledger.

For `bell-advance/1` the producer emits the original fragment journal in `trace.jsonl`. For `bell-ports/1` it records one byte per selected factor in `choices.bin`. Both mirror every consumed byte into `captured.raw`. Early EOF on either exact-prefix format aborts without another look. The independent online check reads the exact spool. A subsequent audit with separately retained originals checks the consumed prefix and permits additional unscored data in those original files. The decision journal cannot continue past the stop. Keep both job readers together. The extended verifier needs `check.py` plus `advance_check.py` for these versions, and `port_check.py` for ordered plans. None imports the issuer.

### Single-attempt policies

Use the same commands with the independently registered template, one start time, `attempt=1`, `slots=1` and `timed-lab` input. These schedules have one allocation at 2⁻⁶⁴ with 480 units of total conditional standard robustness. The reader rejects an increased attempt count, even when the station could fit another attempt inside the window. A read failure, deadline, timeout or abandonment consumes the allocation. A new job cannot silently inherit it.

* For `bell-xy/1`, `bell-xy/2` and `bell-xy/3`, the [setting reader](../setting_check.py) checks the calendar and the original trace in `trace.jsonl`. The controller signals each complete packet. An independent recording can extend past the stop. Install NumPy on both hosts before registration. The tested version is 2.3.5. The timed checker requires the array decoder on all three versions. A missing decoder on the acquisition side prevents reservation.
* For `bell-finish/1` and `bell-stake/1`, the station consumes one tag per action, then writes `trace.bin` and the exact consumed `captured.raw` in the attempt's stream directory. A separate process checks both before publication. Provide the **exact** independently retained prefix as `attempt-01.raw`, ending at the last consumed tag. The [one-switch reader](../finish_check.py) and [adaptive reader](../stake_check.py) reject even one additional byte. For a longer source recording supply an authenticated prefix extraction and retain both it and the original for custody.
* A stake plan binds the uncompressed action table. Install the released `results/stake-*.bin.gz` files next to the code on both systems. The registered tariff selects a specific filename. Each reader checks the table digest. A new table requires separate review and registration.
* Results for these policies give `bell_slots`, `setting_slots`, `scored_spans`, `setting_range` and `observed_enclosure`. Index pairs are zero-based, inclusive at the left and exclusive at the right. A grid stop before the draw has no setting range. After an unsuccessful reserved draw, recovery can create a second Bell segment. The two segments exclude the reserved observations. In each segment `[a,b)` we use the uncertainty for the **entire prefix through b**, add `a × period_ps` to the lower time bound and retain the upper bound. This preserves drift from the original epoch. The outer `enclosure` can cover the gap. Only the union of scored spans supports the conditional operation claim. The entire observation must fit the window.

The implementation validates a recorded choice from preceding inputs. Separate laboratory controls must enforce that the fresh settings really were unavailable when the decision was made. They must also record trigger and response deadlines outside this process.

### Signed examples

Run `python3 -I scripts/witness_demo.py --variant all` in the signed environment to create six independent synthetic histories. The original, advance and ordered examples each allocate four attempts. Abandonment on the first and a timeout on the second leave the third at risk at most 2⁻⁶⁶ with all 480 units charged through its stop. A crossing makes the fourth unavailable. The settings, finish and stake examples each reserve and close one attempt. Each of those checks four signatures including a checkpoint. All inputs are manufactured. No physical position, timing or comparative power claim follows.

## Optional single-pass decoder

For trusted POSIX hosts with a C11 compiler, `station.py collect --native` uses the [47-line integer decoder](../native/tags.c) for 38-byte records. Other command arguments stay the same. Add `--arrays` to use NumPy in the checker's independent decoder. Without `--arrays` the checker uses the standard library. The native path cannot process a packed or binned plan.

The [adapter](../native_gate.py) builds the bundled C source with `cc` in a private temporary directory. It never loads a path supplied by the plan. Trust the checkout, compiler, system libraries and local environment. The build is setup time before collection starts. For a cold deployment include that cost. Do not arm the logger based on an assumed compilation latency. No compiled library is distributed.

The decoder reads little-endian words bytewise, validates the 64-bit sequence, gates each return independently and fills 32 unsigned counters. At most 60 million slots enter a block. All valid indices are in 0 through 31. Counters fit in 32 bits. Signed time tags are widened before arithmetic. Any invalid record rejects the entire block before a score is committed. The producer still hashes the original bytes and uses the registered rule. The checker never calls this C routine. Exact score arithmetic and the timing model are unchanged.

Run `python3 -m unittest discover -s tests -p test_native.py` for the optional [port, boundary, fragment and receipt tests](../tests/test_native.py). The [paired decoder design](native-design.md) separates prepared CPU work, fresh launch, compilation and checking on stored synthetic inputs.
