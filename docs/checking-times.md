# Checking the delivery evidence

The primary question is when the relying program has received a checked certificate. Crossing a statistical threshold, having all the needed data and completing the computation are separate events. The measurements use real elapsed time on an existing shared arm64 computer. The input is either a stored two-party recording or simulated trials. No new position experiment was run.

## Recheck without repeating the wait

Start with the [seven-study findings](measured-results.md). Save the [offline explorer](../output/delivery.html) and open it locally. Choose the workload and comparison, then move the time marker. The initial confidence scope uses one 5% error budget over 1,348 tests. Changing the scope leaves the 44,971 empirical steps unchanged. For long clock discrepancies, **Show full clock** expands the view. The denominator and timing uncertainty stay the same.

The closed March studies have their own [registered tests and separate clock analysis](march-supplement.md). In **Measured receipt**, choose one of the March workloads to inspect a nominal or imposed rate, paired margins, missing deliveries and costs. The shaded regions count receipts ranging from certain through possible. Changing the time marker cannot drop a failure.

In **Projected receipt**, compare a candidate with the stopped reference at an identical preparation convention. The shaded regions now show the range over assignments of delays to simulated days at each second. They do not describe clock discrepancies. The single missing delay stays at infinity even at zero cost. **Extra missing returns** removes the chosen number of fastest finite candidate receipts for a post-evaluation sensitivity check. The separate [static figure](../output/service-delay.html) shows how this changes the lead. Model limits cover sampling under the chosen day laws. The earlier costs are an assumption about service on a new input.

Use a POSIX system. The first two commands require Python 3.10+ and no third-party Python packages. Node 18+ enables a check of the offline controls. Run from the project root.

```sh
./clock-check
./clock-check --csv steps.csv
python3 -I scripts/receipt_clocks.py --sensitivity
```

For the CSV, choose a fresh file in an existing directory. It contains all 49,000 empirical steps from 18 measured panels. The seven-study family accounts for 44,971. The additional panels are `paired-delivery`, `native-rate` and `triples`. To export just the original family run `python3 -I scripts/measured.py --csv original.csv`. Projections and model curves are separate. Each row is an inclusive step at an integer nanosecond with the panel, method, counts of certain and possible acceptances, and number of enrollments. Find the last step at or before a desired deadline. The denominator never decreases. A plateau below one is intentional.

