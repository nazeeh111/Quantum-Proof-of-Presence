# Reservation for a broadcast with fluctuating return quality

This is a new **synthetic** study. No operator request, original recording, registered clock study or holdout from another protocol is reopened. The 2024 position data are still unavailable. The [existing projection result](ordered-ports.md) and all published counts are known.

## Separation of work

* The theory and illustrative parameters were designed together. Both link efficiencies, the persistence and the horizon were chosen while examining theoretical margins. No blind inference about prevalence in nature is intended.
* Generator and verifier development may use stream IDs 0 through 9999. Hand examples, troubleshooting, numerical optimization, small comparisons and performance profiling on those inputs are exploratory.
* Reserve complete independent simulated histories at IDs 10000 through 11023 inclusive for each eventual regime. Use a separate deterministic random stream for each regime and each ID, numbered chronologically within a history from its first calibration slot. No prefix of a reserved history may be used for development, timing tests or fitting across histories. Choose the final number of histories, arms, tuning pipeline, scenario list, evaluation metrics and implementation in a public freeze before any evaluation draws. A declared unused suffix stays unused. A changed design needs a new reservation.
* Freeze all code that generates random outcomes, derives choices or defines a decision, and the parameters, including the development choices, before generating any reserved evaluation histories. Have a separate reader check the measurements of interest. A computational rerun must reproduce the same committed bytes. Retain failures, missing decisions, whole groups and timeouts. A problem requiring a design change on inspected histories invalidates their confirmatory status.
* Earlier positions, histories and original studies cannot be selected by results. The new open-loop model broadcasts a common intended measurement bit through independently impaired, named ports. Its purpose is to test a **previous-observation** rule, predictability, score symmetry and delayed information, including negative controls. There is no physical setting change triggered by the verifier.

## Scope

Preserve the registered illustrative geometry and window, all slots, challenge law, loss handling, conditional cut, full pathwise 480-unit standard robustness allowance and job error at most 2⁻⁶⁴. One attempt per separate deployment. A theoretical hit probability, Monte Carlo frequency, modeled end-to-end service time and measured software duration are different quantities. Any new acquisition, changed channel physics or assumption needs separate validation. No simulated timing is a measured position-verification time.
