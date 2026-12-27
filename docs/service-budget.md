# How much delay would erase the lead?

This sensitivity calculation inverts the [registered simulation analysis](service-transfer-design.md). It keeps every lost request. It uses the same seven quantiles and their simultaneous limits. It adds no new experimental decision. The service costs come from a **fixed replay workload** with 280 assignments. A multiplier of one uses its finite delays unchanged. Zero keeps the interruption and gives the candidate free processing after its last packet.

With the published archive installed, run the following commands. The first asks for a strict lead of at least one nanosecond. The second asks whether a whole second can be guaranteed.

```sh
./transfer-check --budget
./transfer-check --budget 1000000000
```

Each row describes one simulated input law, preparation convention and candidate against a stopped reference with zero processing cost. Read a fraction as the largest allowed multiplier of the finite delays. For example, 3/4 means the analysis allows 75% of each assigned finite delay, rounded up to a whole nanosecond. The entry `empty` means even zero finite cost does not meet the indicated test. The entry `inf` allows every finite multiplier.

- **Guaranteed** uses the upper confidence limits on the time differences. A multiplier no larger than this value is sufficient for the specified lead under every pairing in the model.
- **Empirical** uses the observed simulated days with equal weights. Each day can be split between several delays.
- **Possible upper** uses lower confidence limits. Beyond it the requested uniform guarantee is impossible under the model, on the same simultaneous coverage event. An empty guaranteed set alone is inconclusive.

The 95% coverage applies to Monte Carlo sampling under the specified day laws. It does not cover the transfer of a replay delay distribution to a new calibration or laboratory.

## Exact inversion

Write $X$ for candidate latest arrival minus reference earliest arrival on one simulated day, in nanoseconds. It is infinite if either crossing is missing. For $j=0,\ldots,6$ write $x_j$ for its left quantile at $3909/4000+j/280$, and $d_j$ for the $(j+1)$st largest candidate residual, including the single infinite residual at $j=0$. For delay multiplier $s\ge0$ and required lead $L$ in positive integer nanoseconds, the adverse quantile clears the target precisely when at least one finite row obeys

$$
 x_j + \lceil s d_j \rceil \le -L.
$$

Discard infinite rows, even at zero. Since the right side and $x_j$ are integers, each remaining row with $x_j\le -L$ allows the closed interval from zero to $(-L-x_j)/d_j$. A zero delay in such a row allows every finite multiplier. Take the union. Substituting the simultaneous upper limits for the $x_j$ shrinks the allowed set. Substituting the lower limits enlarges it. The same inequalities hold for every requested lead at once. The [implementation](../scripts/service_budget.py) compares all three columns with the directly computed quantiles at multipliers zero, one and two.

## A concrete unfavorable pairing

```sh
./transfer-check --assignment new-pairing.json
```

Use a new path with an existing parent directory. This command checks all 270 empirical quantiles from the three finite-cost settings using explicit assignments. It writes one witness for the primary comparison. If the empirical time is finite, the witness misses the target one nanosecond before it. If it is infinite, the witness misses even at the largest possible finite sum.

The table entries are zero-based day index, zero-based delay rank in ascending order with interruption last, and integer weight. Divide weights by 71,680, the least common multiple of 2,048 and 280. Every day receives 35 units and every delay 256. The checker verifies both sets of totals and sums the on-time mass. Its [independent construction](../scripts/transport_check.py) works from the released clock steps. An assignment explains why an empirical bound cannot be improved without assumptions about dependence. Its only claim concerns the two empirical distributions.
