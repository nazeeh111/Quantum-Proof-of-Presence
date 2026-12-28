# Evidence and comparisons

[Project overview](../README.md) · [Reproduction guide](reproduce.md) · [Measured delivery](measured-results.md) · [Simulation explorer](../output/report.html) · [Source inventory](provenance.md)

All commands on this page run from the project root. The studies vary the input source and the parts of the service that are timed. Use the indicated evidence within each comparison. A gain on one machine or a projection under a chosen law has no automatic interpretation as a faster position experiment.

## What the evidence supports

**The published endpoint labels reproduce. A physical speedup at matched success remains unverified.** The original ordered position-test recordings and live laboratory clocks were unavailable. The [source inventory](provenance.md) distinguishes publisher data, the signed Colorado transfer, simulation and physical evidence.

**Explore the measured results.** Open the [offline delivery comparison](../output/delivery.html) locally or read the [seven-study summary](measured-results.md). The 18 measured panels show certain and possible acceptance against elapsed time, including timeouts, interruptions and overlapping work. The original 15 share a joint analysis. The March panels have separate tests. A fresh ten-minute calibration missed the target. The signed-input speedup over full staging survived the joint correction.

**How much delay erases the lead?** The [delay chart](../output/service-delay.html) separates the [fresh-day projection](service-transfer.md) from the measured replay results. The reference simulation supports at least 25.446 seconds of paired lead against the earliest stopped release. This requires transferring the residual service costs of a known recording. Drift and stress both failed the paired success target.

**Forecasting a crossing on 20 ETH recordings.** The [registered comparison](eth-results.md) reproduced the published CHSH and μ-MDL statistics on 1,342,177,280 trials. The forecast saved 4,000–9,000 observations on every reserved suffix. On a shared computer the warm empirical 97.725% time to checked receipt fell by **at least 31.19%**, with 12 of 20 paired leads. Reading calibration on demand or removing the release clock reversed the gain. These are two-party replays. The rank is the largest of twenty observed times.

[![Twenty paired warm requests and four comparisons of empirical target deadlines on the ETH recordings.](../output/eth-contrast.svg)](eth-results.md)

**Measured delivery on a NIST recording.** With paced reads from 8 March 2017, the averaged service delivered its checked result **at least 26.879 s earlier** than the reference with valid stopping in [all ten cold pairs](march-delivery.md). Every comparison retained the same geometry, risk, 480-unit allowance and recording. This is one two-party tape with an imposed 250 kHz clock. It cannot establish 97.725% population success or a physical speedup. The averaged service lost twice with unrestricted disk reads. It beat its locked version in only four cold pairs.

[![All ten paced cold comparisons delivered the averaged result by 148.641 seconds. The stopped reference could first read its final packet at 168 seconds. The disk-only comparison had two reversals.](../output/march-delivery.svg)](march-delivery.md)

**A deterministic lead, including disagreements.** The [completed Bell score](pointwise.md) keeps the original adaptive choices and never stops later on a commonly available ordered stream. For the fixed analytical reference it saves **at least 614 slots** on every reference-accepted tape. The [one-slot boundary control](advance.md) shows why 615 cannot be promised for that score. A [post-evaluation replay](advance-results.md) found 7,500,598 fewer slots on the March tape. Only 598 were due to splitting the last block. The next comparison times the completed score on a known input.

**The tuned average at the reported 100 kHz rate.** On the same input, a [fixed study of 140 pairs](native-rate-results.md) imposed 2.5 s per full packet and 27 ms of link delay. All 137 completed pairs favored the average by at least 49.005 s through checked receipt. Counting three interruptions, the empirical target time fell by 49.554–87.390 s. The all-success test failed. Neither clock records the original acquisition. No change of score occurred after calibration.

**Two averages on the same requests.** In the [three-service comparison](triple-results.md), the tuned and locked averages reached the controller before the stopped reference in all 393 completed groups. The joint test required 393 out of 396 to meet both deadlines. Only 392 did. In one group both averages were published before 156 seconds but arrived after 161. Publication would have hidden the failure. The average never switched scores on this tape.

**A larger timed comparison missed its confidence target.** Of [280 enrolled pairs](paired-delivery-results.md), 278 certainly delivered the completed score before the stopped reference. The empirical 97.725% receipt time was 25.95–33.53 s earlier. One ambiguous clock, one interruption and one late receipt defeated the registered criterion. This measures host performance at an imposed 250 kHz, with full 480-unit allowance and both services paying for calibration.

**A paired timing guarantee under stated assumptions.** Completing the fixed analytical reference gives at least **43.733 s** of cold delivery lead with probability at least **97.7539261%** on the same modeled input, counting only pairs that both accept. The [derivation and failed ablation](advance-power.md) include the law and service allowances. This is a projection. A [separate hardware comparison](paired-service.md) uses a known two-party recording and a different fitted plan.

