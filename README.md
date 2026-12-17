# Quantum Proof of Presence

Stream a two-setting Bell position test, stop at the first authorized crossing, and check the consumed prefix in a separate process. Under the stated physical and resource assumptions, a crossing gives evidence for at least one **non-removable quantum operation** in the union of the scored spacetime regions. It identifies neither a particular gate nor a person.

[Paper](output/pdf/bell-position.pdf) · [Example certificate and checker](output/checked-example.zip) · [Self-contained LaTeX](output/bell-position-source.zip) · [Interactive timing report](output/report.html) · [Laboratory protocol](docs/laboratory.md) · [Soundness argument](docs/soundness.md) · [Evidence inventory](docs/provenance.md)

**Evidence boundary.** The two published pass totals reproduce. The original trial order and laboratory clocks were unavailable. Faster physical verification at matched honest success remains unverified. The model favors a tighter entanglement penalty and early looks. Repeatedly changing factors during a job produced no reliable extra benefit.

## Replay a stopping decision

From a checkout, with Python 3.10 or newer and no third-party dependencies, run

```sh
./replay
```

This checks two pinned plans, writes each trace and certificate under a new `build/verify-*` directory, then tests that changing the entanglement allowance is rejected.

| Input | First success | What it checks |
|---|---:|---|
| CURBy two-party transport diagnostic | 5,750,000 slots | A recorded single remote answer is copied to both return fields. This cannot establish position. |
| Synthetic calibration fixture | 30,500,000 slots | A reproducible example with the full 480-unit debit. |

The [small offline example](output/checked-example.zip) contains just the transfer plan, trace, certificate, checker and a command to run in the extracted directory. To repeat the independent calculation on a chosen replay directory, set `run` to the path printed after `Artifacts` and run

```sh
python3 -I check.py data/curby.plan "$run/transfer/trace.jsonl" \
  "$run/transfer/certificate.json" --require-crossing \
  --pin 28948c337edd32080308da1d7dd6efcf2fdf7c422fa55234c8e88aede08bbf01
```

The standalone [checker](check.py) imports no producer code. It rebuilds the policy choices, local bounds, directed log ticks by a rational series, worst-prefix debit, earliest eligible stop, hash chain and spacetime enclosure. A valid timeout remains a timeout. Require `--require-crossing` to make it an unsuccessful check. In a laboratory the pin must come from prior registration and the raw input must be supplied independently.

## What reproduced

