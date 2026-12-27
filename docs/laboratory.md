# Laboratory contract and failure modes

The checker validates a conditional statistical computation. A fabricated laptop log can pass it. It cannot authenticate a laboratory. Require trusted, independently time-stamped session registration, identity and custody of the verifier stations, independent fresh random settings, isolated laboratories, classical gates and clocks, uncertainty bounds on every event, complete sequential logging, a rollback-resistant ledger and the physical robustness bound on the conditional state at every trial boundary. The source and measurement devices themselves need no model. Source location, emission timing, direct target inputs and any memory or side channels have to be covered by the resource argument in [the proof](soundness.md).

The code supplies no secret key, RNG driver, trigger control, clock-discipline daemon or instrument credentials. Commission first with known patterns. Then measure latency, drift and geometry independently. A Gaussian error bar does not provide a hard causal bound. Set the envelope expansively enough to cover the whole session, or budget and disclose a separate failure probability. Do not absorb an unallocated tail probability into the 2^-64 claim.

For a supervised register with an independent check of all spent attempts, use the [job controller](jobs.md). It adds a predeclared collection deadline, a separate reservation step and a cross-attempt timing check. The single-attempt tools below remain available for the frozen study.

## Register before the first test input

Agree on the coordinate frame, six hard event bounds, separation interval, external epoch and clock model, target cylinder, time window, normalized binary gates, calibration, expected length and attempt count. Register canonical bytes of the plan, enrolled independent checker version, acquisition specification and a nonce-bound job ID outside the device under test. Give the checker the expected plan digest independently. The producer's own digest is no evidence of advance commitment. Authenticate the plan, contiguous frame hashes and terminal digest over a trusted external channel or append-only log. Include failed runs. Authenticate ledger completion separately.

The calibration menu may be arbitrary if precommitted. Never relabel the simulation fixture as a real deployment. For a new plan call `qpv.design.plan` with your surveyed geometry, arm, source identifiers, committed integer candidates and nonnegative prior. Use `qpv.core.wire` for canonical bytes. The 64-character lowercase `source_sha256` identifies the calibration manifest or enrolled predictor source. It is a binding label. No fitting code or optimizer forms part of the checker. It validates the menu and selects entries independently.

A single attempt uses `slots=1, attempt=1`. For retries register a power of two K in [1,64], pay 2^-64/K for attempts 1 through K, and keep the same job identifier and K. Allocate before obtaining any new test outcomes. Starting an abandoned, corrupt or timed-out stream spends a slot. Never reset on a crash. The CLI reserves attempts by SQLite immediate transaction before opening the acquisition input. Do not arm physical triggers before reservation. A local database guards against accidental repeats only. With always-running input, reserve externally first. A fleet-wide risk statement needs a fleet-wide allocation.

## Stream one registered attempt

For new runs use a single entry point across the supported plan versions. Start with an externally registered canonical plan. Use a new output directory and the same persistent, access-controlled registry across attempts.

```sh
./stream PLAN INPUT NEW_OUTPUT --pin "$REGISTERED_SHA256" --ledger raw/attempts.sqlite
```

Pass `-` for standard input. This command validates the external SHA-256, reserves before reading the acquisition input, and only publishes a certificate after an independent checker returns successfully. A checked `TIMEOUT` is a negative decision. Require a crossing explicitly in the independent check. Preserve the source outside the process for the audit. Restrict file permissions, paths and parent directories to the operator.

| Plan version | Independent reader | Extra input |
|---|---|---|
| `bell-xor/2` | [check.py](../check.py) | Optional `--arrays` for tagged input |
| `bell-xy/1`, `/2`, `/3` | [setting_check.py](../setting_check.py) | Registered setting policy. Timed input requires NumPy |
| `bell-advance/1` | [advance_check.py](../advance_check.py) | [Within-block schedule](advance.md) |
| `bell-ports/1` | [port_check.py](../port_check.py) | [Ordered return plan](ports.md) |
| `bell-finish/1` | [finish_check.py](../finish_check.py) | [One-switch plan](finish.md) |
| `bell-stake/1` | [stake_check.py](../stake_check.py) | [Compressed action table](adaptive-stakes.md) supplied to both programs with `--table FILE` |

