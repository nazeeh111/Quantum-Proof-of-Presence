# Two checks on the scheduled-queue calculation

These checks follow the [registered analysis](grouped-results.md). They did not change a trigger, arm, clock or enrolled index. Both condition on the four fixed lists and hypothetical iid uniform selection of which list to read. All cutoffs below are inclusive and all probabilities concern the original integer log scores. A single firmware replay cannot establish the law of a scheduler, the provenance of a circuit result or the security of a position.

## How often can a queue leave its count band?

For one setting, the number K of selections in a packet of 500 is binomial (500, 1/4). The setting count at look t is the sum of the first t/500 such increments. Start at zero and discard any mass outside the original allowed interval at each look, including early looks. At the horizon the discarded mass is the probability of having departed **at least once**. This includes departures followed by a return. It improves the original union over 120 marginal bounds.

Set D = 2⁸⁰. Form integer weights by flooring D times each exact probability. Store the surviving measure with the same scaling. Convolve by an exact integer polynomial product and divide by D, flooring each retained coefficient. The true and approximate recursions are positive. At every step the approximate mass is a pointwise lower bound. For an upper bound on the accumulated loss of precision, add the sum of omitted increment fractions and one unit per retained count. This follows from the contraction in total mass of nonnegative differences, including the effect of killing at a boundary. Pack the coefficients as nonnegative integers in fields strictly wider than 160 bits. Since both coefficient sums are at most D, no product entry can reach the next field. The starting index is advanced to the new lower count after each multiplication.

The [independent program](../scripts/grouped_independent.py) bounds the single-queue exit probability by [524078550, 524078551] × 10⁻¹⁵. A union over four such events gives **at least 0.999997903** for remaining inside all four bands through all 120 looks. The same event suffices simultaneously for all four batches on one schedule. Four different schedules with the same marginal scheduler law give at least **0.999991614** by a second union, even if dependent. There is no assumption of independence between the counts of different settings in one schedule.

This program imports no study code. Given the original lists, it also checks every slope witness, reverses the scan for segment bounds and partitions the settings by the other input bit at each unresolved look. It computes the central binomial numerator exactly before shifting to 108 fractional bits. It sums sorted conditional tails in place of the original double histogram sum. All 34 recalculated in-band probabilities fit inside the original outward intervals. The [recomputed intervals](../results/grouped-independent.json) are separate from the frozen result. These analyses resolve acquisition, conditional only on the setting choices and the data. They do not use actual service durations.

## Why the last batch needs a joint calculation

In the fourth batch, let A be a setting-wise score at or above the gate after 15,500 slots and B the same event after 16,000. They require 12,511 and 12,899 cumulative wins. A terminal failure at the second look cannot undo an accepted certificate. For the first hit R,

    P(A or B) ≤ P(R ≤ 16,000) ≤ P(A or B) + P(R ≤ 15,000).

The registered upper bound on the final term is 351,900 ppb. The experiment permits computation of the events on a full hypothetical schedule even if the verifier would stop. No queue can be exhausted through 16,000, since each contains 22,500 responses.

## Bivariate count calculation

Partition the four settings into two pairs. During the first n slots let s slots address the first pair. During the next d slots let t address that pair. Here n = 15,500 and d = 500. The counts s and t are independent binomials with parameters (n,1/2) and (d,1/2). Conditional on s,t, within-pair selections in the two periods and two pairs are four independent binomials with success probability 1/2 and sizes s,t,n−s,d−t. One way to see this is to generate two fair bits per slot, the first choosing the pair, the other its member. Any relabeling of the four settings preserves this law.

For a given pair of queues use W₀ and W₁ for their prefix win counts. With first-member counts i,j in the two periods for pair one, its contribution to the two cumulative totals is

    X = W₀(i) + W₁(s−i)
    Y = W₀(i+j) + W₁(s+t−i−j).

The second term continues from exactly the previous prefix. Replacing it with a fresh sample would change the problem. Build the joint mass array for (X,Y) and the corresponding independent array for pair two. Turn the latter array into a bivariate CDF by summing rows and then columns. For each point of the first array subtract its coordinates from the two thresholds. The two strict-failure conditions give one rectangle of the second CDF, evaluated at the residual cutoffs minus one. Either marginal failure is a strip through the upper edge. The four disjoint cells, neither, first only, second only and both, then follow by exact subtraction on the stored array. Weight by the two outer count probabilities and add. The same calculation applies to each of the three partitions.

## Every direction of rounding

The [C11 implementation](../native/two_dates.c) uses only integer arithmetic. For each m initialize the center of a binomial (m,1/2) from the previous center by multiplying by m and dividing by twice the ceiling of m/2, flooring at scale 2⁴⁸. Start at one for zero trials. Generate the left tail with the ratio k/(m−k+1), again flooring, and use symmetry. Reduce to 31 fractional bits by truncation. A side may be omitted as soon as the stored weight is zero. All weights are lower bounds. The largest intermediate in these recurrences is at most 22,500 × 2⁴⁸ < 2⁶³. Even the unit mass for size zero fits in 32 unsigned bits at the final scale.

The inner tables contain pair products at scale D = 2⁶². Marginal summation and the CDF are exact on these weights. Subtraction is used only to partition a single nonnegative stored joint mass. Consequently the four stored event masses each underestimate their true probability. No subtraction of two separately rounded probability bounds is needed for this step.

For 0 ≤ x,y ≤ D write x = ar+b and y = cr+d with r=2³¹ and 0≤b,d<r. Multiply scaled entries with the exact floor

    floor(xy/D) = ac + floor((ad + bc + floor(bd/r))/r).

The middle sum is below 2⁶³. Each array sum, conditional event sum and final sum over s,t is bounded by D by positivity and the unit norm of the input distributions. This bounds partial sums as well. For any union of cells the sum of its lower entries bounds it below. One minus the sum of the other lower entries bounds it above, including omitted tails and all roundoff. The [reader](../scripts/grouped_pair.py) checks that even the sum of the four best cell-wise lower bounds across partitions is at most one. It intersects compatible intervals for the two marginal events and the joint union, with outward conversion to integer parts per billion. A single valid partition is sufficient. The [tests](../tests/test_grouped_pair.py) enumerate small multinomial experiments independently, include thresholds at equality, exercise truncated probabilities and test a first hit that disappears.

## What the second look changed

After the [original result](grouped-results.md), we recomputed the fourth batch from the files with each of the three partitions. All bounds in the [joint report](../results/grouped-joint.json) are intersections of outward intervals. At 16,000 slots, counting only paths still above the gate loses **between 1.2755375% and 1.2755872%** that were above it at 15,500 and no longer are. The probability of at least one crossing through 16,000 lies in **[0.965396290, 0.965748667]**. This is below 0.97725. The 16,500-slot lower bound already clears that target. The fourth setting-wise quantile is therefore **16,500** and the gap to 13,000 is **3,500 slots**. This resolves an uncertainty in a calculation on fixed lists. It changes no experimental decision or timing receipt.

To check the saved arithmetic run `./group-check`. To recompute the probabilities and all raw receipts run `./group-check --fetch --full --workers 3`. An existing input directory can replace `--fetch` with `--source DIR`. Use a trusted C11 compiler for the joint mass calculation and Node 18 or later for the second independently implemented certificate reader. The [timing comparison](grouped-timing.md) uses a different estimand.
