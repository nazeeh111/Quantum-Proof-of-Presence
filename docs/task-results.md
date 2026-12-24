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
