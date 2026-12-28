# ACA 0.12 vs 0.11 archive size and restore time

[Summary CSV](results/public-0.12.csv) · [Measurements](results/public-0.12.json) · [Reproduction](../examples/compare_cost.py) · [Selection policy](COMPACT.md)

Five public corpora contain 2,424 files and 1,297,263,073 input bytes. One balanced pack per corpus produced **268.451 MB** in 0.12, or 20.69% of input. That is -57,979 bytes versus the new 0.11 run. Default throughput changed by +7.13% overall, +15.37% for SQLite and +27.68% for the two small-file corpora.

The result is 1,458,827 bytes below the [previous TAR + XZ 9e result](PUBLIC-0.10.md). Only 0.11 and 0.12 were rerun here. The 0.11 Silesia run selected different Zstd levels than in the previous comparison. The corpora were used during development. enwik9 accounts for 77.1% of all bytes.

## Archive sizes

| Input | 0.11 bytes | 0.12 bytes | Difference | 0.12 stored |
| --- | ---: | ---: | ---: | ---: |
| enwik9 | 206,812,040 | 206,812,040 | +0 | 20.68% |
| Silesia | 52,335,793 | 52,300,978 | -34,815 | 24.68% |
| SQLite | 5,323,354 | 5,340,556 | +17,202 | 20.77% |
| CPython C/H | 3,524,371 | 3,524,371 | +0 | 13.09% |
| CLDR JSON | 513,738 | 473,372 | -40,366 | 1.45% |
| Small files | 4,038,109 | 3,997,743 | -40,366 | 6.71% |
| Excluding enwik9 | 61,697,256 | 61,639,277 | -57,979 | 20.74% |
| All | 268,509,296 | 268,451,317 | -57,979 | 20.69% |

## Restore throughput · 512 MiB target, 4 group workers

| Input | 0.11 s | 0.12 s | 0.11 MiB/s | 0.12 MiB/s | Change | 0.12 wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1.2418 | 1.2374 | 767.9 | 770.7 | +0.36% | 3/5 |
| Silesia | 0.1585 | 0.1590 | 1275.3 | 1270.9 | -0.35% | 3/5 |
| SQLite | 0.0877 | 0.0760 | 279.5 | 322.4 | +15.37% | 5/5 |
| CPython C/H | 0.1701 | 0.1428 | 150.9 | 179.7 | +19.11% | 4/5 |
| CLDR JSON | 0.3858 | 0.2926 | 80.8 | 106.6 | +31.87% | 5/5 |
| Small files | 0.5559 | 0.4354 | 102.3 | 130.6 | +27.68% | — |
| Excluding enwik9 | 0.8022 | 0.6705 | 353.4 | 422.8 | +19.64% | — |
| All | 2.0440 | 1.9079 | 605.3 | 648.4 | +7.13% | — |

## Restore throughput · 1,280 MiB target, 8 group workers

| Input | 0.11 s | 0.12 s | 0.11 MiB/s | 0.12 MiB/s | Change | 0.12 wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 0.8747 | 0.8676 | 1090.3 | 1099.2 | +0.82% | 3/5 |
| Silesia | 0.1571 | 0.1584 | 1286.5 | 1275.8 | -0.83% | 1/5 |
| SQLite | 0.0880 | 0.0762 | 278.7 | 322.0 | +15.51% | 5/5 |
| CPython C/H | 0.1742 | 0.1515 | 147.4 | 169.4 | +14.94% | 4/5 |
| CLDR JSON | 0.3805 | 0.3032 | 81.9 | 102.8 | +25.52% | 5/5 |
| Small files | 0.5547 | 0.4547 | 102.5 | 125.0 | +21.99% | — |
| Excluding enwik9 | 0.7998 | 0.6893 | 354.5 | 411.3 | +16.03% | — |
| All | 1.6745 | 1.5569 | 738.8 | 794.6 | +7.55% | — |

## Variation between trials