[Kavuri et al.](https://www.nature.com/articles/s41586-026-11247-3) used 30 million scheduled trials for the basic arm and 60 million for the bounded arm. Both arms aim for false acceptance at most 2⁻⁶⁴ per registered job and honest success 97.725%.

| Recorded evidence | Basic, 20 September 2024 | Bounded, 7 October 2024 |
|---|---:|---:|
| [Figure 4 endpoint decisions](results/endpoints.json) | 224 / 232 | 102 / 103 |
| Acceptance | 96.55% | 99.03% |
| [Descriptive 95% moving-block interval](results/endpoint_uncertainty.json) | 93.97–98.71% | 97.09–100% |
| Nominal acquisition limit | 120 s | 240 s |

Reapplying the 64-bit threshold to the publisher's workbook agrees with all 335 labels. Each series spans one day. The first point estimate misses the target. The second exceeds it but its interval extends below it. Both lack timestamps of first crossings. The [NIST dataset](https://doi.org/10.18434/mds2-4322) could not be retrieved here. A separate [vector-plot audit](docs/figures.md) recovers the reversed-day totals from Figure 17 at the bin level, 205/205 basic and 106/116 bounded. The latter depends on the assignment of any exact threshold ties. Individual reversed scores remain unavailable.

* The independent [fit](results/calibration.json) to 75,080,425 earlier trials matches the displayed probability and ratio tables to maximum differences of 4.9 × 10⁻¹¹ and 4.8 × 10⁻¹⁰. The [six planning curves](results/figure_audit.json) agree at 747 plotted points to within 0.0008 bits or 1.6 × 10⁻⁹ in robustness rate.
* A [deterministic strategy](tests/witness.py) gives expectation 1.000000005525 for the literal ten-decimal example in both [Supplementary Table S7](https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-026-11247-3/MediaObjects/41586_2026_11247_MOESM1_ESM.pdf#page=68) and [preprint v2, Table VII](https://arxiv.org/pdf/2601.16892v2). The implementation recomputes a sufficient disagreement value, 0.911840908350 on that diagonal. This does not establish a defect in the authors' undisclosed run-specific code.
* The [geometry audit](results/geometry.json) gives an axial classical-union ratio of 3.473, compared with 4.48 in Tables S4 and IV. The [exact axial identity](results/publisher.json) puts the ratio between 3.4039 and 3.5453 throughout the illustrative uncertainty box. Summing the lengths without subtracting the overlap gives 4.473 at nominal inputs. The cause of the discrepancy remains unresolved.
* [An endpoint bound](docs/endpoints.md) can exclude only a short suffix under explicit additional assumptions. A separate [two-party transfer](results/surrogate.json) uses five consecutive Colorado beacon rounds. [All 27 signed records](docs/beacon.md) and the five file commitments verified under pinned keys. Request to randomness release took 687–838 seconds per round. Neither source yields the missing QPV acceptance curve.

## An acquisition bound under a specified honest law

The [finite-sample proof](docs/power.md) is separate from the simulations. In a specified independent model, a fixed average-reply factor attains at least **97.7651% by 147 seconds**. Every adaptive procedure in the stated constant-disagreement class is at most **97.6793% through 164 seconds**. Both retain the same 480-unit allowance, 2⁻⁶⁴ error target and 250 kHz acquisition clock. With whole-second decisions, the separation is at least 18 seconds.

| Mathematical result | Permitted scores and criterion |
|---|---|
| [Upper bound on required time](results/power.json) | The [fixed averaged plan](math/power.plan) succeeds by 147 s at the 97.725% target. |
| [Lower bounds on required time](results/limits.json) | At least 165 whole seconds when all disagreements in a slot have one common score. At least 138 seconds even with arbitrary scores on the five measured bits. |
| [Local witnesses](results/local_response.json) | The lower bounds require two-sided calibration on deterministic local responses, decisions based only on earlier information, one attempt and the specified prefix debit. |

This is a post-evaluation theorem under a quantum-realizable output law derived from the printed calibration, with two last-unit adjustments. A shared host-cost projection maps 147 and 164 seconds to 199.8 and 222.6 seconds through checking. No such bound is claimed for arbitrary position protocols or different hardware costs.

## How much time the model predicts

The entries below are **reference simulation and timing projections**. Each arm has 64 independent model days of 32 jobs, paired across policies. Times are seconds to reach 97.725% of all jobs. A timeout has infinite acceptance time. The checked columns include communication and independent checking. The ready case starts with summarized history and prepared devices. The cold case includes overlapping startup and ten usable minutes of calibration. Shared divides initial overhead across 32 jobs.

| Policy | Basic checked, ready | Bounded acquisition | Bounded checked, ready | Cold bounded | Shared bounded |
|---|---:|---:|---:|---:|---:|
| Corrected published endpoint | 160.2 | 240 | 322.1 | 954.4 | 341.9 |
| Same factors, early looks | 140.2 | 215 | 288.6 | 920.9 | 308.4 |
| Retuned constant, coupling bound | 144.7 | 176 | 237.4 | 869.7 | 257.2 |
| Retuned average, local range | 137.0 | 145 | 196.7 | 828.9 | 216.4 |
| Initial average factor locked | 135.6 | 145 | 196.7 | 828.9 | 216.4 |

For the bounded arm the retuned average reaches the ready target 40.7 s before the stronger constant comparator. The paired 95% whole-day bootstrap interval is 36.7–43.4 s with software and laboratory cost inputs held fixed. The retuned average never changed its initial factor in the bounded reference or drift scenarios. In the basic reference arm, locking its initial choice took one fewer second of acquisition at target. **All methods missed the success target in both stress arms.** No matched speed ratio exists there.

Download [the standalone report](output/report.html) and open it locally to inspect acceptance by elapsed time, timeouts and ablations. The [elapsed CDFs](results/elapsed.csv.gz), [stopping decisions](results/simulation.csv.gz) and [model summaries](results/simulation.json) are machine-readable. The [host samples](results/host.json) and [component measurements](results/components.json) come from synthetic workloads. They do not measure the response of an optical setup. See the [analysis plan](docs/experiment-design.md) for the queue model, comparison arms and nonattainment rules.

### A fresh check of the success target

The [supplementary design](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/97743c42da33a0cfd6410ebe816e3d1ff921bc15) preceded 4,096 new simulated jobs. Each was the first job of a separate reference day with ten earlier calibration minutes. Exact binomial tails give a simultaneous 95% interval for each of the ten method and arm quantiles. The order statistics have ranks 1,981 and 2,020. These intervals cover simulation noise under the specified law. They do not quantify uncertainty about the actual apparatus.

| Ready-time difference in seconds | Basic | Bounded |
|---|---:|---:|
| Retuned constant minus retuned average | 10.5 [−0.7, 18.8] | 39.4 [32.6, 46.1] |
| Locked minus adaptive average | −1.4 [−9.6, 9.6] | 0.0 [−8.1, 8.1] |

The [replication](results/validation.json) separates the bounded average from the stronger constant comparator. It leaves the basic comparison inconclusive. An interval including zero cannot prove equivalence. See the [job-level records](results/validation.csv).

### Complete certificate comparison

An [exhaustive post-evaluation audit](docs/certificate-audit.md) replayed all 159,744 main and 20,480 replication policy outcomes through the streaming implementation and the independent checker. All 180,224 matched, including 29,417 timeouts. The [receipt](results/certificates.json) binds the regenerated prefixes across 512 batches. The original outcome tables did not contain individual test-stream hashes. Policies on the same input share observations, and multiple tests add no independent laboratory evidence.

### Measured software timing

A [separate timing test](docs/pace-design.md) on one 60-million-slot synthetic tape delayed each read until its scheduled arrival. A new interpreter fitted the supplied calibration summary, processed the one-byte packets and ran the original checker concurrently. Four cyclic orders produced these measurements.

| Policy | Consumed slots | Median through process exit | Range |
|---|---:|---:|---:|
| Corrected endpoint | 60,000,000 | 251.39 s | 247.24–252.97 s |
| Same factors, early looks | 47,500,000 | 200.95 s | 199.01–203.91 s |
| Retuned constant, coupling | 38,500,000 | 163.68 s | 162.97–164.56 s |
| Retuned average, local range | 30,000,000 | 128.21 s | 125.31–128.78 s |

All 16 runs crossed. Each policy produced identical certificates across repeats. The [observations](results/clock.json) include packet timing, setup and checker completion. The timings exclude real network and optical activity. One tape cannot establish a success probability. These numbers describe a different workload from the model quantiles above.

## Why the allowance survives stopping

The basic null allows zero prior standard robustness. The bounded null allows total conditional standard robustness at most **480** across the cut including the source and retained memory. Use the same allowance even if the test stops early. The hypothesis is pathwise and permits front-loading.

For a predictable nonnegative score with separable mean between L and U, divide by U and charge slope c = 1 − L/U. Both components of the standard-robustness decomposition are separable. The test subtracts 480 times the largest slope used so far from the accumulated natural log evidence. The latent compensated product gives a joint probability bound at every look. A [quantum example](paper/budget.tex) exceeds the requested false-acceptance limit by a factor above 59,000 when the allowance is prorated. The [arithmetic test](scripts/budget_examples.py) checks the 128 projector branches exactly. Reserve the risk for all attempts before testing.

For the printed calibration, the setting-wise constant penalty is 0.194480790350, the stronger two-party lower bound gives 0.123039163800 and averaging with the local range gives 0.078959617975. A **post-evaluation** exact tripartite calculation also gives 0.123033370025 for the repaired constant. A [primal and dual certificate](results/diagonal.json), an [independent witness checker](scripts/verify_diagonal.py) and a [180-vertex enumeration](scripts/vertices.py) agree. The frozen timing comparison retains the original coupling bound. See the [technical paper](paper/main.tex), [initial challenges](docs/review.md) and [follow-up checks](docs/referee.md).

## From acquisition to a claim

The [lab contract](docs/laboratory.md) specifies 38-byte time-tag records, packed one-byte slots, block histograms, streamed input, retries, external authentication, plan pins and chronological whole-day conversion. All slots count, including detector errors and loss. The target is the union of four-light-cone intersections. In the example a survey and clock envelope places this inside an axial interval of 76–159 m, radius 100 m and a 240 s window relative to the registered epoch. These illustrative margins are assumptions.

The [full time-tag control](results/tagged-control.json) verifies a 30.5-million-slot prefix of a 60-million-slot synthetic tape. Its checker rejects a one-picosecond mutation. The [lab guide](docs/laboratory.md#full-time-tag-control) includes both the full test and a short timeout case.

The checker cannot verify physical isolation, independent fresh inputs, clock or survey truth, actual entanglement, transcript custody or the absence of unlogged attempts. A fabricated transcript can pass arithmetic checks. A physical deployment must justify these premises and account separately for any failure probability.

## Reproduce and audit

| Command | Scope |
|---|---|
| `./replay` | Two offline prefix decisions with positive and negative checks |
| `./audit` | Scientific reproduction, both replays, exact bounds, artifact checks, 156 independently checked model decisions and the full receipt summary |
| `./audit --full --workers 4` | Also regenerate the main and supplementary simulations, verify all four timed decisions and independently replay all 180,224 policy outcomes. Supports the original input options below. |
| `python3 -I scripts/all_certificates.py --batch 0` | Check the first batch of 416 simulated outcomes with NumPy installed. Omit `--batch 0` for all 512 batches. |
| `./reproduce` | Frozen input hashes, tests, fits, geometry, secondary replay and analysis from aggregate and model records |
| `./reproduce --full --workers 4` | Also regenerate development and held-out streams and compare all decisions and curves |
| `./reproduce --full --source DIR --workers 4` | Additionally decode the publisher workbook and five original beacon binaries from [verified paths](docs/provenance.md). Add `--fetch` to try the public hosts. |
| `python3 -I scripts/verify_diagonal.py` and `python3 -I scripts/vertices.py` | Check the additional exact bounds by separate routes |
| `./power-check` | Rebuild both honest-model bounds and the local decompositions using only the standard library |
| `python3 scripts/report.py` | Generate the offline report from stored curve points |
| `./scripts/paper.sh` | Regenerate the tables and vector figure, bundle the source and compile the extracted bundle with pdfLaTeX |

Provide the original workbook, beacon files, four [arXiv plots](docs/figures.md) and optional [publisher supplement](docs/provenance.md#version-of-record) together for a single source-level run with `./audit --full --workers 4 --source DIR`. Use `--fetch` to try to download missing files. The supplement comparison needs pypdf 6.21.4 to check individual digits. A [signed beacon check](docs/beacon.md) additionally needs the beacon metadata and the optional cryptography package. Without original inputs the default run checks stored summaries and derived counts.

The full audit also regenerates the separate 4,096-job validation sample and the paced tape. It checks the saved observations and replays the four decisions without imposing delays. To remeasure the host run `python3 scripts/paced.py build/new-clock.json`. The complete paced run takes roughly an hour here.

The scientific pipeline uses NumPy 2.3.5. Use Python 3.12 and set `PYTHON` to a compatible interpreter for an offline run. Otherwise the script tries to install the pin under `build/`. A full run can take hours. Set `VALIDATION_WORKERS=4` to use four workers in the additional replication and certificate checks. Measurements vary by host. Raw publisher and laboratory files, credentials and scratch outputs are excluded.

[Chronological reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/2263be02366a2c7b0d1978ddee78092ef5630efa) · [Secondary reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/1f59bcc2decbe81c4b58230bebcd31302d5e8727) · [Policy and analysis freeze](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/f296a967d420f23ac168f642a4abb4efbfd713eb)
