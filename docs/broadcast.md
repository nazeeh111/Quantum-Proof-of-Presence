# Predicting the stronger return

On **320 scheduled cold jobs with simulated inputs**, the adaptive verifier delivered every independently checked receipt by 30.393 s. The first complete symmetric certificate needed data unavailable before 88.940 s, even allowing it zero startup, computation and link delay. The predeclared 64 s versus 80 s test passes. The experiment measured one software path against an ideal lower bound on the other. It measured no optical position.

At the empirical 97.725% target, rank 313 of 320, the adaptive upper clock reads 20.650348729 s and the ideal symmetric lower clock reads 191.429855 s. The ratio of these marginal order statistics is 9.270054. It is descriptive and gives no separate paired ratio guarantee. The registered inference concerns the two fixed deadlines, with the encountered workloads and imposed clock. A **separate theorem** gives more than 50 times the acquisition-time separation on a specified honest law. Neither finding claims a speedup of an installed quantum network.

## Reproduce and inspect

Open the downloaded [timing explorer](../output/broadcast.html) offline to compare methods, move to an exact crossing or inspect the seven disjoint timing components of a request. The [paper](../output/pdf/broadcast-memory.pdf) and [typeset source](../output/broadcast-memory-source.zip) give the conditional claims and derivations. Section 21 reports the follow-up on new pairs. Sections 22 and 23 address a different question about the minimum number of individual pilot outcomes.

~~~sh
./memory-check --replay 10000
./memory-check --case fog --at 90
./memory-check --json
~~~

The first command needs only Python 3.10+ and reads one job from its initial generator state. It recomputes the table, stream, stopping look, matching plan, raw digest and certificate. IDs 10000 through 10319 are supported. There is no download, history expansion or live dispatch. JSON includes all 72 step curves, full denominators, losses, assignments and nanosecond clock bounds. The default human table shows acquisition in seconds. In JSON a null target means the requested fraction was never reached.

To preserve and independently inspect a small exact prefix use a **new** output directory.

~~~sh
./memory-check --replay 10000 --export sample
python3 -IBS memory_check.py sample/plan.json sample/prefix.bin \
  sample/certificate.json --require-crossing \
  --pin 960aafae32df5bfd8fe965b3aa996258233a5da7979d3c6a2bf83b846ac2dda5
~~~

This simulation stops at slot 375,000. The prefix digest is `a1266279c571f9300a8abb7b6162be4eb892819e35791b1029d1702bb8ee97a9`. The pin above is specific to this job. For a physical test obtain the expected plan from an authenticated external registration before replay.

Run `./memory-check --all-prefixes` to repeat the independent pure-Python replay of every primary decision. All 320 matched. Add `--full` to regenerate all 34.56 billion slots and all 320 initial states from the seed labels. This takes hours and needs NumPy 2.3.5, a C compiler and a POSIX environment. The clean regeneration ignores checkpoints and uses a different buffer size. It cannot re-create the host clock readings. Read-only analysis checks original times and their order, joins each to its exact plan, consumed bytes and receipt, and retains failed assignments.

## What changed and what stayed fixed

Both ends receive the same intended bit. One link tends to work better for a while. When a one arrives at just one end, that label predicts which link will be stronger next. The settings have different correlations. Using this prediction in the **next** score lets the more informative setting benefit from the better return. The acquisition, settings and physical routing are unchanged. Every present loss and disagreement still contributes. A previous agreement gives the neutral factor one to every possible current symbol.

All methods use the same illustrative enclosure, fresh input assumptions, risk $2^{-64}$, one attempt, full conditional standard robustness allowance 480, 250 kHz schedule, 12,500-slot pilot, 50 ms packet looks and 240 s cap. Each is a separate deployment. One cannot select the earliest winning method afterward. Only the registered four-way cover pays for multiple choices within a deployment. The argument for correlated adaptive behavior is in [soundness](soundness.md) and the [ordered comparison](ordered-ports.md). Pilot fitting consumes time and earns no evidence. A timed-out run stays in the denominator.

**Current symmetry** means that at every fixed ordered past, exchanging today's two ports leaves the current factor unchanged. A symmetric competitor can still use the entire ordered past. The lower bound concerns products calibrated on the ordered nonsignaling projection with the peak charge. It does not rule out other protocols. In particular the reference paper permits ordered optimization and past-dependent factors. The comparison cannot attribute a universal loss to the paper.

