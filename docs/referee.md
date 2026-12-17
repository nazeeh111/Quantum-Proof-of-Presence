# Independent follow-up checks

These are AI specialist reviews, not human peer review. The [first round](review.md) preceded evaluation. These checks came afterward and did not select or change any experimental rule.

## Manuscript

Review packet `5a4e2a2627d7d56f356016f02796ffa64dc20e06cbc527f538db65d361ea61a7` covered the paper draft, resource and evaluation definitions, stopping and timing code, summary evidence and endpoint diagnostic. It excluded raw data, full model traces and checker code.

* The reviewer confirmed that the stopping theorem bounds a **joint** crossing event. Conditioning on reporting a favorable resource history could invalidate the guarantee.
* A committed function of earlier data can be evaluated after a later packet arrives. The actual source may run ahead of the controller. The paper now distinguishes mathematical predictability, acquisition time, physical stopping and independently checked delivery. Applying a choice to the next optical block would need new timing evidence.
* Barrett et al. already characterized the two-party vertices. The explicit minimum formula is a way to use that result. Separate enumeration of 64 deterministic and 288 parity vertices gives a relaxed maximum of 1.0394798089875. This relaxation would be unsafe for the required upper bound. The proof uses the tripartite restriction.
* The reviewer supplied an exact minorant for the printed repaired example. The manuscript includes it and tests read it back from the typesetting source. The new exact tripartite calculation lowers the unshrunk 480-unit debit by just 0.002781012 nats relative to the coupling method. The timing study still uses the frozen coupling rule.
* The endpoint lead calculation assumes accuracy of the undisclosed tables and eligibility at every slot. Neither the accuracy assumption nor the proposed 48 microsecond decision lead was verified on an instrument.

## Exact optimization

A second review of packet `dff0e7ac92b651aae256e1c403c47d9a119f87ec637fd79bbb878851ebb5038e` checked the extension, linear program, dual signs and witnesses. The reviewer constructed the unmeasured input triples and independently reduced the problem to a two-party nonsignaling polytope cut by eight CHSH inequalities. The reviewer found 180 projected vertices. The [separate enumeration](../scripts/vertices.py) reproduces this count with integer rank tests. The [witness checker](../scripts/verify_diagonal.py) reconstructs all eight input triples and verifies attainment and the dual inequalities without importing the optimizer. The tests additionally include arbitrary signed scores and a parity example which separates nonsignaling from quantum feasibility.

These reductions build on shareability, the full nonsignaling optimization and prior vertex classifications cited in the paper. The two common end settings permit the single local marginal construction here. Further inputs could require separate consistency checks. No general quantum attainability or literature priority is claimed.

## Resource counterexamples and enumeration

Packet `ae8cc058b387790be5d21310484ce75a97753c1255b5e96177a022918172ba71` covered the new constructive counterexample, measured-diagonal arguments and arithmetic checks. The reviewer independently contracted the four-qubit states, found agreement on all 128 input and measurement cases and recovered the projected vertex counts by cutting the polytope one inequality at a time. The revised proof gives explicit send and receive margins at the nominal geometry. It distinguishes a preassigned factor change inside a second from the experimental one-second blocks. The ideal circuit uses fresh entanglement each active trial. This is a counterexample to prorating an allowance or substituting a mean across histories. It does not predict a failure in the corrected procedure.

## Supplementary comparisons

Review packet `54c98569fbdb4d4a350f4b6d8637bfa6bd0d73b6aa6e10e81cd72011891a1dd4` covered the supplementary designs and the measured timing records. The reviewer verified the 1,981 and 2,020 ranks using direct integer binomial sums. The two tails have probabilities about 0.001703 and 0.002114. The reviewer checked all 2,816 packet releases and the 16 balanced repeats, independent of the acquisition software. The new simulation outcomes were excluded from the packet. Comparing the unaccelerated producer took place once per policy, and all four repeats within each policy had the same digest. The revised checker requires all three-block smoke controls to time out. An infinite quantile means no finite time attains the target. An interval for the difference that contains zero cannot prove equivalence.

## Corpus and power comparison

A reviewer of packet `7e28e1b00c59183e9aeb15455ccc676bced50e788ccff16cfd4d1c8254014351` independently counted all 180,224 policy outcomes, 29,417 timeouts and 21,932,719 frames. The [audit](certificate-audit.md) reports duplicated outcome patterns and missing historical stream hashes. The post-evaluation receipt binds regenerated prefixes. An independent policy mapping test covers the two arms and a forced calibration fallback.

Three independent AI specialists challenged the model-specific argument in packet `0262fd0d6bdaab4eae633a13a6d71e960e959ea7d36b669409490e376ef9a98d`. They reproduced the original rational bounds, checked the quantum mixture, identified antecedents for the tests and the deadline inequality, and distinguished the auxiliary comparison distribution from any physical strategy. The first positive witness required only a nonsignaling extension. A reviewer found an obstruction to interpreting it as quantum. A later comparison uses only deterministic local assignments on both sides.

Two specialists checked the extension in packet `c29b9f0b3d8ce65618393199a4033255075b7dce1de3c2839939f95b750da595`. A separate 80-digit calculation and normal tail evaluation gave 0.976791997 and 0.974300620 before directed enclosure at 164 and 137 seconds. The reviewer checked all 192 lower-tail enclosures. The theory reviewer supplied the coupling of the potential output bits for the second local witness. The [reconstruction](../scripts/local_response.py) verifies it and [tests](../tests/test_limits.py) reconstruct the full oriented probabilities. The two score classes both retain the full prefix debit. These limits do not apply to unrestricted QPV protocols.
