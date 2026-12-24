# How much survives a single 5% timing error budget?

This supplementary sensitivity check was specified after the five individual studies were designed. Timing data had already been generated, some interruptions and interim counts were known and multiple studies were still in progress. This check cannot change the registered clock, score, stopping criterion, denominator, inspection date or arm. It neither creates new observations nor replaces a negative registered finding.

The reported 95% limits in each of the [prior](paired-design.md), [fixed](fixed-design.md), [recorded](service-design.md), [queue](grouped-service.md) and [full-history](cold-design.md) studies apply within that family. Reading the five sets of statements together gives only a 75% guarantee by addition. For a comparison across all five, assign each family exactly one percentage point. Divide every original test allocation by five, keeping its direction, bet, target, deadline, indicator and eligibility rule fixed. Use the original sample size even if that size is a stopping time. Do not continue a campaign to pass a stricter gate. Keep the recorded-path majority test at a target of one half. All other targets are 3909/4000. The beacon cadence comparison on one tape and the descriptive controls are outside these tests.

At count n, with s positive indicators and tilt z, use the exact inequality

    (a/5) z^(n−s) ≥ [q + z(1−q)]^n

where a is the original allocation. The [observable-history argument](conditional-monitors.md) gives an error probability at most a/5 over the inspections of this test. The grouped experiment spends 696 such allocations, stored service 31, fixed plans three, the prior two and fresh calibration two. Their sum is 1/20. This includes all searched deadlines, even when the reported pair of deadlines changes. An average conditional CDF is specific to the ordered workload of its own experiment. Neither the differing histories nor the empirical percentiles get pooled.

Report both analyses. A simultaneous 95% interpretation across these five families attaches only to the stricter set. It is conditional on the original timing envelopes, completeness, design and eligible observations. It excludes other exploratory work and any physical claim. Statistical error in reporting service comparisons has no effect on the false-acceptance allowance for a position certificate.
