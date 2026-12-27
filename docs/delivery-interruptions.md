# Interruptions during delivery comparisons

On 26 December 2026 around 17:00 UTC several controllers stopped in the same interruption of the computing session. We observed broken standard-output pipes after the interruption. An operating-system log alone cannot establish why the transport closed. No in-progress timing result was inspected. These are failures of delivery in the recorded requests. Rechecking the arithmetic cannot supply a delivery receipt.

* **[Serial group 466](../data/serial-interruption-466.json)** had valid partial records from the first two services and a pending candidate from the final service. The final service logged a broken output pipe and a nonzero checker exit. The serial design charges the entire group as unknown on all three arms. The previous [343 and 373 dispositions](serial-recovery.md) remain binding.
* **[Paired group 31](../data/paired-interruption-31.json)** had two pending candidates. Each service logged a broken pipe and nonzero checker exit. Neither published a certificate or returned a receipt. Both elapsed times remain unknown. This is a primary failure under the [paired design](paired-delivery-design.md).
* In the [cold study](cold-design.md) the eight unresolved requests were 471, 477, 478, 484, 489, 490, 491 and 504. Three had started their three workers and one partial receipt survived. Five had no recorded worker group. Eight premature socket closures were logged and no fault marker survived. The log digest was `b09e8869b696238939e2cd03a3b47b0d405b102a367de3917e5119356c76e395`. We checked the lease, all process group records and the enrolled indices. The unchanged controller retained all 490 assignments so far, marking the eight as further unknowns. The higher index 504 reflects the original staggered parallel lanes.

The [incident reader](../scripts/lost_pipe.py) for the two broken pipes requires the original frozen revision and registration, matching diagnostic and enrollment digests, an exclusive lease, no living worker groups and no later enrollment. Before disposition we separately checked that the unchanged controller refused to resume. We confirmed that every affected attempt had been allocated and that the exact pending source, plan, journal and candidate matched the previously checked commitments. The serial candidate at 5,750,000 slots and the reference candidate at 37,000,000 slots each passed the Python, C-assisted and JavaScript checks. The completed candidate at 29,499,402 slots passed the independent ordered-prefix check. No result from that audit contributes a time.

For each of the two calendars the operator preserved the diagnostic bytes under the affected group's `disposition/` subdirectory, leaving all other evidence in place. The unchanged controller wrote the interrupted settlement. The reader compared the complete directory inventories before and after, retained all previously published partial records and committed the settled prefix. Neither group can be repeated. In the final audit use `python3 -I scripts/lost_pipe.py serial` and `python3 -I scripts/lost_pipe.py paired` with the corresponding archived measurements. These public checks reconstruct the prefix digests and classifications without operator files. An uninvestigated diagnostic or unknown fault still blocks automatic reporting.

## The 27 December restart

The host recorded a reboot at 05:29 UTC. Both leases were free and both frozen checkouts clean. Each last ordinal was unresolved with no receipt, later enrollment or live worker group. Only operational evidence was examined.

* Native assignment 46 had no controller fault or diagnostic. Both plans and spent entries matched. Each capture contained the same first 6,000,000 slots. Both journals matched the first 24 frames of the reconstructed decisions. Neither arm had a candidate or certificate. We retained both incomplete streams privately. [The prefix](../data/native-retired-46.json) records 46 as unknown before continuing at 47. This interruption alone precludes the required 140 successes.
* Serial assignment 1,057 had one process-group marker, an empty log and no service receipts or worker files remaining. The controller recorded ValueError at 05:28:01 UTC. The frozen reader refused that unresolved error. In isolation the original collector produced ValueError for both an empty successful worker reply and an unsuccessful exit. A separate excluded run at the frozen revision verified all three expected approvals from the signed originals. The evidence cannot determine which branch failed or establish causation. Temporary worker files can be cleaned on exception. We do not infer an unused attempt.

We retained the exact fault under that ordinal’s disposition directory and used the unchanged controller to settle the group as interrupted. The fault counts against positive conclusions even if intrinsic to the service. [The commitment](../data/serial-retired-1057.json) extends earlier checks through 466. The next ordinal was 1,058. No assignment was repeated. After closure use `python3 -I scripts/retired.py native` and `python3 -I scripts/retired.py serial` to verify these public prefixes. These checks cannot establish absence of unlogged execution.

