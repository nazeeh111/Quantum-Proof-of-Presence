# Experimental vector interface

This is a separate finite-alphabet extension of the [single-slot protocol](laboratory.md). A trial is **one vector task** with a single fresh challenge triple, two distinct logged return ports, and one standard-robustness cut for the whole vector. No code here assembles a vector from independently timed shots in the original apparatus. The [quantitative deadlines](task-limits.md) require a new physical acquisition to have a geographic interpretation. There is no instrument driver.

## Check a stopped prefix

```sh
./vector-replay
```

This regenerates a seeded 512-coordinate simulation with legal timing tags, spends one attempt in an isolated temporary registry, streams until the first hit and invokes a separate verifier before publication. It also invokes that verifier on a copy with the charge deleted. That copy must fail. A valid simulation contains no evidence of a physical operation.

Use the directory ending in `verified` printed by the command. For the included simulation the [registered example](../results/vector-example.json) fixes the pin as follows.

```sh
python3 -I vector_check.py "$directory" --require-crossing \
  --pin 73e0fc20ece571b394df6f35130265168f368356ae56e4027f29e1f4f2214f72
```

Only [vector_check.py](../vector_check.py), [check.py](../check.py), the four files in the directory and a trusted external registration are needed. The raw capture has exactly the consumed prefix. Neither the remaining fixture nor any source of future challenges belongs in that verification. A valid timeout passes the structural check unless `--require-crossing` is given.

This example stops after 1,615 tasks and includes the full 480-unit allowance. The first favorable setting occurs on the second task. The actual score is 464,606,896,544,648,248 log ticks, including a debit of 420,244,772,094,709,798 ticks to subtract. The 64-bit risk threshold is 44,361,419,555,836,544 ticks. The implied conditional region extends from 76,951 to 157,736 mm axially with radius 96,761 mm. The time enclosure is [1,681,283, 6,457,952,767] ps relative to the named simulation epoch. This interval covers the scored task diamonds, not the time spent executing the checker. The input generator uses public deterministic bits and integer thresholding, separate from the exact probability law.

## Registration and operator responsibilities

A laboratory can construct a plan with `vector_run.make_plan(job, "timed-vector-lab", source_pin, geometry, method, b, charge, slots, attempt)`. Serialize with `qpv.core.wire`. The source pin is a SHA-256 of the approved **configuration and provenance** of equipment. Never commit a predictable future sequence of challenges or substitute a digest of untrusted observations as registration. Authenticate the canonical plan's SHA-256 out of band before the first challenge. Retain the trusted registration, complete logs, source and clock evidence, equipment configuration, attempted starts and persistent registry outside the experimental computer.

```sh
python3 -I vector_run.py "$plan" - "$out" --ledger "$ledger" --pin "$pin" < "$stream"
python3 -I vector_check.py "$out" --pin "$pin" --require-crossing
```

The reference service accepts an unbuffered stream or a fresh regular file at offset zero. Its local SQLite registry spends an ordinal before opening the input. It refuses gaps, retries of a spent ordinal and changes to the registered number of slots. All planned slots must be fixed before any attempt. Use one job and the same protected registry throughout. An unexpected EOF, abort, failed independent check or interrupted delivery cannot recover its attempt. Every ordinal receives at most 2⁻⁶⁴ divided by the power-of-two slot count, even if prior starts inform later choices. An actual deployment must prevent database rollback, job aliasing and independent copies of the registry. These are external duties. A single certificate cannot validate them. The checker never authenticates the source, clock or earlier attempts. Deleting the output directory cannot authorize another start.

The reference program performs synchronous verification after the last consumed task and moves the approved certificate last. A request clock must include that extra check. The reader's placement cannot show an optical shutter has stopped or that the instrument did not run ahead. This implementation has no hardware throughput guarantee.

## Record layout

Each task has a 59-byte little-endian header `<QBBB6q` followed by three bit strings, each ceil(m/8) bytes. The header fields, in order, are

1. the zero-based task number and binary X,U,V,
2. lower bounds on the two challenge release times,
3. A′ local operation start lower bound and finish upper bound,
4. upper bounds on the two complete reply times.

All six times are signed integers in picoseconds relative to the task sync. The fixed gates use the same order and conventions as the [scalar geometry](region.md). The three strings are A′, port 1, port 2. Bit j is the low-first bit at index j. Unused high bits must be zero. Keep the settings separate until computing Y=U XOR V. A late vector or a −1 tag (missing or invalid) supplies an all-zero string for that port only. A trusted front end applies the registered zero fill for individual invalid detections before the record is committed. Do not infer an absent port from the other one. Unknown input bits, headers, gaps, impossible clock intervals, unrecognized fields, truncated records or nonzero padding stop issuance. Authentication and mark uncertainties must be enforced at the input boundary.