The client rejects SQLite special names such as `:memory:`, URI spellings and final symbolic links. Some earlier experiment drivers, including `python3 -m qpv`, `scripts/setting.py`, `scripts/advance.py` and `scripts/ports.py`, predate this guard. Running those directly with a transient database could allocate the same attempt twice across processes. Keep these frozen drivers for historical reproduction. A persistent local file alone cannot prevent a rollback, choosing another database or a second issuer. Enforce allocation, the risk budget and completion in the external register.

## Canonical JSON and stream formats

Use one ASCII line per JSON record, sorted object keys, no spaces, a single LF and integer numbers. See [the simulation fixture](../data/demo.plan). Version bell-xor/2 adds expected_slots and a fixed reason for stopping. Re-enroll before using new software. Earlier v1 demo plans are deliberately incompatible. `CROSSING` means threshold at an authorized look. `TIMEOUT` includes exhausting the planned prefix without crossing and unplanned EOF. Malformed, inconsistent or empty streams abort. Discard output from unsuccessful commands. Impose a physical read deadline in the instrument supervisor. Log and charge a stalled or missing stream as a failure. Only a predeclared short tail can contribute a terminal look with neutral padding. Never drop holes within an instance.

1. In **timed-lab** mode stream little-endian records `<Q6B6i` of 38 bytes each. Field order is slot number from zero, six unsigned binary bytes X,U,V,A,Z1,Z2, then six signed 32-bit bounds in ps relative to that slot's sync. The bounds are two earliest challenge sends, earliest A' setting, latest A' outcome and latest reply arrivals 1 and 2 including measurement error. Use -1 for absent or invalid replies. A' output is already gated with no-click mapped to zero. Lock a zero by the deadline on a miss. Times beyond a deadline can never change that port's output. Each end acts independently of the other port's flags. Gaps, nonbinary settings, invalid trusted timing and torn records abort. The checker recomputes the gates, slot order and frame hash from the input.
2. For **laboratory** or **packed-replay** the trusted logger supplies one byte per scheduled slot, least-significant bit first X,U,V,A,Z1,Z2 with two zero padding bits. Timing, slot numbering and any invalid or duplicate pulse handling are trusted here. Preserve a separate authenticated timing audit. Use X as the local setting and Y = U xor V as the remote setting requested of the honest prover. Keep A' isolated. This adapter consumes a merged ordered stream after local gates.
3. For **simulation**, **binned-replay** or **two-party-surrogate** supply 32 nonnegative counts per line, index X+2Y+4A+8Z1+16Z2. The collapsed form loses within-block order and the individual challenges. Only complete block boundaries (and the declared terminal partial block) are observable. Such data cannot establish the laboratory facts or recover a finer crossing.

Each frame has a zero-based contiguous `first`, a 32-cell histogram, a predictable `choice` and a SHA-256 of the raw frame bytes or null for binned evidence. The certificate binds SHA-256 of the ASCII domain tag `bell-xor/2`, one zero byte, the canonical plan and each canonical frame in order. Only that prefix is attested. A longer raw recording can be retained. Canonical re-encoding and bytewise comparison prevent alternate numeric, duplicate-key and boolean encodings. Keep sensitive raw data, traces and certificates private.

## Timing

Use the verifier-rest frame, with A at the origin and B on the positive axis. `d_mm` gives the full interval of separations. `aprime_min_mm` lower-bounds the B distance throughout local measurement. `gates_ps` gives earliest sends sA,sB, latest accepted replies rA,rB, earliest A' setting and latest A' outcome. These are hard event bounds including local clock skew and jitter. The epoch offset and drift refer to the common external clock. For k consumed slots enlarge the absolute window at both ends by the offset plus the ceiling of (k−1) × period × drift_ppb / 10^9. Bound the minimum separation of neighboring syncs after subtracting fractional drift. All activity must be compatible with trial ordering.

