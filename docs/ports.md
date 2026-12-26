# Ordered Bell verifier and lab interface

Run one command with Python 3.10+ to regenerate the [mathematical controls](ordered-ports.md), perform two measured-format synthetic replays with a separate checker and run the mutation tests.

~~~sh
./port-check --export build/ports
python3 -I port_check.py build/ports/constructed/checked/plan \
  build/ports/constructed/checked/choices.bin build/ports/constructed/checked/certificate.json \
  --raw build/ports/constructed/checked/prefix.bin --require-crossing \
  --pin 68f4f1acc2be1de2f60681ec5880b52f73313b494edebd30d6775b3c4e2a888c
~~~

Omit the export argument to use temporary storage. The constructed example puts 851 losses before 4,608 wins. It is a deliberately ordered arithmetic boundary. A second simulation draws fresh pseudo-random inputs, outcomes and two independent static channel erasures from a single documented seed. It crossed at 74,000 slots on a 1,000-slot grid. That single trajectory is a software control. The 100,000-slot acceptance statement is a separate inequality on the ideal law.

## Replay the real two-party control

With the [2017 originals](march2017-results.md) available, generate their test tape using the registered calibration and transfer. The first command needs NumPy 2.3.5. Use new directories.

~~~sh
python3 -I scripts/march2017.py --source raw/midas-2017 --export build/march
./port-check --march build/march/march.slots --export build/ports-with-march
~~~

The March control uses all 32 entries of the [completed](pointwise.md) stopped reference as a maximal ordered score. The two implementations reproduce its earlier ticks and slope. The verifier checks the full test tape hash, all 221 packet hashes and every histogram before replay. It stops after 118 complete packets and 29,500,000 scored slots. This agrees with the previous whole-packet result. The source has one reply copied into both fields and cannot show a benefit from distinguishing the ports. The extra [subpacket rule](advance.md) is a different schedule.

## Submit an independently registered input

Use the [laboratory timing and gating requirements](laboratory.md), with the original geometry, trust statement and [attempt controls](jobs.md). Use a fresh ordered plan and a registry covering all attempts. A local database only detects repeats in its own history.

~~~sh
python3 -I scripts/ports.py PLAN INPUT NEW_OUTPUT --pin PIN --ledger LEDGER
python3 -I port_check.py NEW_OUTPUT/plan NEW_OUTPUT/choices.bin NEW_OUTPUT/certificate.json \
  --raw NEW_OUTPUT/prefix.bin --pin PIN --require-crossing
~~~

* Obtain the SHA-256 plan pin from a separate authenticated registration before arming the source. Do not accept a pin provided only inside the evidence. A new job needs its own identity, source commitment and external timing and resource evidence. The demonstration plans are marked for replay.
* The plan follows the [original plan format](laboratory.md), with version `bell-ports/1`, extension `ordered` and one to twelve arrays of 32 positive integer weights, each at most $10^{13}$. The index is $x+2(u\oplus v)+4a+8b+16c$ in physical return order. Normalize by the exact largest local assignment mean. Supported normalized entries lie in $[1/2,3/2]$. The verifier admits only scores in the [maximal class](ordered-ports.md). The issuer checks Walsh coefficients. The separate reader reconstructs the two CHSH contrasts and checks all 64 deterministic assignments for residual identities, orientation compatibility and exact extrema.
* Set `evidence` to `timed-lab` or `timed-replay` for the 38-byte timing format. With the packed modes `laboratory` or `packed-replay` gating and slot order need independent attestation. Input may be a path or `-` for standard input. The two service alternatives and the different versions never authorize additional attempts.
* The prediction rule uses only the prior and earlier complete packets. Choose the smallest index maximizing nominal length times historical log ticks less total historical count times the budget times the new peak debit rate. Freeze the choice before reading a byte. The endpoint schedule inspects only at the planned end. Other schedules inspect each complete prescribed packet including the planned final partial packet. Unexpected EOF aborts. Every loss is retained with its fixed fallback. Missing settings or invalid timing fail closed.
* The binary transcript consists of the exact raw prefix and one zero-based score choice byte per packet. The checker reads both online at explicit notifications and consumes exactly both files, rejecting extra bytes. It independently recovers outcomes, prediction, gate, first crossing or timeout and the conservative geometry. The certificate binds the plan, both hashes and a domain-separated SHA-256 of the version plus zero byte, canonical plan and two binary digests in raw-then-choice order. The publication step requires the separate checker to approve. This is an integrity commitment. For a supervised deployment use the [job controller](jobs.md) and [external witness](witness.md). An operator must independently provide custody, authenticated registration, complete nonrollback attempt logs, clock calibration, input independence and cut assumptions. Treat any incomplete publication as a spent attempt.
* The checker uses the Python standard library plus the preexisting independent modules `check.py` and `advance_check.py`. It imports no issuer or optimizer. The output remains conditional on the recorded trust statement. A statistically valid timeout is never position evidence.

## Analyze a proposed ideal law

Use `python3 -I scripts/port_geometry.py --law PATH` with a canonical JSON list of 32 reduced nonnegative rational strings, integers without trailing denominator one, no whitespace and one final newline. Use the above index order. Supply the conditional probabilities at each setting, each group of eight summing to one. The reader rejects inconsistent marginals. It returns two comparison boxes with input rows in lexicographic order of $(x,y_1,y_2)$ and columns $a+2b+4c$. This checks model probabilities only. Empirical frequencies generally require a statistical model and should never be silently projected into this interface.
