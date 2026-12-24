# Four ordered circuit lists

The [public archive](https://github.com/dorahacksglobal/quantum-randomness-generator/tree/d45624616a57a8b98da2ad85b4aa254855ce1202) contains **400,000 outcome pairs**, divided evenly among four setting files. It provides a useful transfer test for the checker. Its authors report running separate jobs on Rigetti Aspen-M-3. We did not run those jobs, obtain provider-signed logs, or establish the physical order of shots. These are two-party lists with no observed common setting sequence. The timing of a geographic position experiment cannot be inferred from these files.

All four Git object IDs, lengths, row counts and all 16 cells agree with the [notebook's four circuit results](https://github.com/dorahacksglobal/quantum-randomness-generator/blob/d45624616a57a8b98da2ad85b4aa254855ce1202/Rigetti_CHSH_pub.ipynb). On the original records the parity condition gives **321,455 wins**, or 0.8036375. The [README](https://github.com/dorahacksglobal/quantum-randomness-generator/blob/d45624616a57a8b98da2ad85b4aa254855ce1202/README.md#L126-L135) reverses the setting and outcome labels of the table. Reading its headings literally gives unequal totals across settings and 228,036 wins. We identified the conflict using the published notebook before reading the rows. The [frozen calculation](grouped-design.md) accounts for both interpretations. The table below tests the files in the order specified by the notebook. The aggregate table was already public.

We [reserved the chronological rows](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/c1f6bed5b385a6e988d6007adbe8ca7326613098) and [froze the analysis](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/4d452b2d944d6ca16c8deeae80b5047b510238df) before obtaining individual outcomes on 21 December 2026 UTC. Each of the four lists excludes 10,000 development rows. Every held-out batch uses a new 22,500 rows per setting. No record from one batch is reused in another. Repeated executions within a batch share its measurements.

## Scheduled slots on archived outcomes

Numbers are **slots**, with 500-slot looks through 60,000 and the full 480-unit charge rule. The first two columns are acceptance quantiles at 97.725% over hypothetical independent uniform choices of which queue to read next. Each request starts at the first row of each of the four lists for that batch. The probability law covers even schedules never simulated. The deadline difference contrasts marginal quantiles. The last column is a paired bound on the same schedule, with both tests required to accept.

| Batch and one-based rows in each list | Averaged | Setting-wise | Deadline difference | Paired lead |
|---|---:|---:|---:|---:|
| 1 · 10,001–32,500 | 12,000 | 15,500 | 3,500 | [1,500, 5,500] |
| 2 · 32,501–55,000 | 12,500 | 15,500 | 3,000 | [1,500, 4,500] |
| 3 · 55,001–77,500 | 14,000 | 19,000 | 5,000 | [1,500, 7,000] |
| 4 · 77,501–100,000 | 13,000 | [16,000, 16,500] | [3,000, 3,500] | [1,000, 5,500] |

All four paired intervals hold together with probability **at least 0.999803632** when applying a single ideal setting sequence to the four batches. For four distinct ideal schedules the union bound gives at least 0.999214528. The setting-wise mandatory endpoint hits the 97.725% target at exactly 60,000 in all four. Using the generic coupling bound on the constant extension alone saves exactly zero for this symmetric score. Only the additional average structure changes the charge. No increment, schedule, attempt allocation or physical premise changes between the two stopping tests.

The fourth interval is intentional. The registered lower bound for the setting-wise test at 16,000 is 0.952641294, and the union upper bound reaches one. An unsuccessful final look could follow a successful earlier look. A calculation on just this final number of wins cannot distinguish 16,000 from 16,500. This report preserves the [original registered output](../results/grouped.json) even if a later numerical refinement is possible.

## Reproduction

```sh
python3 -I scripts/grouped_bounds.py
python3 -I scripts/grouped_bounds.py --source raw/grouped --fetch
python3 -I scripts/grouped_bounds.py --source raw/grouped --example build/queue-example --batch 0
```

The first line checks arithmetic on the supplied supports and masses offline. The second verifies four pinned public files and reruns the probability bounds and all twelve example certificates. Omit `--fetch` with existing sources. The third command writes the plan, consumed prefix, trace and certificate under each arm in a new directory. A separate recording of the frozen pin is essential for use of a real service. To replay this particular archived example, use the plan hash already stored in the released results.

```sh
d=build/queue-example/averaged
python3 -I check.py "$d/plan" "$d/trace.jsonl" "$d/certificate.json" \
  --raw "$d/source.slots" --require-crossing \
  --pin be25dc8de644e56a67dbfb8805a1b5b718359061dcf4204e837167609cb13fdc
```

The example uses one deterministic schedule for all four batches. The averaged checks stop after 11,500, 12,000, 13,500 and 12,500 slots. The setting-wise checks use 15,500, 15,500, 18,500 and 16,000. The mandatory checks all use 60,000. Both Python and the separate JavaScript checker verified all twelve raw prefixes. This schedule is a software example. The probabilities above come from the finite count argument.

All services generate a hypothetical split and duplicate B. There is no position conclusion, fresh randomness claim or conclusion about future quantum success. Read the [service precommitment](grouped-service.md) for the separate elapsed-time experiment.

The [later joint calculation](grouped-joint.md) resolves the fourth quantile at 16,500 slots. The [elapsed-time experiment](grouped-timing.md) compares all three services and retains interruptions.
