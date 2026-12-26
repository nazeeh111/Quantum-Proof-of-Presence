# Extra looks before the reserved settings

**143 seconds of nominal acquisition suffice under the stated independent law.** Both schedules retain the full 480-unit standard-robustness charge, one 2⁻⁶⁴ attempt, the same Bell score and the same 60-million-slot geometry. The required honest success is 97.725%. The new calculation uses no hardware times or experimental outcomes.

| Decision rule | Ordinary looks before the rank | Lower bound at 143 s | With law change | With law change and service exceptions |
|---|---:|---:|---:|---:|
| Every 100 ms in the last six seconds | 61 | 0.977328091757 | 0.977302308 | 0.977252308 |
| Every 50 ms in the last six seconds | 121 | 0.977397713248 | 0.977371969 | 0.977321969 |

The [best single early look](rank-budget.md) with the same ordinary score and a fixed number of reserved pairs needs 35,818,981 observations. Adding decisions during the final six seconds saves 68,981 slots, or 275.924 ms. There is no claim that the new schedule is optimal. The [class bound](deadlines.md) shows that every calibrated common-disagreement policy in the comparison falls short through second 165. Its first possible integer deadline is therefore 166 or later. The difference in required integer deadlines is at least **23 seconds**. The new rule has within-second looks.

## What changes in the verifier

Use the [same fixed averaged score](../math/deadline.json). For either calendar the first eligible look is at slot 34,249,990, ten slots before second 137. Use increments of either 25,000 or 12,500 slots and stop at the first ordinary crossing, including at slot 35,749,990. With no crossing, commit to the winning count before requesting the ten reserved setting pairs. A rank below that cutoff pays the registered winning multiplier. An unfavorable rank with a nonzero cutoff leaves a fraction 2⁻²². A zero cutoff leaves capital unchanged. If the test misses at 35,750,000, keep all charges and the actual payout, resume ordinary scoring and check once at 60,000,000. No second attempt or retroactive selection is permitted.

The [issuer](../scripts/setting.py) and [standalone checker](../setting_check.py) agree on the strict `bell-xy/3` format. The plan commits to start, spacing, terminal slot, rank size, losing payout, survey, window, evidence type, risk and assumptions. The checker reconstructs the schedule, digests, stop, score, debit and physical enclosure from the original input. It refuses an extra record after an earlier hit and requires the ten raw slots when the terminal decision is reached. Full prefixes and one-byte notification barriers work as in the [previous implementation](rank-delivery.md). An independent registry and actual timing, freshness, resource and laboratory evidence are still required.

## Why both parts cannot simply be added

[Ramdas and Manole, Corollary 4.1.1](https://arxiv.org/pdf/2304.02611#page=10) already combine prior monitoring with terminal randomization. Here we bound finite power, charge the ten observations used for the randomizer and preserve capital for a later decision.

Continue a hypothetical independent tape past each earlier stop. Let S be the first ordinary log score, Y the subsequent ordinary sum, M its maximum including zero, and g the charged gate. Given the ordinary tape, the ten-pair test alone can succeed with conditional probability at most min(1, exp(S + Y − g)). Extra hits therefore have probability at least

> Pr(Y + E < g − S ≤ M), with E an independent mean-one exponential.

E is an integration device. The instrument needs no additional random draw. The interval is empty when E is at least the drawdown M − Y. Its mean width and the expected integral of a lower line for the prefix density are computed from joint maximum and drawdown moments. The [bivariate Spitzer identity](https://arxiv.org/pdf/1309.5928#page=5) and [cycle construction](https://arxiv.org/pdf/1011.3262#page=6) retain their dependence. The smooth density belongs to a finite-error approximation of a discrete distribution. The bound includes the error, trimming at both endpoints, both signs of the periodization error, truncated frequencies, arithmetic and grid effects. The [calculation](../scripts/late_grid.py) explicitly checks the prior terminal bound, uses four damped Fourier transforms and propagates directed moment intervals.

The terminal-only lower bound here is 0.976358489784. Added probability is at least 0.000969601973 or 0.001039223464 for 100 or 50 ms respectively. The [record](../results/late-grid.json) uses a 10¹² probability scale. The conditional soundness statement follows separately from [the resource and stopping argument](soundness.md) and the [reserved pair proof](setting-finish.md). Neither equality of the two replies nor the honest model is a premise of that argument.

## End-to-end bounds for a specified service

The [illustrative profile](../math/delivery-example.json) includes overlapping preparation, reservation and readiness, elapsed drift, gate times, transport, issuer and checker startup, both service queues and finalization. Charge 100 ms total extra processing, including the price calculation and all additional handoffs, across the entire path. The [calculation](../scripts/late_delivery.py) uses each actual width, including the 249,990-slot packet, the fine blocks and ten-slot rank. The two paths have 198 and 258 packets. Earlier stops can only shorten their deadlines. The projections use the [change-of-law hypothesis](law-link.md) with cap 3×10⁻⁸ and a separate whole-service exception probability of at most 0.00005 per method. The same success target must survive both deductions.

| Spacing | Start | Checked receipt by | Minimum lead over whole-second average | Over stopped reference | Over endpoint |
|---|---|---:|---:|---:|---:|
| 100 ms | Cold | 148.222711 s | 1.804285 s | 72.804285 s | 96.804285 s |
| 50 ms | Cold | 148.218836 s | 1.808160 s | 72.808160 s | 96.808160 s |
| 100 ms | Warm | 143.277711 s | 1.849285 s | 72.849285 s | 96.849285 s |
| 50 ms | Warm | 143.273836 s | 1.853160 s | 72.853160 s | 96.853160 s |

The [fixed comparators](matched-power.md) receive the same clocks, geometry, attempt and allowance. Score preparation uses fixed coefficients. There is no fresh training wait on any path. The columns compare marginal quantiles. They are not probabilities of a paired time advantage. The [full record](../results/late-delivery.json) also includes both common-score versions and the independent checker deferred until after input. In that deferred case the cold upper deadline exceeds 155 s for both new schedules. This calculation cannot guarantee a lead over the whole-second average then.

The 100 ms result has only 2,308 parts per billion above target after both charges. With an exception allowance of 52,309 parts per billion it no longer certifies the comparison. The 50 ms result can absorb up to 121,969 parts per billion. These service conditions have not been demonstrated by a laboratory. The probability of missing both the 143 s test and the final 240 s decision is at most 0.0000033 under the law change alone. That separate bound excludes service exceptions.

## Recheck from source

```sh
./delivery-check --late
./replay --settings --late-ms 50 --control grid
./replay --settings --late-ms 100 --control recover --export build/late-example
python3 -I setting_check.py build/late-example/checked/plan \
  build/late-example/checked/trace.jsonl build/late-example/checked/certificate.json \
  --raw build/late-example/checked/prefix.slots --exact-size --require-crossing \
  --pin 963fef49026bc83ea94425bc0b97fc5e3954b152c11d32798c72c708b8346aab
```

The command accepts a fresh destination. Both spacings exercise four 60-million-slot controls. The grid control stops at the second ordinary look, the win control uses the last winning rank, and recovery and timeout use the first losing rank. The last two end exactly at the charged gate and one tick below it. The inputs are intentionally biased controls. With NumPy 2.3.5, `--sample 0` instead gives a reproducible simulated tape. The 100 ms rule stopped on it at slot 35,374,990. With the original signed [secondary recording](beacon.md), `--source raw` exercises its transfer after data authentication. These replays test the interfaces. Neither an isolated example nor a timing projection measures the honest success rate of a deployed device.
