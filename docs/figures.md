# Numerical audit of Figures 14–17

This is a post-evaluation diagnostic of the [v2 supplement](https://arxiv.org/html/2601.16892v2). It uses no trial ordering, retraining, tuning or laboratory time measurement. The [reader](../scripts/figure_audit.py) checks file hashes before parsing numeric paths. The [receipt](../results/figure_audit.json) gives the digests, counts and residuals. Only derived numbers are distributed.

Run `python3 -I scripts/figure_audit.py raw --fetch` on a host that can retrieve the arXiv files. Alternatively supply the four original files in a directory and omit `--fetch`. With the [publisher workbook](provenance.md) also present, run `python3 -I scripts/figure_audit.py raw --workbook raw/fig4.xlsx` to reconcile the 80 basic bins cell by cell. The script stops on a hash or rendering mismatch. arXiv may regenerate its HTML assets independently of the source.

## Planning curves

Use the one-, two- and three-sigma labels of [Figure 14](https://arxiv.org/html/2601.16892v2/tradeoff_basic.svg) and [Figure 15](https://arxiv.org/html/2601.16892v2/tradeoff_ent.svg). The horizontal scales are 1–5 and 2–7 minutes respectively, at 15 million trials per minute. In path coordinates the corresponding horizontal spans are 161–1118 and 163–1132. Read the vertical axes from 821 to 69 for 0–300 bits and 846 to 71 for 0–0.000016 average robustness. Exclude the short legend strokes. Compare every point in all six curves against a separately evaluated Gaussian endpoint formula.

For this plot check alone, use the displayed Table VII values, including the printed mismatch weight, under the regularized Table VI model. They are unsuitable as literal instructions for a sound test. Write g and v for the mean and variance of the natural log of the factor, c for the setting-wise debit coefficient, n for slots and z for the number of standard deviations.

* The basic ordinate is (ng − z√(nv)) / log 2. On 594 points the largest absolute difference was below 0.0008 bits.
* For bounded runs mix the factor with one using strength λ. At each n and z maximize (g(λ) − z√(v(λ)/n) − 64 log(2)/n) / (λc). The script searches a 127-point interior grid and refines the best bracket by 48 ternary steps. On 153 points the largest absolute difference was below 1.6 × 10⁻⁹ in average standard robustness. This is a numerical comparison, with no claim to the authors' optimizer or an exact global optimum.

Linear interpolation of the plotted two-sigma curves reaches 64 bits at about 103.63 s and a rate of 8 × 10⁻⁶ at about 195.40 s. These plots describe the original **rate-based endpoint design**. The matched stopped comparison retains 480 even if it ends early. Its time includes the independent check.

## Histograms

In [Figure 16](https://arxiv.org/html/2601.16892v2/histogram_final.svg) and [Figure 17](https://arxiv.org/html/2601.16892v2/histogram_reversed.svg) the left panel uses the basic log score and the right panel uses the reported lower bound on average robustness. In particular the right panel is not the workbook's bounded bits column. Do not convert between the two without the instance-specific coefficients.

| Analysis | Day and arm | Left of cut | Right of cut | Adjacent bars, left / right |
|---|---|---:|---:|---:|
| Primary | September 20, basic | 8 | 224 | 0 / 0 |
| Primary | October 7, bounded | 1 | 102 | 0 / 0 |
| Reversed | October 7, basic | 0 | 205 | 0 / 0 |
| Reversed | September 20, bounded | 10 | 106 | 4 / 8 |

Each outline gives one horizontal bar top. Heights scale linearly from a common baseline at 733 to 62, representing 14 instances in Figure 16 and 12 in Figure 17. Require a unique integer height within 0.00001. Recover counts again from the colored fills, which can merge adjacent columns. The red marker centers coincide with edges 12 and 8 counting from zero. The basic bins begin at 40 bits with width 2. The bounded bins begin at 4 × 10⁻⁶ with width 0.5 × 10⁻⁶. All 80 basic primary bins matched an independent regrouping of the workbook.

The right-side counts match all four reported success totals. A count is a pass count under the convention that threshold ties are assigned consistently with the pass rule, or when there are no ties. The reversed bounded panel has nonempty bars on **both** sides of the threshold. That plot cannot distinguish exact ties or recover individual decisions. None of the histograms identifies any stopping path, period of downtime or time of delivery.