| Input | Target MiB | 0.11 MiB/s | 0.12 MiB/s |
| --- | ---: | ---: | ---: |
| enwik9 | 512 | 762.4–776.4 | 556.8–795.6 |
| enwik9 | 1280 | 791.9–1442.7 | 1034.9–1134.6 |
| Silesia | 512 | 1198.6–1299.7 | 1186.7–1309.3 |
| Silesia | 1280 | 1231.8–1325.1 | 1223.7–1300.7 |
| SQLite | 512 | 260.9–280.9 | 291.8–328.7 |
| SQLite | 1280 | 277.2–284.4 | 299.9–331.2 |
| CPython C/H | 512 | 149.0–155.9 | 140.1–193.6 |
| CPython C/H | 1280 | 89.8–158.7 | 74.7–192.6 |
| CLDR JSON | 512 | 46.9–87.7 | 94.4–114.9 |
| CLDR JSON | 1280 | 77.5–89.0 | 95.0–111.7 |

Ranges are minimum and maximum speeds from five trials. Both versions produced identical enwik9 and CPython archives by SHA-256. The large single-file path is effectively unchanged. Small differences may be caused by cache or load.

## Packing time and codec decisions

| Input | 0.11 s | 0.12 s | 0.11 | 0.12 |
| --- | ---: | ---: | ---: | ---: |
| enwik9 | 80.24 | 74.28 | word-zstd-22 × 8 | word-zstd-22 × 8 |
| Silesia | 74.58 | 71.15 | zstd-19 × 4 | zstd-22 × 4 |
| SQLite | 15.89 | 13.93 | lzma2-page × 4 | lzma2-text × 2, lzma2-page64 × 1, lzma2-page × 1 |
| CPython C/H | 13.28 | 15.95 | word-zstd-22 × 2 | word-zstd-22 × 2 |
| CLDR JSON | 23.11 | 36.29 | zstd-22 × 1 | lzma2-text × 1 |

Packing took place once per input and version. Timings exclude planning and overlap development work. Treat them as indicative. Adding a strong LZMA2 candidate reduced CLDR size and increased encoding time.

## Decisions and limitations

- SQLite group sizes changed from 7.961 + 8.000 + 8.000 + 0.559 MiB to 6.188 + 6.188 + 6.188 + 5.957 MiB. Balancing the four jobs and tuning LZMA2 by group cost 17,202 bytes and reduced completion time.
- CLDR contains 727 directories and 1,450 files. The model factored in file handling and selected LZMA2. The new reader can prepare directories during decompression after checking all paths. File writes wait for completed staging and the corresponding verified group hash.
- Four SQLite groups and one CLDR group timed distinct full inverses. All five selected the smallest candidate. A unit test covers the path that spends extra bytes on a faster inverse.
- `estimated_ns` in `route_trial` ranks sample candidates. It uses median small-file reads as a proxy for file creation. Long-distance dictionaries, deduplication and parallelism require an end-to-end measurement.

## Method and reproduction

The host ran Windows 11 with a Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and each release’s extended C module. All input paths, sizes and SHA-256 hashes matched the previous experiment. SQLite includes Chinook and Northwind. The small-file subset contains 959 CPython 3.13.2 C/H sources and 1,450 CLDR Numbers 46.1.0 JSON files.

We used `--compact --by-extension --evolve 3 --sample-mib 3` and the same local rule callback, with no external model. Across 100 restores we shuffled corpus and budget pairs and alternated which version ran first within each pair by round. Ten additional restores used the other version’s reader. All 110 passed independent checks of paths, directories, sizes and SHA-256. Publication retries totaled 0.

Timing includes archive reads, integrity checks, real writes and directory publication. The separate file audit and cleanup follow the timer. No cache purge or fsync was requested. Divide original bytes by the sum of the per-corpus median times to obtain aggregate throughput. The workspace targets control group concurrency. Peak memory was not measured.

Place the files listed in `sources` in the JSON under `downloads`, install the matching native modules and point `--reference` at a trusted 0.11.0 installation. Run from the source root. The command keeps user-supplied downloads and cleans up its own temporary tree.

```sh
python -m examples.compare_cost downloads --reference ../ACA-0.11.0
```
