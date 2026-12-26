# Service comparison with a completed Bell score

The [registered design](paired-delivery-design.md) was [published before engineering](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/57e0db3dd9907a63b3cf80bda00a1d81a8cc8572). The observation is a pair of cold, concurrent services operating on the same historical local input. The original verifier in [march_service.py](../scripts/march_service.py) uses its fast counting routine and compiled independent checker. The [completed service](../scripts/completed_service.py) uses exact integers and a separate [Python checker](../advance_check.py). The reference sees no new code on its path to publication.

The original ten source files and the prior [packet index](../data/march-packets.json) are prerequisites. For both services the worker reads the 20 calibration packets as they become available, refits from their raw data, verifies the original plan and registers before scoring. Calibration, launch, compilation, checking, publication and receipt are included. The candidate worker pays for a whole packet before exposing its head to the scorer. The scorer commits to its two fragment lengths before requesting either. At the last packet 598 buffered bytes are never scored. The same trial order, plan commitments, scores and gates apply as in the [ordered replay](advance-results.md). No changed decisions can be passed off as new timings.

## Controls

One full cold engineering pair returned the completed certificate in 141.325288917 seconds and the reference in 171.572860667 seconds of monotone elapsed time. This pair was rechecked from retained spools and is excluded from the study. Independent review of the service and statistical design, including high-precision arithmetic on the three bounds and the stopping logic, found no blocking discrepancy. Tests cover early release of the last packet by a single nanosecond, use of both clocks, partial receipts, diagnostics, earlier successful looks, forbidden continuation and a premature final look with excessive error probability.

The [three-look upper bounds](../scripts/paired_delivery.py) in parts per trillion are 16,655,746,283, 14,330,772,718 and 18,287,928,031. The sum is 49,274,447,032. There is only one inferential event. If the calendar qualifies, the same joint indicator implies the marginal and paired deadline statements. In particular the probability of a reference receipt below 167.98 s is then bounded above by the probability of failure. On this recording its scheduled release also supplies a lower bound on elapsed time under the clock assumptions. This confidence statement concerns the average of the conditional service laws at the chosen look. It does not estimate success on a new recording.

## Commands

For the simulation environment and original files see [reproduction](reproduce.md). With Python 3.12, NumPy 2.3.5 and a C compiler, an isolated engineering pair and offline tests are possible before a final measurement archive is present.

~~~sh
python3 -m unittest discover -s tests -p test_paired_delivery.py
python3 -I scripts/delivery_calendar.py --control cold --folder build/engineering --source raw/midas-2017
~~~

Use a new folder. Reopening it retains its records. Each fresh pair takes at least 168 seconds on the imposed 250 kHz clock. The controller and all official studies are separate. Never reuse a live registration or treat the alternative plans as another free attempt.

Once the measurement archive is present the following commands check its registration, receipt identities, release floors, timelines, early stopping and reported bounds. The second regenerates the packet commitments from all ten binaries and exports every empirical curve. To regenerate the actual decisions and independently check the prefixes as well, use the [ordered replay](advance.md) with the full original source directories.

~~~sh
python3 -I scripts/delivery_calendar.py
python3 -I scripts/delivery_calendar.py --source raw/midas-2017 --csv build/pair-steps.csv
~~~

The public archive omits local source binaries, registries, process identifiers and working directories. Checking recorded clocks cannot authenticate their origin or establish a position claim.
