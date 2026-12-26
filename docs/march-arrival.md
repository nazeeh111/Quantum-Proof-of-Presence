# Measuring the previously frozen March replay

The [prospective calendar](march-arrival-design.md) was [committed](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/229afaf37eb225f135f2958466350b6409540bc6) before service measurements. All five policies and their [statistical outcomes](march2017-results.md) on this recording were already fixed. These measurements test the wait for a checked response on a shared computer. Every optical outcome comes from the same earlier two-party tape.

## What the clocks include

* **Provisioning.** The input is the ten original 8 March binaries on local storage and a [pinned index](../data/march-packets.json) of SHA-256 digests. Each byte in that index calculation contributes to both a complete instrument file and a chronological packet. Both hashes use the same read. File boundaries never reset a packet. The ten original digests must match [the published pins](../data/march2017-pins.json). The first index build on the measurement host took 18.411917708 s monotone and 18.411989 s UTC, from just before imports to hashing the newly written index. Initial interpreter startup, downloads and catalogue preparation are outside that figure. The read index can be distributed with the code and reused. Building it locally for every request would add a separate provisioning cost. No spool, fit or running service is provided.
* **Cold start.** The common timer begins before worker launch. Five distinct fresh processes reach a common barrier. Within each process compilation can overlap numerical imports, checking the input inventory, reading and checking the 20 calibration packets, decoding and fitting. A ready history removes the artificial wait for those initial packets only. The implementation always refits, verifies the training digest and checks the refit against its committed plan before reading test bytes. Registration precedes testing. Each alternative has a separate registry. The deployment trust model still requires external registration and protection against rollback.
* **Acquisition clock.** For paced inputs the [service](../scripts/march_service.py) delays the first unbuffered application read of each packet until the last scheduled slot is available. It reads across file boundaries as necessary, verifies the raw packet, and transfers the measured fields using the original synthetic shares and copied remote bit. Kernel caches or read-ahead are uncontrolled. It never waits on the disk-only schedule beyond normal processing and scheduling. There is no simulated transport delay. File reads, pipes and controller communication are local. This setup cannot establish a network latency, a measured event time, the original 100 kHz instrument clock or the availability of either remote response.
* **Checked delivery.** The issuer fixes the score before each pull. It forwards the captured raw prefix and running trace to [the checker](../packed_check.py). The worker publishes only on approval and returns the certificate on its pipe. Five active collectors require an approval line, successful process exit, matching certificate bytes on disk and the previously committed plan and certificate hashes. Those checks precede the end timestamp. Retrospective spool, trace and archive reconciliation follow outside the delivery interval. The [audit](../scripts/march_arrival.py) separates disjoint elapsed intervals and reports compilation and its intersection with calibration separately. The gaps between packet conversions include processing and scheduling. They cannot identify an isolated CPU cost.
* **Failures.** Every reference decision is a crossing. Even a properly formatted timeout on this particular input would contradict a pinned outcome and require a fault investigation. A watchdog is an engineering fault. Neither is a new statistical trial. For an interrupted group the complete comparison remains unknown even if some arms returned. No enrollment is replaced. The fixed risks apply to each hypothetical deployment separately. No live claim can be drawn from this replay or from choosing the fastest service retrospectively.

## Numerical controls

Only the cold comparison against the stopped reference is primary. Its earliest possible causal read ends at 168 s, giving 167.9822 s after downward clock allowance. The greater raw clock reading for the averaged rule can be at most 162,964,903,509 ns to clear that floor with five seconds to spare. One nanosecond more fails. The observed lower reference receipt must also allow the five-second lead. The last endpoint packet has 110,210 slots, with a cold release of 240.44084 s including history. It would be incorrect to treat all 221 test packets as complete seconds. The registered 240 s positional window concerns the test itself. It does not include calibration or subsequent checking.

The excluded engineering controls ran on the same shared host. Values are monotone seconds through checked receipt. The second cold control followed a synthetic fragment test that exposed a bound default argument in the test fixture. The new code supplies the packet size explicitly and verifies the refit before any test read. Every control reproduced all five prior decisions exactly.

| Control | Endpoint | Reference with stops | Tuned common | Adaptive average | Locked average |
|---|---:|---:|---:|---:|---:|
| Disk | 113.913 | 95.039 | 77.965 | 88.568 | 88.643 |
| Cold | 245.849 | 178.914 | 172.504 | 156.124 | 151.866 |
| Ready | 224.137 | 155.435 | 147.842 | 125.183 | 127.021 |
| Cold after checks | 249.431 | 175.347 | 170.687 | 146.800 | 147.717 |

## Recheck the inputs and exercise a group

Use Python 3.12, NumPy 2.3.5, POSIX and a C11 compiler. Keep the [original files](march2017-results.md#reproduction) local. A control uses its own directory and never enters the calendar.

```sh
shasum -a 256 -c data/march-arrival.sha256
python3 -m unittest discover -s tests -p test_march_arrival.py
python3 -I scripts/march_packets.py raw/midas-2017
python3 -I scripts/march_calendar.py --source raw/midas-2017 --control disk --folder build/march-example
```

Choose a fresh control directory or use the same command to validate a settled control without replacing it. Replace `disk` with `cold` or `ready` and use separate directories to exercise the two paced conditions. The full experimental controller uses `--measure --source raw/midas-2017` and a protected local folder in `build/march-calendar`. Its lease covers registration and retirement. Repeating this command can only resume the same ordered calendar in that directory. Other installations are replications, outside the original record. After fixed closure, `--seal build/new-archive` reconciles the local spools and creates a compressed record and summary. The ordinary audit reads the released files without initiating any service.