## Three different kinds of evidence

| Calculation | Adaptive | Symmetric | Scope |
|---|---:|---:|---|
| Finite proof | ≥99.5015937% by 2.55 s | No current-symmetric product in the class reaches 97.725% by 128 s. One reaches ≥99.3219659% by 240 s. | Specified honest broadcast law |
| Simulated slot clock | 2.15 s | 191.45 s | Rank 313, same 320 primary histories |
| Host time versus ideal release | ≤20.651 s | ≥191.429 s | Same rank, widened clocks. Only the adaptive software ran on the host clock. |

### Finite argument

For the primary law, the [independent arithmetic reader](../scripts/memory_independent.py) checks a three-state transition matrix for the adaptive score and a separate symmetric score. The first pilot misclassification bound is 0.000382860 on this law. The directed table miss bound is 0.004601203. A change of measure gives 0.002173004 as an upper bound on any early crossing by 48 s for a calibrated current-symmetric competitor. The displayed symmetric construction misses by 240 s with probability at most 0.006780341. The union bound therefore gives at least **0.986062592** probability of two actual acceptances with a lead of at least 45.45 s. This joint event does not require independence of the methods.

The 128 s statement uses a different inequality. Conditional on each past, replace the current unordered outcomes by a calibrated comparison law and retain the conditional split between the two orders. Symmetric factors have conditional mean at most one under that replacement. Accumulated relative entropy through 32 million slots is below the amount needed to distinguish a 97.725% acceptance event from an event of probability at most $2^{-64}$. This time comparison concerns acquisition. For a delivered 64 s guarantee under the primary honest law, a sufficient extra condition is that the chance of **more than 61.45 s of additional delay or any operational failure** be at most 0.017765937. This follows by addition of error probabilities, even with dependence. The host calendar does not establish this condition for an optical service.

In the distinct `cutoff` law one-slot memory gives at least 0.991463574 by 13.05 s. With information two slots old, even the best prediction of the current hidden sign has bias at most 81/256. This is below the threshold 4751/13671. The delayed-product argument bounds success by $2^{-31}$ including stopping. It assumes the whole current factor and its price are chosen using the delayed information, with no extra hidden-state labels. Processing ordered packets later without changing a setting does not itself create this loss of information.

### Sealed simulation