The receipt clock reader uses only the standard library to check the original seven-study family. It independently reads the compressed archives, takes the outer receipt for the cold grouped service and uses both elapsed clocks in each comparison. It evaluates the two cumulative counts by binary search at every distinct observed limit, checks their joint hash, and gives the [clock sensitivity](measured-results.md#how-fragile-are-the-clock-intervals) separately. This is an independent check of the timing arithmetic. Both readers trust the pinned recordings of the clocks.

With NumPy 2.3.5 and a Python installation capable of executing the pinned generators, rebuild a full simulated tape and replay the actual decision. Add `--node` with Node 18+ and `--both` with a trusted C11 compiler to check the consumed raw prefix three ways.

```sh
python3 -I scripts/receipts.py --index 0 --both --node
python3 -I scripts/receipts.py --fixed --index 0 --arm coupled --both --node
```

The first command uses the calibrated study. The second uses the fixed study. No elapsed time is simulated in the recheck. The new directory under `build/` contains the generated source, plan, trace and checked certificate. The calibrated example also stores the prior. Keep the registration pin printed from the study archive. The supplied tape has all 60 million slots. Only the requested prefix belongs in the certificate. Use the selected arm's subdirectory and the parent directory's `source.slots` file for a separate check.

```sh
python3 -I check.py "$arm/plan" "$arm/trace.jsonl" "$arm/certificate.json" \
  --pin "$pin" --raw "$tape" --require-crossing
```

For a timeout, omit `--require-crossing`. Never infer a pin by hashing the certificate under review. Here the pins refer to the original timed receipts. The corresponding repository revision is the root of trust for a public consistency check. The operator of a real service must establish its own independent registration and complete acquisition history.

```sh
./clock-check --full --refit --workers 4
```

This command checks every available synthetic receipt against the regenerated raw slots, using the independent [one-pass packed counter](packed-check.md) and the [mathematical checker](../check.py). It also uses all three readers for one complete example from each study. Pass `--node-all` to add the independent JavaScript reader for every generated receipt. That increases cost considerably. These are computational replays without sleeping or enrolling more requests. Set `PYTHON` if necessary. Numerical refitting can depend on the linear algebra libraries. Omitting `--refit` uses the original integer menus, all checked against the pre-release plan hashes in the enrollment records. A differing regenerated tape is always an error.

* The [delivery records](../data/measurements.sha256) preserve the per-block waits, committed prefix lengths and hashes. They include hardware-dependent measurements. Repeating a launch cannot reproduce its time. An offline audit can verify consistency and causal order of retained marks. A trusted clock is still necessary.
* `python3 -I scripts/measured.py --regenerate` regenerates every available decision using the original offline audit paths and compares the full [report](../results/measured.json). It does not require the C compiler. The original [calibrated audit](../scripts/paired_audit.py), [fixed audit](../scripts/fixed_audit.py) and [stored service audit](../scripts/service_study.py) independently enforce the frozen schedules. The first two have a separate control mode. The time measurements cannot be silently replaced by controls.
* Pass `--source DIR` to `./clock-check` for the additional [signed workload](beacon.md). With the two source subdirectories and cryptography installed this checks the 27 signatures, file identities, conversion, chronology and issued decisions. In full mode the distinct signed-transfer decisions and the all-zero setting control also get three raw checks. No original packets are bundled.
* With the four [additional archives](recorded.md), use `--extra DIR`, or place those files under the source directory's `extra` subdirectory. Without h5py the archive replay covers just the two spin records. Without the extra files the frozen summaries and sample-size bounds are checked. Retrieval is separate and optional.

## What each clock includes

**Paced streams.** Use the same controller origin across the arms of a request before process creation. Each arm reads the prior or fixed pin, prepares its own plan and spends its registered attempt. For the last consumed packet, denote its earliest permitted availability by A, controller request arrival by R, send start by S, final read by B, publication by P and receipt by T. Let O be acknowledgment of that arm's registration. The stored stage totals telescope exactly to T.

| Stage | Elapsed contribution |
|---|---|
| Imports and launch, prior or pin, score, registration and acknowledgment | O |
| Remaining time to the release | max(A−O,0) |
| Delay while waiting for a demand after eligibility | max(R−A,0) |
| Dispatch after both prerequisites | S−max(A,R) |
| Final packet transfer | B−S |
| Final processing, independent check and publication | P−B |
| Returning the complete certificate | T−P |

The release split is the number of complete one-second packets and one 27 ms imposed delay on the final packet. Earlier acquisition, transport, scoring and independent checking overlap. An earlier task that stalls the pipeline appears in the delay to demand or in later completion. Total producer and checker CPU time must never be added to T. The process-exit tail and the simulator's generation time are reported separately. For signed batch release use the original offsets from the common clock. The first signed batch is later than every registration acknowledgment in this replay.

**Stored input.** For the [packed study](service-design.md) the data are already available. Record interpreter startup, input handling, calibration and plan preparation, issuance with registry and checking, then receipt and process exit. Cold service redoes authentication of the archived source under the pinned keys, raw conversion and storage, and any candidate kernel build. Warm requests share these setup costs. The table of amortized overheads divides the one-time verification, conversion, storage and candidate build by the endpoint pair count, rounding upward in ns. It excludes the research-only control construction. Cold means a fresh process and service preparation. Operating-system cache contents are uncontrolled.

**A new calibration is a projection.** The calibrated simulation starts with an available prior and measures its use. Its 150 million ideal calibration slots would take 600 s at 250 kHz in the absence of outages. A serial preparation adds 600 s. If startup can overlap it until the import-complete mark I, add max(0,600 s−I). The sensitivity table propagates the elapsed-time brackets in opposite directions, assigning the single import mark the nominal 1 ms and 100 ppm margin. It preserves the supplied history, the original fitting workload and all later service intervals. It is not evidence that a real refresh, new challenges or calendar would retain that law.

## Interpreting the tests

All scheduled slots count. Incomplete requests contribute [0,∞] for every arm. Valid timeouts have finite processing cost and infinite acceptance time. The descriptive target time is the ceiling of 0.97725 times the total number of enrollments, taken as an order statistic of the lower and upper receipt times separately. Use opposite ends for differences. Per-pair service differences include timeouts in complete deliveries. A reported gain in time to **acceptance** always uses the full denominator.

The [calibrated](paired-design.md), [fixed](fixed-design.md) and [stored](service-design.md) studies prespecify their probability gates. The tested probabilities concern the average of the conditional receipt distributions given earlier resolved requests. The next machine and the next laboratory remain outside that claim. Each family has 95% simultaneous coverage. A union bound gives at least 85% coverage across all three families without independence. No bands on a displayed empirical step function should be interpreted as simultaneous confidence bands. The model panels instead give numerical probability enclosures [under the indicated laws](paired-lead.md).
