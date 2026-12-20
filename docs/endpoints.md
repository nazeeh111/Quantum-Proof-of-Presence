# What can be inferred without trial order?

This is a retrospective, conditional calculation. For an eligible nonnegative factor depending on the four equally likely setting pairs (and three outcomes), choose a local deterministic response reproducing any one cell at its setting. That cell occurs with probability 1/4. The expectation constraint implies that every entry is at most four. This bound holds also for the two validated constructions. The example of an invalid printed table is a warning that the unreleased run tables cannot simply be assumed valid.

Suppose there are m real trials, the full terminal robustness charge D in bits is paid at every look, each factor is positive and at most four and the reported endpoint H is accurate to e bits. For every ordering,

    sum_{i <= m-r} log2(G_i) - D >= H - e - 2r.

Thus a displayed score at least 64+e+2r implies a possible acceptance by the (m-r)th real slot if every slot is an eligible look. Artificial terminal factors of one add no raw log evidence. The charge stays fixed. This uses a bound on how much the unknown suffix can add, not a guess at its order.

The [computed counts](../results/endpoint_bounds.json) give at least 101 of 103 bounded instances at r=12 and all 102 passes at r=9 even allowing e=1. At 250 kHz, twelve periods correspond to 48 microseconds. No observed run-time gain follows. This is far shorter than the one-second looks in the evaluated stream. No such lower-count bound reaches 227 of 232 basic instances even at the terminal score.

The printed agreement weights 1.0836976498 and 0.7390162290 supply a separate control. A thousand favorable terms and 100 adverse terms give the same final 72.330098 bits whether the favorable or adverse block goes first. The first crossings are 552 and 1,029. With 140 adverse terms the final score is 54.877216 bits, yet one ordering crosses and the other never does. The script checks the values through the actual stream engine. No aggregate was expanded into a purported recorded sequence.

## Precision of the published classifications

This second, post-evaluation check uses the exact decimal strings in the two numeric score columns of the [publisher workbook](provenance.md). Each stored value is a base-two log score. A tie at 64 passes. Apply no extra resource debit or log-base conversion. The [independent calculation](../scripts/workbook_precision.py) pins the workbook bytes before opening the archive, verifies row and sheet identities, excludes formulas, compares all 335 source labels and hashes the ordered rational values. Only [derived summaries](../results/workbook-precision.json) are distributed.

| Property | Basic | Bounded |
|---|---:|---:|
| Smallest passing margin in bits | 2.617440 | 19.42170400000001 |
| Smallest failure deficit in bits | 2.903923 | 37.363235 |
| Passes needed for a sample fraction ≥ 97.725% | 227 of 232 | 101 of 103 |
| Observed passes | 224 | 102 |
| Required-rank score minus 64 in bits | −4.520666 | +25.636071 |

The largest absolute change from reading a score into binary64 is less than 1.5 × 10⁻¹⁴ bits on both sheets. The maximum conversion error is measured as a rational by recovering the exact fraction of each binary value. Even allowing a simultaneous perturbation of one full bit per endpoint cannot change a single decision. This is an arithmetic comparison of the scores actually stored. It cannot establish the authors' score-generation precision or reconstruct missing experimental records.

For decimal scores Hᵢ with any simultaneous absolute error limit e, the sharp minimum pass count is the number of Hᵢ ≥ 64 + e. The maximum is the number of Hᵢ ≥ 64 − e. Uniform downward and upward shifts attain the respective extrema. The sample fraction reaches the target exactly when the required-rank score in descending order clears 64. Thus the basic sample cannot reach the target under an error smaller than 4.520666 bits, even in the favorable direction. At equality it can. The bounded sample stays above target for any such changes up to and including 25.636071 bits. An increase in that allowance by 10⁻¹² bits can reduce the count to 100. These are perturbation limits for observed rows, without assumptions on their dependence. They are not confidence statements about future jobs or guarantees of any physical error budget.

With the original file, run `python3 -I scripts/workbook_precision.py DIR/fig4.xlsx --check`. The [tests](../tests/test_workbook_precision.py) exhaust small perturbation patterns, including a decimal just below 64 which rounds to 64 in binary64. An inconclusive conversion envelope fails the audit.
