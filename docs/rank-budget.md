# How many setting pairs should the last decision use?

This optimization allows **one early decision**. Adding ordinary looks before the reserved pairs [saves another 68,981 slots](late-grid.md) relative to the best small-reserve design below. Those additional looks change the class being optimized.

Under the [independent honest model](../paper/power.tex), **ten pairs** give the earliest 97.725% deadline if at least one eighth of the current capital must survive a miss. If any nonnegative payout is allowed, ten and eleven pairs tie. The latter designs still retain a small positive amount. Every design uses the same ordinary Bell score, full 480 units of total conditional standard robustness, one attempt, risk 2⁻⁶⁴, example geometry and 60-million-slot window. These are nominal acquisition times. No computer or optical speed claim follows.

| Allowed multiplier floor | First total slots | All optimal numbers of pairs | Acquisition at 250 kHz | Joint miss through 240 s |
|---|---:|---:|---:|---:|
| Ordinary single look | 36,232,677 | 0 | 144.930708 s | — |
| 1/8, at most three pairs | 35,859,714 | 3 | 143.438856 s | < 2⁻²⁷ |
| 1/8, any fixed count | 35,845,897 | 10 | 143.383588 s | < 2⁻²⁷ |
| Zero, any fixed count | 35,818,981 | 10 or 11 | 143.275924 s | < 2⁻¹⁸ |

The last two columns refer to the specific constructions, using 2⁻²² on the last row. The last column bounds the probability of missing both looks. It says nothing about recovery conditional on a particular loss. A 55.268 ms gain over the three-pair design could disappear in a single slow handoff. Reducing the required floor saves another 107.664 ms but incurs a larger possible loss. The gain relative to a single ordinary look is 1.654784 s.

## Exact scope

The suffix length b and total length N to the first decision are fixed before collection. Use N−b ordinary slots with the [fixed averaged score](../math/deadline.json), even if a running sum looks promising earlier. No interim decision is allowed. Preserve every observation. The last b slots use only the fresh setting pairs (X, U xor V) to form a base-four rank. No hidden share or additional randomness supplies a winning digit. Commit the payout function before seeing any of these pairs. The first decision is tested at N. After a miss, resume from the actual paid score through slot 60,000,000 without a new bet or risk allocation.

For rank count M = 4ᵇ and reserve ρ, the largest common payout for j winners is ρ + (1−ρ)M/j. Paying it on j ranks and ρ otherwise gives mean one. The rule has zero sensitivity to entanglement during the rank step. All resource use still counts before any hit or continuation. Only fresh conditional uniformity is required for soundness. The checker reconstructs the plan and rank but cannot establish uniformity, the actual expenditure, timing truth or isolation. The [three-pair explanation](setting-finish.md) gives the conditional argument, earlier related methods and rounding caveats. Only the three-pair instance has a specialized [Lean proof](../formal/README.md).

The [arithmetic argument](../scripts/rank_budget.py) includes every deterministic b. Refining a small rank set to 65,536 ranks can only help when the ordinary length is held fixed. A continuous uniform upper bound covers arbitrarily many ranks. A signed Gaussian expansion with a finite Fourier error, a mixture of exponentials for the log payout and an explicit error on the finite rank grid handle the four intermediate sizes. The proof allows adversarially favorable exact logs in the upper bound. It includes all directed rounding losses in the construction. The smallest positive lower margin is 6.2613×10⁻¹⁰ in probability, at b = 10 and floor 1/8. Changes to the honest law may overwhelm that margin. The result leaves arbitrary score adaptation, additional looks and scheduling choices open.