## Loss of service output on 27 December

At the next computing-session interruption, all three leases were free. There were no later enrollments, live worker groups, controller fault markers or watchdog findings. Six workers had nonzero checker exits with a broken standard-output pipe in the diagnostic. The logs do not establish the initiating cause. The common interruption is one reason to allow dependence across runs. No elapsed-time result was consulted in making a disposition.

| Study and original ordinal | Missing delivery | Disposition |
|---|---|---|
| [Serial 1,083](../data/serial-undelivered-1083.json) | Overlap had a candidate only. Two earlier service records survived. | All three times unknown. Continue at 1,084. |
| [Native 52](../data/native-undelivered-52.json) | Both services had candidates only. | One failed pair. Continue at 53. |
| [Concurrent triple 6](../data/triple-undelivered-6.json) | All three services had candidates only. | One failed triple. Continue at 7. |

We checked the frozen checkouts and registrations, the exact enrollment, diagnostic and partial receipt hashes, all spent records and every saved candidate. We compared each March capture with its authenticated packet hashes. An ordinary Python reader, a packed reader and a separate JavaScript reader all verified the pending bytes. Successful offline arithmetic cannot retroactively deliver a certificate.

The [reconciliation program](../scripts/undelivered.py) required the existing controller to refuse unresolved diagnostics. Each private log was retained in the interrupted group's disposition folder. Only the frozen reader then wrote the missing settlement. A second read checked the resulting sequence. Every original file was hashed before and after, allowing only the log moves and the new settlement. No failed assignment was issued a second time. The launcher for subsequent requests ran each controller in its own process session, with the original checks, dispatch barrier, service code, timing rules and deadline unchanged.

After the respective calendars close, check the three prefix commitments with the following commands. These commitments preserve existing partial receipts. No inference can exclude activity outside the recorded controller.

~~~sh
python3 -I scripts/undelivered.py serial
python3 -I scripts/undelivered.py native
python3 -I scripts/undelivered.py triple
~~~

## Interrupted controllers on 27 December

Two other assignments were active before a host restart. On resumption both controller leases were free, both saved controller processes and the five worker groups were absent, and neither assignment had a fault record or a nonempty diagnostic. No cause is assumed. Both enrollments and all attempt registrations had already been written.

| Frozen study | Zero-based index | Retained records | Next unused index |
|---|---:|---|---:|
| [100 kHz pair](native-rate-design.md) | 89 | Two partial spools and traces, no receipt | 90 |
| [250 kHz triple](triple-design.md) | 95 | Two complete returns for the adaptive and locked averages, one incomplete reference | 96 |

Before resumption we checked the original revisions and registration, spent rows, plans, recorded prefixes, byte digests and trace prefixes. The original controllers settled both as interrupted. Comparing the captured file inventories before and after recovery left only the new settlement in each directory. No input was reissued, no partial service earned timing credit and no interim timing result was viewed. Each assignment is a failure for its joint criterion. Every arm contributes [0,∞] to the empirical acceptance clock, including both retained returns.

The [commitments](../data/march-interrupted.json) cover the whole settled rows, including the enrollment and any saved receipts. After closure the [independent reader](../scripts/march_ledger.py) verifies those hashes against the released calendars. They document what the operator retained. They cannot authenticate the source clocks or establish that no other experiment was run.

## Three-service assignment 266

The controller stopped before settling assignment 266. The tuned and locked services had delivered. The stopped reference had only a partial stream. The original lease was free. All worker groups had retired, with no nonempty diagnostic or fault record. We verified the registration, spent entries, commitments, retained captures and traces before resuming from the frozen revision. The controller settled 266 as interrupted and continued at 267. All 26 retained files matched the pre-resumption inventory. The only new file in assignment 266 was the settlement.

Neither completed service receives timing credit. All three services have unknown time and the group is a miss. No measurement was repeated or selected by duration. The [additional commitment](../data/triple-interruption-266.json) binds the complete settled row including both returned records. After closure, `python3 -I scripts/undelivered.py triple` checks this commitment and the earlier loss at 6. The separate March reader checks assignment 95. The study retains its fixed length and single inspection.
