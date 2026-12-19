# Reproduce and audit

| Command | Scope |
|---|---|
| `./replay` | Two offline prefix decisions with positive and negative checks |
| `python3 -I scripts/job_demo.py` | Synthetic registered job with an abandonment, a timeout and an independently checked crossing on POSIX |
| `./replay --node` | Require both independent checkers on the same two fresh replays and altered allowances |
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

The full audit also regenerates the separate 4,096-job validation sample and the paced tape. It checks the saved observations and replays the four decisions without imposing delays. To remeasure the host run `python3 scripts/paced.py build/new-clock.json`. The complete paced run takes roughly an hour here.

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

### Optional cross-language evidence

With Node 18+ the unit suite also exercises the [independent inspector](inspector.md). Given the five original files the source-level audit separately reconstructs all 300 histograms from 75 million two-party slots in JavaScript. Skipping this optional path is reported. The HTML and README figure can be checked with `python3 -I scripts/inspector.py --check` and `node scripts/prefix_figure.cjs --check`.

The [paired timing design](cadence-design.md) uses a separate input stream and wall clock. The public [registration commit](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/79ce68b3d971fe2a764edef0c765527e44d2e193) precedes the full timing measurements. With NumPy 2.3.5 and Node available, use the following compact control. It synthesizes 500,000 fixed-width records, times both policies and checks both timeouts. A full timing run needs at least 5 GB of free scratch space.

```sh
python3 -I scripts/cadence.py --measure smoke --out build/short-cadence
python3 -I scripts/cadence.py --check build/short-cadence/timing.json.gz --replay
```

For actual timing replace `smoke` with `shared` while a four-worker replay is active, then `after` following its completion. Use separate directories. The program retains completed launches, rejects an unfinished launch for inspection and never replaces a measured timeout. The extra JavaScript comparison uses the original tag tape, independently of the checked spool. Its runtime is recorded separately from the two-process delivery time.
