# Checking every simulated decision

The paired primary analysis and its separate replication used a batch implementation for speed. A post-evaluation audit asks whether the streaming verifier and the standalone checker reproduce each recorded outcome. The audit consumes no new data, changes no policy and has no role in calibrating or estimating success.

## Coverage

| Sample | Input streams | Policies per stream | Expected certificates |
|---|---:|---:|---:|
| Main evaluation | 2 arms × 3 models × 64 days × 32 jobs | 13 | 159,744 |
| Separate reference replication | 2 arms × 2,048 independent model days | 5 | 20,480 |

A certificate is an outcome for one policy on one stream. Policies within a job use the same underlying observations. Multiple certificates therefore do not create multiple independent observations. Re-evaluating them does not spend a real deployment's risk budget or justify choosing the best after testing.

The [audit program](../scripts/all_certificates.py) regenerates inputs and their calibration histories with the frozen model and plan constructors. It checks ordering, calibration fallback, time span and outage counts. In the separate replication it compares the calibration digest for each job. It streams the regenerated one-second histograms in order except for the minute-look policy, which sums each 60 consecutive histograms. No samples are drawn to replace timeouts.

For each policy the producer starts with its locally pinned plan, writes a trace as it consumes frames and emits a certificate. The audit calls the separate implementation in [check.py](../check.py) on the actual files. It then compares every trace histogram with the corresponding source prefix and every success time or timeout with its stored value. It counts changes of factor and compares them with all recorded primary change counts. The replication table did not record change counts. A short stream is an error here. The batch scoring function is never called. The standalone checker has no imports from the producer. For the large audit each worker invokes both implementations in one interpreter. The separate-process test is available via `./replay`.

This checks the agreement of implementations given the same generator, calibration, menus, gates and clocks. Both use the same operating system and Python runtime. A common modeling, calibration or design error can survive. The registered digest in this check is computed from the simulated plan. It cannot authenticate a physical experiment, show the plan predates a real trial, or establish the statistical theorem.

## Results and limits

The [receipt](../results/certificates.json) covers all 512 batches. The streaming decisions, independently verified prefixes and historical outcome columns agreed throughout. Multiple policies can inspect the same source block.

| Sample | Crossings | Timeouts | Frames including timeouts |
|---|---:|---:|---:|
| Main | 130,358 | 29,386 | 19,502,321 |
| Replication | 20,449 | 31 | 2,430,398 |

An independent reviewer counted the jobs, timeout frames, and policy outcomes directly from the two tables. The main study has 27,565 minute frames. Timeouts account for 4,911,384 main frames and 3,720 replication frames. The endpoint reconstruction missed 47 main jobs and 3 replication jobs in which its early-look version crossed. Reversing the comparison gives zero such jobs. The corresponding comparison of the locked average with its endpoint version finds 57 extra main crossings. These are descriptive paired counts over the specified models.

**Historical identity.** The original tables contain no per-job test-input hashes. After removing day and job number, 872 main rows belong to 266 repeated patterns including outcomes, calibration duration and outages. The largest pattern covers 61 basic stress jobs. Swapping inputs within a pattern could leave the recorded columns unchanged. No such substitution was observed. The public freeze fixes the generator, seeds, ordering and analysis. The post-evaluation receipt binds the newly regenerated checked prefixes for subsequent comparisons. It cannot prove the exact bytes presented during the first evaluation.

**Shared construction.** The main jobs share calibration history within 384 day clusters. All 4,096 replication histories have distinct digests. Neither sample triggered fallback. In all 6,144 basic jobs the three adaptive constant methods have identical stop and change counts. Such outcomes alone cannot identify their policy assignments. [Separate tests](../tests/test_policy_map.py) transcribe the menus independently, check the method mapping, prior, calibration identifier, initial choice, geometry, attempt limit and schedule in both arms, and exercise forced fallback. These are representative construction tests. The full run shares the original plan generator and is not a second calibration implementation.

## Reproduction

Use Python 3.12 with NumPy 2.3.5 installed. Invoke `python3 -I scripts/all_certificates.py --workers 4` for the entire comparison. Run `python3 -I scripts/all_certificates.py --batch 0` for the first 416 certificates. Batches 0–383 are full primary days in arm, model and day order. Batches 384–511 are groups of 32 consecutive replication days in arm and job order. Individual certificates and raw prefixes are temporary files reused by each worker. The command emits one line per completed batch. A full replay can take several hours.

Use `--summary-only` for a fast count and integrity check. It checks the recorded input digests and structure, reconstructs counts from both CSV files and verifies the aggregate hash. It trusts the stored batch hashes. Only replaying the corresponding streams can check those hashes. `--write NEWFILE` runs the full replay against the recorded outcome tables to create a new manifest. It will not overwrite a file.

## Receipt construction

All hashes are SHA-256. Canonical JSON uses sorted keys, no insignificant spaces, ASCII escapes and a final LF. Put the UTF-8 bytes of `bell-xor/all-certificates/v1` and one zero byte at the start of each batch hash. Append the canonical tuple of sample, arm, scenario and day or first job. For successive jobs and the policy order in the two designs append one canonical JSON array containing the zero-based job offset within the batch, policy name, first crossing in acquired seconds or zero for a timeout, observed number of factor changes and the lowercase digest of the checked canonical certificate. The certificate itself binds the trace, plan and assumptions. The aggregate hash starts with the same tag and zero byte, followed by the input digest dictionary and each summary row in order, each encoded separately as canonical JSON.
