# Quantum Proof of Presence

Stream a Bell position test, stop at the first authorized crossing and independently verify the consumed prefix. Under the stated assumptions, acceptance is evidence that **at least one input-dependent quantum operation was necessary inside the certified region and time window**.

[Main paper](output/pdf/bell-position.pdf) · [Evidence guide](docs/evidence.md) · [Offline inspector](output/inspector.html) · [Delivery explorer](output/delivery.html) · [Laboratory interface](docs/laboratory.md) · [Reproduce](docs/reproduce.md)

**All 335 published decisions match. A live position speedup remains unverified.** On a signed two-party recording, streaming delivered the identical checked certificate over one third sooner at the 97.725% target than staging all files first. Against the reference with early stopping, the target-time ordering was inconclusive.

## Replay the broadcast study

[Interactive timing explorer](output/broadcast.html) · [25-page paper](output/pdf/broadcast-memory.pdf) · [LaTeX bundle](output/broadcast-memory-source.zip)

Open the downloaded HTML offline. Move the deadline, switch to a low-visibility channel or trace any request from 10000 through 10319. The explorer gives the exact replay command and certificate pin for each one.

~~~sh
./memory-check --replay 10000
~~~

All 320 scheduled jobs passed the predeclared service comparison on **simulated inputs**. At rank 313 of 320, the adaptive receipt took at most **20.651 s** on a measured cold software path. The symmetric test needed at least **191.429 s** for the data alone, with free computation and link time. These are separate empirical ranks. The [report and failure cases](docs/broadcast.md) distinguish the empirical result from the finite probability bound.

A fresh run from the registered seeds reproduced all 576 histories, totaling 34.56 billion simulated slots. A separate Python implementation replayed **all 320 primary prefixes**. Every stopping decision and certificate matched. Run `./memory-check --all-prefixes` for those checks without storing the streams.

In a separate [paired visibility study](docs/visibility.md), the original calibration timed out on all 64 low-visibility inputs. Reading the isolated outcome in the **same** pilot brought all 64 within the assigned deadline. The revised rule met both deadlines on all 64 pairs. The finite proof supplies the probability bound. Run `./broadcast-check` to verify the analytical witnesses, archive and representative replays offline.

## Choose a calibration rule

