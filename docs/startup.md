# Can earlier library loading shorten delivery?

The [registered design](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/be793c0458402ae175325842479c46bb7964b1c1) uses a fresh producer and independent checker for each launch. Each launch uses the same fixed 20 ms scoring schedule as the [earlier study](host-measurements.md). The two modes change only when NumPy loads. In early mode, each process imports NumPy before requesting its own first block. There is no barrier between the processes. In deferred mode the first block triggers loading.

Of 12 scheduled launches, 11 have complete records. The checks cover 101,300 blocks. The three known synthetic tapes generated the same decisions as the original study in every complete launch. Read access was gated at the operating system file descriptor, with the position recorded at every read. This is a software experiment on a shared host.

**Early loading reduced delay at the first flush in all five complete pairs.** Certificate publication was earlier in only two of the four crossing pairs. In active pair 2, the early process exited sooner even though its certificate appeared later. Measuring exit alone would reverse that result.

The final all-zero pair was interrupted. The early launch left 10,543 complete trace frames and no certificate or timing row. The host had rebooted by the time of recovery. The original marker remains charged. The final deferred launch proceeded as scheduled and has no timed partner.

![Paired time savings at first flush and certificate publication](../output/readiness.svg)

## Paired savings

All times are seconds. Subtract early from deferred, regardless of which launched first. Positive savings favor early loading. For each publication difference the lowest and highest possible values use opposite ends of the clock brackets. The last column identifies the earlier publication from the original nanosecond brackets. The available all-zero comparison measures the cost of a failed attempt. Acceptance time is infinite on timeout.

| Tape | Pair | First mode | First flush | Publication interval | Exit | Tail | Earlier publication |
|---|---:|---|---:|---:|---:|---:|---|
| Active | 1 | Deferred | 1.264 | [1.240, 1.251] | 2.409 | 1.247 | Early |
| Active | 2 | Early | 1.535 | [-0.306, -0.293] | 0.204 | -0.300 | Deferred |
| Feedback | 1 | Early | 1.942 | [22.244, 22.309] | 22.426 | 22.283 | Early |
| Feedback | 2 | Deferred | 2.892 | [-3.043, -1.563] | -0.852 | -1.594 | Deferred |
| All zero | 1 | Deferred | 0.294 | [6.283, 6.426] | 5.029 | 6.387 | Early |
| All zero | 2 | Early | n/a | n/a | n/a | n/a | n/a |

## Every launch

Origin is the later of allocation and five seconds of modeled detector preparation from the request. Nominal counts acquisition time only. Each block has 27 ms of modeled transit. The first, peak through block 19 and later peak columns measure delays from scheduled release to flushing the trace and checker pipe. The split at 19 was fixed from an earlier study. A pipe flush is not a checker acknowledgment.

| Tape | Pair | Mode | Origin | Nominal | First | Peak 1–19 | Peak after 19 | Publication interval | Tail | Exit | Loaded by first release, producer / checker |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Active | 1 | Deferred | 5.000 | 126.640 | 1.286 | 1.286 | 4.537 | [133.795, 133.802] | 2.134 | 135.857 | — |
| Active | 1 | Early | 5.000 | 126.640 | 0.021 | 0.477 | 4.121 | [132.551, 132.555] | 0.888 | 133.448 | yes / yes |
| Active | 2 | Early | 5.000 | 126.640 | 0.244 | 0.352 | 3.333 | [133.617, 133.625] | 1.957 | 134.448 | no / no |
| Active | 2 | Deferred | 5.000 | 126.640 | 1.779 | 2.193 | 2.843 | [133.319, 133.325] | 1.657 | 134.652 | — |
| Feedback | 1 | Early | 5.000 | 199.860 | 0.009 | 0.297 | 5.021 | [213.071, 213.097] | 8.210 | 214.485 | yes / yes |
| Feedback | 1 | Deferred | 5.000 | 199.860 | 1.951 | 2.226 | 24.013 | [235.341, 235.381] | 30.493 | 236.911 | — |
| Feedback | 2 | Deferred | 5.000 | 199.860 | 3.061 | 3.436 | 11.908 | [210.019, 211.468] | 6.581 | 214.233 | — |
| Feedback | 2 | Early | 5.000 | 199.860 | 0.169 | 0.197 | 5.377 | [213.031, 213.063] | 8.175 | 215.086 | yes / yes |
| All zero | 1 | Deferred | 5.000 | 240.000 | 2.393 | 2.444 | 13.196 | [253.185, 253.290] | 8.262 | 254.470 | — |
| All zero | 1 | Early | 5.000 | 240.000 | 2.099 | 2.120 | 17.343 | [246.863, 246.902] | 1.875 | 249.441 | no / no |
| All zero | 2 | Early | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| All zero | 2 | Deferred | 5.000 | 240.000 | 2.024 | 2.024 | 3.023 | [246.933, 246.938] | 1.911 | 247.842 | — |

Publication is the rename of a locally checked certificate. Times in brackets round outwards. Single times round to the nearest millisecond. Tail uses the upper publication mark minus the scheduled release of the final consumed block. Exit also includes writing the clock log and process teardown. The checker import mark precedes plan verification. No other readiness claim follows from it.

The same recorded input, full 480-unit debit, one attempt, gate, pinned plan and first stop apply in each pair. Different modes are alternative executions. No additional attempts are authorized. The fixed factors do not require online calibration. Generation of the ordered tapes and a separate Node check against the original file are outside the timer.

## Interrupted launch

The surviving raw prefix contained 52,715,000 slots. The [partial record](../results/startup-interruption.json) binds the original marker, plan, raw bytes and ordered trace. The [interruption check](../scripts/interruption.py) reconciled the 2,003,170,000 saved bytes with the full source tape and every recorded frame. Run `python3 -I scripts/interruption.py --replay` to reproduce the prefix only. A reconstructed continuation cannot recover a publication time.

## Audit

Run `python3 -I scripts/readiness.py --check results/readiness.json.gz` to verify the archive. Add `--replay` to regenerate the tapes and recheck both modes without pacing. The report is reconstructed by [a separate timing calculation](../scripts/startup_report.py).

The [recorded launch archive](../results/readiness.json.gz) has SHA-256 `fa0b049156586d3a645c99eac7d38faf2f78249f46ae1c4a2757ecb6e361d1c6`. Its records omit absolute system times and can establish internal consistency only. See the [design](readiness-design.md) for the assignment, failures and limitations.

A process-start intervention can influence the delay at the first flush and have a different effect on later work. System load, storage and caches are uncontrolled. Repeats of these three tapes provide no independent experiment on honest success, no population confidence statement and no evidence of live position verification.
