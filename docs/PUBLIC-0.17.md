# ACA 0.17.0 on seven public SQLite databases

[한국어](PUBLIC-0.17.ko.md) · [HTML](PUBLIC-0.17.html) · [CSV](results/public-0.17.csv) · [JSON](results/public-0.17.json) · [AC14](INTEGERS.md)

**0.17 balanced took 17,078,075 bytes** for 181,481,472 bytes of input. Against 0.16 balanced, archive size changed by -11.04%, file throughput by +11.94% and memory throughput by +16.50%. File restores were faster in 9 of nine rounds.

- **Smallest total** was 0.17 Deep at 16,409,301 bytes.
- **Fastest file restore** was 0.17 Fast at 1,093.92 MiB/s. ACA 0.17 Fast had a size change of -35.23% relative to XZ 9e.
- **Against TAR + XZ 9e**, 0.17 balanced was smaller on 4 of six cases. Total size changed by -39.60% and file throughput was 5.03× as high.

TAR + Zstd 6 led serial memory restores at 685.17 MiB/s. 0.17 Fast reached 502.55 MiB/s there. File throughput also reflects parallelism and file creation. The balanced file rate changed by +22.99% on F1DB and -3.99% on the paired Chinook and Northwind case.

## All six cases

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.16 | 19,197,663 | 10.578% | 627.56 | 251.25 | 275.79 |
| ACA 0.17 | 17,078,075 | 9.410% | 702.48 | 292.72 | 246.38 |
| 0.16 Fast | 22,643,413 | 12.477% | 1,072.96 | 496.48 | 161.31 |
| 0.17 Fast | 18,314,397 | 10.092% | 1,093.92 | 502.55 | 158.21 |
| 0.16 Deep | 18,473,169 | 10.179% | 439.05 | 181.90 | 394.20 |
| 0.17 Deep | 16,409,301 | 9.042% | 474.07 | 201.46 | 365.09 |
| 0.17 AC13 | 19,196,762 | 10.578% | 624.17 | 248.87 | 277.29 |
| TAR + Zstd 6 | 44,616,319 | 24.585% | 635.09 | 685.17 | 272.52 |
| TAR + Zstd 22 | 36,476,804 | 20.099% | 562.19 | 629.66 | 307.86 |
| TAR + XZ 9e | 28,275,880 | 15.581% | 139.60 | 138.72 | 1,239.82 |

Changes compare each mode against the same mode in 0.16. Negative size changes and positive throughput changes are improvements. Totals reflect the bytes tested, so large inputs contribute more.

| 0.17 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.17 | -11.04% | +11.94% | +16.50% | 9/9 |
| 0.17 Fast | -19.12% | +1.95% | +1.22% | 8/9 |
| 0.17 Deep | -11.17% | +7.98% | +10.75% | 9/9 |

## Three held-out inputs

Balanced saved 1,150,874 bytes across the three new databases. **F1DB accounted for 99.78% of that reduction.** Omitting F1DB gives -0.12% for the other two combined. World Cities did not change in size. XZ 9e beat balanced on bytes for both AdventureWorks and World Cities.

The AC13 control disabled integer columns in 0.17 and matched 0.16 balanced on aggregate holdout bytes. Enabling them changed file throughput by +17.57% and memory throughput by +22.87% on those inputs. Direct version comparisons also include C decoder changes and planning differences.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.16 | 8,035,493 | 9.960% | 595.05 | 228.83 | 129.30 |
| ACA 0.17 | 6,884,619 | 8.533% | 700.41 | 282.28 | 109.85 |
| 0.16 Fast | 10,220,497 | 12.668% | 1,174.91 | 630.31 | 65.49 |
| 0.17 Fast | 7,763,836 | 9.623% | 1,185.15 | 634.13 | 64.92 |
| 0.16 Deep | 7,823,880 | 9.698% | 403.34 | 194.99 | 190.76 |
| 0.17 Deep | 6,686,257 | 8.287% | 455.24 | 228.89 | 169.01 |
| 0.17 AC13 | 8,035,493 | 9.960% | 595.76 | 229.73 | 129.15 |
| TAR + Zstd 6 | 13,790,609 | 17.093% | 696.79 | 768.58 | 110.42 |
| TAR + Zstd 22 | 11,050,122 | 13.696% | 627.25 | 720.25 | 122.66 |
| TAR + XZ 9e | 8,719,456 | 10.808% | 184.40 | 182.46 | 417.26 |

| 0.17 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.17 | -14.32% | +17.71% | +23.36% | 9/9 |
| 0.17 Fast | -24.04% | +0.87% | +0.61% | 7/9 |
| 0.17 Deep | -14.54% | +12.87% | +17.39% | 9/9 |