| Available information | Command | What it checks |
|---|---|---|
| Two possible visibility levels | [`./channel contrast`](docs/visibility-design.md) | The same pilot supports deadlines of 2.4 and 66.8 seconds under the two specified laws. |
| Limited access to individual pilot outcomes | [`./pilot-bits`](docs/pilot-bits.md) | An exact minimum of 1,803 individual queries for D versus F at 3.2 and 120 seconds. Try other deadlines with `--normal` and `--faint`. |
| Costly pilot reads or requests | [`./pilot-bits adaptive --price 50`](docs/adaptive-pilot.md) | Enter the overhead per group in units of one read. Add `--minimax` to [plan without a workload forecast](docs/adaptive-pilot.md#when-the-workload-mix-is-unknown). |
| Several credible loss models | [`./channel portfolio --demo`](docs/portfolio.md) | One risk budget and verified packet overhead across the supplied models. |
| One ordered pilot with no channel fit | [`./channel learn --demo`](docs/pilot.md) | Fit before validation and compute a conditional deadline with a drift limit. |

With individual access, the adaptive rule averages at most **1,341.825 reads** in each of the two models while keeping the 1,803 cap. That saves 24.74% against stopping as soon as the original answer becomes inevitable. At an overhead of 700 reads, equal weighting favors two requests. One request minimizes the worst expected cost when the mix is unknown.

Each result states its own assumptions and denominator. All durations in this table refer to acquisition. The individual-query minimum does not bound arbitrary summaries or total network traffic.

## Plan for a new return channel

```sh
./channel --simulate
```

The [planner](docs/channel.md) searches for a score and verifies its acquisition deadline with a separate rational checker. Try `./channel --case cutoff` and then `./channel --case cutoff --lag 2` to see how one extra slot of delay changes what can be certified. Use `--case drift` for ranges of parameters. All examples are hypothetical broadcasts. The result concerns a specified honest model and a class of calibrated scores.

For an unfamiliar recording run `./channel learn --demo`. The [pilot guide](docs/pilot.md) shows how to recover the lag, score and orientation without a fitted channel model. A reserved suffix bounds the forecast under a stated transfer condition. The example also checks how much deterioration would leave the deadline unsupported.

When several models are plausible, `./channel portfolio --demo` computes [one stopping rule for all five](docs/portfolio.md). It shares a single risk allowance and certifies the smallest worst delay for these fixed bounds, including predictable blackouts. The low-visibility case is covered by this follow-up analysis and remains a failure of the frozen pilot experiment.

## Replay a decision

```sh
./replay
```

Python 3.10+ is enough. The command writes two new traces and certificates under `build/verify-*`, checks both independently, and confirms that replacing the entanglement allowance with zero is rejected. Run `./replay --node` with Node 18+ to require a second independent checker as well.

**To check the broader evidence with little disk space**, run [`./audit --compact`](docs/reproduce.md#compact-offline-audit) on a POSIX host. It checks the two replays, example region, five March decisions, all 49,000 earlier receipt steps, 270 projected timing comparisons and the broadcast study. It needs no downloads. A passing audit includes the three failed March deadline tests.

**Have the original files?** [Recheck the recordings](docs/reproduce.md#check-original-recordings-without-expanded-slot-files) with `./audit --recordings --colorado raw --march raw/midas-2017 --node`. Either source works on its own. The two readers check the raw prefixes without writing 175 MB of expanded slot files.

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

| Evidence | Result | Interpretation |
|---|---|---|
| [Published workbook](docs/endpoints.md) | 224/232 basic and 102/103 bounded passes | Endpoint labels. The [2024 trial sequence](docs/nist-2024.md) remains unavailable here. |
| [Signed Colorado recording](docs/ingest-results.md) | 512/512 groups returned the same tuned result on demand and after staging. Their conditional target-time intervals were (5, 8] and (12, 18] seconds. | Fresh software processes on one host. Both early policies had intervals of (5, 8] seconds. |
| [Sequential service](docs/serial-results.md) | Overlapping authentication and calibration saved at least 100 ms in 1,096/1,152 assignments. Against the stopped reference it did so in 709/1,152. | Both majorities passed. Neither paired 97.725% criterion passed. Six groups were interrupted. |
| [NIST at 100 kHz](docs/native-rate-results.md) | The tuned average delivered at least 49.005 s earlier on all 137 completed pairs. The empirical 97.725% time fell by 49.554–87.390 s across all 140 assignments. | Three interruptions failed the all-success test. The score stayed fixed after calibration. |
| [NIST at 250 kHz](docs/paired-delivery-results.md) | 278/280 definite paired leads for the completed score. The empirical target fell by 25.95–33.53 s. | Known tape paced at 250 kHz. The larger study missed its registered confidence criterion. |
| [Three concurrent services](docs/triple-results.md) | Both averages beat the stopped reference by at least 11.177 s in every one of 393 complete groups. At the empirical target the tuned average saved 31.793–33.486 s. | Only 392 of 396 groups met all deadlines. The test required 393. No benefit from repeated tuning was established. |
| [ETH superconducting circuit](docs/eth-results.md) | On 20 held-out suffixes the forecast saved 4,000–9,000 observations each. Its warm empirical target time fell by at least 31.19%. | The gain reversed with on-demand history or unrestricted disk access. The target rank here is the maximum of 20. |
| [Fresh calibration](docs/measured-results.md) | 511 complete simulated groups and 33 unknown out of 544. | No finite upper time for the empirical 97.725% target. |
| [Fresh simulated inputs](docs/service-transfer.md) | Under the reference law, a completed score led the stopped release by at least 25.446 s at the target, allowing arbitrary pairing with assigned costs. | Conditional projection. The paired target failed under drift and stress. |
| [Mathematical model](docs/late-grid.md) | An averaged score with reserved final settings reaches the target by 143 acquisition seconds. | Conditional on a specified honest law, acquisition rate and available looks. |

[![At eight seconds the on-demand service had delivered the tuned certificate in all 512 groups and full staging in six. Both the tuned service and the reference with early stopping have target intervals of more than five and at most eight seconds.](output/signed-delivery.svg)](docs/ingest-results.md)

The [delay chart](output/service-delay.html) shows when extra processing or missing receipts erase the projected lead. The [seven-study report](docs/measured-results.md) separates a lead on the same input from a difference of target times. It includes one 5% error budget across 1,348 timing tests. The [full evidence guide](docs/evidence.md) covers the other experiments, disjoint costs, ablations, projections and negative results. The two-party transfers split a setting synthetically and copy one return. A replay cannot establish the security bound.

## What a certificate means

Each plan fixes the schedule, score menu, calibration digest, retry allocation, physical assumptions, station survey, event gates, clock bounds, region and time window. The verifier chooses each factor before requesting the next block. Both [Python](check.py) and [JavaScript](inspector/engine.js) independently reconstruct the first eligible stop, integer log bounds, largest slope, transcript commitment and conservative enclosure.

The bounded test deducts 480 times the **largest slope used so far** in natural log units. The [proof](docs/soundness.md) covers correlated and adaptive trials. The [resource calculation](paper/budget.tex) explains why scaling the allowance down with the observed prefix is unsafe. A valid timeout is never a crossing.

The example target is a cylinder from 76 to 159 m along the station axis, radius 100 m, in a 240 s window. These are illustrative limits. Physical isolation, fresh settings, survey and clock truth, actual entanglement, authenticated custody and the completeness of the attempt register require external evidence. A fabricated transcript can pass arithmetic checks. Use the [laboratory contract](docs/laboratory.md) before connecting an instrument.

The [optional Lean proofs](formal/README.md) cover finite conditional laws, the integer stopping gate, the 32 fixed-design log increments and the spatial inequalities. They take the physical reduction and signed law as assumptions. The `./region-check --demo` command rechecks the [example intersection](docs/region.md) using exact rational witnesses. The tight transverse bound under those survey intervals is 94.721 m, a 2.040 m reduction in the mathematical enclosure. The original registered cylinder remains unchanged.

### Audit retries as one job

The optional [POSIX controller](station.py) reserves each ordinal before collection and records timeouts, abandoned starts and checked crossings. The [job checker](check_job.py) needs only the standalone Python checker, the registered plans, the history, the original records and two authenticated external digests. It rejects a changed earlier timeout or an extra attempt after a crossing. Try the full [synthetic example](docs/jobs.md) with `python3 -I scripts/job_demo.py`. It exercises the interfaces with manufactured test patterns.

For a laboratory with a protected register, the optional [witness checker](docs/witness.md) authenticates the registration, reservations, closures and a challenge-bound checkpoint before it replays each completed attempt. The control uses a disposable key and manufactured time tags. A real deployment needs independent custody, registration and challenge management.

## Assess repeated honest jobs

The [campaign monitor](docs/honest.md) checks whether paired recordings support earlier delivery at the same 97.725% target under drift and repeated inspection. It includes failed jobs and treats uncertain clock intervals conservatively. Run `./honest-check --demo` for a manufactured control. Even 103 perfect observations would fall short of the 131 needed for a single prespecified one-sided 5% perfect-prefix test. Allowing two misses at one fixed inspection requires at least [286 requests](docs/calendar-risk.md) under feedback. This performance calculation is separate from position security.

**How much room remains in the ideal routing model?** With the full peak charge, the [earliest qualifying horizon](docs/peak-tail.md) lies between 5,407 and 5,431 slots for predictable calibrated factors. The 24-slot gap corresponds to 96 microseconds at 250 kHz before controller costs. Use `./peak-check --full` to check the upper bound on honest power two ways.

## Papers

| Manuscript | Scope | Bundle |
|---|---|---|
| [Adaptive access to a Bell-test pilot](output/pdf/pilot-access.pdf) | [Expected query counts](docs/adaptive-pilot.md), near-optimality under two error limits and when to use a single request | [LaTeX](output/pilot-access-source.zip) |
| [Predicting the stronger return](output/pdf/broadcast-memory.pdf) | [Finite acquisition guarantees](docs/broadcast.md), changing losses, measured software delivery and the individual pilot query limit | [LaTeX](output/broadcast-memory-source.zip) |
| [Stopping a Bell position test](output/pdf/bell-position.pdf) | Conditional soundness, adaptive calibration, geometry, endpoint reconstruction and measured delivery | [LaTeX](output/bell-position-source.zip) |
| [Shared settings](output/pdf/shared-settings.pdf) | Exact [local fractions and robustness](docs/shared-robustness.md) for parallel CHSH strings | [LaTeX](output/shared-settings-source.zip) |
| [When return labels matter](output/pdf/ordered-ports.pdf) | [Ordered scores](docs/ordered-ports.md), unequal channels and [predictable stakes](docs/adaptive-stakes.md) | [LaTeX](output/ordered-ports-source.zip) |
| [Controlling an adaptive failure count](output/pdf/finite-delivery.pdf) | Finite-horizon correction and [minimum numbers of delivery requests](docs/calendar-risk.md) | [LaTeX](output/finite-delivery-source.zip) |

## Reproduce the research

| Command | What it checks |
|---|---|
| `./audit --compact --node` | Offline evidence audit with both certificate readers. Add `--workbook raw/fig4.xlsx` to recheck every published label. |
| `./replay --node` | Both standalone readers on two crossings and a rejected change |
| `./pilot-bits adaptive --price 50 --simulate normal` | Verify a batch schedule and check the first crossing in memory. Use `python3 -IBS scripts/query_paper.py` for all tabulated costs. |
| `./clock-check` | All 18 measured panels and the [offline delivery report](docs/checking-times.md) |
| `python3 -I scripts/receipt_clocks.py --sensitivity` | Independent reaggregation of 44,971 empirical timing steps |
| `./advance-check` | The [614-slot guarantee](docs/advance.md), its one-slot boundary and 15 historical ranges |
| `./transfer-check` | The [6,144 simulated days](docs/service-transfer.md), assigned delay distributions and 270 worst-case timing comparisons |
| `./calendar-check --full` | The shortest delivery studies for zero through four misses, with two independent upper calculations |
| `./region-check --demo` | The survey and time enclosure, including the tight transverse bound |
| `./audit` | Saved scientific results, reports, controls and source commitments |
| `./audit --all-checks --resume study1 --workers 4` | Full regeneration, Lean kernel replay, raw simulations, time tags and compilation of the bundled manuscripts |

For prerequisites and optional original data see the [reproduction guide](docs/reproduce.md). Review the [chronological reservations](docs/reservation.md), [frozen policy](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/f296a967d420f23ac168f642a4abb4efbfd713eb), [specialist reviews](docs/referee.md) and [source provenance](docs/provenance.md). Restarting a computation never authorizes another physical attempt.
