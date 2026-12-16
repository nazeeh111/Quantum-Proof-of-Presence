# Confirmatory simulation within the reference model

This supplementary design follows the paired evaluation and does not modify it. The observed primary results informed the question. No new outcomes enter the policy choice. The reference model is a hypothesis, so confidence here concerns Monte Carlo sampling under that model only.

## Fixed population and sampling

Retain the policy and reconstruction from commit f296a967d420f23ac168f642a4abb4efbfd713eb including geometry, per-job false acceptance 2⁻⁶⁴, zero or 480 units of total standard robustness and the stated gate and trial rate. Use exactly five previously frozen policies in each arm. They are the corrected endpoint and early-stop reconstruction, the retuned constant with the coupling penalty, the retuned average and its locked first choice.

Take 2,048 independent simulated histories per arm. Use the first test group of a fresh reference-model day for every job with NumPy PCG64 root 2026121681, job index from zero and the existing arm and regime separation. Each history begins with ten completed calibration minutes. Use all subsequent blocks in order until the first authorized crossing or deadline. Pair policies on the same history. Use no other root, selection, retuning, refit after seeing an outcome, early termination of the study, or substitution of a history. Retain all timeouts as infinite acceptance times. Independence here is a modeling assumption for simulated days, never a premise about real devices.

## Endpoints and exact uncertainty

Use the lower 3909/4000 quantile of acquisition seconds and its image under the frozen ready serial-check timing map. All profiles have block service time below one second. With ready links and fixed costs this map is strictly increasing in acquired seconds. Extend it to send infinity to infinity. Neither curve uses measured time stamps.

For each of ten policy-arm pairs invert the binomial tails for the order statistics of the target time. Allocate 1/400 to each of two tails per pair, a simultaneous 95% family guarantee. With R binomial with n=2048 and p=3909/4000, choose the greatest l with Pr(R<l) at most 1/400 and the smallest u with Pr(R>=u) at most 1/400. Use the order statistics at l and u as a closed interval, extending the right endpoint to infinity if necessary. Count ties and infinities. Bounds are conservative at atoms. Use exact integer comparisons for rank selection. No smoothness, independent-policy assumption or individual job censoring adjustment is allowed.

Report all ten estimates and intervals. For the retuned average, subtract its upper endpoint from each alternative's lower endpoint and its lower endpoint from that alternative's upper endpoint. Do not compare if an endpoint is infinite. A strictly positive lower difference supports earlier completion at matched model success. A difference interval containing zero is inconclusive. Primary interest is bounded average versus retuned constant and versus locked average, with all comparisons charged to the same family. No separation would be a reportable result. This check cannot establish an honest laboratory rate or a cryptographic bound.
