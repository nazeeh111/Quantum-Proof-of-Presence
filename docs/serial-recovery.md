# Disposition of an interrupted serial service

The [reservation](serial-reservation.md) and [analysis](serial-design.md) require investigation of any worker diagnostic before reporting. This disposition addresses one interrupted enrollment. It cannot convert a failed service to a timed success. No serial timing results have been inspected in making this decision.

## What was retained

The shared Mac shut down on 26 December 2026 UTC. Enrollment 343 in the serial study had started only its first service, `wait`. The system loader reported that the system was shutting down while opening the freshly compiled checker library. The checker rejected startup. The issuer observed a broken pipe. The group had one attempt entry, one captured packet, one frame, no pending or published certificate, no receipt and no settlement. On resumption the exclusive lease was free and the recorded worker group no longer existed. No other study can supply this receipt.

| Artifact | SHA-256 |
|---|---|
| Enrollment | `0c0a3b38b24d4b0458f6a669519d57ee0847fa566cc2f3f794417d8a171d406f` |
| Private diagnostic | `3b3470e3529344e44b4dafcc5a5168fcabd94f7c560f0ea1572e503a04a99a4f` |
| Local library | `5c9f6566c530658abf505c4dd584a579bcc5667047a663697511165e9d0c0997` |
| Plan and registry commitment | `f317e1e22ffa5873ecb589ba80305badc4e81e132c249bedbf528ba321dcb56a` |
| First 250,000 slots | `6763265ceb00d6f9f97052872fa5d1db5f23da0d498764655e5711baae3e997d` |
| First frame | `31758a0df490a0d2802e3721d810e1be3599fa9b4346723fdc17ce7701ca865f` |

The partial bytes, trace and plan match the earlier authenticated Colorado replay. The attempt was spent. The original library passed local code signature verification after reboot. Recompiling the pinned C source with the same embedded install name produced identical bytes. That rebuild independently verified the previously committed 5,750,000-slot result. An excluded control at the registered revision passed for all three methods. None of the control timings enter the trial.

## Continuation rule

Treat 343 as an infrastructure interruption with a recorded and investigated worker error. It is an unknown outcome on **all three arms**. Do not use the partial frame to impute a closing time. Never launch another worker at this ordinal. An adverse result is still possible at 343. This treatment applies even if the software failure were intrinsic to the arm.

The original operator tree, including the diagnostic at its original name, stays intact. The [handoff check](../scripts/serial_shutdown.py) takes the exclusive lease, checks the exact enrollment, diagnostic, spent attempt and packet, and verifies the context against the control and the original source revision. In a second clean checkout of the identical [frozen commit](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/60ef19c37ab34d9a8ef561b7c3c74e64fd66b561) it copies the entire record. In the continuation copy the reviewed diagnostic belongs to a disposition subdirectory with its original name and bytes. That path change is explicit because the original reader refuses all unresolved diagnostics. The check compares all file digests including this file and checks the untouched original again. The registered reader must then validate the history, settle 343 as interrupted and issue **344** next. A different diagnostic or receipt is outside this disposition. The event is retained in the public report by ordinal and digest. The private diagnostic, local paths, binaries and raw records are excluded from publication.

## Single continuation

The original checkout is archive-only. Group 343 remains unknown even if a partial receipt is later recovered. The sole authorized successor for this experiment is `build/extra-60ef19c` at the original frozen revision. No other copy can contribute results. The original reader first rejected the diagnostic on an identical scratch copy. After investigation the exact log was retained in `0343/disposition` there, and the frozen reader recorded one interruption. The host refused a directory rename. We therefore compared every file in that settled staging copy with the original and copied it to the designated working directory. The [handoff commitment](../data/serial-handoff.json) fixes the full registration and canonical records through ordinal 343 before launching 344. The [reader](../scripts/serial_shutdown.py) checks that prefix again in the final archive. Neither scratch directory supplies a further service. As with the experiment's private attempt registers, the uniqueness of physical execution requires trusted operation. A hash alone cannot prove it.

## Interrupted pipe on enrollment 373

After the [first disposition](../data/serial-handoff.json), the controller stopped during the `overlap` service of 373. The retained diagnostic records a broken standard-output pipe and a nonzero checker exit. There is a pending candidate but no published certificate, controller receipt or fault settlement. The underlying reason for the pipe closure cannot be authenticated from that diagnostic. The plan, captured 5,750,000 slots, full trace and pending candidate match the four existing digests in the [original target](../data/ingest-targets.json). A separate post-interruption check of the bytes succeeded in standard Python, the compiled checker and JavaScript. This establishes the candidate's arithmetic only. It supplies no delivery time or receipt.

The [specific pipe disposition](../scripts/serial_pipe.py) required the free lease, exact diagnostic and enrollment hashes, absence of any later enrollment or active group, spent attempt, clean frozen code and agreement of all three readers. After verifying the original reader refused an unresolved diagnostic, it retained every byte in place in the one continuation directory, filing the diagnostic under `0373/disposition/`. The unchanged controller settled the entire group as unknown on all arms. We [pinned the prefix](../data/serial-373.json) before enrollment 374. A verified copy of a pending candidate is never a delivered crossing. This group can only count against affirmative comparisons.
