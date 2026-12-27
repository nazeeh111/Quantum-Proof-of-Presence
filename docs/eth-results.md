# What twenty superconducting Bell records show about calibration

**The forecast needed fewer test observations on all 20 evaluation suffixes. It delivered earlier in 12 of 20 warm requests.** On a shared arm64 computer, the empirical 97.725% time to checked receipt improved by at least **472.561 ms** with a ready calibration summary and imposed 50 kHz release. The target became slower by at least 388.372 ms when the service had to read its history and by at least 377.030 ms on unrestricted disk. This is measured software replay on previously reserved data. The reference in this study is the fixed win score, distinct from the [Kavuri reconstruction](reproduce.md).

![All 20 block differences, with the rank difference on each of four service schedules](../output/eth-contrast.svg)

## Source and independence

A. Kulikov and collaborators report [Experimental randomness amplification](https://www.nature.com/articles/s41586-026-10521-8) in Nature 653, 1033–1038 (2026). The authors link the [ETH Zurich Research Collection](https://doi.org/10.3929/ethz-c-000797430). We used their original 3,602,822,036-byte ZIP for noncommercial research. Neither recordings nor third-party software are bundled. See the [metadata and terms](https://www.research-collection.ethz.ch/entities/researchdata/e3c50eb3-c3e6-4d18-a054-a3eb99277260/full). The [SHA-256](../data/eth26.json) identifies our downloaded copy. Transfer completed after a reported browser timeout. We compared the private working copy with the download before analysis. We have no provider-signed checksum for this file.

1. The [original reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/2b27adcf51e8eed36d01a112d861641a888fdafb) assigned the first 60 million rows per block to a fixed score. The published summaries, format and conversion code were known. [We specified the additional split](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/cac7f3c861cdcdc1a1630afe36e469fd69c61001) before reading outcomes. The next million observations in that block are for calibration only. The final 6,108,864 are for evaluation, without combining histories across blocks.
2. A pre-evaluation reviewer detected a swapped cell in the secondary μ-MDL statistic. We corrected the 0-based index from 12 to 3, added all 16 single-cell perturbations and checked that earlier impossibility statements use a lower bound on the exact threshold. The [frozen implementation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/16a1336e58c85a74a0d03fd2ca65a2282d2891c7) passed eight tests. The [service schedule](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/7cec3e2cf05e185eb57d8f876c4be8aee746d780) was registered before evaluation. The [timing implementation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/a5c36edf65fce765ec4bcfccd2c4758bc7f56743) was frozen after the statistical decisions and before the 80 measured groups.
3. The [Python decoder](../scripts/eth_source.py) and [direct C reader](../native/eth_rows.c) agree at every station position. We checked each 128-trial reversal, both Bacchus complements and the four packed bit exports in full. The exports all aligned at byte 37. Each of the 40 station files has 16,777,344 further bytes outside the published input convention. We hashed the entire files and interpreted only the specified columns. A [separate Node pass](../scripts/eth_split.cjs) regenerated the simulated split and checked both copies of the remote result and all 16 tallies.
4. All **1,342,177,280** rows give conditional CHSH **2.2707515573** and unconditional μ-MDL **0.0029647079** at μ = 0.0075. These reproduce the reported rounding. In input-first order (X,Y,A,B), the positive cell is 0000 with coefficient 0.4925² and the three negative cells 0101, 1010 and 1100 have coefficient −0.5075². CHSH uses parity A xor B = XY conditional on each input with signs +,+,+,− for the correlators. The [independent reader](../scripts/eth_ledger.py) checks both statistics. No bit-extraction or randomness claim was attempted.

## Stopping policies

All policies inspect 1,000-slot boundaries and a final partial packet. Each one uses a single attempt at 2⁻⁶⁴ and retains 480 units of total conditional standard robustness throughout. These are separate counterfactual deployments on the same input. The two-port score is [fully specified](eth-design.md). At stake t a win earns 1+t/2 and a loss 1−3t/2. The gate includes 480 times the largest chosen t. The fixed reference uses 0.0334. All three calibrated policies use exactly the same prior counts.

* **Forecast** picks one stake minimizing the ratio of charged boundary to estimated positive log gain. The empirical win fraction in calibration determines that gain. The comparison is by integer cross products with a fixed fallback and tie order.
* **Adaptive** repeatedly maximizes estimated net log wealth at the original 60-million horizon, including the peak debit. **Locked** keeps its first choice. This contrasts planning for a crossing with planning for the final score.
* **Best constant** uses the realized test outcomes to ask how early any one fixed stake could have crossed. This column cannot issue a certificate or select a method.

All 100 statistical decisions crossed, with zero timeouts. Units in the following table are thousands of test slots. The primary column refers to the earlier fixed diagnostic. Every other result uses the separate evaluation suffix. All six-digit labels follow the source order.

| Block | Primary | Reference | Forecast | Adaptive | Locked | Best constant | Forecast stake |
|---|---:|---:|---:|---:|---:|---:|---:|
| 004745 | 49 | 39 | 34 | 39 | 39 | 34 | 0.067 |
| 011207 | 49 | 30 | 24 | 26 | 26 | 24 | 0.067 |
| 013626 | 51 | 32 | 27 | 28 | 28 | 27 | 0.067 |
| 020045 | 46 | 35 | 30 | 33 | 32 | 30 | 0.067 |
| 022506 | 45 | 42 | 36 | 40 | 40 | 36 | 0.059 |
| 024924 | 44 | 28 | 20 | 21 | 21 | 20 | 0.075 |
| 031342 | 51 | 37 | 28 | 35 | 35 | 28 | 0.067 |
| 033800 | 47 | 31 | 22 | 23 | 23 | 22 | 0.067 |
| 040216 | 44 | 39 | 34 | 37 | 37 | 34 | 0.059 |
| 042634 | 46 | 29 | 22 | 22 | 22 | 22 | 0.067 |
| 045049 | 54 | 38 | 33 | 37 | 37 | 33 | 0.067 |
| 051509 | 50 | 37 | 30 | 32 | 32 | 30 | 0.067 |
| 053924 | 42 | 35 | 31 | 33 | 33 | 30 | 0.059 |
| 060342 | 50 | 35 | 27 | 30 | 30 | 27 | 0.067 |
| 062758 | 48 | 31 | 25 | 26 | 26 | 25 | 0.067 |
| 065216 | 50 | 32 | 24 | 25 | 25 | 24 | 0.067 |
| 071633 | 53 | 33 | 28 | 30 | 30 | 28 | 0.067 |
| 074052 | 59 | 35 | 28 | 32 | 32 | 28 | 0.067 |
| 080509 | 46 | 27 | 20 | 20 | 20 | 20 | 0.067 |
| 082927 | 50 | 34 | 27 | 27 | 27 | 27 | 0.059 |

The forecast saved 129,000 of the reference's 679,000 suffix observations in total. It matched the earliest feasible constant-stake boundary 19 times. Block 053924 was one packet late. Repeated selection did not improve any stop over the locked rule. Its six switches on 020045 cost one additional packet. All other adaptive decisions kept the initial score.

### Why the hindsight bound is sharp here

For w wins at a look n let

$$
 f(t)=w\log(1+t/2)+(n-w)\log(1-3t/2)-480t,\qquad 0\le t\le 1/3.
$$

The second derivative is strictly negative. Compare the sign of the exact rational derivative at multiples of 2·10⁻¹⁰ and bisect to the last nonnegative one, clipping to the domain. At zero with a nonpositive derivative the maximizer is zero. Otherwise the tangent at this point gives an upper bound on the maximum by adding at most 2·10⁻¹⁰ times the positive derivative. Round the log terms and tangent contribution up. Exclude an earlier look only below a **lower** enclosure of 64 log 2. At the reported look require a feasible rounded stake, lower log ticks and an upper threshold. The smallest certified earlier gap is over 0.0858 nats and the smallest witness margin exceeds 0.0946 nats. All 20 intervals resolved. This argument covers constant stakes with the stated charge and packet looks. It gives no converse for predictable stakes or alternative Bell scores.

## Elapsed results

There were **320 independently checked receipts**, no missing groups and no timeouts. The time origin precedes each request. The end follows checking of the published receipt. We use the span of monotone and UTC readings plus 1 ms and 100 ppm of the larger reading on each side. The local gate enforces a 50 kHz exposure floor on packed reads except in disk mode. The physical geometry recorded in the counterfactual plans remains illustrative. Each table entry brackets a sample rank in seconds, rounded out to milliseconds. With 20 recordings the 97.725% rank is the **maximum**. A positive last column favors the forecast.

| Schedule | Fixed reference | Forecast | Adaptive | Locked | Reference − forecast |
|---|---:|---:|---:|---:|---:|
| warm | [1.515, 1.518] | [1.040, 1.043] | [1.730, 1.733] | [0.966, 0.970] | [0.472, 0.478] |
| ready | [1.280, 1.283] | [1.670, 1.674] | [2.783, 2.786] | [2.530, 2.533] | [-0.393, -0.388] |
| cold | [22.607, 22.615] | [22.555, 22.563] | [23.920, 23.928] | [22.727, 22.735] | [0.044, 0.059] |
| disk | [0.736, 0.739] | [1.115, 1.118] | [1.447, 1.450] | [0.859, 0.862] | [-0.382, -0.377] |

**Warm** uses a provisioned historical summary, then chooses the stake and registers on request. The unrounded forecast upper of 1.042540144 s is at least 31.19% below the reference lower of 1.515101539 s. These maxima occurred on different blocks. Seven forecasts finished before the reference could have read its last packet. The largest paired lower lead was 823.297 ms. The worst paired loss was between 269.568 and 273.950 ms. The locked policy had the best warm rank. **Ready** instead reads and counts the one million stored history slots on demand. The fixed service can skip that work. **Cold** starts a new interpreter and releases evaluation only after the same 20 s history interval for both. The fixed service's release floor would be 20 s earlier without that common waiting requirement. That subtraction models availability only. **Disk** is the unpaced warm ablation.

| Schedule | Forecast vs fixed, earlier / later / overlap | vs adaptive | vs locked | Earlier than fixed release |
|---|---:|---:|---:|---:|
| Warm | 12 / 8 / 0 | 14 / 6 / 0 | 10 / 10 / 0 | 7 |
| Ready | 2 / 18 / 0 | 19 / 1 / 0 | 11 / 9 / 0 | 2 |
| Cold | 12 / 8 / 0 | 14 / 6 / 0 | 11 / 9 / 0 | 2 |
| Disk | 8 / 10 / 2 | 17 / 3 / 0 | 13 / 6 / 1 | 0 |

As a post-evaluation sensitivity check, delete each block in turn and recompute the reference lower minus forecast upper at rank 19. The 20 values lie in [49,575] ms warm, [−529,−236] ms ready, [11,121] ms cold and [−385,−48] ms disk. This is a check of dependence on one block. It gives no confidence interval. Background load, serial order and shared recording conditions preclude treating the blocks as independent devices or days.

## Overlap and amortization

Mean monotone contributions in milliseconds follow. I/O includes validation and local file operations. Ready history counting appears in the history column. Cold launch includes dispatch. Closing includes publication, receipt comparison and any process exit. Each hold is only the unelapsed wait at the actual call. Sums use unrounded values.

| Schedule and service | Start | History wait | History | Fit and register | Test wait | Test I/O and score | Check | Close | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| warm, reference | 0.06 | 0.00 | 0.16 | 19.80 | 445.26 | 339.09 | 19.33 | 17.45 | 841.15 |
| warm, forecast | 0.01 | 0.00 | 0.14 | 22.95 | 387.48 | 294.50 | 49.88 | 3.02 | 757.99 |
| ready, reference | 0.05 | 0.00 | 0.18 | 7.03 | 398.74 | 373.49 | 32.00 | 21.13 | 832.64 |
| ready, forecast | 0.03 | 0.50 | 779.59 | 107.11 | 37.32 | 55.65 | 96.65 | 29.55 | 1106.41 |
| cold, reference | 2967.97 | 0.00 | 4.17 | 41.09 | 17576.83 | 130.27 | 52.77 | 1054.21 | 21827.32 |
| cold, forecast | 2537.49 | 17308.92 | 169.57 | 102.74 | 339.36 | 169.88 | 43.39 | 949.34 | 21620.69 |
| disk, reference | 4.21 | 0.00 | 6.49 | 14.74 | 0.25 | 167.31 | 22.14 | 3.64 | 218.77 |
| disk, forecast | 0.01 | 0.00 | 1.90 | 36.14 | 0.02 | 71.62 | 42.07 | 30.38 | 182.13 |

Starting with private verified tapes on disk, one preparation measured the shared packet index in [82.250,82.270] s. The input-read, history, test-index and other components were 40.268, 28.486, 8.777 and 4.729 s on the monotone clock. Policy checks and cache preparation before the worker setup cost another [15.472,15.478] s. Incremental warm setup took [1.085,1.088] s. These stages occurred before requests in an already loaded controller. A serial allocation charges [98.808,98.835] s once, or [4.940,4.942] s per use over twenty requests.

**If the reference can skip the historical preparation, a different conclusion is possible.** Allocating the observed 28.486 s history component solely to the forecast over 20 uses costs 1.424 s per request. That exceeds the 0.473 s warm gain. At least 61 uses would be needed to cover that component at the observed lower lead. These are cost allocations, with no time measured on a reference-only installation. Downloads, conversion of the source ZIP into the shared packed tapes, optical acquisition and remote communication are outside the service clocks.

## Check the evidence

~~~sh
./eth-check
python3 -I scripts/eth_calendar.py
python3 -I scripts/eth_ledger.py
python3 -I scripts/eth_figure.py
~~~

The first command checks the [source statistics and all decisions](../results/eth26.json) from retained counts and hashes. The second verifies the [compressed receipt archive](../results/eth-clock.json.gz) and [full acceptance curves](../results/eth-clock.json). Add `--csv build/eth-steps.csv` for a fresh step table. The third is an independent timeline and rank calculation. The last checks the illustration. These arithmetic checks need Python 3.10+ and no external packages.

For an original-data check place the unmodified ZIP under `raw/eth-2026/archive.zip` with the research permissions indicated by the provider. Use Python 3.12 with NumPy 2.3.5, C11 and Node 18+.

~~~sh
./eth-check --source raw/eth-2026 --export build/eth-replay
node scripts/eth_split.cjs build/eth-replay
~~~

Use a new private export directory. The recheck reads all input bytes and runs the independent decision checker, without measuring a new calendar. The two-party archive lacks an independent second response and authenticated position timing. Its weak-setting model does not establish the position test's conditional setting assumptions. Replaying simulated shares and duplicating a result cannot turn these computations into a location claim or a physical honest-success estimate.