The single-attempt verifier checks spacing between the earliest send or local setting and the last gate. Return tags are upper bounds. A nonnegative return at or before its port deadline can count even before the earliest send. For a physical deployment enforce an independent lower gate and correct slot attribution in the trusted logger. Use the [job profile](jobs.md) to protect the full interval from sync through the latest gate, including a return at time zero. Require the true interval between syncs after drift to be strictly larger than the latest gate. The frozen example's 4,000,000 ps nominal stride satisfies this stronger check. A single matching raw transcript gives no evidence of the physical lower gate.

A named epoch and `t0_ps` place slot zero. `target_mm` is [axial lower, axial upper, transverse radius]. `window_ps` is the predeclared interval. Check containment for the entire nominal horizon first. The certificate also tightens the window using the prefix length. The cylinder is an outer enclosure. Exact membership requires both future and both past cones in the same slot. The fixture uses three times the displayed errors from Tables I and II as illustrative hard margins, plus 1 ppb epoch drift and a 1 ns offset. They are unvalidated assumptions. A clock bound for the full run alone does not imply the smaller error bound at the stopping slot. See the [prefix and horizon counterexample](region.md#clock-and-output-fields).

## Commands

Use a new output directory. With an enrolled plan and ledger, run

```sh
python3 -m qpv raw/plan.json raw/acquisition.tags raw/attempt-one --ledger raw/registry.sqlite
python3 -I check.py raw/plan.json raw/attempt-one/trace.jsonl raw/attempt-one/certificate.json \
  --raw raw/acquisition.tags --pin "$REGISTERED_SHA256" --require-crossing
```

The producer also accepts `-` for stdin. Tee the logger to authenticated storage at the trusted boundary. A valid timeout returns a successful check unless `--require-crossing` is passed. Require this option and a trusted external pin plus all physical approvals before interpreting a crossing.

## Whole-day conversion

`python -m qpv.recordings raw/day.json build/day` requires a JSON object with date (2024-09-20 or 2024-10-07), geometry as above and a records array in acquisition order. Here window endpoints are offsets from the instance start. The adapter sets t0 to each instance's first file start and translates both window endpoints. Each entry has integer index from zero, file named 0000.slots, 0001.slots and so on, lowercase sha256, boolean detector_error and absolute start_ps. All files must be adjacent to the manifest. Verify clocks, provenance, source numbering and errors during vendor-specific conversion. No native NIST file format is assumed. Unavailable metadata, unresolved sync gaps or missing slots prevent complete matched replay.

The manifest enforces file counts, continuity including calibration and group boundaries, and hashes before fitting. `--swapped` is a secondary diagnostic. Per-instance merged inputs are written in the requested private output. Each certificate is checked against the merged input. For separate inspection use the checker with each plan, trace, certificate and the containing block.slots as `--raw`. This pipeline is tested on constructed packed days.

The optional `--parallel` switch pipes each committed frame to an isolated checker process as it arrives. The checker uses its own decoder, log enclosures and policy selection. A raw input is mirrored to captured.raw so the child can validate each block before the end. The producer publishes certificate.json only if the child exits successfully. Retain the independent external plan pin even when using this local consistency check. With `timed-lab`, `--arrays` enables optional integer NumPy decoding in both programs. The default standard-library decoder can be used for a separate audit. Protect the spool and its retention in the same way as the original input.

## Optional single-pass packed reader

With NumPy 2.3.5 installed, run the following after registering a one-byte plan. The adapter expects an externally supplied plan digest and always launches the unchanged checker as a separate process. Use a fresh output directory.

```sh
python3 fastpacked.py raw/plan.json raw/source.slots raw/checked-one \
  --pin "$REGISTERED_SHA256" --ledger raw/registry.sqlite
```

This path supports only laboratory or packed-replay input. It counts the 64 allowed bytes in one pass, rejects set padding bits and then folds the two challenge bits into their XOR. The independent checker still rereads the mirrored prefix, translates slots separately and recomputes every count and decision. The spool is a consistency aid. Keep a trusted copy from the acquisition boundary. A final check against that independently stored raw recording is needed for custody. Commit the full job cost and authorize the trigger before any test data. For a deliberate timing experiment on a synthetic source, see the [paced measurement design](pace-design.md).

## Full time-tag control

With NumPy 2.3.5 run `python3 scripts/tagged_control.py --short` for a two-block timeout or `python3 scripts/tagged_control.py` for a full synthetic 60-million-slot tape. The long run checks for 4.8 GB of available scratch space and temporarily uses about 3.5 GB. It writes a 38-byte record for every slot, supplies a predeclared attempt to the actual streaming CLI with the parallel checker, and rechecks the original tape independently. It also tests rejection of a one-picosecond change to a send time, even though the gate output stays unchanged, and denial of the same ledger attempt twice.

The input is synthetic throughout. NumPy PCG64 seed 301204 fixes a constructed order inside each simulation block, samples the first XOR challenge and computes the second from the simulated basis. One-bit outputs arriving at the deadline count. Among zero-return slots the control alternates between an absent pulse, a one arriving one picosecond too late, and a zero at the deadline. Times, ordering and the decomposition of the simulated basis are test inputs. No laboratory observations are inferred from the bins. The source and job identifiers explicitly label this control. The plan's timed-lab field selects a record grammar only.

The [long-run receipt](../results/tagged-control.json) binds the generated tape and certificate. The checked prefix has 30,500,000 records, matching the synthetic histogram control. Neither the binary input nor the captured spool is published. Changing the hardware feed or gate envelope requires new physical evidence.

## Input buffering and timestamp boundaries

A causal replay requires that a decoder receive no future observation before its release. If the recording contract also prohibits application reads beyond that boundary, specify a separate unbuffered gate. A buffered file object's logical position can agree with the consumed prefix while the operating system file descriptor has advanced into the next block. The [startup measurement](readiness-design.md) records a descriptor position after every unbuffered read on a regular file. Filesystem caching remains outside that test. For live streams place the gate at the trusted logger and record sequence numbers or offsets at the instrument boundary. A failed gate invalidates the attempt.

Distinguish a decoder handoff, checker acceptance, local publication and receipt by a remote client. A pipe flush does not acknowledge a frame. The startup experiment brackets the local rename after the checker has exited successfully. A real end-to-end service guarantee would also need authenticated handoff to the relying party, with delay and failure accounting appropriate to that application.

## Test a live input pipe with recorded bytes

A reader that silently waits for end of file cannot return a live stopping decision. The [pipe control](../scripts/stream_replay.py) regenerates the signed Colorado transfer, compares the complete workload with its published commitments and supplies exactly the first 34,249,990 slots of it through standard input. **The writer remains open until the verifier exits.** The chosen late-grid plan crosses at its first eligible look. We require the published prefix to match every supplied byte and launch a separate check with the precise extent. The writer supplies no further bytes. This is an offline control whose crossing on this tape is already known.

~~~sh
python3 -I scripts/stream_replay.py --source raw
~~~

Use the `curby/` and `beacon/` sources described in the [signed recording guide](beacon.md), NumPy 2.3.5 and cryptography. If the complete 60-million-slot transfer has already been regenerated, `--packed FILE` verifies the full tape digest without rechecking the source signatures. Add `--export NEW_DIRECTORY` to retain the private prefix. The default removes temporary files. The plan SHA-256 is `1a1dc7fc5d5519d00f86b7c10961227a9af19851b30f5971a4a39420bb16818b`, the certificate SHA-256 is `5289c6d17a80bd363dcf86108fffe7e26f907ffb16f374bd58a1a5d311b6c84a`. This result uses the full 480 units, two-party observations with a copied reply and synthetic verifier shares. It provides no authenticated three-site timing.

On base `bell-xor/2` streams, a nonempty record-aligned premature EOF produces an independently checked negative result. Even a favorable partial frame cannot cross. An empty source or a torn time tag aborts. Other plans that require an exact packet still abort on a short read. All of these consume the reservation. Run `python3 -m unittest discover -s tests -p test_stream.py` for the smaller pipe controls.
