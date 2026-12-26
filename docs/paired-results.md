# Checked delivery from a simulated source with a ready history

**The registered test missed its target.** A calibrated average gave much earlier empirical delivery than either reconstructed reference. Repeating the score selection gave exactly the same decision and stop as locking the initial choice in all 142 complete requests. Two more requests were interrupted. One complete request timed out under both references.

The [reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/2b27adcf51e8eed36d01a112d861641a888fdafb) and [implementation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/54381649f0574fa8f3491b0b9cee4cb4cdd248a8) precede the draws. The [design](paired-design.md) explains the five fresh processes per request on a shared arm64 Darwin host, the sparse sampler, planned order and independence of the source from the decisions. All five use the same 150-million-slot calibration summary, same test tape, geometry, window and premises. Each represents a separate one-attempt deployment at risk 2⁻⁶⁴ with 480 total units of conditional standard robustness. Choosing a winner from five running verifiers would require a different security argument.

The [calibration code](../qpv/policies.py) uses a nominal prior weight of 15 million on the tuned arms. It rounds individual cells to integers. Across the 429 surviving nonzero prior vectors the totals range from 14,999,999 to 15,000,004. Exactly 27 total 15 million. The two reference arms use no prior. All decisions use the actual integers in the plan.

## All 144 enrollments

The table uses the 141st order statistic, the first to attain 97.725% in this sample. The possible and certain times include the monotone and UTC readings widened by one millisecond and 100 parts per million. Rank the two ends separately. All table bounds round outward to milliseconds. A known timeout takes infinite time to acceptance. An interruption contributes the interval from zero to infinity on every arm. No known or missing job leaves the denominator.

| Method | Checked crossings | Timeouts | Missing | Empirical target, s | Reference time minus tuned average time, s |
|---|---:|---:|---:|---:|---:|
| Reconstructed mandatory endpoint | 141 | 1 | 2 | [248.380, 253.977] | [90.256, 103.761] |
| Same reference with valid stops | 141 | 1 | 2 | [223.153, 227.232] | [65.029, 77.015] |
| Calibrated common disagreement | 142 | 0 | 2 | [185.940, 191.273] | [27.816, 41.056] |
| Tuned average | 142 | 0 | 2 | [150.216, 158.124] | — |
| Locked initial choice | 142 | 0 | 2 | [149.868, 157.703] | [−8.256, 7.487] |

The right column subtracts **marginal target times**. A separate count asks for a 42 s lead on the *same input* with both methods crossing. The tuned average met that condition relative to the stopped reconstruction on 141 inputs even at the unfavorable ends of the clock ranges. The two missing inputs leave 141 to 143 such cases. The request at index 136 accounts for both timeouts. The archives retain no receipts for interrupted index 68 and four for interrupted index 75. The four cannot improve any reported comparison. Across complete groups there was no calibration fallback.

The 42 s comparison is descriptive and separate from the [model calculation for different scores](paired-lead.md). Among the 142 complete inputs, intervals for the paired wall time favor retuning on 67 and locking on 69. The remaining six overlap.

## Why the result is inconclusive

The prespecified joint event requires the average by 190 s and both references by 360 s. There were 141 certain successes, short of the required 144. Either reference could be early by 195 s in 117 cases, including both interruptions. With the fixed bets, the simultaneous one-sided 95% limits on the respective averages of the [conditional probabilities](conditional-monitors.md) were **at least 0.899952** and **at most 0.945981**. The lower limit fails the 0.97725 requirement. The strong observed separation and the separate common-input count do not repair this failure. These statements describe this ordered workload under the timing assumptions. The finite-sample success rate cannot establish future laboratory success or bound false acceptance.

Even imputing both interrupted requests as joint successes gives 143 successes and a lower limit of only 0.951342 after outward rounding. The known timeout alone prevents qualification. This sensitivity calculation does not replace the registered treatment of missing records.

## Overlap and cold costs

