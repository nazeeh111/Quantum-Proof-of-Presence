# Grouped circuit measurements, reservation

On 21 December 2026 UTC we identified a public [Rigetti CHSH archive](https://github.com/dorahacksglobal/quantum-randomness-generator/tree/d45624616a57a8b98da2ad85b4aa254855ce1202). The [authors' table](https://github.com/dorahacksglobal/quantum-randomness-generator/blob/d45624616a57a8b98da2ad85b4aa254855ce1202/README.md) reports a win frequency of about 0.8036. We have seen the aggregate table, Git object inventory and [notebook](https://github.com/dorahacksglobal/quantum-randomness-generator/blob/d45624616a57a8b98da2ad85b4aa254855ce1202/Rigetti_CHSH_pub.ipynb). We have not read the four files of individual outcomes. The notebook uses separate jobs with 100,000 shots each and writes two integer columns. Its output stems are spelled `regetti`. The files are spelled `rigetti`. Check the entire table against the archived bytes and report discrepancies. Provider provenance, shot order and linkage to actual jobs are unverified. Do not redistribute raw shots or job identifiers.

| File in repository root | Bytes | Git object |
|---|---:|---|
| rigetti_a0b0_raw.txt | 400,000 | a07ac8bf6a610a211b8d7406cebac4d91565a253 |
| rigetti_a0b1_raw.txt | 400,000 | 0cd5a8c9ac52ef364a7d358a3cfe2d6899c62dc4 |
| rigetti_a1b0_raw.txt | 400,000 | 3d2e5867037d11334c29a5119260105ed3f3f80d |
| rigetti_a1b1_raw.txt | 400,000 | 989065fa2883eb09d7618c0f7567ca1dc1811763 |

Reserve rows 1 through 10,000 in each file as development only. Reserve all later rows in four consecutive, disjoint batches of 22,500 in each file. Preserve order within each file, use the same offsets across settings and never reshuffle the outcomes. No development is needed to tune the score. Use independent synthetic controls before opening any files. Freeze the methods and executable comparison before opening evaluation rows, with no selection of a preferred batch. Timing experiments, if any, must be specified separately before viewing their test outcomes.

There is no observed sequence of joint settings. For each batch study all interleavings in a simultaneous high-probability set under a hypothetical independent uniform scheduler, using the four lists as fixed queues. Compare whole-prefix tests of the same CHSH increment, including adaptive stopping, the full 480-unit allowance, risk 2⁻⁶⁴, a 60,000-slot horizon and 500-slot looks. Charge queue exhaustion as failure. A prerecorded counterfactual response to both possible settings cannot implement a live position experiment. The returned bit will be copied, with a synthetic XOR split. Success refers to consuming archived responses under the stated service model. There is no inference to new quantum hardware, to fresh shots, to a physical geometry or to the original position protocol.