A score for either return uses the count of coordinates satisfying a XOR z = X Y. Compare the counts separately using the **same** function, average the two scores equally and only then take a logarithm. The preselected function on the settings is determined before requesting the header. The trace retains that choice, both counts, both zero-fill flags, the setting score, exact raw hash and running integer bounds. SHA-256 of the domain separator `vector-trace-v1` followed by a zero byte, canonical plan and ordered canonical trace records binds the transcript. The certificate carries the plan, source, assumptions, claim, allowance, score, risk, debit, largest coefficient, attempt allocation, termination status and the enclosure recomputed for the stopped prefix. The checker derives every quantity afresh. Its logarithm uses a positive series for −log(1−z) on a reduced range, with explicit truncation and fixed-point errors independent of the producer's rational atanh series.

| Method | Width | Pricing | Purpose |
|---|---:|---|---|
| `frequency` | 100 | max or product | Linear frequency, d=1/4 |
| `threshold` | 100 | max or product | Strictly more than 75%, d=1/4 |
| `clip` | 100 | max or product | Three registered model comparisons in the [calculation](task-limits.md) |
| `wide` | 512 | max or product | Constant stakes of the sharpness construction and control |
| `setting` | 512 | dual, B=480 only | Seven predictable setting rules with price 323/419 |
| `compact` | 259 | dual, B=480 only | Up to 34 bets on X=U=V=0, price 323/419 |
| `recovery` | 231 | dual, B=480 only | Up to three setting bets after a low count, price 323/419 |

The model count limit is 4,000 in every plan. For the dual procedure the full price of the budget is paid before earning any score. None of these plans replaces the historical scoring of single photons.

## Shorter simultaneous replies

Run `./vector-replay --method compact` or `./vector-replay --method recovery` for the [259-bit](../results/vector-compact.json) and [231-bit](../results/vector-recovery.json) simulation controls. The commands exercise the actual stream reader, registration and separate checker, then require rejection of a changed debit. The two pins are

* `f01921896531223454e0c81ce02f6e300f7551ed4f9711f9feca10c1ac88e374` for compact,
* `3a6b8aaf4f63d03334dd238cb01a5ed8047888b3049935884d8c56eefa396b28` for recovery.

They stop at 1,615 and 1,616 tasks respectively. Neither stream estimates a probability. The [power argument](vector-width.md) and independent [behavior calculation](shared-robustness.md) use exact or outward arithmetic. The compact bet uses all three fresh bits. In particular X=Y=0 with U=V=1 is a losing setting. The recovery bet begins on the next task after either port first scores below 174. It cannot select a new stake after observing the current settings or outputs. Both rules retire the betting sequence on the first positive payout. The trace stores millionths for the compact mixture, thousandths for the other setting mixtures. Unused bits of the last byte of each string are zero, including for a late return. The byte-aligned storage layout does not imply that the link may charge the minimum bit span. A link with padding, framing or error correction needs its own budget.

## A link constraint

Suppose a joint operation must receive both challenges before sending either reply string over two simultaneous serial channels. With propagation speed v, leg lengths d₁,d₂, launch lower bounds a,b and finish upper bounds A,B, the available time for processing and serialization is at most

    min(A−d₁/v, B−d₂/v) − max(a+d₁/v, b+d₂/v)
    ≤ min(A−b, B−a) − D/v,

since d₁+d₂≥D. Credit the first bit immediately, so an m-bit vector needs a span of at least (m−1)/R at net payload rate R. The extension requires **fresh isolation through the last bit**. An instrument which releases inputs earlier, buffers shots across trials, accepts later bits or leaks a setting can invalidate the claimed region.

```sh
python3 -I scripts/vector_link.py
python3 -I scripts/vector_link.py --mbps 1000 --turnaround-ps 0 --guard-ps 0
python3 -I scripts/vector_link.py --plan "$plan" --speed-ppm 666667
```

At light speed, even the favorable 194.2 m baseline gives only 266.719 ns before processing and guards. At 196.0 m this drops to 260.715 ns. For 512 bits and zero overhead those two optimistic lower rate limits, rounded up, are 1,916 and 1,960 Mbit/s on **each** reply. A 1 Gbit/s serial path cannot fit this model. At two thirds of light speed even the propagation term alone exceeds the gate. These are scenario bounds, with no assertion about the apparatus's cables or bit rates.

The calculator defaults to a hypothetical placement at 118 m with ±150 mm axial and 250 mm radial deviation, light-speed legs, 25 ns processing, 2 ns guard at each end and 2,500 Mbit/s per reply. It gives at least 27.311 ns slack **within this projection**. It rounds propagation times and serialization spans up. Each deadline difference involves a sum of two distances convex in the axial coordinate, increasing in radius, and nondecreasing in D when the installation remains between the stations. Checking the two axial endpoints at the largest radius and baseline suffices. Actual clock discipline, full-vector measurements, losses, queueing and environmental tolerances still require new acquisition.
