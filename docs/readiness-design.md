# Loading the array library before the first tag block

This supplementary software experiment was designed **after examining** the [timed replays](cadence-design.md). The first few blocks constrained a model of constant service times. We ask whether moving two imports earlier changes initial delivery and whole-run latency under the same decision rule. The earlier recordings, endpoint comparisons and policy selection stay unchanged. The new observations will be launch times only.

## Fixed comparison

Regenerate the three [previously registered synthetic inputs](../results/cadence-shared.json.gz) with the original generator, NumPy 2.3.5 and PCG64. Require each tape digest and its original 20 ms decision. This reuses the precise inputs that motivated the question. There is no new blinded hardware sample.

Use one attempt per alternative, the original fixed average, 480 units of total conditional standard robustness at every prefix, risk 2⁻⁶⁴, the same geometry and 240 s window, and 5,000-slot blocks. Use the original NumPy tag decoder and the independent isolated Python checker with its own NumPy decoder. A third JavaScript audit reads the original file outside the timed interval. Both alternatives start both processes for each launch.

* **Deferred** leaves the array library to load when the first block needs it.
* **Early** imports NumPy in both processes before the producer asks for a block and before the checker reads a frame, respectively. Each process acts independently. A slow import may overlap acquisition or outlast the preparation interval. No synchronization barrier hides that cost.

Do not fetch or decode trial bytes to warm up. In both arms start timing before a fresh producer interpreter is launched. Use the later of completed allocation and five seconds after the request as the acquisition origin. This represents detector preparation concurrent with software startup. The fixed table needs no new calibration. Allow software to start as soon as it can. The first tag block is available at origin + 20 ms + 27 ms. Continue at 20 ms intervals on an absolute monotone clock. Preserve delayed reads, all timeouts and the first authorized decision. No read may access a block before it is available or after a stop.

Use unbuffered reads on the timed source. Before and after each gate-authorized read, check the operating system file descriptor offset and retain its value after the read. Require exactly 190,000 bytes per block and a final offset of 38 times the consumed slots, even at an early stop. This is an application-level read limit. It places no constraint on filesystem caching. The earlier timing study gated the bytes returned to the decoder but did not enforce a separate descriptor offset.

## Order, outcomes and failures

Use the following sequence of fresh processes in one shared-host series. Logical identifiers match the prior synthetic records to allow exact receipt comparisons. These are mutually exclusive alternatives, never a set of retries from which to select a crossing.

| Tape | Seed | Schedule |
|---|---:|---|
| Active | 67291001 | Deferred, early, early, deferred |
| Feedback | 67291002 | Early, deferred, deferred, early |
| All-zero timeout | 67291003 | Deferred, early, early, deferred |

The two-second all-zero smoke control uses 67291004. It can be repeated before the measurement. Pin the code and design, run the smoke control from an isolated copy and check the publication of the design before the first full launch. Do not tune on a partial timing result. Include every scheduled run and preserve start markers. A failed launch remains unresolved. A subsequent launch may start only after the interrupted process has ended. Never overwrite its marker or substitute a later successful launch. If a pair is incomplete, report its timing difference as unavailable.

For each launch keep the read request, access, read completion, frame completion and pipe flush marks for **every** consumed block. Measure checker process exit and bracket certificate publication immediately before and after the rename. Include those times and the producer's later exit relative to the same request. The last exit includes serialization of timing diagnostics. Require agreement with the archived trace chain, consumed length, decision and certificate digest. A failed consistency check precludes a favorable timing claim.

The primary comparison is elapsed time to certificate publication, paired by adjacent runs. Subtract early from deferred, bounding the difference by subtracting opposite bracket ends. Report both differences per tape, including reversals and ambiguous signs. Report timeout publication as a cost only. Its acceptance time is infinite. Secondary diagnostics are producer flush delay past the first release, maximum flush delay over the first 19 blocks, maximum over the remaining blocks, final publication delay beyond the final release and time to process exit. Compare the two import completion marks with first release on early launches.

Twelve launches on three known inputs cannot establish an honest success rate, a confidence interval for a deployment, a startup distribution or a change in security. Detector preparation and transit are hypothetical. Competing processes, CPU scheduling and filesystem caches are uncontrolled. No speed claim about a laboratory or speed ratio from a failed pair is allowed.

## Reproduction

Run `python3 -I scripts/readiness.py --smoke` for the short control. Run `python3 -I scripts/readiness.py --measure NAME` on POSIX with Node 18+, Python 3.12, NumPy 2.3.5 and at least 5 GB of free disk for the full study. Use a fresh name. Full measurements use wall time and can take hours. The original clock values cannot be regenerated. The `--check ARCHIVE` mode revalidates the retained measurements. With `--replay` it also reconstructs the three tapes and runs both alternatives without imposed release delays. No physical attempt, readiness signal or external registration is created. To resume a stopped offline measurement, repeat its name. A start without a complete record blocks continuation until the operator confirms that its processes have ended. Only then add `--acknowledge-ended` to record the interrupted launch as incomplete and continue with the remaining schedule. No completed or interrupted launch is replaced.
