# Quantum Proof of Presence

A streaming verifier and an independent certificate checker for the two-setting Bell position protocol of [Kavuri et al.](https://doi.org/10.1038/s41586-026-11247-3). The checked statement concerns at least one non-removable quantum action in a union of spacetime regions, subject to the [physical and statistical assumptions](docs/soundness.md).

## Run an offline stopping decision

Use Python 3.10 or newer. The replay and checker use only the standard library.

```sh
./scripts/smoke.sh
python3 -m unittest discover -s tests -v
python3 tests/witness.py
```

The example replays one-second histograms generated from a published calibration model, using NumPy PCG64 seed 160919. It is synthetic. The producer writes the consumed prefix and a certificate, then a separate process reconstructs the predictable choices, exact factor bounds, directed log ticks, full robustness debit, first crossing and spacetime enclosure. A timeout is a valid outcome. To require a crossing use `check.py --require-crossing`.

The basic arm allows zero prior standard robustness. The bounded arm charges the entire 480 units available over 60 million trials even if it stops early. Both use one per-job risk budget of 2⁻⁶⁴. A hash binds supplied bytes. Physical isolation, calibration provenance, hardware timing, authentic transcript collection and nonrollback registration require independent trust.

See the [chronological reservation](docs/reservation.md) and [derivation](docs/soundness.md). Reference numbers are factual transcriptions of Tables V–VII of [arXiv:2601.16892v2](https://arxiv.org/pdf/2601.16892v2). No instrument recordings, private keys or publisher files are distributed here.