The primary joint event occurred on 320/320 histories. Its exact equal-tailed 95% binomial interval, rounded outward, is [0.988538, 1]. The registered four-way cover also met that joint condition 320 times. These intervals assume independent whole histories in the simulator. Within-history dependence and shared arms are preserved. For simultaneous descriptive curves use the [DKW inequality](https://doi.org/10.1214/aop/1176990746) and a union bound over 72 curves. The common half-widths for 320, 128 and 32 histories are 0.111573, 0.176412 and 0.352824 respectively. The broad bands alone do not resolve a 97.725% population deadline.

Each cell below gives the empirical acquisition deadline in seconds. Fractions indicate **insufficient acceptances** by 240 s. The final two columns use the registered pilot and report how many histories selected the directed score and how often the historical fit fell back.

| Case | Predict | Delayed | Symmetric | Locked | Untuned | Always directed | Cover | Directed | Fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Primary | 2.15 | 7.70 | 191.45 | 0/320 | 3.55 | 2.15 | 2.20 | 320 | 17 |
| Cutoff | 11.10 | 0/128 | 0/128 | 0/128 | 11.10 | 17.95 | 11.25 | 0 | 2 |
| No memory | 0/32 | 0/32 | 0/32 | 0/32 | 0/32 | 0/32 | 0/32 | 0 | 1 |
| Low visibility | 0/32 | 0/32 | 0/32 | 0/32 | 28/32 | 0/32 | 28/32 | 32 | 0 |
| Outages | 2.25 | 7.45 | 0/32 | 0/32 | 3.60 | 2.25 | 2.30 | 32 | 0 |
| Stable | 0.95 | 1.05 | 195.55 | 15/32 | 1.75 | 0.95 | 0.25 | 32 | 0 |

On the primary histories the corresponding restricted means are 1.7442, 5.0156, 143.8753, 240, 2.9853, 1.7442 and 1.7812 seconds. All five historical controls had zero acceptances on all six models, including the reference endpoint and its early-stopped version. Their restricted means equal the timeout. Their transferred settings were chosen for very different disagreement rates. See the [fixed design](memory-design.md#methods) for that mismatch. The useful baseline is the purpose-built symmetric factor with a finite success proof. The calibration switch gave **no gain** over always using directed on the primary histories and failed completely at reduced visibility. This is why reporting only a round-count gain over a timed-out reference would mislead.

### Host measurements

| Elapsed seconds | 5 | 10 | 15 | 20 | 25 | 30 | 64 | 80 | 120 | 180 | 200 | 240 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adaptive delivered by upper clock | 0 | 39 | 238 | 308 | 318 | 319 | 320 | 320 | 320 | 320 | 320 | 320 |
| Symmetric eligible by lower clock | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 47 | 300 | 316 | 320 |

Every one of 320 enrollments resolved. The minimum widened paired lead was 71.342400505 s. The registered event required a checked adaptive receipt by 64 s and an ideal symmetric release at or after 80 s with both tests accepting within the slot cap. The single-look criterion allowed up to two failures. Its [conditional error bound](paired-delivery-design.md#a-dependence-robust-three-look-guarantee) at 320 jobs uses $q=7.28$ and $e^{-q}(3+2q+q^2/2)\le0.030364965$. It controls the probability of passing while the average encountered conditional success probability is at most 0.97725, allowing dependence on the entire previous workload. This is a statement about the equal-weight mixture of conditional laws for the encountered requests. It is neither an average of quantiles nor a forecast for another machine.

The timer starts before preparing the plan. A new interpreter computes each receipt. Each input packet is blocked until 50 ms times the packet index plus a fixed 27 ms allowance. This is an imposed local link. Cold launch can overlap acquisition and the link. The controller clock ends after return, worker exit and parsing. For each request take the bracket of monotonic and UTC durations and widen it by 1 ms plus 100 ppm of the larger value, rounding outward. The symmetric bound gets no cost for any of these stages. A host crossing the stopping boundary still has to finish checking and deliver the receipt.

| Disjoint component | Mean seconds |
|---|---:|
| Request, launch and source readiness | 3.638394 |
| Remaining wait for scheduled releases | 0.007026 |
| Synthetic generation and decoding | 3.618585 |
| Inter-packet interval containing calibration | 0.107520 |
| Other issuer computation | 1.251140 |
| Serialization and independent checking | 3.443841 |
| Reply, process exit and parsing | 1.197166 |
| **Total** | **13.263672** |

These components sum exactly in integer nanoseconds before rounding. Do not add acquisition or the 27 ms link again. The calibration interval runs from the end of the first read to the start of the second and includes bookkeeping. The cold nominal target was 20.647192 s. Charging only 1/20 of startup gives 15.033303 s, and removing startup gives 14.821211 s, rounded upward. These are optimistic projections floored at last-packet release plus link. Neither is a measured warm service. Setup of the frozen code, registration and ledger enrollment occurred outside the clock. The study did not time a remote transfer of the entire byte prefix or a new site installation.

## Audit trail

The [reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/6301d39f701f0cec800301200d55f5354a11920e) preceded [the freeze](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/e9e0998e2c8507aec39107606fa05b264de63837). The [sampling design](memory-design.md), [simulation manifest](../data/memory.sha256) and [service manifest](../data/memory-host.sha256) identify all assumptions and inputs. All cases have consecutive IDs within scenario, starting at 10000. Each history contains all 60 million slots. The first two per scenario have additional raw controls. Deterministic computation was interrupted after 299 saved histories. Resumption verified existing records and filled only missing ordinals. No timed job was repeated or substituted. A second calculation reconstructed all 576 histories from seeds with a different buffer size, ignoring checkpoints. All rows agreed.

The [days](../results/memory-days.json.gz) store compressed counts and decisions. The [host calendar](../results/memory-host.json.gz) stores elapsed marks and per-packet times, with system, architecture and Python version. Matching plan, prefix and certificate digests join the two on each ID. The [small state table](../data/broadcast-states.json.gz) stores the initial 128-bit state and increment for each primary ID as 64 hexadecimal digits. The [portable replay](../scripts/broadcast_replay.py) implements the [PCG64 recurrence](https://numpy.org/doc/2.3/reference/random/bit_generators/pcg64.html) in integers. Its emitted words are checked through the frozen receipt digests. No raw experimental input or credential is required. The closed records are evidence about computation. They do not prove the validity of the physical model, the clocks or the adversary resource premise.
