# Reproduce and audit

## Broadcasts with memory

Open the [standalone timing explorer](../output/broadcast.html) locally. It contains aggregated times and digests for 320 software requests, 72 simulated acquisition curves and ten curves from a separate paired experiment. It never loads raw recordings. **Previous** and **Next** go to exact crossing times. When times tie the entire jump counts. Inspect the request at upper rank 313 or the request with the narrowest lead, then run the in-memory replay in a clean checkout. Expand **Export and check separately** for the two standalone commands.

Use `python3 -IBS scripts/broadcast_explorer.py --check --node` to rebuild the page in memory and exercise its controls, including nanosecond boundaries. Omit `--node` on a Python-only host to allow skipping the JavaScript test. Use `python3 -IBS scripts/compile_paper.py broadcast-memory --verify` to compile the [bundled source](../output/broadcast-memory-source.zip) and compare the [paper](../output/pdf/broadcast-memory.pdf) byte for byte with the distributed build. The builder uses pdfLaTeX and Latin Modern. The numerical table and plot audit alone needs only `python3 -IBS scripts/broadcast_paper.py`.

Use `./broadcast-check` for a single offline check of the broadcast results, including the [paired visibility study](visibility.md), masked pilot, clock records and independent decision replay. With NumPy 2.3.5 and a C compiler, `./broadcast-check --full` also regenerates all 42.24 billion simulated slots across both experiments. This can take hours. It never launches the measured service calendar.

Run `./memory-check --replay 10000` for a [checked primary prefix](broadcast.md) without third-party dependencies. Use `./memory-check --all-prefixes --full` for all checked prefixes and a second, complete generation of every registered history. The latter needs NumPy 2.3.5 and a C compiler. It rechecks the timed archive without launching a new timed job. Use `./channel learn --demo` to audit the separate pilot transfer example and `./channel portfolio --demo` to check the five-family design.

### Pilot access and request costs

Use `./pilot-bits adaptive --price 50 --simulate normal` for the checked [adaptive query example](adaptive-pilot.md) without storing the prefix. The default broadcast audit uses the no-prior variant, `./pilot-bits adaptive --minimax --price 50 --simulate normal`. Both commands include an independent recomputation of the schedule costs and the scored prefix. Use `python3 -IBS scripts/query_paper.py` to regenerate the four policies, compare all survival probabilities between two calculations, audit the figure and recompute the full cost table. The table check includes a changed workload, the unknown-workload optimum, and adjacent prices at both one-batch transitions. Use `python3 -IBS scripts/compile_paper.py pilot-access --verify` to compile the [LaTeX bundle](../output/pilot-access-source.zip) and check the bytes against the [nine-page paper](../output/pdf/pilot-access.pdf).

## Check original recordings without expanded slot files

On a POSIX system with `/dev/stdin`, run the following command from a checkout with local copies. Supply at least one input and give each flag only once. The program never downloads a missing recording or starts a timing experiment.

~~~sh
./audit --recordings --colorado raw --march raw/midas-2017 --workbook raw/fig4.xlsx --node
~~~