Mean wall seconds over all 142 complete requests, including finite delivery of timeout decisions, are shown to four decimals. The first five columns partition elapsed time. Rounding can affect the last digit. Exit lag starts after receipt. CPU is a separate process accounting measure.

| Method | Launch and import | History, fit and registration | Through last release | Last transfer | Finish and deliver | Total | Exit lag | CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Endpoint | 2.0410 | .4401 | 240.0270 | .0134 | .0644 | 242.5859 | .4518 | 2.4643 |
| Stopped | 2.1093 | .4679 | 179.7664 | .0109 | .0879 | 182.4425 | .4397 | 1.9241 |
| Common | 2.0646 | .4789 | 144.5693 | .0097 | .1088 | 147.2312 | .4596 | 1.6275 |
| Average | 2.0638 | .4794 | 115.5340 | .0096 | .1034 | 118.1903 | .5362 | 1.3625 |
| Locked | 1.9889 | .4897 | 115.5340 | .0166 | .0988 | 118.1279 | .5470 | 1.3492 |

The controller starts the release clock at receipt of each registered plan. The release column is the number of one-second packets plus one 27 ms link offset. Earlier reads, scoring and checking may overlap it. The last transfer includes delays from its release until its read. Finishing includes any remaining check, publication and receipt. The independent checker reads the spooled prefix. Preparing the simulated source, maintaining a trusted registry outside the machine and establishing real light-cone bounds are outside this clock.

A *projection* of 600 s of fresh history preceding launch moves the tuned target interval to [750.216, 758.124] s. Allowing imports to overlap history, holding each subsequent duration and input fixed, gives [749.205, 755.811] s. Reusing one ready history across requests amortizes its cost but may change calibration quality. A [separate study](cold-design.md) puts the history inside the measured wait.

If one acquisition supplies the identical history for m requests, the allocated acquisition cost is 600/m s each, for example 6 s at m = 100. The elapsed service clock of a request that arrives after preparation contains no such wait. Neither calculation accounts for staleness.

## Rebuild a crossing and a timeout

From the repository root, check the [sealed receipts](../results/paired-requests.json.gz) with the standard library. For source regeneration use Python 3.12 with NumPy 2.3.5 and a fresh output directory.

```sh
python3 -I scripts/paired_audit.py results/paired-requests.json.gz
python3 -I scripts/paired_audit.py results/paired-requests.json.gz \
  --index 136 --export build/paired-136
```

Add `--regenerate` to rebuild the full set. The [registered menus](../results/clock-plans.json.gz) preserve the exact integer plans for all 714 surviving receipts. They were regenerated from the distinct histories and reconciled against the original plan hashes. An exact match of commitments checks the reconstruction. Replaying the inputs cannot repeat a clock reading, authenticate the host or establish a physical speedup.

To export every unconditional acceptance curve from these receipts alone, use a fresh CSV path in `build/`. At any deadline take the last row for that arm at or before the deadline. The following also checks the count with a 42 s lead.

```sh
python3 -I - <<'PY'
import csv, sys
sys.path.insert(0, ".")
from scripts import paired_audit as audit, paired_stats as s
from pathlib import Path
rows = audit.read_archive(Path("results/paired-requests.json.gz"))
audit.analyze(rows)
r = rows["records"]
lead = sum(s.acceptance(x, s.STOP)[0] - s.acceptance(x, s.CANDIDATE)[1]
           >= 42 * s.NS for x in r if not x.get("interrupted")
           and all(s.acceptance(x, a)[1] is not None for a in (s.STOP, s.CANDIDATE)))
print("Certain joint crossings at least 42 seconds apart", lead)
with open("build/paired-steps.csv", "x") as f:
    w = csv.writer(f)
    w.writerow(["arm", "elapsed_ns", "certain", "possible", "enrolled"])
    for arm in s.ARMS:
        t = [s.acceptance(x, arm) for x in r]
        for d in sorted({0} | {v for p in t for v in p if v is not None}):
            w.writerow([arm, d, sum(h is not None and h <= d for _, h in t),
                        sum(l is not None and l <= d for l, _ in t), len(t)])
PY
```
