# What the two NIST optical archives contain

Neither record passed the predeclared intact-stream check. The records contain **539,301,827 rows at each station** when their lengths are added. A match of column lengths does not settle the setting and synchronization failures. We left every row in place and calculated no position score.

The National Institute of Standards and Technology is the data source. We thank Shalm et al. for the [experiment](https://arxiv.org/abs/1511.03189). The [original listing](https://www.nist.gov/pml/applied-physics-division/bell-test-research-software-and-data/repository-bell-test-research-2) links the two processed HDF5 files under September 18 and 19. Both downloads outlasted a browser timeout. We checked the completed sizes, copied them privately, compared both copies byte for byte and [committed the identifiers and SHA-256](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/b57488a3397c3b8cb43cdfa732c98d30f5bf84f0) before decoding. These local digests identify our copies. We have no independently authenticated file checksum. Keep the unmodified [complete NIST notice](https://s3.amazonaws.com/nist-belltestdata/belldata/File_Folder_Descriptions_Addendum_2017_02.pdf) beside the originals. The work here on 26 December 2026 UTC consists of derived integrity counts and optical load diagnostics. There is no NIST endorsement.

## Reserved tests and results

The [design](https://github.com/nazeeh111/Quantum-Proof-of-Presence/commit/d460c30645cd57bd2195174ca96ffc66280670f8) fixed both column checks and the treatment of missingness. Indices below are zero based. A dash means no invalid setting. For each station the number of click words equals the number of settings.

| Record | Station | Rows | Setting 1 | Setting 2 | Code 3 | First invalid | Sync reports | Minimum reported index |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| [17:04](https://s3.amazonaws.com/nist-belltestdata/belldata/processed_compressed/hdf5/2015_09_18/17_04_CH_pockel_100kHz.run.completeblind.dat.compressed.build.hdf5) | Alice | 356,464,574 | 178,275,385 | 178,189,187 | 2 | 138,611,763 | 28,711 | 15,545 |
| 17:04 | Bob | 356,464,574 | 178,235,407 | 178,229,167 | 0 | — | 28,711 | 15,545 |
| [03:12](https://s3.amazonaws.com/nist-belltestdata/belldata/processed_compressed/hdf5/2015_09_19/03_12_CH_pockel_100kHz.run.Blind_2.dat.compressed.build.hdf5) | Alice | 182,837,253 | 91,435,823 | 91,401,430 | 0 | — | 18 | 4,730,999 |
| 03:12 | Bob | 182,837,253 | 91,412,926 | 91,424,327 | 0 | — | 1 | 97,366,267 |

The reported count is a count of entries. Repeated indices, order and equality of station totals cannot establish the number of distinct incidents or their cause. Settings and sync reports refer to their own columns.

| Record | Station | Nonzero words | Mask 32 | Mask 112 | Mask 248 | Mask 508 |
|---|---|---:|---:|---:|---:|---:|
| 17:04 | Alice | 513,702 | 31,911 | 96,006 | 159,955 | 224,107 |
| 17:04 | Bob | 531,943 | 32,700 | 98,857 | 164,322 | 230,485 |
| 03:12 | Alice | 223,323 | 14,500 | 43,010 | 71,657 | 100,719 |
| 03:12 | Bob | 264,752 | 16,315 | 49,241 | 82,474 | 115,351 |

Each mask counts words with at least one active bit in that mask. The [complete summary](../results/nist-blind.json) includes all 60 and 31 consecutive blocks per station, with partial final lengths 2,464,574 and 2,837,253. Counting blocks from one, the two invalid settings occurred in blocks 24 and 38. For Alice at 03:12, blocks 29 through 31 contain **14,837,253 consecutive zero click words**. That lower bound on a zero run needs no assumptions about the preceding word. A block of six million corresponds to one minute of slots at nominal 100 kHz. We cannot infer uninterrupted wall time, detector function, or recover an omitted outcome.

## Reader correction and verification

The [previous second reader](https://github.com/nazeeh111/Quantum-Proof-of-Presence/blob/3f63d740e7989be0e8b100e91f00409aecb0c620/scripts/nist_columns.py) rejected both inputs before scoring. It required signed 64-bit synchronization words. Inspection found unsigned little-endian 64-bit words at all four stations. The original [frozen reader](../scripts/optical.py) accepts both. We left it unchanged, restricted the added type to the separate blind-file mode and preserved the raw index bytes in order. The original histogram pass and the independent comparison and mask pass agree on all totals. The extra check commits to invalid setting positions as little-endian signed 64-bit indices and sync positions as stored unsigned 64-bit words, including repeated reports. The earlier pair also reproduced under its original signed convention.

~~~sh
python3 -I scripts/nist_columns.py --blind
python3 -I scripts/nist_columns.py --blind --source raw/optical-2015
~~~

The first command checks the released arithmetic. The second needs NumPy, h5py, the two [files with original names](../data/nist-blind.json) and the notice in that directory. It hashes each original before opening it and compares the complete reconstructed report. Neither command pairs or deletes observations. These older Bell measurements lack a second independently timed return and cannot resolve the [2024 experiment](nist-2024.md).