* **Colorado** uses the five compressed rounds under `curby/` and their [signed records](beacon.md) under `beacon/`. It checks 27 signatures and all five commitments, fits from the first round and reconstructs the remaining four rounds. All five score rules and the zero-output timeout are checked, along with the identities and timing summary of [2,048 archived deliveries](ingest-results.md).
* **March 2017** uses the [fourteen NIST binaries and checksum files](march2017-results.md#file-custody-and-decoding). The reader checks the first four development files, then fits from the first five million trials of the reserved files and verifies the result against the frozen fit. It applies the five rules to the remaining 55,110,210 slots, including the shorter terminal packet.
* **Workbook** rechecks [335 endpoint decisions](endpoints.md) using the original XML decimal scores. Workbook-only mode needs just Python 3.10+ and omits `--node`.

For either recording use Python with NumPy 2.3.5. Colorado also needs cryptography. The optional `--node` adds independent JavaScript decoding of the original files and a second certificate reader using Node 18+. Both full recordings are two-party controls. They use synthetic challenge shares and one copied return. None supplies the [2024 position trials](nist-2024.md).

### Storage and checks

The [recording audit](../scripts/recording_audit.py) processes one source at a time. It keeps converted packets in RAM and sends each reader only the bytes through that rule's stopping point. The charge stays at 480 units through every prefix. A complete source audit still decodes the suffix for the endpoint rule and checks every packet commitment. No score can use the unseen suffix for selection.

The ordinary [signed export](ingest-results.md#reproduce) can write two 60,000,000-byte slot files. The [March export](march2017-results.md#reproduction) can write another 55,110,210 bytes. This audit avoids those **175,110,210 bytes** of expanded files. That number excludes input files and metadata. It keeps up to 120 million bytes of converted packets in memory for Colorado, plus source decoding buffers, arrays and runtime overhead. Short plans, count traces and certificates use a private temporary directory under `build/`. Successful exit requires their removal. Some hosts may leave empty directories. The final report goes to standard output. Use the export commands if you want persistent copies.

On the supplied recordings the two readers reproduced ten crossings and the timeout. The March fitted average stopped at 29,750,000 trials and the early-stopped reference at 37,000,000. The fixed average stopped at the same point as the adaptive average. These are pathwise results. They cannot establish a population success rate, a security bound or a live speedup.

## Compact offline audit

Run `./audit --compact` from the project root with standard-library Python 3.10+ on POSIX. This mode never installs a dependency or downloads data. The only retained experiment output is the small [replay](../README.md#replay-a-decision) directory printed as `Artifacts`. It used 64 KiB on the test Mac. Temporary certificates are removed on normal exit. File allocation varies by system.

Add `--node` for a second independent certificate reader and tests of the explorer controls with Node 18+. With the [original Figure 4 workbook](provenance.md) already present, run

```sh
./audit --compact --node --workbook raw/fig4.xlsx
```

The optional workbook check verifies the file digest and recomputes all 335 labels using the stored decimal scores. Omitting it skips this check. The two demo crossings and [example region](region.md) use public inputs. The five [March 2017 decisions](march2017-results.md) use released packet counts. This avoids expanding the original 179 million records. It cannot verify the mapping from raw trials to counts.

The [compact reader](../scripts/compact_audit.py) rebuilds both the delivery and broadcast explorers in memory and compares their bytes. It also checks the broadcast witnesses, paired results, clock curve and sample stopping decisions. Full broadcast regeneration remains a separate, opt-in command. The [original 15 panels](checking-times.md) use independently recomputed receipt curves and the pinned summaries for the statistical decisions. For the [three March calendars](march-supplement.md), a separate reader recomputes the decisions and one-second bands. A second calculation adds a possible acceptance at each interval's lower end and a certain acceptance at its upper end. An interrupted group contributes only a possible acceptance from time zero. A checked timeout never contributes an acceptance. Both stay in the denominator. A successful audit preserves all three failed tests, including **392 qualified groups out of 396** when 393 were required.

The audit also recomputes the [projections](service-transfer.md) and 270 adverse assignments from the saved simulation and service records, checks the proof inventory and compares all six LaTeX archives with their sources. To regenerate the simulated days use `./transfer-check --full`. The [extended checks](#combined-verification) include proof compilation, raw synthetic prefixes and PDF builds. Physical clocks, isolation, setting freshness, the resource bound and completeness of the job record still require independent evidence.

## Commands by scope

| Command | Scope |
|---|---|
| `./transfer-check` | Recheck all [6,144 fresh simulated days](service-transfer.md) using their saved stopping records. Add `--full` for complete regeneration with Python 3.12 and NumPy 2.3.5. |
| `python3 -I scripts/delay_figure.py --check` | Rebuild the [static delay chart](../output/service-delay.html) from the simulation and archived service clocks. |
| `./transfer-check --delay-stress` | Invert the same paired target under 21 service delay assumptions. `--budget 1000000000` instead reports cost multipliers for a one-second lead. |
| `python3 -I scripts/march_ledger.py --all` | Rebuild all three March clock comparisons, including the [396-group test](triple-results.md). Add `--csv seconds.csv` for the one-second uncertainty bands. |
| `python3 -I scripts/march_ledger.py --study native-rate` | Verify all [140 assignments at 100 kHz](native-rate-results.md), including three interruptions. |
| `./clock-check` | Check the [18 measured panels](checking-times.md) and the [offline explorer](../output/delivery.html). Add `--csv steps.csv` to export the empirical acceptance steps. |
| `python3 -I scripts/receipt_clocks.py --sensitivity` | Independently recompute the 44,971 steps directly from the receipt clocks, including the [clock discrepancy diagnostic](checking-times.md). |
| `./eth-check` | Check all 100 ETH replay decisions and both Bell statistics. The [guide](eth-results.md) gives the private original-data check. |
| `python3 -I scripts/eth_calendar.py` | Check 320 measured ETH receipts. Add `--csv build/eth-delivery.csv` to export curves. |
| `python3 -I scripts/eth_ledger.py` | Independently recompute ETH timing brackets, ranks, margins and the leave-one-out sensitivity. |
| `python3 -I scripts/nist_columns.py --blind` | Check [both formerly blind 2015 files](blind-results.md). With h5py and NumPy add `--source raw/optical-2015` to regenerate the counts. |
| `./calendar-check --full` | Recompute [fixed inspection lengths](calendar-risk.md) with a C11 compiler and NumPy. Use `./scripts/calendar_paper.sh --verify` to rebuild the bundled derivation. |
| `./finish-check --full` | Derive [5,433 and 5,434](finish.md) by backward and forward recursions and check five tagged controls. |
| `./peak-check` | Regenerate the [5,406-slot limit](peak-tail.md) with a C11 compiler. Add `--full` for a separate implementation, or use `--weights` for the fast standard-library check of 4,581 actions. |
| `./mark-check` | Regenerate the [5,372-slot impossibility result](conditional-marks.md) with a C11 compiler. Add `--full` for independent propagation in Python. |
| `./stake-check --full` | Verify the [finite charge and predictable stakes](adaptive-stakes.md) by two recursions. Use `--export build/stakes` for independent raw checks. |
| `python3 -I scripts/stream_replay.py --source raw` | [Checked return with standard input still open](laboratory.md#test-a-live-input-pipe-with-recorded-bytes), using the signed Colorado transfer. |
| `./stream --help` | [Stream a registered plan](laboratory.md#stream-one-registered-attempt) with an independent pin, one attempt register and a separate checker. |
| `./port-check` | Ordered return ports, 32 orientation witnesses, two synthetic decisions and finite deadline bounds. Add `--march FILE` for the [recorded control](ports.md). |
| `./advance-power-check --full` | Paired delivery bounds under stated law and service assumptions, including the failed ablation |
| `python3 -I scripts/witness_demo.py --variant all` | Six externally checked synthetic histories including setting and variable-stake policies, using disposable keys, NumPy and cryptography |
| `./replay` | Two offline prefix decisions with positive and negative checks |
| `python3 -I scripts/job_demo.py` | Synthetic registered job with an abandonment, a timeout and an independently checked crossing on POSIX |
| `./replay --node` | Require both independent checkers on the same two fresh replays and altered allowances |
| `python3 -I scripts/march_ledger.py --study paired-delivery` | Independently audit the [280 paired requests](paired-delivery-results.md), including the failed stopping test. Add `--csv NEW_FILE` for one-second counts and simultaneous sensitivity bands. |
| `./arrival-check` | Recompute the [measured cold leads](march-delivery.md) and independently check all 149 retained receipt timelines. |
| `./advance-check` | Check the [614-slot sharp control](advance.md) and all 15 count-based ranges. Add `--source raw --node` for [raw replay](advance-results.md). |
| `./delivery-check --late` | Recompute [143-second success and service bounds](late-grid.md) under the specified model. The exact calculation and example inputs are listed in [the manifest](../data/late-proof.sha256). |
| `./replay --settings --late-ms 100 --control recover` | Use ten setting pairs after the ordinary looks and check recovery at exactly the final threshold. Replace `recover` by `timeout` for one tick short. |
| `./replay --settings --pairs 10` | Reproduce the [ten-pair boundary case](rank-budget.md#recheck-and-replay) and check the growing raw prefix independently |
| `./delivery-check --settings` | Project cold and ready [service bounds](rank-delivery.md), including a negative comparison |
| `./feedback-check` | Matched conditional analytical deadlines for predictable interruptions and the hypothetical service envelope |
| `./outage-check` | [Worst-case deadlines](outages.md) with no trigger, the missed peak bound and a checker service limit for all 76 outage caps |
| `python3 -I scripts/host_limit.py --check` | Test the example's timing assumptions against every retained read mark across the 24 launches |
| `./region-check --demo` | Check a real two-party example and compute a tight transverse bound for the illustrative geometry |
| `./audit --resume RUN --workers 4` | Rebuild the study with checked, reusable offline batches |
| `./audit --status RUN` | Read and revalidate an existing checkpoint without starting work |
| `./audit` | Scientific reproduction, both replays, exact bounds, artifact checks, 156 independently checked model decisions and the full receipt summary |
| `./audit --full --workers 4` | Also regenerate the main and supplementary simulations, verify all four timed decisions and independently replay all 180,224 policy outcomes. Supports the original input options below. |
| `python3 -I scripts/all_certificates.py --batch 0` | Check the first batch of 416 simulated outcomes with NumPy installed. Omit `--batch 0` for all 512 batches. |
| `./reproduce` | Frozen input hashes, tests, fits, geometry, secondary replay and analysis from aggregate and model records |
| `./reproduce --full --workers 4` | Also regenerate development and held-out streams and compare all decisions and curves |
| `./reproduce --full --source DIR --workers 4` | Additionally decode the publisher workbook and five original beacon binaries from [verified paths](provenance.md). Add `--fetch` to try the public hosts. |
| `python3 -I scripts/verify_diagonal.py` and `python3 -I scripts/vertices.py` | Check the additional exact bounds by separate routes |
| `./power-check` | Reproduce the finite-model bounds, design search, feedback guarantees and local decompositions using only the standard library |
| `python3 scripts/report.py` | Generate the offline report from stored curve points |
| `./scripts/paper.sh` | Regenerate the tables and vector figure, bundle the source and compile the extracted bundle with pdfLaTeX |

Provide the original workbook, beacon files, four [arXiv plots](figures.md) and optional [publisher supplement](provenance.md#version-of-record) together for a single source-level run with `./audit --full --workers 4 --source DIR`. Use `--fetch` to try to download missing files. The supplement comparison needs pypdf 6.21.4 to check individual digits. A [signed beacon check](beacon.md) additionally needs the beacon metadata and the optional cryptography package. Without original inputs the default run checks stored summaries and derived counts.

The full audit also regenerates the 6,144 independent days in the service projection, the separate 4,096-job validation sample and the paced tape. The projection is repeated from the first day in a full or resumed audit. Its deterministic seeds preserve the original sample. It checks the saved observations and replays the four decisions without imposing delays. To remeasure the host run `python3 scripts/paced.py build/new-clock.json`. The complete paced run takes roughly an hour here.

The scientific pipeline uses NumPy 2.3.5. Use Python 3.12 and set `PYTHON` to a compatible interpreter for an offline run. Otherwise the script tries to install the pin under `build/`. A full run can take hours. Set `VALIDATION_WORKERS=4` to use four workers in the additional replication and certificate checks. Measurements vary by host. Raw publisher and laboratory files, credentials and scratch outputs are excluded.

[Chronological reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/2263be02366a2c7b0d1978ddee78092ef5630efa) · [Secondary reservation](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/1f59bcc2decbe81c4b58230bebcd31302d5e8727) · [Policy and analysis freeze](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/f296a967d420f23ac168f642a4abb4efbfd713eb)

## Additional decision schedules and delivery

`./look-replay --node` checks [four alternatives](look-replay.md) from ordered aggregate counts with Python and JavaScript. Supply `--source DIR` for a NumPy rederivation from four public files. The five-file cross-check with Node also reconstructs every new boundary. The [design](look-transfer-design.md) was committed after earlier one-second analyses and before extracting these finer bins.

`./delivery-check --json` verifies the first-passage calculations and propagates the [example service bounds](delivery.md). This is a conditional calculation with no inference from recorded wall clocks. Both `./power-check` and `./audit` reproduce the example. See the [separate unpaced time-tag comparison](decoder-results.md) for timing receipts and a command to regenerate both synthetic inputs and rerun both producers.

Run `./honest-check --check` to recalculate the [historical sensitivity ranges and required sample sizes](honest.md). Run `./honest-check --demo` for the separate manufactured paired-job experiment. With the optional signature package installed, `python3 -I scripts/witness_demo.py` exercises the [signed witness interface](witness.md) with a temporary in-memory key. Neither command obtains new laboratory measurements.

## Resume an offline validation run

Set `PYTHON` to an interpreter with the pinned NumPy if you already have one. Choose a name beginning with an ASCII letter or digit. Use at most 64 letters, digits, underscores and hyphens. Run the first command again after an interruption.

```sh
./audit --resume study1 --workers 4
./audit --status study1
```

The normal front-end checks run again each time. [The recovery code](../scripts/resume.py) stores expensive work in `build/audit-study1`. A single-writer lock excludes conflicting writers. Completed batch files are flushed and replaced atomically. A status check reopens the retained files and can run during a computation. It reads a snapshot. An incomplete snapshot is not a completion receipt.

| Stage | Batches | Evidence checked |
|---|---:|---|
| Development | 64 | Complete ordered training grids, selected settings and the retained tuning report |
| Evaluation | 384 | Each simulated day, every ordered output row and the full primary CSV |
| Replication | 256 | Blocks of independent jobs and the full replication CSV |
| Certificates | 512 | Each group of reconstructed decisions, the aggregate counts and the [complete receipt](../results/certificates.json) |

A batch binds its stage, position, canonical payload and the input and runtime fingerprint. The fingerprint covers the enrolled program and input versions, Python, NumPy, OS family and architecture. If any change, use a new name. A changed, misplaced or inconsistent record stops the run. Preserve the original directory for diagnosis. The completion record is written only after every comparison and a final check of the frozen inputs. Worker counts may change between launches.

To exercise an intentional pause with the pinned environment, run `python3 -I scripts/resume.py small --limit 3 --workers 2`, then `./audit --status small`. Continue with `./audit --resume small --workers 2`. The lower-level batch command alone skips the enclosing report and optional external source checks.

A trusted local cache saves computation. Its hashes do not prove that someone executed the declared code. For a new independent execution use `./audit --full` or a fresh run name. These files are never a laboratory checkpoint. An interrupted physical attempt stays spent. Use the [registration and failure rules](laboratory.md) before accepting any new trial data.

## Combined verification

With the extended environment installed, run the following command from the repository root.

~~~sh
./audit --all-checks --resume study1 --workers 4
~~~

Use a new run name for a fresh regeneration. Repeat the same invocation to check and reuse completed numerical batches. Omitting `--resume study1` selects the longer noncheckpointed `--full` path. Optional `--source DIR` also checks locally supplied [publisher and Colorado files](provenance.md). Without these, only their retained summaries, signatures of the synthetic control and public derived inputs are available. No signed external source proof can be reconstructed from a digest alone.

Use a POSIX host with Python 3.12, NumPy 2.3.5, Node 18 or newer, a C11 compiler named `cc`, the [Lean toolchain and locked mathlib](../formal/README.md), Git, and pdfLaTeX. The extended checks also use Python cryptography for the witness control and pypdf for the optional publisher supplement. The tested extra packages were cryptography 51.0.1, pypdf 6.21.4 and openpyxl 3.1.5. With the original workbook, the [exact decimal audit](endpoints.md#precision-of-the-published-classifications) uses the standard library. Openpyxl provides another independent reading. Set `PYTHON` to the interpreter in the prepared environment. The default numerical audit needs only NumPy beyond the standard library.

The extended command rechecks the [pinned study](reservation.md), validates the proof reports and invokes the kernel replay, verifies all six distributed TeX bundles, runs positive and negative controls in both checkers, replays the witnessed job, regenerates the paced inputs and checks the time-tag decoders. It recomputes **decisions**, never the numerical values of past hardware or operating system clocks. The extended command checks the archived broadcast studies and a replay. To regenerate the broadcast histories as well, run `./broadcast-check --full` separately. The tagged inputs need at least 5 GB of free temporary space in addition to the proof dependencies and simulation. Full computation can take hours. No registration messages leave the local control and no physical attempt is created.

`./scripts/paper.sh --verify` checks the exact ZIP entries against the project, compiles their bytes with shell escape disabled and compares the PDF without overwriting the distributed copy. This strict check depends on the TeX toolchain. The release uses pdfTeX 1.40.29 from TeX Live 2026. A different TeX distribution may render or encode a different PDF. The script leaves the comparison copy under `build/` if the bytes differ. Run `./scripts/paper.sh` without options to regenerate the bundle and PDF. Run `python3 -I formal/check.py --inventory` to compare inputs without a Lean installation. That check alone does not validate a proof.

### Optional cross-language evidence

With Node 18+ the unit suite also exercises the [independent inspector](inspector.md). Given the five original files the source-level audit separately reconstructs all 300 histograms from 75 million two-party slots in JavaScript. Skipping this optional path is reported. The HTML and README figure can be checked with `python3 -I scripts/inspector.py --check` and `node scripts/prefix_figure.cjs --check`.

The [paired timing design](cadence-design.md) uses a separate input stream and wall clock. The public [registration commit](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/79ce68b3d971fe2a764edef0c765527e44d2e193) precedes the full timing measurements. With NumPy 2.3.5 and Node available, use the following compact control. It synthesizes 500,000 fixed-width records, times both policies and checks both timeouts. A full timing run needs at least 5 GB of free scratch space.

```sh
python3 -I scripts/cadence.py --measure smoke --out build/short-cadence
python3 -I scripts/cadence.py --check build/short-cadence/timing.json.gz --replay
```

For actual timing replace `smoke` with `shared` while a four-worker replay is active, then `after` following its completion. Use separate directories. The program retains completed launches, rejects an unfinished launch for inspection and never replaces a measured timeout. The extra JavaScript comparison uses the original tag tape, independently of the checked spool. Its runtime is recorded separately from the two-process delivery time.

### Original launch chronology

The two [original timing archives](host-measurements.md) contain relative times and identifiers. We compared them with all original launch markers and the completion times of the 1,216 offline batches on this host. Run `python3 -I scripts/launch_order.py --check` to verify the [released summary](../results/launch-order.json) and archive identities. The relative file times are operator-reported. Only a custodian of the original directories, with their filesystem times preserved, can repeat the source comparison with `--source OFFLINE SHARED AFTER --check`. The bounds are rounded down to seconds relative to the completion file. The underlying count uses the unrounded interval from creating the launch marker until writing the result, including the retrospective audit. Copying inputs or timing new launches cannot reproduce those timestamps.

## Ordered return labels

The [31-page paper](../output/pdf/ordered-ports.pdf) proves the two-port characterization, fixed-score and switching deadlines, adaptive separations and a general converse. The [unbranded source bundle](../output/ordered-ports-source.zip) has one main file, all derivations, its vector figure and 24 references. Run `./scripts/port_paper.sh --verify` to extract the bundle, check every source, run pdfLaTeX three times without shell escape and compare the resulting bytes to the distributed PDF. All 31 pages were rendered and visually checked. The source and PDF contain no raw measurements. The paper has not been submitted.

## Timing the first block and certificate publication

The [registered loading comparison](readiness-design.md) uses the same three synthetic recordings as the historical cadence experiment and times new launches. The program keeps all request, access, read-return, frame-completion and pipe-flush marks. Each record includes the descriptor offset immediately after the read. It brackets publication around the local rename. The child process exit is measured separately.

~~~sh
python3 -I scripts/readiness.py --check results/readiness.json.gz
python3 -I scripts/startup_report.py --check
python3 -I scripts/readiness.py --check results/readiness.json.gz --replay
~~~

The first command recomputes comparisons and checks the launch order, read boundaries, complete stream identities and per-block clock conditions. The second independently reconstructs the timing table and graph. The third repeats both loading modes on new copies of the same three inputs, under the prepared environment for the combined verification. These untimed controls cannot replace the missing launch. It omits artificial delays and checks the entire consumed prefix against the original simulation bytes. It leaves the original measurements unchanged.

Use `python3 -I scripts/readiness.py --smoke` to run two short, paced timeout controls. For a new timed series see the [measurement protocol and recovery rules](readiness-design.md). Full launches on a busy host can take hours. Monitor free space for the source and spool. Unfinished measurements stay visible in their original directory and are never eligible for a replacement within the same series.

The retained [interruption record](../results/startup-interruption.json) identifies the 10,543 full frames left by the early launch of the second all-zero pair. The registered measurement ran in a clean checkout at [be793c0](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/be793c0458402ae175325842479c46bb7964b1c1). The host had rebooted when work resumed. We checked the ten completed launches against their markers, checked that no writer held the lock, sealed the unresolved start and continued with the last scheduled launch. No replacement was run. Eleven completed launches plus one incomplete row are retained.

Run `python3 -I scripts/interruption.py --replay` with NumPy 2.3.5 to regenerate just the 52,715,000-slot prefix and compare its raw and ordered frame digests. The script never completes an interrupted attempt or publishes a certificate. Use `--original DIRECTORY` instead to inspect retained original files in the measurement layout. The absence of a publication time cannot be resolved by generating new bytes.

## Shared settings

Run `./task-check` for the saved IBM summary, coding checks, exact behavior decompositions, finite power bounds, the link calculations, and four separate simulated decisions. This uses Python 3.10+ on a POSIX system. `./task-check --fetch --full` also retrieves the companion archive and the orientation example, verifies every member and row, sends all 173 signed decompositions through the independent reader and compiles the dense cross-check with a trusted C compiler supporting unsigned 128-bit arithmetic. The fetch uses the [source revision](task-design.md). No archive is redistributed. For local copies, specify `--source DIR/ibm` instead of `--fetch`. The optional `--scipy` performs a third MATLAB decode.

Use `python3 -I scripts/shared_robustness.py --width 237 --export signed237.json` to construct a new exact signed mixture. Supply it to `python3 -I width_check.py --mixture signed237.json`. A separate reader solves for the four parity masks and reconstructs the honest mass polynomial. Width 4,096, the exporter limit, also passed a full write and independent file read. The [frontier table](../results/task-frontier.json) records the last excluded task probability and signs of the two adjacent log margins at 26 widths. The first count left open by an upper bound alone is not an achieved deadline.

The [11-page paper on adaptive failure counts](../output/pdf/finite-delivery.pdf) derives the finite-horizon correction for fixed exposure. It gives a separate finite calculation at 97.725% success. Use `./scripts/calendar_paper.sh --verify` to compile the [source archive](../output/finite-delivery-source.zip) and match all inspected pages, including the two numerical tables.

For the [20-page paper](../output/pdf/shared-settings.pdf), `./scripts/task_paper.sh` constructs [the source archive](../output/shared-settings-source.zip), extracts all twelve files to a new directory and runs pdfLaTeX three times with shell escape disabled. `./scripts/task_paper.sh --verify` checks the exact columns against the arithmetic certificate, the figure against directed probability bounds, all source bytes against the bundle and the compiled PDF against the distributed copy. Use the same TeX environment as the main paper. All 20 pages of the distributed document were rendered and checked, including the compact support table and references. No paper has been submitted.
