# What the additional recordings establish

**Two archival Bell results reproduce. The Delft and NIST files here contain no position-verification trials.** They distinguish source failure, missing trials and clock normalization from statistical failure at a high threshold. We [reserved the files](transfer-reservation.md), separately [declared the optical control pair](nist2015-reservation.md) and [froze the readers](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/565f69865a885297156d32cb7e367b191f4fa096) before processing the later data. Public outcomes were known. The [protocol](transfer-protocol.md) lists the timing and scoring rules.

## Reproduce locally

```sh
python3 -I scripts/recorded.py
python3 scripts/recorded.py --source raw/extra --fetch
```

The first command checks the frozen file hashes, both complete result digests, derived arithmetic and exact sample-size bounds without downloads. The second reads all four public mirrors, preserving any existing local copies and refusing a checksum mismatch. The optional input path needs NumPy 2.3.5 and h5py 3.16.0, tested with Python 3.12.16. Drop `--fetch` to use local inputs. Add `--delft-only` for a standard-library raw spin replay. The clocks and prefix maxima in the archived results can be reconstructed only with the corresponding input. No recordings or third-party analysis programs are bundled.

## Spin readout and achievable power

The [first experiment](https://arxiv.org/abs/1508.05949) is the implementation check. Its [successor](https://arxiv.org/abs/1603.05705) is the test run. The old and replacement detector periods contribute 56 and 244 trials in the second run. File order has no backwards timestamps. The spin settings and readouts never enter the herald filter. The data begin after a broader detector trigger and do not cover every physical attempt. The [counts and checkpoints](../results/delft.json) retain the non-herald classifications. Neither apparatus is the 2024 QPV experiment.

| Archive | Trigger rows | Heralded | CHSH wins | S | Tail at archive example bias | Maximum running log₂ factor |
|---|---:|---:|---:|---:|---:|---:|
| Hensen et al. [first](https://doi.org/10.4121/uuid:6e19e9b2-4a2d-40b5-8dd3-a660bf3c0a31) | 4,746 | 245 | 196 | 2.42250 | 0.039175 | 1.11954 |
| Hensen et al. [second](https://doi.org/10.4121/uuid:53644d31-d862-4f9f-9ad2-0b571874b829) | 3,918 | 300 | 237 | 2.34643 | 0.060728 | 2.58241 |

The last column uses an ideal-alternative likelihood ratio against the symmetric local law. Published tail probabilities do not equal the reciprocal of its running peak. Even if every trial were a win, the peaks could not exceed 45.715 and 55.978 bits in the two runs. Neither can reach 64 bits with this factor.

An additional bound applies to **any level-2⁻⁶⁴ test of these idealized symbols**, including a stopped test. With independent trials in each simple law, uniform settings, the same win probability for each setting pair, conditionally fair win and loss orientations and ideal win probability (2+√2)/4, the most powerful test against the symmetric 3/4 local law has success below 0.0000000100 at 245 trials and below 0.0000001415 at 300. The first integer horizon that permits 97.725% power is 1,866. The powers bracketing that transition are approximately 0.97711911 and 0.97734781. The [exact calculation](../scripts/delft.py) and [separate check by direct summation](../tests/test_delft.py) agree. The comparison uses no entanglement allowance. It does not predict a power curve for a different optical law or generalize to other symbols.

## What failed on the NIST files

Credit goes to the National Institute of Standards and Technology and Shalm et al. The [2015 experiment](https://arxiv.org/abs/1511.03189), [file catalogue](https://www.nist.gov/pml/applied-physics-division/bell-test-research-software-and-data/repository-bell-test-research-2), [run notes](https://s3.amazonaws.com/nist-belltestdata/belldata/File_Folder_Descriptions.pdf) and [reuse notice](https://s3.amazonaws.com/nist-belltestdata/belldata/File_Folder_Descriptions_Addendum_2017_02.pdf) describe the underlying data. Work performed on 20 December 2026 UTC consists of reading the two derived formats, counting rows, timing gaps and bursts, and checking availability. No original data are redistributed. This project and the transformation have no NIST endorsement.

* **03_31 training.** The laser never established mode lock according to the log. The [HDF5 mirror](https://github.com/cinfis1977/final/tree/c39f07ba20eecf72c526e454a4c252ccd08a4da8/data/nist/hdf5/2015_09_18) is 87,774,101 bytes, consistent with the official size listing. Alice and Bob have 28,526,907 and 28,526,894 settings, but only 363 click words each, all zero. The first reported sync anomaly has index 363 on each side. Bob has nine setting entries outside the single-setting codes. This is an invalid complete input. Truncating to the shorter column or treating millions of unavailable measurements as no-clicks would manufacture a different record. The mirror matches its pinned Git object. We lack an independent NIST file digest for this run.
* **03_43 later run.** The Git LFS pointer names a 736,902,908-byte HDF5 object whose digest agrees with a [second source manifest](https://github.com/stevenwarejones/quantum-data-identifiability/blob/main/studies/nist-bell-causal-audit/manifest.json). The Git host was unreachable. The complete original was subsequently recovered through NIST and checked below. We recovered a [third-party export](https://github.com/EnterOgawa/p-model/tree/2560088d09e04f8dfd9ff2dbd87277e9a529f3e5/output/public/quantum/bell/nist_03_43_afterfixingModeLocking_s3600) of 9,434,529 click timestamps with marks. It lacks settings for non-clicks and was already filtered for available settings and sync. It cannot establish intact denominators, source alignment, or absence of channel-dependent selection.
* **Registered failure.** The original reader assumed a counter starting at zero. It rejected the export on clock extent. The [source reader](https://github.com/EnterOgawa/p-model/blob/2560088d09e04f8dfd9ff2dbd87277e9a529f3e5/scripts/quantum/nist_belltest_time_tag_reanalysis.py#L635-L649) cuts on a separate seconds field. The [export writer](https://github.com/EnterOgawa/p-model/blob/2560088d09e04f8dfd9ff2dbd87277e9a529f3e5/scripts/quantum/bell_primary_products.py#L3817-L3836) retains absolute counter values with one offset already added to Bob. The seconds field does not survive. The one-hour parameter therefore does not bound the raw counter value.
* **Exploratory correction.** The [second reader](../scripts/optical_epoch.py) first requires the original failure and then subtracts a single common origin of 2,213,760,000,000,000 ticks from all event and pulse counters. This is the lowest observed whole-second bin. It neither sorts events nor estimates an offset from correlations. Adding the origin back must reproduce every counter. A second calculation compares the peaks and minute counts on the original integer bins. The relative split cannot reconstruct the lost seconds field. We show the whole result including the first 60 bins.

| Station | First 60 bins | Later clicks | Later peak/s | Later peak/ms | PPS gaps over 1.5 s |
|---|---:|---:|---:|---:|---:|
| Alice | 259,708 | 4,829,418 | 12,474 | 261 | 7 |
| Bob | 241,065 | 4,104,338 | 4,224 | 16 | 0 |

On the rebased counter the clicks span 5.431569–1074.170164 s for Alice and 0.219975–1082.113856 s for Bob. Alice's first five bins contain no clicks. The [results](../results/optical.json) contain zero reversed timestamps. The longest Alice pulse-per-second gap is about 30.00006 s. This is a gap in recorded clock marks. It does not establish detector downtime. File clocks are unrelated to the QPV survey and have no physical certification here.

## Recovery of the 03_43 HDF5 control

On 26 December 2026 UTC the original processed [03_43 HDF5 file](https://s3.amazonaws.com/nist-belltestdata/belldata/processed_compressed/hdf5/2015_09_18/03_43_CH_pockel_100kHz.run4.afterTimingfix2_afterfixingModeLocking.dat.compressed.build.hdf5) became accessible through the NIST index. The complete 736,902,908 bytes match both independent hash references recorded in the [reservation](nist2015-reservation.md). We credit the National Institute of Standards and Technology. The changes on 26 December are derived column counts, load summaries and consistency checks. Keep the [complete notice](https://s3.amazonaws.com/nist-belltestdata/belldata/File_Folder_Descriptions_Addendum_2017_02.pdf) with local data. No endorsement is implied.

The unchanged [frozen reader](../scripts/optical.py) returned the [full-file diagnostic](../results/nist-0343.json). Both stations have 107,109,596 settings and as many click words. The identical lengths conceal irregularities.

| Station | Code 1 | Code 2 | Other | Earliest invalid index | Reported sync entries | Minimum sync index |
|---|---:|---:|---:|---:|---:|---:|
| Alice | 53,564,324 | 53,545,270 | 2 | 76,768,317 | 10 | 4,220,443 |
| Bob | 53,558,174 | 53,551,422 | 0 | None | 8 | 10,806,521 |

Both invalid settings are code 3. They fall into different six-million-row blocks, 13 and 15 in one-based numbering. The earliest invalid row uses zero-based indexing. A reported sync entry is a station record, without an inference about missing trials. Keeping just the period before the first anomaly would violate the whole-record comparison.

| Station | Nonzero words | Mask 32 | Mask 112 | Mask 248 | Mask 508 |
|---|---:|---:|---:|---:|---:|
| Alice | 151,849 | 9,453 | 28,229 | 47,062 | 65,830 |
| Bob | 161,690 | 9,984 | 29,988 | 50,083 | 70,084 |

A word with one or more marked pulses inside a mask counts once. No row was dropped. None of these totals can be compared one for one with a raw timetag count. The earlier click export and this processed record use different observables.

An [independent pass](../scripts/nist_columns.py) checks every station column by direct bit tests and separate comparisons of the setting codes. The frozen reader instead forms full setting and click-word histograms. The [report](../results/nist-columns.json) covers both 03_31 and 03_43. For each station, `settings_blocks` contains length and invalid count. Each `click_blocks` row contains length, count of nonzero words and counts for the four masks in order. Blocks have 6,000,000 rows except the final partial blocks. The last 03_43 block on both sides contains 5,109,596 rows. Index digests use SHA-256 over consecutive signed little-endian 64-bit integers. The invalid indices are zero-based. The sync indices are the first row of the supplied table, retaining repetitions and order. File checks and the [negative controls](../tests/test_nist_columns.py) cover changed totals, unsafe links, block edges and repeated sync indices. No inferred position or new clock data result from this audit.

### Reproduction

For the original HDF5 pass use Python 3.12, NumPy 2.3.5 and h5py 3.16.0. Place the [pinned files](../data/nist-columns.json) under the indicated local names in `raw/extra`, alongside the unmodified `File_Folder_Descriptions_Addendum_2017_02.pdf`. The first command checks only the derived summaries. The second runs the two independent column calculations on all original files.

```sh
python3 -I scripts/nist_columns.py
python3 -I scripts/nist_columns.py --source raw/extra
python3 -I scripts/optical.py --inspect-full raw/extra/measure.hdf5
```

## Source custody

The two Delft ZIP files came from [the public archive mirror](https://github.com/DenBraun/onto2d/tree/02eb6e81815234a19613a6acfb2e4e377c19640c/references/canonical/data). Both match the MD5 identifiers in a [separate inventory](https://github.com/tzafrir/bell-witness/blob/6fb5c81fc79b19d082757a3950efd01014cff65a/data/SOURCES.md), which are used only as catalogue cross-checks. The [retriever](../scripts/recorded.py) pins Git object IDs, byte counts and SHA-256 for all four files. These digests identify the copies used. They do not authenticate a chain from the instruments. Follow the archive owners’ terms and cite the original papers and data deposits.

## Formerly blind external checks

As of 26 December 2026 UTC neither of the [two reserved NIST HDF5 files](blind-design.md) completed transfer. Both official links timed out in the browser and later direct requests were refused at the network tunnel. No bit, count, timing or integrity result was obtained for either file. The recovered 03:43 file was a separate control. The material available for the [March 2017 analysis](march2017-results.md) belongs to another experimental protocol.

**Later recovery on 26 December 2026 UTC.** Both previously missing downloads completed after browser timeouts. The [frozen comparison and format correction](blind-results.md) report all rows. Neither passed intact-stream checks.
