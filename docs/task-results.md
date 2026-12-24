# No crossing in the registered IBM replay

The [reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/6746be8ece8c2fa04d5f7bee4b70adc9601bd7b6) preceded retrieval. We inspected the inventory and array headers, then [froze the rules and both readers](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/bb1c82b86c8d8843621bc1832f580d8566e01562) before decoding individual values. A new GitHub checkout of that revision generated the [full report](../results/tasks.json). A separate reader rederived all 540 decision records and 5,400 single-column checks from the original archive. See the [source design](task-design.md) for the recording convention and limitations.

**All 27 configurations timed out in every eligible analysis, for both budgets.** No finite acceptance quantile is observed. This result applies to the declared orientation and coding. It cannot classify device quality or performance in a position experiment.

| Source labels | File pairs | Calibration tasks | Test tasks | Wins out of 100 times the test count | Test tasks with ≥76 wins |
|---|---:|---:|---:|---:|---:|
| Circuit4 | 12 | 7,200 | 14,400 | 565,502 | 0 |
| Circuit13 | 15 | 9,000 | 18,000 | 864,017 | 5,119 |
| All | 27 | 16,200 | 32,400 | 1,429,519 | 5,119 |

The 3,240,000 test outputs correspond to 32,400 submitted settings across the file pairs. No assumption is made that these settings are independent, spatially separated, or even unknown to the server. The 1,620,000 calibration outputs do not count toward evidence. The complete [per-pair census and curves](../results/tasks.json) retain all non-crossings and files. At q=0.97725 the empirical rank is 27. None of the 2,700 individual columns crossed in either budget. Neither did the deliberately invalid product. On these inputs its illegitimacy is invisible from a crossing count alone. The [proof](task-proof.md) gives a control where the distinction is material.

A second reason for the bounded result is independent of the files. Even with 1,200 perfect test tasks no eligible declared rule can clear its 480-unit threshold. Neither pooling unrelated circuit runs nor crediting a single setting a hundred times is a valid way to extend the test.

## Reconstruct the result

Python 3.10 or newer suffices. The first command checks the saved summary. The following commands retrieve the pinned public archive, verify its members and check the underlying decisions twice. To use a local copy put the original ZIP in `raw/ibm` and omit `--fetch`.

```sh
python3 -I scripts/task_check.py
python3 -I scripts/task_study.py --fetch
python3 -I scripts/task_check.py --source raw/ibm
```

The unexpectedly low win totals merit a post-evaluation coding check. Compare the authors' example MATLAB file with shot column 15 on Washington (91,98) and report agreement or conflict in every field. Check all 54 matrices with an external parser and tabulate the four setting-conditioned parity rates in the original order. Report all eight equivalent CHSH orientations as a diagnostic. Preserve the registered analysis regardless of that comparison. No alternative may be selected as a new performance result on the same outcomes.

## Coding check after publication of the negative result

We performed this diagnostic after [publishing the unchanged report](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/605baeab63ba3f5885b0086530330814a5f48e4e). The [public example](https://github.com/ycliangTW/AlmostDICertCrossTalks/blob/23f871ea784ee9c13c7becb4bd1937624af8a5e5/Data_Washington_91_98_CircNL_BellTest15.mat) uses labels 1 and 2 in the order a,b,x,y specified by the [authors' MATLAB code](https://github.com/ycliangTW/AlmostDICertCrossTalks/blob/23f871ea784ee9c13c7becb4bd1937624af8a5e5/PBRPValueBoundForNSFromRawData.m). Subtracting one reproduced every one of the 7,200 entries in column 15 of the Washington (91,98) Circuit13 data and corresponding inputs. The same procedure on the Circuit4 pair disagreed in 918, 710, 843 and 923 entries respectively. A third decoder, SciPy 1.18.1 with NumPy 2.5.5, matched all 54 raw matrices and the example. This checks byte layout and labels. It cannot identify an undocumented physical rotation.

For the following table, the named settings require unequal outputs. All others require equal outputs. Use all 27 files in each row. The denominators are 1,620,000 and 3,240,000 shots. The last two columns count configurations over 75% under the corresponding coding. These are descriptive fractions, without an adjustment for the input frequencies or testing multiple hypotheses.

| Require unequal at | Calibration wins | Test wins | Calibration configurations | Test configurations |
|---|---:|---:|---:|---:|
| 00 | 1,063,269 | 2,134,161 | 8 | 8 |
| 01 | 876,255 | 1,766,369 | 0 | 0 |
| 10 | 886,743 | 1,772,289 | 0 | 0 |
| 11, registered | 718,135 | 1,429,519 | 0 | 0 |
| 00,01,10 | 901,865 | 1,810,481 | 0 | 0 |
| 00,01,11 | 733,257 | 1,467,711 | 0 | 0 |
| 00,10,11 | 743,745 | 1,473,631 | 0 | 0 |
| 01,10,11 | 556,731 | 1,105,839 | 0 | 0 |

For example, Cairo (13,14) Circuit13 shows equality in about 16%, 85%, 84% and 84% of its test shots in order 00,01,10,11. This is consistent with a different setting convention. It does not establish how the device implemented the bases. A fresh performance evaluation would need an externally fixed map or a fully predeclared calibration algorithm and new evaluation data. We computed no replacement stopping times from these alternatives.

Run `python3 -I scripts/task_coding.py` to check [all saved parity cells](../results/task-coding.json) against the primary counts. Run `python3 -I scripts/task_coding.py --fetch` to rederive all cells and compare the example. Add `--scipy` for the optional independent MATLAB parser.