The fixed-prefix count also follows from [Yao’s fair finite bold-play recursion](https://doi.org/10.1239/jap/1175267173). [Ramdas and Manole](https://arxiv.org/pdf/2304.02611#page=27) use internal ranks for randomization. The continuous calculation here uses the [Adamidis–Loukas distribution](https://www.sciencedirect.com/science/article/pii/S0167715298000121), with the [rate and success convention in Section 5 of Fatima and Reinert](https://doi.org/10.1017/apr.2025.20). The result to distinguish is the numerical tradeoff between the 4ᵇ available ranks and the N−b ordinary observations at this particular law and gate. No general priority follows.

## Recheck and replay

```sh
python3 -I scripts/rank_budget.py
./replay --settings --pairs 10 --export build/ten
python3 -I setting_check.py build/ten/checked/plan build/ten/checked/trace.jsonl \
  build/ten/checked/certificate.json --raw build/ten/checked/prefix.slots \
  --pin 04a914ef86ac16e990568b934a64484799660be5488655d589fe11d5a802caae \
  --exact-size --require-crossing
./replay --settings --pairs 10 --reserve-bits 22 --control timeout
./replay --settings --pairs 11 --control recover
```

Choose a new export directory. The [arithmetic audit](../scripts/rank_budget.py) recomputes the [tables and derivative bounds](../results/rank-budget.json). Run `./power-check` to verify the inherited early exclusion, ordinary table and all previous deadlines as well. Neither numerical program issues an operational certificate.

The controls are deliberately biased. For every new plan an early hit uses rank j−1. The loss controls use j, followed by different suffixes. The table gives the exact score in ticks after the loss. For all three rows the recovery suffix ends at 69,819,562,211,836,544 ticks and the timeout suffix one tick below. Both consume exactly 60 million slots. These cases would catch a free restart or an omitted loss.

| Pairs | Reserve bits | j | Ticks after loss |
|---:|---:|---:|---:|
| 10 | 3 | 490,974 | 67,050,107,595,587,178 |
| 10 | 22 | 525,925 | 53,880,296,383,439,740 |
| 11 | 22 | 2,103,746 | 53,880,316,637,744,858 |

For an independent synthetic example use `./replay --settings --pairs 10 --reserve-bits 22 --sample 0`. With the original compressed Colorado files use `./replay --settings --pairs 10 --source raw`. The recording was already known. This replay tests parsing and checking only. One return is copied, the challenge split is simulated and neither a location nor a new trial is certified.

On the signed path the ten-pair one-eighth design used plan pin `fdd98fd92594ec19123228704f7e114566a8550ef5b6c4b1d1caaf2410c6b730`. The rank was 906,474. All 1,048,576 ranks qualified because the ordinary score already met the gate. The separate synthetic example with ten pairs and 22 reserve bits also qualified on every rank. Neither example measures a gain due to randomization.

The [issuer](../scripts/setting.py) retains the original `bell-xy/1` schema for three pairs. The strict `bell-xy/2` schema adds `pairs` and `reserve_bits` and fixes the schedule to `reserved-pairs`. Both bind the version into the transcript hash. The producer finds j by binary search, evaluates each reduced polynomial by Horner's rule and fixes the cutoff before requesting the suffix. The [reader](../setting_check.py) independently constructs j bit by bit, sums exact powers and verifies both sides of the cutoff. Version 2 uses the floor of a positive 20-term log series after range reduction. The [laboratory contract](laboratory.md) still governs every setting, gate and response including on the reserved slots.

For the two-stage implementation and an explicit accounting of model error, service failures and processing time, see the [delivery calculation](rank-delivery.md).

## Exercise the gate decoder

```sh
./replay --settings --pairs 10 --source raw --synthetic-tags --export build/tagged-ten
```

NumPy is required for the timed reader. The example uses real Colorado observations with a duplicated return and **manufactured** gates. Omitting `--source raw` uses the deliberately biased control instead. Every zero reply is carried as a one with an absent first-port tag or a second-port tag one picosecond late. A timely one arrives at the gate. The source values must reappear after gating. Both readers require the exact slot order, including the last ten reserved pairs. The `timed-replay` label and the synthetic source name are committed. Changing the label to `timed-lab` changes the registered plan. A real deployment still requires the [trusted physical records](laboratory.md).

Allow up to 4.6 GB of free disk when running this option. The script retains the consumed prefix in the selected directory, which is up to 2.28 GB for a complete timed tape. The archive itself supplies no send times or dual return times.

The signed-source control consumed 1,362,144,086 bytes. Its independent plan pin was `de93d904301f75caed03001589ff38e1f641143f67c6138e2d5e6b889b68ea5a`. The certificate digest was `e361c61df4d8869b2ccc4b04739c44e9994a117688e76f9a42fb710102882103`. All 145 trace records agreed with the original packed replay after removing each raw-block hash. Both gave 440,846,673,945,619,858 ticks and the same geometry. The source labels, plan digests, input bytes and transcript commitments differ intentionally. An earlier header or hash must never authenticate a later replay.
