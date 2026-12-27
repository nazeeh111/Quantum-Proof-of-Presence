# Quantum Proof of Presence

Stream a Bell position test, stop at the first authorized crossing and verify the consumed prefix independently. The result is conditional evidence that **at least one input-dependent quantum operation was necessary in a stated spacetime region**. It cannot identify a person, a particular gate or a single trial.

[Paper](output/pdf/bell-position.pdf) · [Offline inspector](output/inspector.html) · [Timing report](output/report.html) · [Proof audit](formal/README.md) · [Job controller](docs/jobs.md) · [Lab interface](docs/laboratory.md) · [Reproduction guide](docs/reproduce.md) · [LaTeX source](output/bell-position-source.zip)

## Replay a decision

```sh
./replay
```

Python 3.10+ is enough. The command writes two new traces and certificates under `build/verify-*`, checks both independently, and confirms that replacing the entanglement allowance with zero is rejected. Run `./replay --node` with Node 18+ to require a second independent checker as well.

For a registered input, use `./stream PLAN INPUT NEW_OUTPUT --pin SHA256 --ledger REGISTRY`. The [laboratory guide](docs/laboratory.md#stream-one-registered-attempt) explains the independent pin, persistent register, clock requirements and per-format checkers. Use a separate authenticated acquisition log for physical evidence.

[![Simulation of a bounded Bell test. The net score increases from 63.306 bits to 64.426 at block 122, crossing the 64-bit gate.](output/first-crossing.svg)](output/inspector.html)

**Try it without installing anything.** Save [the single HTML file](output/inspector.html) and open it locally. Select **Simulated run**, step back one block and toggle **Show before debit**. Inspect the counts, change a copy of the evidence or verify your own files. The [inspector guide](docs/inspector.md) includes the plan pins and file limits.

| Input | Expected decision | What was observed |
|---|---|---|
| Colorado beacon | Crossing at 5,750,000 slots | Two-party data with the single remote reply copied into both fields |
| Simulated run | Crossing at 30,500,000 slots | Synthetic adaptive run with the full 480-unit allowance |
| Loss control in the inspector | Timeout at 60,000,000 slots | Every slot retained with all three responses set to zero |

For an isolated Python check, download the [minimal example](output/checked-example.zip) or set `run` to the directory printed by `./replay` and run

```sh
python3 -I check.py data/curby.plan "$run/transfer/trace.jsonl" \
  "$run/transfer/certificate.json" --require-crossing \
  --pin 28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01
```

## What the evidence supports

**The published endpoint labels reproduce. A physical speedup at matched success remains unverified.** The original ordered position-test recordings and live laboratory clocks were unavailable. The [source inventory](docs/provenance.md) distinguishes publisher data, the signed Colorado transfer, simulation and physical evidence.

**Explore the measured results.** Open the [offline delivery comparison](output/delivery.html) locally or read the [seven-study summary](docs/measured-results.md). The 15 panels show certain and possible acceptance against elapsed time, including timeouts, interruptions and overlapping work. Compare the original and joint confidence limits. A fresh ten-minute calibration missed the target. The signed-input speedup over full staging survived the joint correction.

**Forecasting a crossing on 20 ETH recordings.** The [registered comparison](docs/eth-results.md) reproduced the published CHSH and μ-MDL statistics on 1,342,177,280 trials. The forecast saved 4,000–9,000 observations on every reserved suffix. On a shared computer the warm empirical 97.725% time to checked receipt fell by **at least 31.19%**, with 12 of 20 paired leads. Reading calibration on demand or removing the release clock reversed the gain. These are two-party replays. The rank is the largest of twenty observed times.

[![Twenty paired warm requests and four comparisons of empirical target deadlines on the ETH recordings.](output/eth-contrast.svg)](docs/eth-results.md)

**Measured delivery on a NIST recording.** With paced reads from 8 March 2017, the averaged service delivered its checked result **at least 26.879 s earlier** than the reference with valid stopping in [all ten cold pairs](docs/march-delivery.md). Every comparison retained the same geometry, risk, 480-unit allowance and recording. This is one two-party tape with an imposed 250 kHz clock. It cannot establish 97.725% population success or a physical speedup. The averaged service lost twice with unrestricted disk reads. It beat its locked version in only four cold pairs.

[![All ten paced cold comparisons delivered the averaged result by 148.641 seconds. The stopped reference could first read its final packet at 168 seconds. The disk-only comparison had two reversals.](output/march-delivery.svg)](docs/march-delivery.md)

**A deterministic lead, including disagreements.** The [completed Bell score](docs/pointwise.md) keeps the original adaptive choices and never stops later on a commonly available ordered stream. For the fixed analytical reference it saves **at least 614 slots** on every reference-accepted tape. The [one-slot boundary control](docs/advance.md) shows why 615 cannot be promised for that score. A [post-evaluation replay](docs/advance-results.md) found 7,500,598 fewer slots on the March tape. Only 598 were due to splitting the last block. The next comparison times the completed score on a known input.

**A larger timed comparison missed its confidence target.** Of [280 enrolled pairs](docs/paired-delivery-results.md), 278 certainly delivered the completed score before the stopped reference. The empirical 97.725% receipt time was 25.95–33.53 s earlier. One ambiguous clock, one interruption and one late receipt defeated the registered criterion. This measures host performance at an imposed 250 kHz, with full 480-unit allowance and both services paying for calibration.

**A paired timing guarantee under stated assumptions.** Completing the fixed analytical reference gives at least **43.733 s** of cold delivery lead with probability at least **97.7539261%** on the same modeled input, counting only pairs that both accept. The [derivation and failed ablation](docs/advance-power.md) include the law and service allowances. This is a projection. A [separate hardware comparison](docs/paired-service.md) uses a known two-party recording and a different fitted plan.

**Unequal return channels.** The [ordered-port paper](output/pdf/ordered-ports.pdf) and [worked examples](docs/ordered-ports.md) characterize all maximal ordered scores for the binary relaxation. With fixed 99% and 41% transmission and an ideal Bell pair, an ordered test reaches at least 97.831% by 100,000 slots. A low-mismatch control defeats even the ordered method. These are changed acquisition models. The [checker](docs/ports.md) reproduces the 29.5 million whole-packet result on the earlier March recording, where copying a reply eliminates any advantage from its order.

**When to switch to the last settings.** In the ideal routed-return example, [one predictable switch](docs/finish.md) meets the honest target in 5,433 slots. A mandatory fixed switch first succeeds at 5,434. The best constant win score with ordinary stopping needs 5,459. These comparisons use the same 480-unit budget. They do not price control latency. Run `./finish-check --full` to recompute the bounds in both directions.

**When changing the stake helps.** With the same peak charge, a [four-stake rule](docs/adaptive-stakes.md) reaches the target by **5,431** slots. Bounding the cost of the full 480 units at each finite horizon gives sharp constant-stake deadlines of 5,439 with ordinary stopping and 5,412 with a predictable switch. An eleven-stake rule reaches **5,409** in the latter model. This last improvement buys only 12 microseconds at 250 kHz before controller costs. Both adaptive witnesses time out on the March transfer. Run `./stake-check --full` for the constructive and converse calculations.

**How much room is left?** For the ideal routing law with the peak charge, [an upper bound on honest success](docs/conditional-marks.md) rules out **every predictable calibrated score** through 5,372 trials. The earliest attainable deadline lies in [5,373, 5,431]. Run `./mark-check` to reproduce the integer bound or `./mark-check --full` for a second propagation.

**Original NIST Bell trials.** The [2017 holdout](docs/march2017-results.md) crossed in 29.75 million trials with reply averaging versus 37 million with the stopped reference, using one fewer file. The [second Colorado sequence](docs/reserved-results.md) used 3.75 versus 5 million trials, both in the same file. On both tapes the adaptive rule kept its first score and tied the locked control. These are two-party recordings with one copied return. Neither supplies the [missing 2024 position trials](docs/nist-2024.md).

**Overlap with signature checking.** In [1,152 sequential groups](docs/serial-results.md) on the signed Colorado transfer, the same tuned certificate arrived at least 100 ms faster in 1,096 assignments when calibration overlapped authentication. With both services overlapping, the tuned certificate beat the stopped reference by at least that much in 709. Both comparisons support a majority. Neither established a 97.725% paired lead. All six interrupted assignments count against both.

**Faster delivery of an identical certificate.** Starting with compressed signed files on disk, the streaming service reached the 97.725% delivery target by **8 seconds**. Staging the full recording first took **over 12 seconds**. [All 512 groups](docs/ingest-results.md) returned identical verified bytes for these two services on a shared arm64 host. Against the reference with early stopping the result was inconclusive. Run `./signed-check --node` to check the release offline.

[![At eight seconds the on-demand service had delivered the tuned certificate in all 512 groups and full staging in six. Both the tuned service and the reference with early stopping have target intervals of more than five and at most eight seconds.](output/signed-delivery.svg)](docs/ingest-results.md)

| Evidence | Finding | Limit |
|---|---|---|
| [Published workbook](docs/results.md#what-reproduced) | 224/232 basic and 102/103 bounded passes, all 335 labels matched | Endpoint scores do not reveal first crossing times |
| [Analytical power](docs/deadlines.md) | A fixed averaged score reaches the 97.725% target by 144.40 s with 20 ms checks. Every calibrated common-disagreement score falls short through 165 s. | One specified independent honest law, acquisition only |
| [Extra looks before ten reserved pairs](docs/late-grid.md) | Starting the checks six seconds before the reserved pairs reaches the target by **143 s**. At 50 ms spacing the success lower bound is 97.73977%. | The independent law and the specified score. An illustrative service meets the target by 148.219 s cold or 143.274 s warm. |
| [A single early decision](docs/rank-budget.md) | Ten reserved pairs attain 143.383588 s with a one-eighth reserve. Allowing a smaller reserve gives 143.275924 s with ten or eleven pairs, 1.654784 s earlier than the ordinary single look. | Exact over fixed suffix lengths, with the specified ordinary score and independent model. A smaller reserve weakens recovery after losing. |
| [Arbitrary interruptions](docs/outages.md) | At a 75 s cap the uniform deadline is at most 219.84 s for 20 ms checks and between 220 and 221 s for whole-second checks | Outages chosen before the next trial, active law unchanged. The worst cases may differ. |
| [Independent simulation](docs/results.md#a-fresh-check-of-the-success-target) | The retuned average reached the bounded ready-time target 39.4 s earlier than the retuned constant rule, interval 32.6–46.1 s | Simulated jobs and projected host costs. The basic-arm comparison was inconclusive. |
| [Adaptation ablation](results/validation.json) | Repeated adaptation versus locking the initial average gave a 0.0 s bounded difference, interval −8.1–8.1 s | No reliable extra gain from changing factors repeatedly |
| [Paced requests](docs/paired-results.md) | The tuned and locked choices returned identical stopping lengths on every complete simulated input. Both were empirically faster than the stopped reference. | 144 assigned jobs, two interruptions and one reference timeout. The registered confidence test failed. |
| [Exhaustive replay](docs/certificate-audit.md) | 180,224 regenerated policy outcomes checked, including 29,417 timeouts | A software consistency test, independent of the soundness proof |

Both arms target at most 2⁻⁶⁴ false acceptance per registered job. The bounded arm permits **480 units of total conditional standard robustness**. The analytical comparison holds this allowance fixed. Under the independent model, adding 50 or 100 ms checks before the reserved settings yields a gap of at least **23 seconds in whole-second deadlines** against the [calibrated common-disagreement class](docs/deadlines.md), even with arbitrary predictable adaptation. Some of those checks occur between whole seconds. The fastest possible deadline remains open.

Under a [common score-triggered outage rule](docs/feedback.md) with a cap of 75 seconds, the **same fixed score** reaches the target by 219.40 s with 20 ms checks and needs 220 s with one-second checks. Every calibrated common-disagreement rule falls short through 240 s. This comparison holds for each controller in the specified family.

If outages can split any block, [the worst-case comparison](docs/outages.md) still gives at least 160 ms of acquisition savings. In the hypothetical service example, only 72.447 ms of that guarantee remains after cold startup and checking. Run `./outage-check` to see how fast a checker must be to preserve the lead.

**The measured host missed that timing budget.** In each of eight fine-grid launches that crossed, covering the recorded reads required a constant producer allowance of at least 28.038 ms per block. The example needs less than 20.087 ms even with free checking. The [read-time audit](docs/outages.md#testing-the-example-against-recorded-reads) explains why this rules out the simple timing guarantee for those runs.

The [complete numerical report](docs/results.md) includes cold and shared startup, communication, acquisition, independent checking, elapsed acceptance curves, dependence-aware uncertainty, ablations and the audit of the [published experiment](https://www.nature.com/articles/s41586-026-11247-3). In the [paired time-tag replays](docs/host-measurements.md), 20 ms checks saved 1.36 s of nominal acquisition on the active tape and 0.14 s on the feedback tape. On the latter, a checked launch finished 12.371 s later and another 88.948 s earlier. The 24 launches replay just three synthetic inputs. More frequent checks did not consistently improve delivery.

### Does one input really save 42 seconds?

At 250,000 slots per second, holding all 32 log increments fixed, a tighter lower bound in the entanglement charge moves the modeled 97.725% acceptance quantile from **215 to 173 seconds**. On the same input the chance that both procedures accept by 240 seconds with at least that 42-second lead is only **32.134%**. The largest integer lead achieved with probability 97.725% is **25 seconds**. Allowing a timeout by the slower test increases it to 26.

[![Cumulative acceptance reaches the target at 173 and 215 seconds. On the same input a 25-second lead clears the target, but a 26-second lead falls short.](output/paired-lead.svg)](docs/paired-lead.md)

The [acquisition proof](docs/matched-power.md) and [paired calculation](docs/paired-lead.md) specify the honest law and allowed changes. They include discrete score ticks, conditioning, first crossings and timeouts. Run `./power-check` to regenerate the [full probability bands](results/lead-curve.json). A service still has to deliver the checked certificate.

### Can earlier loading save time?

In a [separate preregistered software comparison](docs/startup.md), loading NumPy ahead of the first block reduced its handoff delay in all five complete pairs. Certificate publication improved in two of the four pairs that crossed. One active pair would give the opposite answer if measured at process exit. Eleven of twelve launches completed. A host interruption left one timeout comparison unavailable.

[![Seconds saved at first flush and certificate publication in five complete pairs. Earlier first flushes did not consistently deliver the certificate sooner.](output/readiness.svg)](docs/startup.md)

### What does an extra check buy?

For the same fixed score and ideal independent law, whole-second checks require **145 seconds** to reach 97.725% honest acceptance. Two preannounced opportunities at 144 and 144.8 s suffice. A single endpoint through 144.9 s falls short. The [proof and executable schedules](docs/deadlines.md#changing-only-the-decision-times) preserve the initial 480-unit allowance.

[![Four decision schedules on an ordered two-party transfer. The 20 ms schedule crosses at 24.400 virtual seconds. The 2,415 ms schedule crosses last at 26.565.](output/look-transfer.svg)](docs/look-replay.md)

Run `./look-replay --node` to recheck these [four decisions on real two-party data](docs/look-replay.md). The virtual times in this figure describe one stream. The probability bounds use a different, specified model. Run `./delivery-check` to explore how [startup, clock uncertainty and checking time](docs/delivery.md) affect the comparison. The supplied service times are hypothetical. The [decoder comparison](docs/decoder-results.md) separately measures software cost on stored time tags.

### Check a deadline

The [power calculator](docs/deadlines.md#check-a-different-honest-performance-assumption) computes a conservative success bound under a stated honest model. This example allows 75 seconds of outages, a one-sided conditional score distribution tolerance of 500 parts per billion and 48 extra wrong return bits before trusted logging. It gives at least **97.8109%** success by 240 seconds in that model.

```sh
./power-check --deadline-s 240 --look-ms 20 --outage-s 75 \
  --cdf-ppb 500 --reply-errors 48
```

## What if many outcomes share one setting?

The [second paper](output/pdf/shared-settings.pdf) and its [standalone LaTeX source](output/shared-settings-source.zip) study aligned CHSH output strings. They give [exact local fraction and robustness formulas](docs/shared-robustness.md) at every positive integer width. The models for state entanglement and observed behavior are separate.

With 480 units of conditional standard robustness, product charging, false acceptance at most 2⁻⁶⁴ and the same ideal 97.725% target, the sharp count is **1,616 tasks at widths 231 through 236**, and **1,615 at 259** in the stated test class. A [separate rule](docs/terminal-draw.md) reaches 1,615 at width 237 with one additional trusted 11-bit draw after commitment. A task requires simultaneous returns under a common gate. The [link margins](docs/vector-width.md) are projections. Across 27 configurations the [held-out IBM replay](docs/task-results.md) gave no eligible crossing.

| Local command | Evidence |
|---|---|
| `./vector-replay --method recovery` | Simulated 231-bit stream with a predictable response to a low count |
| `./vector-replay --method compact` | Simulated 259-bit stream with bets on the original three challenges |
| `./terminal-replay` | Simulated 237-bit endpoint with a deliberately predictable example draw |
| `python3 -I width_check.py` | Independent check of the signed local mixture, matching witness and setting schedules |
| `./task-check --fetch --full` | Retrieve the two pinned public circuit inputs, verify the held-out analysis, recompute bounds and exercise the readers |
| `./scripts/port_paper.sh --verify` | Compile the [ordered-port sources](output/ordered-ports-source.zip) and check the published PDF |
| `./scripts/task_paper.sh --verify` | Recompile the distributed source and require a byte-for-byte match |

## What a certificate means

Each plan fixes the schedule, score menu, calibration digest, retry allocation, physical assumptions, station survey, event gates, clock bounds, region and time window. The verifier chooses each factor before requesting the next block. Both [Python](check.py) and [JavaScript](inspector/engine.js) independently reconstruct the first eligible stop, integer log bounds, largest slope, transcript commitment and conservative enclosure.

The bounded test deducts 480 times the **largest slope used so far** in natural log units. The [proof](docs/soundness.md) covers correlated and adaptive trials. The [resource calculation](paper/budget.tex) explains why scaling the allowance down with the observed prefix is unsafe. A valid timeout is never a crossing.

The example target is a cylinder from 76 to 159 m along the station axis, radius 100 m, in a 240 s window. These are illustrative limits. Physical isolation, fresh settings, survey and clock truth, actual entanglement, authenticated custody and the completeness of the attempt register require external evidence. A fabricated transcript can pass arithmetic checks. Use the [laboratory contract](docs/laboratory.md) before connecting an instrument.

The [optional Lean proofs](formal/README.md) cover finite conditional laws, the integer stopping gate, the 32 fixed-design log increments and the spatial inequalities. They take the physical reduction and signed law as assumptions. The `./region-check --demo` command rechecks the [example intersection](docs/region.md) using exact rational witnesses. The tight transverse bound under those survey intervals is 94.721 m, a 2.040 m reduction in the mathematical enclosure. The original registered cylinder remains unchanged.

### Audit retries as one job

The optional [POSIX controller](station.py) reserves each ordinal before collection and records timeouts, abandoned starts and checked crossings. The [job checker](check_job.py) needs only the standalone Python checker, the registered plans, the history, the original records and two authenticated external digests. It rejects a changed earlier timeout or an extra attempt after a crossing. Try the full [synthetic example](docs/jobs.md) with `python3 -I scripts/job_demo.py`. It exercises the interfaces with manufactured test patterns.

For a laboratory with a protected register, the optional [witness checker](docs/witness.md) authenticates the registration, reservations, closures and a challenge-bound checkpoint before it replays each completed attempt. The control uses a disposable key and manufactured time tags. A real deployment needs independent custody, registration and challenge management.

## Assess repeated honest jobs

The [campaign monitor](docs/honest.md) checks whether paired recordings support earlier delivery at the same 97.725% target under drift and repeated inspection. It includes failed jobs and treats uncertain clock intervals conservatively. Run `./honest-check --demo` for a manufactured control. Even 103 perfect observations would fall short of the 131 needed for a single prespecified one-sided 5% perfect-prefix test. This performance calculation is separate from position security.

## Reproduce the research

| Command | Scope |
|---|---|
| `./arrival-check` | Recompute the [measured cold leads](docs/march-delivery.md) and independently check all 149 retained receipt timelines. |
| `./advance-check` | Check the [614-slot sharp control](docs/advance.md) and all 15 count-based ranges. Add `--source raw --node` for [raw replay](docs/advance-results.md). |
| `./replay --settings --pairs 10` | Check the [optimal reserved length](docs/rank-budget.md) on a manufactured input. Add `--reserve-bits 22` for the earliest look, `--control recover` or `--control timeout` for a loss. Omit `--pairs` for the [three-pair example](docs/setting-finish.md#replay-and-check). |
| `./delivery-check --settings` | Recompute [deadline and service margins](docs/rank-delivery.md) under dependent changes in the honest law, pipeline delay and possible service failures. These are projections. |
| `./delivery-check --late` | Verify the [143 s bound](docs/late-grid.md) and service assumptions. Run `./replay --settings --late-ms 50 --control grid` for a checked example. |
| `./signed-check --node` | Check the [512 cold delivery groups](docs/ingest-results.md) against their commitments, compare the registered and six-study timing limits and replay the recorded decisions |
| `./recorded-replay --node` | Verify [six Colorado decisions](docs/packed-results.md#recheck), their byte commitments and the 608-pair stored-input timing result. Add `--source raw` to recheck the signed files. |
| `./look-replay` | Replay and independently check the four registered schedules on one ordered transfer |
| `./region-check --demo` | Verify the example crossing and the jointly attainable radial bound |
| `./feedback-check --cap 75` | Test a score-triggered interruption law with the full allowance and overlapping service delays |
| `./outage-check --cap 75` | Allow any predictable placement of outages and compute the per-block checker time needed for earlier delivery |
| `./delivery-check` | Check the service times and timing exceptions required for an earlier 97.725% quantile |
| `./power-check` | Recreate the analytical design, local decompositions, finite probability bounds and feedback guarantees with the standard library |
| `./audit` | Recheck the frozen study, evidence summaries, statistical analyses, example decisions and release artifacts |
| `./audit --resume study1 --workers 4` | Regenerate all four stages of the costly offline study. Repeat after interruption. |
| `./audit --status study1` | Verify retained work without starting new batches |
| `./audit --full --workers 4` | Fresh regeneration without checkpoints |
| `python3 -I formal/check.py` | Re-elaborate and replay the Lean proofs against the pinned dependencies |
| `./audit --all-checks --resume study1 --workers 4` | Include the time-tag studies, Lean, signatures, Node and the exact TeX bundle with the [extended environment](docs/reproduce.md#combined-verification) |
| `./scripts/paper.sh` | Rebuild tables, bundle the sources and compile the extracted archive |

The scientific study uses NumPy 2.3.5. A full regeneration takes hours. Offline recovery never authorizes a physical retry. See [environment and optional source checks](docs/reproduce.md), [chronological reservation](docs/reservation.md), [policy freeze](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/f296a967d420f23ac168f642a4abb4efbfd713eb), [review findings](docs/referee.md) and [failure cases](docs/laboratory.md).