**Unequal return channels.** The [ordered-port paper](../output/pdf/ordered-ports.pdf) and [worked examples](ordered-ports.md) characterize all maximal ordered scores for the binary relaxation. With fixed 99% and 41% transmission and an ideal Bell pair, an ordered test reaches at least 97.831% by 100,000 slots. A low-mismatch control defeats even the ordered method. These are changed acquisition models. The [checker](ports.md) reproduces the 29.5 million whole-packet result on the earlier March recording, where copying a reply eliminates any advantage from its order.

**When to switch to the last settings.** In the ideal routed-return example, [one predictable switch](finish.md) meets the honest target in 5,433 slots. A mandatory fixed switch first succeeds at 5,434. The best constant win score with ordinary stopping needs 5,459. These comparisons use the same 480-unit budget. They do not price control latency. Run `./finish-check --full` to recompute the bounds in both directions.

**When changing the stake helps.** With the same peak charge, a [four-stake rule](adaptive-stakes.md) reaches the target by **5,431** slots. Bounding the cost of the full 480 units at each finite horizon gives sharp constant-stake deadlines of 5,439 with ordinary stopping and 5,412 with a predictable switch. An eleven-stake rule reaches **5,409** in the latter model. This last improvement buys only 12 microseconds at 250 kHz before controller costs. Both adaptive witnesses time out on the March transfer. Run `./stake-check --full` for the constructive and converse calculations.

**How much room is left?** For the ideal routing law with the peak charge, [a bound on honest success](peak-tail.md) rules out **every predictable calibrated score in this class** through 5,406 trials. The earliest attainable deadline lies in [5,407, 5,431]. Run `./peak-check` for the integer calculation or `./peak-check --full` to add a second propagation. The [earlier hidden-mark argument](conditional-marks.md) excludes 5,372.

**Original NIST Bell trials.** The [2017 holdout](march2017-results.md) crossed in 29.75 million trials with reply averaging versus 37 million with the stopped reference, using one fewer file. The [second Colorado sequence](reserved-results.md) used 3.75 versus 5 million trials, both in the same file. On both tapes the adaptive rule kept its first score and tied the locked control. These are two-party recordings with one copied return. Neither supplies the [missing 2024 position trials](nist-2024.md).

**Overlap with signature checking.** In [1,152 sequential groups](serial-results.md) on the signed Colorado transfer, the same tuned certificate arrived at least 100 ms faster in 1,096 assignments when calibration overlapped authentication. With both services overlapping, the tuned certificate beat the stopped reference by at least that much in 709. Both comparisons support a majority. Neither established a 97.725% paired lead. All six interrupted assignments count against both.

**Faster delivery of an identical certificate.** Starting with compressed signed files on disk, the 97.725% target-time intervals were **(5, 8] seconds** for streaming and **(12, 18] seconds** for full staging. [All 512 groups](ingest-results.md) returned identical verified bytes for these two services on a shared arm64 host. Against the reference with early stopping the result was inconclusive. Run `./signed-check --node` to check the release offline.

[![At eight seconds the on-demand service had delivered the tuned certificate in all 512 groups and full staging in six. Both the tuned service and the reference with early stopping have target intervals of more than five and at most eight seconds.](../output/signed-delivery.svg)](ingest-results.md)