## Three development cases

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.16 | 11,162,170 | 11.073% | 656.25 | 272.63 | 146.49 |
| ACA 0.17 | 10,193,456 | 10.112% | 704.13 | 301.65 | 136.53 |
| 0.16 Fast | 12,422,916 | 12.324% | 1,003.28 | 424.37 | 95.82 |
| 0.17 Fast | 10,550,561 | 10.467% | 1,030.44 | 430.98 | 93.29 |
| 0.16 Deep | 10,649,289 | 10.565% | 472.52 | 172.63 | 203.45 |
| 0.17 Deep | 9,723,044 | 9.646% | 490.29 | 183.84 | 196.07 |
| 0.17 AC13 | 11,161,269 | 11.072% | 648.93 | 266.66 | 148.14 |
| TAR + Zstd 6 | 30,825,710 | 30.580% | 593.06 | 630.42 | 162.10 |
| TAR + Zstd 22 | 25,426,682 | 25.224% | 519.10 | 572.07 | 185.19 |
| TAR + XZ 9e | 19,556,424 | 19.401% | 116.87 | 116.39 | 822.56 |

| 0.17 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.17 | -8.68% | +7.30% | +10.65% | 9/9 |
| 0.17 Fast | -15.07% | +2.71% | +1.56% | 6/9 |
| 0.17 Deep | -8.70% | +3.76% | +6.49% | 9/9 |

## Individual cases

Speeds below refer to file restores. The last column counts AC14 groups out of all groups. SQLite record headers supply the original integer widths. A column can stay raw when that costs less than prediction.

| Data | Setting | 0.16 bytes | 0.17 bytes | Size change | 0.16 MiB/s | 0.17 MiB/s | Integer groups |
|---|---|---:|---:|---:|---:|---:|---:|
| Chinook + Northwind | Balanced | 2,071,059 | 2,028,269 | -2.07% | 1,107.45 | 1,063.32 | 4/4 |
| Chinook + Northwind | Fast | 2,071,059 | 2,028,269 | -2.07% | 1,049.33 | 1,092.81 | 4/4 |
| Chinook + Northwind | Deep | 1,997,824 | 1,960,877 | -1.85% | 534.23 | 537.14 | 4/4 |
| Sakila | Balanced | 586,625 | 548,808 | -6.45% | 164.18 | 174.34 | 1/1 |
| Sakila | Fast | 659,450 | 620,336 | -5.93% | 355.27 | 368.59 | 1/1 |
| Sakila | Deep | 586,625 | 548,808 | -6.45% | 166.79 | 173.64 | 1/1 |
| Lahman 2022 | Balanced | 8,504,486 | 7,616,379 | -10.44% | 728.63 | 808.10 | 10/12 |
| Lahman 2022 | Fast | 9,692,407 | 7,901,956 | -18.47% | 1,161.42 | 1,182.91 | 10/12 |
| Lahman 2022 | Deep | 8,064,840 | 7,213,359 | -10.56% | 531.13 | 557.18 | 11/12 |
| AdventureWorks | Balanced | 366,009 | 363,428 | -0.71% | 345.37 | 355.71 | 1/1 |
| AdventureWorks | Fast | 366,009 | 363,428 | -0.71% | 357.33 | 365.72 | 1/1 |
| AdventureWorks | Deep | 338,958 | 337,466 | -0.44% | 143.41 | 144.26 | 1/1 |
| World Cities | Balanced | 1,793,003 | 1,793,003 | 0.00% | 350.13 | 355.07 | 0/1 |
| World Cities | Fast | 1,793,003 | 1,793,003 | 0.00% | 352.14 | 359.00 | 0/1 |
| World Cities | Deep | 1,630,600 | 1,630,600 | 0.00% | 101.30 | 101.67 | 0/1 |
| F1DB 2024 | Balanced | 5,876,481 | 4,728,188 | -19.54% | 662.97 | 815.38 | 7/12 |
| F1DB 2024 | Fast | 8,061,485 | 5,607,405 | -30.44% | 1,772.42 | 1,772.86 | 7/12 |
| F1DB 2024 | Deep | 5,854,322 | 4,718,191 | -19.41% | 656.97 | 830.56 | 7/12 |

## Compression costs

Planning and packing are single observations. Eighteen development controls retain their earlier times. Other work ran during compression. TAR creation is excluded for external tools. Use this table only to gauge costs.

| Method | Plan (s) | Pack (s) |
|---|---:|---:|
| ACA 0.16 | 61.13 | 208.99 |
| ACA 0.17 | 70.97 | 238.14 |
| 0.16 Fast | 28.11 | 107.51 |
| 0.17 Fast | 34.64 | 128.06 |
| 0.16 Deep | 60.50 | 203.65 |
| 0.17 Deep | 70.96 | 238.03 |
| 0.17 AC13 | 59.99 | 210.36 |
| TAR + Zstd 6 | — | 1.62 |
| TAR + Zstd 22 | — | 74.58 |
| TAR + XZ 9e | — | 57.44 |

## Method

