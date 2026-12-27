# Machine checking the Bell and clock inequalities

This is an optional Lean development for the [mathematical argument](../output/pdf/bell-position.pdf). The standalone [certificate checker](../check.py) has no dependency on Lean.

## Run from the project root

~~~sh
python3 -I formal/check.py
~~~

Use [Lean 4.36.0](https://github.com/leanprover/lean4/releases/tag/v4.36.0) with Lake, Git, Python 3.10 or later and access to the dependencies pinned by [the manifest](lake-manifest.json). With elan the [toolchain file](lean-toolchain) selects the version when the checker enters this directory. The first build can require substantial time and disk space. A compatible mathlib cache is optional. Set `MATHLIB_NO_CACHE_ON_UPDATE=1` to build dependencies locally without the cache service. Lower `LEAN_NUM_THREADS` to limit parallelism.

The [audit driver](check.py) compares the executable designs, builds the proof dependencies, re-elaborates every project source with warnings treated as errors, compiles a downstream [acceptance module](Audit.lean), inspects the requested transitive axiom reports and calls the pinned LeanChecker kernel replay on each local module. It then compares the resulting [inventory](../results/formal.json) byte for byte. The allowed logical dependencies are propositional extensionality, classical choice and quotient soundness. An admission, arbitrary extra axiom or native-evaluation axiom in a required report fails the run. The receipt records inputs and dependencies, without local build paths or clock information.

Use `python3 -I formal/check.py --inventory` for the lightweight offline source and table check alone. The default scientific audit runs this lighter mode. A matching inventory cannot prove that somebody executed Lean. Use the command above or `./audit --all-checks` for proof verification. For development, `--record NEW_PATH` writes a new receipt after a successful proof run and refuses to replace an existing file.

## Replay and recovery

The driver imports the toolchain's [LeanChecker](https://github.com/leanprover/lean4/blob/v4.36.0/src/LeanChecker.lean) and calls its `replayFromImports` entry point. It checks that the object resolves to the expected local build path and requires a successful process and an explicit completion line for each module. This avoids enumerating every object in mathlib for each target. It has the same trust boundary as default LeanChecker replay. Imported dependencies are trusted.

The default run and `./audit --all-checks` always perform all nineteen local kernel replays. On a host prone to interruptions you can instead run the following command again after a process ends.

~~~sh
python3 -I formal/check.py --resume myproof
~~~

This option trusts only a named local progress directory under `formal/.lake` in addition to the normal inputs. Start with an unused name. Do not borrow or accept a progress directory from a third party. Each successful replay leaves a marker bound to the exact module, input inventory, toolchain build string and bytes of all project object parts. A partial marker or changed input stops recovery. Use a new name if anything changes. The driver always checks package revisions, recompiles the downstream application, re-elaborates the source modules and obtains fresh axiom reports. Use the default run to check a release independently. Recovery cannot authorize a physical retry.

## What is checked

| Module | Statement |
|---|---|
| [BellBox](BellBox.lean) | Two off-diagonal orders in a tripartite nonsignaling box imply the deterministic vertex bounds for the average on the observed diagonal. A score can also be bounded by separate comparison tables. |
| [BellStop](BellStop.lean) | The signed conditional law, the one-step expectation, a charge invariant, the probability of a funded crossing in a finite experiment tree and a sum over registered starts. |
| [LogTicks](LogTicks.lean) | For every positive factor, a two-sided real log interval at any finite number of series terms, directed rounding and an upward debit coefficient. |
| [TickLedger](TickLedger.lean) | Normalize a raw positive table, use integer increments and an integer peak slope, and derive the job bound from the actual integer gate. |
| [Design](Design.lean) | The fixed 16-entry analytical average, positive weights, exact extremal local means including attainment and the 53,037,797,200,000-tick slope. |
| [FixedTicks](FixedTicks.lean) | All 32 lower ticks, including both orders of a split reply, and the upper tick for log two, using kernel-checked arithmetic. |
| [Deployed](Deployed.lean) | A complete finite tree for this fixed score with a 480-unit allowance, its joint crossing bound and a nonzero example at the first 5,000-slot look. |
| [Cone](Cone.lean) | A polynomial certificate of the sharp squared transverse radius over every station distance in a survey interval, including a feasible witness and the axial bounds. |
| [Clock](Clock.lean) | A common time for all four cones, local measurement isolation, separation of stages and the rounded prefix-time enclosure given an explicit drift model. |
| [FixedRegion](FixedRegion.lean) | The example gates, distances, 60-million-slot horizon, and a point proving a whole-millimetre radius of 94,720 would be insufficient. |
| [PrefixCost](PrefixCost.lean) | An optional [smaller debit](../docs/prefix-cost.md) with a supporting price, optimality, comparison with uniform allocation and the original debit, and a finite adaptive joint bound. |
| [PairedHit](PairedHit.lean) | Ordering two crossings on one tape, shifting both barriers, splitting at the finite horizon, distinguishing two timeout rules and checking the 26-second decomposition and deriving its 29 ppb margin from the nominal floors and a moment bound. |
| [Monitor](Monitor.lean) | An observable timing test for adaptive conditional probabilities, stopped inspections, incomplete clocks and a simultaneous family of deadlines. |
| [TaskPower](TaskPower.lean) | Local clipping, two affine bounds, honest power on a finite tree under two debit conventions, uniform spending with caps, price inequalities and the 1,614-task exclusion. |
| [Setting](Setting.lean) | Payoffs, conditional rank masses and rounded log bounds when three setting pairs finish an attempt. |
| [BellSwitch](BellSwitch.lean) | Comparisons of integer evidence paths and bounds on honest power for a switch to the reserved settings. |
| [DeliveryRisk](DeliveryRisk.lean) | Conditional error bounds for the three March service experiments, including interruptions and a sum over looks. |
| [PeakPayment](PeakPayment.lean) | Paying for an increase of the peak after a split and bounding the honest crossing probability given a numerical overlap. |
| [Audit](Audit.lean) | Applications at the intended types, gates with one and 64 starts, a one-tick rejection, a positive hit and an example where the terminal slope cannot pay for earlier spending. |

### The probability statement

Each node has a finite conditional law with arbitrary real probabilities. It can depend on all earlier outcomes. Let the raw score on symbol i be wᵢ, and suppose

~~~text
pᵢ = (1 + r) pᵢ⁺ − r pᵢ⁻,         r ≥ 0
sumᵢ pᵢ⁺ wᵢ ≤ U,               sumᵢ pᵢ⁻ wᵢ ≥ L,      L ≤ U, U > 0.
~~~

All three distributions must be nonnegative and normalized. For the concrete table, two possibly distinct boxes bound the positive and negative expectations. The formal argument derives L and U from their nonsignaling constraints. The physical circuit reduction leading to those comparisons is assumed. Finite-dimensional compactness of the separable set gives attainment of the infimum when standard robustness is finite. Identifying r with that resource includes all memory and source systems in the [specified cut](../paper/theory.tex).

Set Q = 10¹⁵. After a slot add a lower log tick for wᵢ/U to integer score V. Retain the largest slope tick C seen, using the ceiling of Q times (1 − L/U). For the logarithm write u = (wᵢ/U − 1)/(wᵢ/U + 1). The error after n terms of twice the odd-power series is at most 2 |u|^(2n+1) / ((2n+1)(1−u²)). The proof rounds under the actual nonnegative law before substituting the signed representation.

A calibration or routing reveal can branch arbitrarily at unit factor. The rule at a scored node is chosen before the draw. Other branches may abort, time out or continue. A counted hit must satisfy both

~~~text
V ≥ (64 + j) × 693147180559946 + B C
sum of r up to the hit ≤ B.
~~~

The second inequality is a statement about the probability space. A transcript alone cannot test it. For 2ʲ registered starts, give each start its own subprobability distribution on the histories reaching it. The sum of unconditional joint hit probabilities is at most 2⁻⁶⁴. The union bound then covers a job without independent trials, retries or restarts. This does not condition on a favorable realized budget. Failed and abandoned starts remain charged. The fixed bounded design uses 69,819,562,211,836,544 ticks at one start.

The positive example uses a local response of one at every station and uniform settings. The all-(1,0) setting path has probability 4⁻⁵⁰⁰⁰. On that path each increment is 59,750,235,134,147 ticks. The example counts just this event and drops all other hits. It shows nonvacuity, without estimating an honest rate.

### Limits of formal coverage

The [four analytical plans](../docs/deadlines.md) are cross-checked against the literal entries, clock templates, separate Python log calculation and reported increments. No proof connects arbitrary program execution or input bytes to a well-formed tree. The broader adaptive theorem takes raw calibration bounds as premises. The coupling and polytope computations, optimization, frequency estimates and honest power remain separate arguments. General continuous histories use the paper's supermartingale proof.

The [projection](../docs/region.md) works in the specified stationary frame. The refined window requires a per-slot origin-error bound. The mathematical check does not authenticate the real clocks, geometry, randomness, experiment history or quantum state. Replaying local declarations uses the Lean toolchain and trusts the imported libraries. It is not validation by an independently implemented kernel. See the [Lean proof validation guide](https://lean-lang.org/doc/reference/latest/ValidatingProofs/).

### Two different clock premises

The clock window theorem uses a bound on each origin error that grows with nominal elapsed time. The station spacing theorem separately assumes the minimum distance between consecutive origins. With nominal spacing 4,000,000 ps and drift 1 ppb its premise is at least 3,999,999.996 ps. It is not a consequence of the individual absolute error bounds alone.

If neighboring errors could take opposite extremes, subtract both magnitudes. For N = 60 million slots, offset z = 1,000 ps and drift accumulation d = 0.004 ps per slot, the weakest pairwise guarantee is P − 2z − (2N−3)d = 3,518,000.012 ps. Even that exceeds the example's 2,341,800 ps last gate. This numerical observation does not replace the stronger registered premise. The [cross-check](../tests/test_proof_inventory.py) compares the literal survey and grid definitions with the four plans, both time calculations, the axial endpoints and the exact radial witness. These are external numerical comparisons, separate from the formal inequalities.


## Capped prefix product

The [additional module](PrefixCost.lean) treats measurable caps as upper bounds on the slot factor. Its calibration lemma applies to the positive-factor signed model in BellStop. Its trial theorem separately accepts arbitrary nonnegative multiplicative factors satisfying the conditional mean inequality. The latter can include zero. The proof uses a product threshold and a certified bound on every resource allocation at a hit. It proves the sufficiency of the supporting conditions. Completeness of an allocation search is outside its scope. The deployed integer test still uses its conservative peak slope.

## Two barriers on one tape

[PairedHit](PairedHit.lean) takes a cumulative path and substitutes horizon plus one for a missing first hit. This preserves the weak order of first hits and includes exact equality with the gate. The split at horizon minus lag accounts for late hits, which matter at a probability target this close to a decision. The [paired calculation](../docs/paired-lead.md) separately justifies and evaluates the probability recurrence. Its Fourier bounds and honest distribution are outside Lean.

## Measured delivery probabilities

[Monitor](Monitor.lean) checks a finite version of the [conditional timing argument](../docs/conditional-monitors.md). A record can leave the true acceptance event unknown. A certain delivery indicator is allowed to underestimate it. A possible delivery indicator may overestimate it. The theorem uses the appropriate direction in a one-step expectation bound and permits arbitrary variation across observed histories. The downstream module checks the exact allocation over 696 tests and four integer power comparisons at the two critical miss counts. The [regression test](../tests/test_monitor.py) links these values to the actual grid and bets.

This argument concerns coverage for a measured workload. Physical clock validity, truthful record keeping and the interpretation of an observed delivery are external premises. Timing coverage cannot substitute for the separate quantum soundness bound.

## Shared settings and whole-string scores

The [finite task argument](../docs/task-limits.md) has separate honest and null models. For the null, the same function and stake are used for both ends. A common setting for 100 outcomes is one trial, priced once for the whole vector. The [prefix theorem](PrefixCost.lean) bounds the risk when the terminal gate covers the entire feasible product. The release does not certify the existence of a vector-capable laboratory.

[TaskPower](TaskPower.lean) adds 36 checked statements. The power theorem works backwards on a finite tree with arbitrary pretrial reveals, random choices, predictable scoring, early acceptance and timeout. It takes a one-step **honest** mean bound as a premise. It admits the maximum-slope charge and a capped product charge. The application `below_at_1614` instantiates the honest bound for a whole-string score to exclude 97.725% by task 1,614. The setting construction also needs a bound on the probability of missing the strict threshold on one task. The theorem `branch_mass` uses that numerical premise. The formation of the actual quantum law, the three-edge construction, multiplication of the numerical scores, the positive margins of the seven branches, and the clipped-score probability integrations are separate arguments. Run `./task-check --full` for the numerical and executable checks.


The [reply-width argument](../docs/vector-width.md) adds conditional checks of the residual mean, both local witnesses, the clipping identity, parity weights, the tail inequality at the boundary, the seven-row price and the full stopped-tree exclusion at 1,615 tasks under that price. The last step compares integer powers by kernel reduction. The branch-mass statements use conservative one-task bounds as hypotheses. The [exact distribution decomposition](../docs/shared-robustness.md), the correspondence of vectors to the position circuit, multinomial enumerations, transcripts, device behavior and hardware are outside Lean. The reports concern selected mathematical claims. They do not verify the entire implementation or a physical experiment.


## A final bet on three setting pairs

[Setting](Setting.lean) connects the [reserved-setting rule](../docs/setting-finish.md) to the original slot theorem. It verifies the total payoff and the upper bound on the number of winning ranks at a given threshold. Given the three successive quarter-mass identities for a finite joint history, `winning_mass` proves that the first j ranks have mass j/64. Distinct histories may share a rank. The theorem `rounded_rank` treats zero winners, the reduced positive ratio on a win and the reciprocal of eight on a loss. It rounds the log after seeing all three digits.

The resource sum can depend on previous digits. In [Audit.final_settings](Audit.lean), the first mathematical transition applies the rounded score to the full history with zero slope. Each child immediately records its own nonnegative cost on a deterministic neutral transition. Only then can a hit or an adaptive continuation occur. This is an accounting identity at the two boundaries. It leaves the earlier peak and debit intact, adds each branch's actual supplied cost and permits different costs even at the same rank.

The inventory checker independently reconstructs the 64 thresholds and the negative ticks from rational series. Physical conditional uniformity, the identification of the supplied branch costs with actual entanglement, the mapping of records to digits, the executable implementation, the finite CDF bounds and the hardware measurements are outside the kernel. The [current receipt](../results/formal.json) covers 158 theorem reports across nineteen local modules including the downstream application.

## Earlier crossing and a final choice of settings

[BellSwitch](BellSwitch.lean) proves a deterministic comparison of integer evidence paths, including a separate peak adjustment and a by-deadline implication. It also bounds the honest probability recursion when a service can switch to a final settings tree. The two-point expectation is monotone, translation by a constant is exact and perturbing the success probability costs at most its absolute change for a payoff in [0,1]. The terminal approximation is charged once. The [audit](check.py) matches seven integer bounds, the target and the stake to the [numerical receipt](../results/finish.json).

The gap theorem is conditional on those computed bounds. The kernel does not rerun the finite CDF calculation. Use `./finish-check --full` to recompute the bounds. This is an honest-power calculation under the stated law. The stop and the use of the settings still require the separate evidence and resource proofs.

## Repeated requests on the same recording

[DeliveryRisk](DeliveryRisk.lean) checks 19 statements about the chance of a mistaken service conclusion. At each request a failure may depend on the entire past. The proof follows how many failures are still allowed and how much of the hypothesized conditional failure probability remains. It covers up to three misses. The [three looks](../docs/paired-delivery-design.md) together cost at most 0.049274447032. For the [140 pairs](../docs/native-rate-design.md) a positive tilt of one trillionth in the observable-history test gives 0.039883666362. For the [396 triples](../docs/triple-design.md) the bound is 0.028625756934. Their sum is 0.117783870328. Choosing the most successful of the studies would not yield a 95% guarantee.

The tree assumes the conditional laws and the identification of certain deliveries. It cannot tell whether a physical clock was accurate or an interruption recorded. This error budget concerns elapsed time. The position test has its own false acceptance bound.

## Charging for a later peak

[PeakPayment](PeakPayment.lean) checks 16 statements for the [ordered routing model](../docs/peak-tail.md). The suffix argument bounds future earnings even when a factor raises a peak already attained on the prefix. The application uses 605 marked positions and 2,316 remaining slots. For a 5,406-slot test, the final exclusion is conditional on the stated envelope and a common mass of at least 0.028974425229. The numerical propagation of that mass is separate. Run `./peak-check --full` to repeat it with both implementations. This model assumes a particular honest input law and a class of predictable factors.
