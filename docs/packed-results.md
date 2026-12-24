# Receiving the same checked answer sooner on stored input

The [registered experiment](service-design.md) reached its first qualifying inspection at **608 ordered pairs** on a shared arm64 host. For this workload the one-pass implementation attained the 97.725% service target by **32 s**. The reference took **over 40 s** and at most 360 s. The registered simultaneous 95% result gives a reduction exceeding 20%. A stricter comparison across studies does **not** preserve the 20% conclusion.

Both services answered the same corrected endpoint request on 60 million available slots from the [signed Colorado archive](beacon.md). Both fit a policy from the same prepositioned calibration, register one attempt, process the raw input, run an independent checker and deliver the same certificate bytes through process exit. The [one-pass checker](packed-check.md) reduces repeated work on the raw symbols. There is no timing gain from changing settings, score, risk, entanglement allowance, geometry, stop, answer or trial count in this comparison. The score uses the same 2⁻⁶⁴ allowance and 480 units of total conditional standard robustness throughout.

The measured event is delivery of an accepting certificate **for replay**. This is a real software measurement on one recorded two-party path. The split setting is synthetic and the remote bit is copied. No measured optical throughput, honest-location success rate or new physical localization follows from repeating the service.

## Stopping and missing evidence

The [prelaunch commit](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/3a7d874022396863e8a17194cd7686dd96ea2ee3) fixes the alternatives, source transformation, chronological accounting and inference. Of 608 pairs, 606 have two checked crossings. Each complete pair saved at least 20% using the adverse clock endpoints and the reference ceiling. Controller interruptions at zero-based indices 341 and 362 left respectively zero and one service receipt. Both were charged as non-wins and unknown on both clocks. No new timing or acceptance replaced either missing comparison.

**Operator observations.** A broken output pipe interrupted a checker at the latter index. The unfinished attempts had spent their registry entries and had no published certificate. A later diagnostic verified the signed input, reconstructed the expected trace and certificate and checked them with both readers. The released timing records establish the missing observations. They cannot independently establish these diagnoses or the state of the original host.

| Inspection sizes | Candidate upper deadline | Reference exceeds | 20% rule |
|---|---:|---:|---|
| 352 | unresolved | 40 s | fail |
| 384, 416, 448 | unresolved | 50 s | fail |
| 480, 512 | unresolved | 40 s | fail |
| 544, 576 | 40 s | 40 s | fail |
| 608 | 32 s | 40 s | pass |

At 32 s there were 605 certain joint arrivals with the reference delivered by 360 s. At 40 s there were 521 possible reference arrivals. The corresponding limits were at least 605 and at most 578. The paired win count was 606 against a threshold of 406. These statements concern the average conditional receipt laws over this ordered schedule. See the [observable-history proof](conditional-monitors.md) for dependence, missing events and optional inspection. No exchangeability or independent timing noise is assumed.

Under the [five-family sensitivity analysis](family-check.md) the counts required are 606, 576 and 407. With 40 s as both grid limits a strict ordering survives but its magnitude is unresolved. Dividing all original allocations by six requires 607 joint deliveries. Even 125 s gives only 606. The majority conclusion survives both corrections. None of these sensitivity checks permit extending the study.

## Recorded service costs

Seconds below are descriptive. Medians use complete pairs and the lower middle order statistic. The acceptance columns enclose empirical rank ⌈0.97725 n⌉ under adverse clock and missingness choices, rounded outwards. They are distinct from statistical limits. The loss control uses the recorded settings with zeroed outputs. Its cost is finite and its time to acceptance is infinite.

| Workload | Pairs | One-pass median | Reference median | One-pass acceptance | Reference acceptance |
|---|---:|---:|---:|---:|---:|
| Stored full endpoint | 608 | 5.045 | 25.182 | 14.282–15.237 | 60.403–62.969 |
| Stored tuned stop | 32 | 1.565 | 2.486 | 2.163–2.167 | 4.290–4.293 |
| All-loss timeout | 4 | 3.353 | 13.931 | ∞ | ∞ |
| Cold full endpoint | 8 | 25.515 | 37.107 | 27.562–27.570 | 42.730–42.742 |

The primary paired median saving is enclosed by 19.950–19.961 s. Median CPU counters were 0.877 and 2.356 s. Shared-host scheduling materially affects these times. Across complete pairs the one-pass implementation spent 2,089.31 s issuing and checking out of 3,475.10 s elapsed. The corresponding reference totals were 15,083.43 and 16,523.91 s. Concurrent issuer and checker work is counted once on the elapsed clock.

Primary setup took 5.679 s to verify the source, 47.443 s to convert it, 0.049 s to store it and 1.434 s to build the candidate kernel. Constructing research controls took 16.244 s separately. Allocating setup over 608 requests per deployment adds at most 89.811 ms to each candidate cost and 87.453 ms to each reference cost. The cold controls charge each request from scratch. The three smaller panels do not receive a 95% guarantee. The [separate signed-input protocol](ingest-design.md) measures a different calendar with concurrent starts.

## Recheck

Use `./recorded-replay` on a POSIX system with Python 3.10 or newer. Add `--node` for a second independent reader. The [release checker](../scripts/recorded_replay.py) pins the [released log](../results/packed-study.json.gz) before decompression, checks the registered manifest, order and first passing inspection and reconstructs each workload separately. The compressed log has SHA-256 `945d9074a0354a85ce2af4e435d5291cd0c2e5c95b074cba82a04f75b92ed0c4`. The [original experiment script](../scripts/service_study.py) is frozen. On its own with no source it assumes its workload metadata is correct.

The [additional replay material](../data/recorded-prefixes.json) contains the original integer menus and hashes of 240 recorded packets and their 240 zero-output controls. A packet has 250,000 slots. From the [published project counts](../data/curby-bins.json), reconstruct every score choice, trace, stop and certificate commitment. Compare every retained service including the partial receipt at 362. The reference alone in the earlier [paced transfer](beacon-clock.md) stops at 31 packets with early looks. The stored study's short workload uses the tuned policy, stopping at 23. The [regressions](../tests/test_recorded_replay.py) change labels and matching expected values together and require rejection.

The independent checker requires raw data for a packed certificate. With no external files the command therefore issues a **separate binned certificate** for each decision and checks it independently. Changes to the evidence type and per-packet digests necessarily change the plan, chain and certificate hashes. All arithmetic, choices, stops and enclosures must agree. Add `--source INPUT` with the [original files](beacon.md), NumPy 2.3.5 and cryptography to recheck the 27 signatures, conversion, calibration, byte commitments and full packed certificates. Use `--export build/checked-recording` to retain the evidence in a fresh directory. The raw mode writes two private local tapes as well. The timing records still require trust in the host, clocks and complete registry.
