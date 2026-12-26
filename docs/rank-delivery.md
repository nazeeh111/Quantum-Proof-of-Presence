# When a setting bet can shorten checked delivery

**A projection.** On the [illustrative service profile](../math/delivery-example.json), a ten-pair procedure with 22 reserve bits and a 143.30 s look has a cold target-time advantage of at least **1.488788 s** over the ordinary one-second stopped version of the same fixed score. After changing the law and allowing service failures, the probability lower bound exceeds the target by only **573 parts per billion**. The measured host has no certified service envelope. These figures do not describe its performance.

```sh
./delivery-check --settings
./delivery-check --settings --rank-extra-ms 1589
./delivery-check --settings math/delivery-example.json --json
```

Use a local copy of the [profile format](delivery.md#how-to-specify-a-service-envelope) to examine other caps. The script checks the [calculation](../results/rank-delivery.json) with exact integer times and outward probability rounding. Run `./power-check` for the earlier analytical premises. A deployment needs independent measurements or justified bounds on the specified delays.

## Four ways a favorable calculation could fail

1. **Near-threshold probabilities.** The [first-slot results](rank-budget.md) use the exact independent law P. Here allow a cumulative conditional chi-square cost of at most 3 × 10⁻⁸ along each path as in the [change-of-law proof](law-link.md). This budget covers the stated ideal row normalization and sampling alternatives. Whether a laboratory fits the budget is unknown. Its value does not modify the null or the resource allowance.
2. **A missed delivery deadline.** Given a changed-law deployment, allow the entire service to depart from the input and time assumptions with probability δ ≤ 0.00005. Include every exception across the job. These events may depend on the measurements. Subtract δ from the timely-acceptance bound, and add δ to the bound on an early arrival. Neither clock conditioning nor dropping timeouts is allowed.
3. **A late checker.** The projected implementation reads the growing files during acquisition. Running the checker after the producer finishes gives an upper cap of 156.117709 s for the cold 143.30 s case and would prove no lead. Waiting to acquire an entire optical file also changes the release law. The [signed calendar](beacon-clock.md) shows the scale of that problem on another instrument.
4. **A different procedure.** The comparator is the fixed averaged score with one-second stops. The candidate has no earlier looks and keeps its actual loss on continuation. Both use a single 2⁻⁶⁴ attempt, 480 units of total conditional standard robustness, the fixed table, same fresh settings, geometry, timing trust and optical window. Neither needs a fresh calibration sample. The 143.30 s case uses the lowest reserve tested for this comparison. Timing claims do not transfer to an arbitrary predictor or to the published apparatus.

## Acquisition and service margins

For any permitted law, the first possible target in the [one-look class](rank-budget.md) lies in **(143.260, 143.300] s** if the terminal multiplier may be any nonnegative value. Requiring a one-eighth floor puts it in **(143.370, 143.400] s**. The continuous uniform comparison bounds all suffix lengths together, granting every slot to the ordinary score before the terminal bet. Its two upper powers, including the law change, are 0.977225376 and 0.977232803 respectively. The earlier through-139-second bound after the same change is 0.977217618. The right endpoints use the finite ten-pair grid.

| Loss factor | Look | Lower under P | With the changed law | With service exceptions too | Max δ in ppb for both services |
|---|---:|---:|---:|---:|---:|
| 2⁻²² | 143.300 s | .977326357 | .977300573 | .977250573 | 50,573 |
| 1/8 | 143.400 s | .977302069 | .977276272 | .977226272 | 26,272 |
| 1/8 | 143.420 s | .977365379 | .977339617 | .977289617 | 89,617 |

The reference has changed-law power at most 0.977064456 by 144 s and at least 0.977411037 by 145 s. For each row the maximum integer δ in parts per billion is the minimum of three limits. Keep the candidate and reference lower bounds at or above 0.97725 and the reference upper bound strictly below it. At 143.400 s the probability condition fails at δ = 0.00005 even with instantaneous extra processing.

| Look | Cold upper cap | Warm upper cap | Cold lead bound | Warm lead bound |
|---|---:|---:|---:|---:|
| 143.300 s | 148.538208 s | 143.593208 s | 1.488788 s | 1.533788 s |
| 143.400 s | 148.645958 s | 143.700958 s | Inconclusive | Inconclusive |
| 143.420 s | 148.667508 s | 143.722508 s | 1.359488 s | 1.404488 s |

Each cap describes completing the first look on a good execution. Only the positive rows bound the time to 97.725% acceptance under all these assumptions. The reference target lies in [150.026995, 150.190499] s cold and [145.126995, 145.245499] s warm. The code subtracts the unrounded integer bounds. The result is a difference between quantiles. An individual lead would need a [separate joint argument](paired-lead.md).

## How the streams overlap

Run the [issuer](../scripts/setting.py) with an externally pinned plan and a protected attempt register. It allocates the one permitted attempt, starts an isolated [checker](../setting_check.py), then opens the input. The stage cap for startup must include interpreter launch, validation and process creation. For the ten-pair 143.30 s example, the ordinary data occupy 143 full packets and one 74,990-slot packet. The last packet holds just the ten reserved slots. The issuer selects the winning count before requesting those bytes.

A single byte of value 1 follows each flush of both append-only files. The checker uses this signal solely to wait for a completed frame. It derives its own size and cutoff and reads all bytes from the original files. No count, digest or eligibility decision is taken from the signal. Candidate closure precedes pipe EOF. The checker rejects an unannounced or duplicate frame, a changed raw record, wrong size, wrong commitment or wrong decision. A certificate becomes visible under the published name only after a successful child exit and exact comparison with the pending bytes. The result assumes immutable earlier bytes and private storage. The final independent file check without `--follow` needs no signaling pipe.

Use each actual packet width in the [two-stage recurrence](delivery.md), including the final partial packet and the ten-slot suffix. Acquisition readiness is the later of detector readiness and completion of score preparation and reservation. Include clock offset, elapsed drift, latest gate, buffering, transfer and demand waits. Each stage starts when both input and the previous job on that stage are ready. The example adds 100 ms total for all extra work across both stages including choosing and checking the cutoff, notification and closure beyond the baseline profile. Each additional delay raises the overall bound by at most its duration, since taking a maximum cannot magnify a delay. The extra amount can be distributed arbitrarily. A slower transport path must be charged as well.

For the first row the largest combined extra cost giving a strict cold lead in this calculation is 1,588,788,567,899 ps. One more picosecond permits equality. The [tests](../tests/test_rank_delivery.py) expand all paths through the service stages, including the path where checker startup dominates. The [process tests](../tests/test_follow_settings.py) cover growing input, framing, independent rejection, publication and spent attempts.

## Replay a planned decision

```sh
./replay --settings --pairs 10 --reserve-bits 22 --early-slots 35825000 --sample 0
./replay --settings --pairs 10 --early-slots 35855000 --source raw
```

The first command requires NumPy 2.3.5. The second requires the [pinned signed Colorado recording](beacon.md) and the signature dependencies. The clocks are excluded from these checks. A different look changes the plan and therefore requires a new registration. Never rescan a live transcript for a favorable first look. The replay examples neither replace an earlier outcome nor enter any measured study.