- Windows 11, Ryzen 7 7800X3D, 64 GiB RAM, Python 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. One MiB is 1,048,576 bytes. Reported sizes include complete files and metadata.
- Seven files form six cases. The paired Chinook and Northwind case, Sakila and Lahman were development data. The code and kernel hashes were fixed before obtaining the three new inputs. See `suite.frozen` in the JSON for hashes and input URLs.
- Each version used its own extended kernel, a 3 MiB planning budget, deterministic local proposals, `--optimize` and up to four pack workers. No external AI was involved. Fast used `--goal fast` and Deep used `--goal smallest --deep`. The AC13 control disables just the integer feature on 0.17.
- Methods and cases rotated across nine rounds. Throughput divides total original MiB by the sum of per-case median restore times. A round win means 0.17 took less cumulative time than the corresponding 0.16 setting in that round. OS caches remained warm. Small differences may reflect noise.
- The 540 file runs timed verified ACA restoration including publication, or the external TAR command. ACA used up to four group workers with a 512 MiB restore target. External commands kept their own defaults. We checked names, sizes and SHA-256 against the originals after each run.
- The 540 memory controls timed preloaded serial frame decoding with SHA-256. External codecs decoded the entire TAR. An additional file-level check followed each run. File and memory tests have different worker counts and scopes.
- Separately, ACA 0.17 read all six 0.16 default archives and Python alone restored all six new default archives. All matched. For development inputs we reused 18 previous 0.16 and TAR archives after verifying their hashes. The other 42 archives were freshly packed. All restore times are from this run.
- These measurements cover seven SQLite files. They cannot predict other formats, cold-storage behavior or the size of a different project.

## Reproduction

Put the seven raw files listed below into an empty `inputs` folder using the listed names. The F1DB link points to a ZIP. Take only `f1db.db`. The ZIP SHA-256 is `3d379c72e7017d296d3ef079530bdfe18518581c9b9a22f8ee24e29a6b1e9f2f`. Digests below describe the extracted inputs.

Run from the 0.17 source with the extended 0.17 kernel. Place a trusted 0.16.0 installation and its extended kernel together in `installed-016`. Use bsdtar with XZ and Zstd support. The first command packs all inputs afresh. Measured decisions at planning and packing time can change codec choices and sizes. The second command rebuilds the dashboard from the published trial records.

```sh
python -m examples.compare_integers --inputs inputs --reference installed-016 --rounds 9 --portable --memory-test > trials.jsonl
python -m examples.integer_dashboard rebuilt.html
python -m unittest tests.test_integers tests.test_compare_integers tests.test_results17
```

- [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · 1,007,616 B · `7651ba378ac2fcd0dfc3c66fb101f7a7eed3ba39a612ec642b96e20702061f15`
- [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · 24,702,976 B · `2f4f5c68dfcd33ba27373eae48c7a4869800c68095ee0f9f0da494f83382a877`
- [sakila_master.db](https://raw.githubusercontent.com/bradleygrant/sakila-sqlite3/9394b42d13888c3d3d3d56cd7e9c84fadafb71c7/sakila_master.db) · 5,791,744 B · `88c91a4a1a6b61f9d3f35904c0a173c887b25e73f20c3c2fdb073818c06f4268`
- [lahman_1871-2022.sqlite](https://github.com/jknecht/baseball-archive-sqlite/releases/download/2022/lahman_1871-2022.sqlite) · 69,300,224 B · `d688f51113bfce19d7314f9824ea0d080c074b5d106493bfea2ac8d3bfb8d3e2`
- [AdventureWorks-sqlite.db](https://raw.githubusercontent.com/martinandersen3d/AdventureWorks-for-SQLite/302d5a8e5a69698fc6434a0497e3047c5c3ef27c/AdventureWorks-sqlite.db) · 2,809,856 B · `85fcfcf7fd8aca965b0bb02d3b33ced57152a612c77f391eb571d70361660a8c`
- [worldcities.sqlite](https://raw.githubusercontent.com/OpenDataFormats/worldcities/a6e9555f1869d96bcae58f412842d97a8612a124/data/worldcities.sqlite) · 7,413,760 B · `8eb73a7ff51eba47113210a2faef7c116e5f762c91745400ab99451596694c0c`
- [f1db.db](https://github.com/f1db/f1db/releases/download/v2024.24.0/f1db-sqlite.zip) · 70,455,296 B · `09cd60bd6b70bd48fc265d21a1cfd4c7d527e0dded96b54a8c71106e39a1d8bd`

The study used the [Sakila conversion](https://github.com/bradleygrant/sakila-sqlite3) and [AdventureWorks conversion](https://github.com/martinandersen3d/AdventureWorks-for-SQLite). [Lahman 2022](https://github.com/jknecht/baseball-archive-sqlite/releases/tag/2022) is Sean Lahman’s baseball data. Its [SQLite distributor](https://github.com/jknecht/baseball-archive-sqlite) lists CC BY-SA 3.0. [World Cities](https://github.com/OpenDataFormats/worldcities/blob/master/dist/README.md) draws on [GeoNames](https://www.geonames.org/). [F1DB 2024](https://github.com/f1db/f1db/releases/tag/v2024.24.0) comes from the [F1DB project, CC BY 4.0](https://github.com/f1db/f1db). See upstream sources for terms. This repository includes no databases or compressed samples.