| Evidence | Finding | Limit |
|---|---|---|
| [Published workbook](results.md#what-reproduced) | 224/232 basic and 102/103 bounded passes, all 335 labels matched | Endpoint scores do not reveal first crossing times |
| [Analytical power](deadlines.md) | A fixed averaged score reaches the 97.725% target by 144.40 s with 20 ms checks. Every calibrated common-disagreement score falls short through 165 s. | One specified independent honest law, acquisition only |
| [Extra looks before ten reserved pairs](late-grid.md) | Starting the checks six seconds before the reserved pairs reaches the target by **143 s**. At 50 ms spacing the success lower bound is 97.73977%. | The independent law and the specified score. An illustrative service meets the target by 148.219 s cold or 143.274 s warm. |
| [A single early decision](rank-budget.md) | Ten reserved pairs attain 143.383588 s with a one-eighth reserve. Allowing a smaller reserve gives 143.275924 s with ten or eleven pairs, 1.654784 s earlier than the ordinary single look. | Exact over fixed suffix lengths, with the specified ordinary score and independent model. A smaller reserve weakens recovery after losing. |
| [Arbitrary interruptions](outages.md) | At a 75 s cap the uniform deadline is at most 219.84 s for 20 ms checks and between 220 and 221 s for whole-second checks | Outages chosen before the next trial, active law unchanged. The worst cases may differ. |
| [Independent simulation](results.md#a-fresh-check-of-the-success-target) | The retuned average reached the bounded ready-time target 39.4 s earlier than the retuned constant rule, interval 32.6–46.1 s | Simulated jobs and projected host costs. The basic-arm comparison was inconclusive. |
| [Adaptation ablation](../results/validation.json) | Repeated adaptation versus locking the initial average gave a 0.0 s bounded difference, interval −8.1–8.1 s | No reliable extra gain from changing factors repeatedly |
| [Paced requests](paired-results.md) | The tuned and locked choices returned identical stopping lengths on every complete simulated input. Both were empirically faster than the stopped reference. | 144 assigned jobs, two interruptions and one reference timeout. The registered confidence test failed. |
| [Exhaustive replay](certificate-audit.md) | 180,224 regenerated policy outcomes checked, including 29,417 timeouts | A software consistency test, independent of the soundness proof |

Both arms target at most 2⁻⁶⁴ false acceptance per registered job. The bounded arm permits **480 units of total conditional standard robustness**. The analytical comparison holds this allowance fixed. Under the independent model, adding 50 or 100 ms checks before the reserved settings yields a gap of at least **23 seconds in whole-second deadlines** against the [calibrated common-disagreement class](deadlines.md), even with arbitrary predictable adaptation. Some of those checks occur between whole seconds. The fastest possible deadline remains open.

Under a [common score-triggered outage rule](feedback.md) with a cap of 75 seconds, the **same fixed score** reaches the target by 219.40 s with 20 ms checks and needs 220 s with one-second checks. Every calibrated common-disagreement rule falls short through 240 s. This comparison holds for each controller in the specified family.

If outages can split any block, [the worst-case comparison](outages.md) still gives at least 160 ms of acquisition savings. In the hypothetical service example, only 72.447 ms of that guarantee remains after cold startup and checking. Run `./outage-check` to see how fast a checker must be to preserve the lead.

**The measured host missed that timing budget.** In each of eight fine-grid launches that crossed, covering the recorded reads required a constant producer allowance of at least 28.038 ms per block. The example needs less than 20.087 ms even with free checking. The [read-time audit](outages.md#testing-the-example-against-recorded-reads) explains why this rules out the simple timing guarantee for those runs.

The [complete numerical report](results.md) includes cold and shared startup, communication, acquisition, independent checking, elapsed acceptance curves, dependence-aware uncertainty, ablations and the audit of the [published experiment](https://www.nature.com/articles/s41586-026-11247-3). In the [paired time-tag replays](host-measurements.md), 20 ms checks saved 1.36 s of nominal acquisition on the active tape and 0.14 s on the feedback tape. On the latter, a checked launch finished 12.371 s later and another 88.948 s earlier. The 24 launches replay just three synthetic inputs. More frequent checks did not consistently improve delivery.

### Does one input really save 42 seconds?

At 250,000 slots per second, holding all 32 log increments fixed, a tighter lower bound in the entanglement charge moves the modeled 97.725% acceptance quantile from **215 to 173 seconds**. On the same input the chance that both procedures accept by 240 seconds with at least that 42-second lead is only **32.134%**. The largest integer lead achieved with probability 97.725% is **25 seconds**. Allowing a timeout by the slower test increases it to 26.

[![Cumulative acceptance reaches the target at 173 and 215 seconds. On the same input a 25-second lead clears the target, but a 26-second lead falls short.](../output/paired-lead.svg)](paired-lead.md)

The [acquisition proof](matched-power.md) and [paired calculation](paired-lead.md) specify the honest law and allowed changes. They include discrete score ticks, conditioning, first crossings and timeouts. Run `./power-check` to regenerate the [full probability bands](../results/lead-curve.json). A service still has to deliver the checked certificate.

### Can earlier loading save time?

In a [separate preregistered software comparison](startup.md), loading NumPy ahead of the first block reduced its handoff delay in all five complete pairs. Certificate publication improved in two of the four pairs that crossed. One active pair would give the opposite answer if measured at process exit. Eleven of twelve launches completed. A host interruption left one timeout comparison unavailable.

[![Seconds saved at first flush and certificate publication in five complete pairs. Earlier first flushes did not consistently deliver the certificate sooner.](../output/readiness.svg)](startup.md)

### What does an extra check buy?

For the same fixed score and ideal independent law, whole-second checks require **145 seconds** to reach 97.725% honest acceptance. Two preannounced opportunities at 144 and 144.8 s suffice. A single endpoint through 144.9 s falls short. The [proof and executable schedules](deadlines.md#changing-only-the-decision-times) preserve the initial 480-unit allowance.

[![Four decision schedules on an ordered two-party transfer. The 20 ms schedule crosses at 24.400 virtual seconds. The 2,415 ms schedule crosses last at 26.565.](../output/look-transfer.svg)](look-replay.md)

Run `./look-replay --node` to recheck these [four decisions on real two-party data](look-replay.md). The virtual times in this figure describe one stream. The probability bounds use a different, specified model. Run `./delivery-check` to explore how [startup, clock uncertainty and checking time](delivery.md) affect the comparison. The supplied service times are hypothetical. The [decoder comparison](decoder-results.md) separately measures software cost on stored time tags.

### Check a deadline

The [power calculator](deadlines.md#check-a-different-honest-performance-assumption) computes a conservative success bound under a stated honest model. This example allows 75 seconds of outages, a one-sided conditional score distribution tolerance of 500 parts per billion and 48 extra wrong return bits before trusted logging. It gives at least **97.8109%** success by 240 seconds in that model.

```sh
./power-check --deadline-s 240 --look-ms 20 --outage-s 75 \
  --cdf-ppb 500 --reply-errors 48
```

## What if many outcomes share one setting?

The [second paper](../output/pdf/shared-settings.pdf) and its [standalone LaTeX source](../output/shared-settings-source.zip) study aligned CHSH output strings. They give [exact local fraction and robustness formulas](shared-robustness.md) at every positive integer width. The models for state entanglement and observed behavior are separate.

With 480 units of conditional standard robustness, product charging, false acceptance at most 2⁻⁶⁴ and the same ideal 97.725% target, the sharp count is **1,616 tasks at widths 231 through 236**, and **1,615 at 259** in the stated test class. A [separate rule](terminal-draw.md) reaches 1,615 at width 237 with one additional trusted 11-bit draw after commitment. A task requires simultaneous returns under a common gate. The [link margins](vector-width.md) are projections. Across 27 configurations the [held-out IBM replay](task-results.md) gave no eligible crossing.

| Local command | Evidence |
|---|---|
| `./vector-replay --method recovery` | Simulated 231-bit stream with a predictable response to a low count |
| `./vector-replay --method compact` | Simulated 259-bit stream with bets on the original three challenges |
| `./terminal-replay` | Simulated 237-bit endpoint with a deliberately predictable example draw |
| `python3 -I width_check.py` | Independent check of the signed local mixture, matching witness and setting schedules |
| `./task-check --fetch --full` | Retrieve the two pinned public circuit inputs, verify the held-out analysis, recompute bounds and exercise the readers |
| `./scripts/port_paper.sh --verify` | Compile the [ordered-port sources](../output/ordered-ports-source.zip) and check the published PDF |
| `./scripts/task_paper.sh --verify` | Recompile the distributed source and require a byte-for-byte match |

## Reproduce the research

| Command | Scope |
|---|---|
| `./arrival-check` | Recompute the [measured cold leads](march-delivery.md) and independently check all 149 retained receipt timelines. |
| `./advance-check` | Check the [614-slot sharp control](advance.md) and all 15 count-based ranges. Add `--source raw --node` for [raw replay](advance-results.md). |
| `./replay --settings --pairs 10` | Check the [optimal reserved length](rank-budget.md) on a manufactured input. Add `--reserve-bits 22` for the earliest look, `--control recover` or `--control timeout` for a loss. Omit `--pairs` for the [three-pair example](setting-finish.md#replay-and-check). |
| `./delivery-check --settings` | Recompute [deadline and service margins](rank-delivery.md) under dependent changes in the honest law, pipeline delay and possible service failures. These are projections. |
| `./delivery-check --late` | Verify the [143 s bound](late-grid.md) and service assumptions. Run `./replay --settings --late-ms 50 --control grid` for a checked example. |
| `./signed-check --node` | Check the [512 cold delivery groups](ingest-results.md) against their commitments, compare the registered and six-study timing limits and replay the recorded decisions |
| `./recorded-replay --node` | Verify [six Colorado decisions](packed-results.md#recheck), their byte commitments and the 608-pair stored-input timing result. Add `--source raw` to recheck the signed files. |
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
| `./audit --all-checks --resume study1 --workers 4` | Include the time-tag studies, Lean, signatures, Node and the exact TeX bundle with the [extended environment](reproduce.md#combined-verification) |
| `./scripts/paper.sh` | Rebuild tables, bundle the sources and compile the extracted archive |

The scientific study uses NumPy 2.3.5. A full regeneration takes hours. Offline recovery never authorizes a physical retry. See [environment and optional source checks](reproduce.md), [chronological reservation](reservation.md), [policy freeze](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/f296a967d420f23ac168f642a4abb4efbfd713eb), [review findings](referee.md) and [failure cases](laboratory.md).
