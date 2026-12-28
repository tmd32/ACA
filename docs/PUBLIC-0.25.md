# ACA 0.25 · Lossless compression of numeric fields

[한국어](PUBLIC-0.25.ko.md) · [HTML](PUBLIC-0.25.html) · [CSV](results/public-0.25.csv) · [JSON](results/public-0.25.json) · [Numeric transforms](PRECISION.md)

The **nine** public simulation fields contain **299,456,352 bytes**. Total size with 0.25 Deep changed by -14.15% on CESM-ATM and -0.09% on XGC versus 0.24 Deep. Against direct XZ 9e the respective changes were -38.04% and -6.07%.

Read the two suites separately. The simulation, layout and value distributions all vary along with the word width. Two matrices account for most XGC bytes. Restoration reproduces the original bits without an external model or access to the inputs.

| Suite | Method | Stored B | Of input | Files MiB/s | Memory MiB/s |
| --- | --- | ---: | ---: | ---: | ---: |
| CESM-ATM · 32-bit | 0.24 Deep | 53,590,411 | 41.35% | 81.76 | 84.19 |
| CESM-ATM · 32-bit | 0.25 Deep | 46,009,206 | 35.50% | 939.15 | 737.30 |
| CESM-ATM · 32-bit | 0.25 Balanced | 46,932,776 | 36.21% | 927.18 | 752.38 |
| CESM-ATM · 32-bit | 0.25 Fast | 47,697,782 | 36.80% | 937.40 | 769.34 |
| CESM-ATM · 32-bit | XZ 9e | 74,253,812 | 57.29% | 40.50 | 41.32 |
| CESM-ATM · 32-bit | Zstd 22 | 93,508,504 | 72.15% | 490.63 | 638.15 |
| CESM-ATM · 32-bit | Zstd 6 | 93,887,771 | 72.44% | 574.78 | 785.02 |
| XGC · 64-bit | 0.24 Deep | 123,774,378 | 72.87% | 331.24 | 138.38 |
| XGC · 64-bit | 0.25 Deep | 123,658,923 | 72.80% | 424.13 | 176.56 |
| XGC · 64-bit | 0.25 Balanced | 124,145,416 | 73.09% | 856.53 | 524.31 |
| XGC · 64-bit | 0.25 Fast | 124,248,802 | 73.15% | 776.90 | 848.07 |
| XGC · 64-bit | XZ 9e | 131,646,724 | 77.50% | 33.96 | 34.59 |
| XGC · 64-bit | Zstd 22 | 136,874,370 | 80.58% | 520.78 | 772.57 |
| XGC · 64-bit | Zstd 6 | 136,871,504 | 80.58% | 526.68 | 777.14 |

**Baselines.** Negative changes indicate a decrease. For a single file, XZ and Zstd encode the original stream directly. ACA sizes include the name and archive header. A separate comparison also includes TAR wrapping. For version histories and general corpora all external codecs receive the same canonical TAR per case.

**Profiles.** Both versions use the extended builds and automatic selection. Balanced weighs size and restore time. Fast prioritizes restoration speed. Deep prioritizes size with `--goal smallest --deep`. Balanced + phrases enables phrase search. Timed choices can change when repacking.

## Joint wins on individual fields

Each cell counts strict wins among the fields, excluding ties. Joint wins require the same archive to meet each condition on the same field. The last column requires a smaller size and faster restoration both to files and in memory.

| Suite | ACA | Reference | Smaller | Faster files | Faster memory | Size + files | Size + memory | All three |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CESM-ATM · 32-bit | 0.25 Deep | 0.24 Deep | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Deep | XZ 9e | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Deep | Zstd 22 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Deep | Zstd 6 | 5/5 | 5/5 | 1/5 | 5/5 | 1/5 | 1/5 |
| CESM-ATM · 32-bit | 0.25 Balanced | 0.24 Balanced | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Balanced | XZ 9e | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Balanced | Zstd 22 | 5/5 | 5/5 | 4/5 | 5/5 | 4/5 | 4/5 |
| CESM-ATM · 32-bit | 0.25 Balanced | Zstd 6 | 5/5 | 5/5 | 1/5 | 5/5 | 1/5 | 1/5 |
| CESM-ATM · 32-bit | 0.25 Fast | 0.24 Fast | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Fast | XZ 9e | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Fast | Zstd 22 | 5/5 | 5/5 | 4/5 | 5/5 | 4/5 | 4/5 |
| CESM-ATM · 32-bit | 0.25 Fast | Zstd 6 | 5/5 | 5/5 | 3/5 | 5/5 | 3/5 | 3/5 |
| CESM-ATM · 32-bit | 0.25 Balanced + phrases | 0.24 Balanced + phrases | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Balanced + phrases | XZ 9e | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| CESM-ATM · 32-bit | 0.25 Balanced + phrases | Zstd 22 | 5/5 | 5/5 | 4/5 | 5/5 | 4/5 | 4/5 |
| CESM-ATM · 32-bit | 0.25 Balanced + phrases | Zstd 6 | 5/5 | 5/5 | 3/5 | 5/5 | 3/5 | 3/5 |
| XGC · 64-bit | 0.25 Deep | 0.24 Deep | 4/4 | 3/4 | 4/4 | 3/4 | 4/4 | 3/4 |
| XGC · 64-bit | 0.25 Deep | XZ 9e | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| XGC · 64-bit | 0.25 Deep | Zstd 22 | 4/4 | 1/4 | 2/4 | 1/4 | 2/4 | 0/4 |
| XGC · 64-bit | 0.25 Deep | Zstd 6 | 4/4 | 1/4 | 1/4 | 1/4 | 1/4 | 0/4 |
| XGC · 64-bit | 0.25 Balanced | 0.24 Balanced | 4/4 | 3/4 | 3/4 | 3/4 | 3/4 | 3/4 |
| XGC · 64-bit | 0.25 Balanced | XZ 9e | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| XGC · 64-bit | 0.25 Balanced | Zstd 22 | 4/4 | 2/4 | 2/4 | 2/4 | 2/4 | 0/4 |
| XGC · 64-bit | 0.25 Balanced | Zstd 6 | 4/4 | 2/4 | 1/4 | 2/4 | 1/4 | 0/4 |
| XGC · 64-bit | 0.25 Fast | 0.24 Fast | 3/4 | 4/4 | 3/4 | 3/4 | 3/4 | 3/4 |
| XGC · 64-bit | 0.25 Fast | XZ 9e | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| XGC · 64-bit | 0.25 Fast | Zstd 22 | 4/4 | 2/4 | 3/4 | 2/4 | 3/4 | 1/4 |
| XGC · 64-bit | 0.25 Fast | Zstd 6 | 4/4 | 2/4 | 3/4 | 2/4 | 3/4 | 1/4 |
| XGC · 64-bit | 0.25 Balanced + phrases | 0.24 Balanced + phrases | 4/4 | 3/4 | 4/4 | 3/4 | 4/4 | 3/4 |
| XGC · 64-bit | 0.25 Balanced + phrases | XZ 9e | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| XGC · 64-bit | 0.25 Balanced + phrases | Zstd 22 | 4/4 | 2/4 | 2/4 | 2/4 | 2/4 | 0/4 |
| XGC · 64-bit | 0.25 Balanced + phrases | Zstd 6 | 4/4 | 2/4 | 1/4 | 2/4 | 1/4 | 0/4 |

## Reading the transform counts

In each Deep breakdown, 42, 43 and 44 count groups stored with byte separation, leading-bit symbols encoded by rANS, or the same symbols encoded by Zstd respectively. Dyadic and decimal indicate reversible integer conversions. Masks separate repeated values. Lanes separate components. Line and grid count predictors, and 64 bit counts eight-byte words. Attributes can overlap. Savings use the local incumbent for each group, so totals can differ from the change across versions.

## CESM-ATM · 32-bit

Compared with XZ 9e, 0.25 Deep was smaller on 5 of 5 cases. It was both smaller and faster in 5 file comparisons and 5 memory comparisons.

Each CESM-ATM field has 1,800 × 3,600 cells and occupies 25,920,000 bytes. Each field is compressed independently.

| Reference for 0.25 Deep | Size change | File speed change | Memory speed change |
| --- | ---: | ---: | ---: |
| 0.24 Deep | -14.15% | +1048.60% | +775.74% |
| XZ 9e | -38.04% | +2218.98% | +1684.49% |
| Zstd 22 | -50.80% | +91.41% | +15.54% |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.24 Balanced | 54,380,302 | 41.96% | 345.04 | 387.84 | 358.21 |
| 0.25 Balanced | 46,932,776 | 36.21% | 927.18 | 752.38 | 133.30 |
| 0.24 Fast | 54,380,761 | 41.96% | 343.28 | 385.19 | 360.05 |
| 0.25 Fast | 47,697,782 | 36.80% | 937.40 | 769.34 | 131.85 |
| 0.24 Deep | 53,590,411 | 41.35% | 81.76 | 84.19 | 1,511.61 |
| 0.25 Deep | 46,009,206 | 35.50% | 939.15 | 737.30 | 131.61 |
| 0.24 Balanced + phrases | 54,380,302 | 41.96% | 344.91 | 385.16 | 358.34 |
| 0.25 Balanced + phrases | 47,063,053 | 36.31% | 924.43 | 755.42 | 133.70 |
| TAR + Zstd 6 | 93,889,203 | 72.45% | 675.42 | 785.43 | 182.99 |
| TAR + Zstd 22 | 93,503,437 | 72.15% | 505.70 | 637.08 | 244.41 |
| TAR + XZ 9e | 74,259,960 | 57.30% | 42.54 | 41.28 | 2,905.50 |
| Zstd 6 | 93,887,771 | 72.44% | 574.78 | 785.02 | 215.03 |
| Zstd 22 | 93,508,504 | 72.15% | 490.63 | 638.15 | 251.91 |
| XZ 9e | 74,253,812 | 57.29% | 40.50 | 41.32 | 3,051.89 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.24 Deep B | 0.25 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AEROD_v | 25,920,000 | 11,888,424 | 10,181,465 | 15,784,376 | -35.50% | 896.75 | 38.25 | 696.27 | 38.91 |
| FSDS | 25,920,000 | 11,653,165 | 10,088,707 | 14,969,904 | -32.61% | 865.97 | 40.32 | 690.95 | 41.24 |
| ODV_bcar1 | 25,920,000 | 9,860,871 | 8,150,229 | 16,449,972 | -50.45% | 900.87 | 36.29 | 672.62 | 36.98 |
| PRECSC | 25,920,000 | 7,215,401 | 6,294,368 | 10,185,056 | -38.20% | 1,138.79 | 58.40 | 983.71 | 59.42 |
| SWCF | 25,920,000 | 12,972,550 | 11,294,437 | 16,864,504 | -33.03% | 938.16 | 35.93 | 716.98 | 36.77 |

### Deep numeric groups

| Case | Groups | Tried | 42 | 43 | 44 | Dyadic | Decimal | Mask | Lanes | Line | Grid | 64 bit | Saved B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AEROD_v | 3 | 3 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1,715,391 |
| FSDS | 3 | 3 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1,571,187 |
| ODV_bcar1 | 3 | 3 | 0 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1,706,862 |
| PRECSC | 4 | 4 | 0 | 0 | 4 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 934,054 |
| SWCF | 4 | 4 | 1 | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1,675,992 |

## XGC · 64-bit

Compared with XZ 9e, 0.25 Deep was smaller on 4 of 4 cases. It was both smaller and faster in 4 file comparisons and 4 memory comparisons.

A separate breakdown below isolates the larger dpot and iden from the shorter pot0 and potm0. Consider absolute timings as well as throughput on short fields.

| Reference for 0.25 Deep | Size change | File speed change | Memory speed change |
| --- | ---: | ---: | ---: |
| 0.24 Deep | -0.09% | +28.04% | +27.59% |
| XZ 9e | -6.07% | +1148.90% | +410.44% |
| Zstd 22 | -9.66% | -18.56% | -77.15% |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.24 Balanced | 124,344,143 | 73.21% | 747.07 | 465.33 | 216.83 |
| 0.25 Balanced | 124,145,416 | 73.09% | 856.53 | 524.31 | 189.12 |
| 0.24 Fast | 124,585,355 | 73.35% | 555.45 | 782.20 | 291.63 |
| 0.25 Fast | 124,248,802 | 73.15% | 776.90 | 848.07 | 208.51 |
| 0.24 Deep | 123,774,378 | 72.87% | 331.24 | 138.38 | 489.04 |
| 0.25 Deep | 123,658,923 | 72.80% | 424.13 | 176.56 | 381.93 |
| 0.24 Balanced + phrases | 124,344,143 | 73.21% | 748.49 | 459.15 | 216.42 |
| 0.25 Balanced + phrases | 124,129,132 | 73.08% | 860.07 | 521.00 | 188.34 |
| TAR + Zstd 6 | 136,872,431 | 80.58% | 739.68 | 774.74 | 219.00 |
| TAR + Zstd 22 | 136,875,276 | 80.58% | 627.30 | 766.52 | 258.23 |
| TAR + XZ 9e | 131,655,088 | 77.51% | 35.40 | 34.39 | 4,575.44 |
| Zstd 6 | 136,871,504 | 80.58% | 526.68 | 777.14 | 307.57 |
| Zstd 22 | 136,874,370 | 80.58% | 520.78 | 772.57 | 311.05 |
| XZ 9e | 131,646,724 | 77.50% | 33.96 | 34.59 | 4,769.93 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.24 Deep B | 0.25 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dpot | 84,762,624 | 58,770,812 | 58,676,819 | 62,502,296 | -6.12% | 674.09 | 35.67 | 257.90 | 35.99 |
| iden | 84,762,624 | 64,850,369 | 64,834,581 | 68,970,256 | -6.00% | 315.98 | 32.40 | 133.91 | 33.26 |
| pot0 | 165,552 | 69,460 | 69,050 | 72,216 | -4.38% | 49.17 | 40.31 | 908.42 | 54.49 |
| potm0 | 165,552 | 83,737 | 78,473 | 101,956 | -23.03% | 53.05 | 32.51 | 858.06 | 41.03 |

### Deep numeric groups

| Case | Groups | Tried | 42 | 43 | 44 | Dyadic | Decimal | Mask | Lanes | Line | Grid | 64 bit | Saved B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dpot | 9 | 9 | 1 | 3 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 4 | 91,209 |
| iden | 4 | 4 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 15,788 |
| pot0 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 410 |
| potm0 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 5,264 |

### Sensitivity checks

| Subset | Method | Input B | Stored B | Files MiB/s | Memory MiB/s | Files ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Two matrices | 0.24 Deep | 169,525,248 | 123,621,181 | 337.32 | 138.54 | 479.28 |
| Two matrices | 0.25 Deep | 169,525,248 | 123,511,400 | 430.27 | 176.28 | 375.74 |
| Two matrices | 0.25 Balanced | 169,525,248 | 123,997,563 | 883.42 | 523.87 | 183.01 |
| Two matrices | 0.25 Fast | 169,525,248 | 124,097,850 | 799.00 | 847.86 | 202.34 |
| Two matrices | 0.25 Balanced + phrases | 169,525,248 | 123,981,279 | 887.89 | 520.56 | 182.09 |
| Two matrices | XZ 9e | 169,525,248 | 131,472,552 | 33.96 | 34.57 | 4,761.16 |
| Two matrices | Zstd 22 | 169,525,248 | 136,682,826 | 523.43 | 772.67 | 308.87 |
| Two matrices | Zstd 6 | 169,525,248 | 136,665,082 | 529.47 | 777.03 | 305.35 |
| Two short fields | 0.24 Deep | 331,104 | 153,197 | 32.34 | 87.46 | 9.76 |
| Two short fields | 0.25 Deep | 331,104 | 147,523 | 51.04 | 882.52 | 6.19 |
| Two short fields | 0.25 Balanced | 331,104 | 147,853 | 51.65 | 917.66 | 6.11 |
| Two short fields | 0.25 Fast | 331,104 | 150,952 | 51.23 | 967.42 | 6.16 |
| Two short fields | 0.25 Balanced + phrases | 331,104 | 147,853 | 50.47 | 920.60 | 6.26 |
| Two short fields | XZ 9e | 331,104 | 174,172 | 35.99 | 46.81 | 8.77 |
| Two short fields | Zstd 22 | 331,104 | 191,544 | 145.20 | 722.24 | 2.17 |
| Two short fields | Zstd 6 | 331,104 | 206,422 | 142.31 | 835.80 | 2.22 |

## Synthetic controls

Compared with XZ 9e, 0.25 Deep was smaller on 9 of 10 cases. It was both smaller and faster in 9 file comparisons and 9 memory comparisons.

The controls include decimal data, frequent repeated values, multicomponent vectors, counters and dyadic grids. We show results with and without independent bytes and zeros.

| Reference for 0.25 Deep | Size change | File speed change | Memory speed change |
| --- | ---: | ---: | ---: |
| 0.24 Deep | -16.34% | +71.13% | +139.46% |
| XZ 9e | -27.33% | +79.85% | +221.10% |
| Zstd 22 | -38.48% | -55.77% | -44.17% |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.24 Balanced | 2,975,469 | 28.38% | 142.79 | 256.35 | 70.03 |
| 0.25 Balanced | 2,468,205 | 23.54% | 221.98 | 726.87 | 45.05 |
| 0.24 Fast | 3,079,660 | 29.37% | 198.88 | 517.32 | 50.28 |
| 0.25 Fast | 2,494,978 | 23.79% | 226.53 | 731.71 | 44.14 |
| 0.24 Deep | 2,942,119 | 28.06% | 93.35 | 132.91 | 107.12 |
| 0.25 Deep | 2,461,240 | 23.47% | 159.75 | 318.26 | 62.60 |
| 0.24 Balanced + phrases | 2,975,469 | 28.38% | 143.51 | 260.00 | 69.68 |
| 0.25 Balanced + phrases | 2,468,205 | 23.54% | 224.06 | 719.21 | 44.63 |
| TAR + Zstd 6 | 4,735,403 | 45.16% | 84.06 | 717.22 | 118.97 |
| TAR + Zstd 22 | 4,002,457 | 38.17% | 84.91 | 560.31 | 117.77 |
| TAR + XZ 9e | 3,388,908 | 32.32% | 51.07 | 98.82 | 195.81 |
| Zstd 6 | 4,733,583 | 45.14% | 402.82 | 708.46 | 24.83 |
| Zstd 22 | 4,000,991 | 38.16% | 361.19 | 570.10 | 27.69 |
| XZ 9e | 3,386,652 | 32.30% | 88.82 | 99.12 | 112.59 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.24 Deep B | 0.25 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Meter 32 | 1,048,576 | 434,871 | 194,475 | 434,784 | -55.27% | 188.55 | 60.81 | 437.79 | 65.57 |
| Meter 64 | 1,048,576 | 228,324 | 98,570 | 228,236 | -56.81% | 223.46 | 113.31 | 769.35 | 131.04 |
| Sparse 32 | 1,048,576 | 156,197 | 132,551 | 171,764 | -22.83% | 260.31 | 112.52 | 1,159.55 | 127.01 |
| Sparse 64 | 1,048,576 | 230,335 | 206,065 | 234,608 | -12.17% | 254.49 | 93.28 | 1,214.18 | 104.62 |
| Vector 32 | 1,048,576 | 301,693 | 301,693 | 342,520 | -11.92% | 68.10 | 52.51 | 89.50 | 56.47 |
| Counter 64 | 1,048,583 | 82,979 | 77,407 | 164,604 | -52.97% | 220.66 | 98.79 | 717.26 | 112.06 |
| Independent bytes | 1,048,576 | 1,048,722 | 1,048,722 | 1,048,688 | +0.00% | 283.00 | 480.38 | 2,284.15 | 1,143.38 |
| Zeros | 1,048,576 | 168 | 168 | 284 | -40.85% | 327.76 | 287.38 | 7,800.31 | 408.86 |
| Binary grid 32 | 1,048,576 | 193,420 | 136,179 | 349,056 | -60.99% | 192.70 | 63.88 | 494.36 | 68.34 |
| Binary grid 64 | 1,048,576 | 265,410 | 265,410 | 412,108 | -35.60% | 71.13 | 57.71 | 90.95 | 62.54 |

### Deep numeric groups

| Case | Groups | Tried | 42 | 43 | 44 | Dyadic | Decimal | Mask | Lanes | Line | Grid | 64 bit | Saved B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Meter 32 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 240,396 |
| Meter 64 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 129,754 |
| Sparse 32 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 23,646 |
| Sparse 64 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 24,270 |
| Vector 32 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Counter 64 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 5,572 |
| Independent bytes | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Zeros | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Binary grid 32 | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 57,241 |
| Binary grid 64 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Sensitivity checks

| Subset | Method | Input B | Stored B | Files MiB/s | Memory MiB/s | Files ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 8 structured controls | 0.24 Deep | 8,388,615 | 1,893,229 | 79.63 | 107.13 | 100.46 |
| 8 structured controls | 0.25 Deep | 8,388,615 | 1,412,350 | 142.82 | 259.28 | 56.01 |
| 8 structured controls | 0.25 Balanced | 8,388,615 | 1,419,315 | 208.12 | 606.51 | 38.44 |
| 8 structured controls | 0.25 Fast | 8,388,615 | 1,446,088 | 214.27 | 610.65 | 37.34 |
| 8 structured controls | 0.25 Balanced + phrases | 8,388,615 | 1,419,315 | 209.90 | 600.03 | 38.11 |
| 8 structured controls | XZ 9e | 8,388,615 | 2,337,680 | 74.75 | 81.99 | 107.03 |
| 8 structured controls | Zstd 22 | 8,388,615 | 2,952,325 | 329.38 | 492.87 | 24.29 |
| 8 structured controls | Zstd 6 | 8,388,615 | 3,684,917 | 375.26 | 625.63 | 21.32 |

## Earlier terrain grids

Compared with XZ 9e, 0.25 Deep was smaller on 6 of 6 cases. It was both smaller and faster in 6 file comparisons and 6 memory comparisons.

These earlier 16-bit grids measure how the added search affects terrain compression.

| Reference for 0.25 Deep | Size change | File speed change | Memory speed change |
| --- | ---: | ---: | ---: |
| 0.24 Deep | +0.00% | +1.41% | -0.55% |
| XZ 9e | -43.80% | +711.95% | +270.14% |
| Zstd 22 | -51.29% | +60.15% | -35.73% |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.24 Balanced | 20,651,123 | 13.27% | 806.55 | 372.44 | 183.99 |
| 0.25 Balanced | 20,651,123 | 13.27% | 801.48 | 373.75 | 185.15 |
| 0.24 Fast | 22,772,102 | 14.63% | 817.46 | 405.68 | 181.54 |
| 0.25 Fast | 25,043,191 | 16.09% | 830.38 | 422.83 | 178.71 |
| 0.24 Deep | 20,621,315 | 13.25% | 791.20 | 375.83 | 187.56 |
| 0.25 Deep | 20,621,315 | 13.25% | 802.37 | 373.76 | 184.95 |
| 0.24 Balanced + phrases | 20,651,123 | 13.27% | 802.25 | 374.68 | 184.98 |
| 0.25 Balanced + phrases | 20,651,123 | 13.27% | 798.37 | 373.67 | 185.88 |
| TAR + Zstd 6 | 52,215,917 | 33.56% | 534.62 | 643.43 | 277.57 |
| TAR + Zstd 22 | 42,336,390 | 27.21% | 523.25 | 583.23 | 283.61 |
| TAR + XZ 9e | 36,694,316 | 23.58% | 107.93 | 100.76 | 1,374.91 |
| Zstd 6 | 52,215,277 | 33.56% | 512.54 | 644.01 | 289.54 |
| Zstd 22 | 42,335,882 | 27.21% | 501.00 | 581.57 | 296.20 |
| XZ 9e | 36,694,264 | 23.58% | 98.82 | 100.98 | 1,501.68 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.24 Deep B | 0.25 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N37E126 | 25,934,402 | 2,297,652 | 2,297,652 | 3,862,884 | -40.52% | 827.52 | 166.34 | 382.60 | 169.08 |
| N35E138 | 25,934,402 | 5,125,031 | 5,125,031 | 9,769,992 | -47.54% | 769.24 | 61.73 | 355.12 | 62.56 |
| N46E008 | 25,934,402 | 5,668,059 | 5,668,059 | 10,202,012 | -44.44% | 762.41 | 58.62 | 348.47 | 58.84 |
| N36W113 | 25,934,402 | 4,020,087 | 4,020,087 | 7,279,588 | -44.78% | 801.37 | 82.04 | 365.47 | 84.92 |
| N52E013 | 25,934,402 | 1,946,869 | 1,946,869 | 3,096,888 | -37.13% | 814.88 | 221.23 | 395.38 | 230.06 |
| S28E153 | 25,934,402 | 1,563,617 | 1,563,617 | 2,482,900 | -37.02% | 845.50 | 211.10 | 401.86 | 227.14 |

### Deep numeric groups

| Case | Groups | Tried | 42 | 43 | 44 | Dyadic | Decimal | Mask | Lanes | Line | Grid | 64 bit | Saved B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N37E126 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| N35E138 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| N46E008 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| N36W113 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| N52E013 | 4 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S28E153 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Version histories

Compared with TAR + XZ 9e, 0.25 Deep was smaller on 6 of 6 cases. It was both smaller and faster in 5 file comparisons and 4 memory comparisons.

Each collection bundles four releases. Time zone text and gzip distributions cover the same releases. The subset excludes the compressed distributions.

| Reference for 0.25 Deep | Size change | File speed change | Memory speed change |
| --- | ---: | ---: | ---: |
| 0.24 Deep | +0.00% | +0.56% | -0.18% |
| TAR + XZ 9e | -1.75% | +15.18% | +5.87% |
| TAR + Zstd 22 | -5.53% | -25.26% | -68.13% |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.24 Balanced | 4,639,026 | 7.05% | 293.50 | 686.05 | 213.81 |
| 0.25 Balanced | 4,639,026 | 7.05% | 294.56 | 686.41 | 213.04 |
| 0.24 Fast | 4,753,558 | 7.22% | 276.90 | 602.00 | 226.63 |
| 0.25 Fast | 4,753,558 | 7.22% | 277.29 | 600.43 | 226.31 |
| 0.24 Deep | 4,498,498 | 6.84% | 213.11 | 358.47 | 294.47 |
| 0.25 Deep | 4,498,498 | 6.84% | 214.29 | 357.83 | 292.84 |
| 0.24 Balanced + phrases | 4,639,026 | 7.05% | 293.66 | 692.18 | 213.69 |
| 0.25 Balanced + phrases | 4,639,026 | 7.05% | 289.21 | 682.18 | 216.98 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 264.14 | 797.35 | 237.58 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 286.71 | 1,122.78 | 218.88 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 186.05 | 337.98 | 337.29 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.24 Deep B | 0.25 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C sources | 42,884,251 | 1,859,425 | 1,859,425 | 1,919,584 | -3.13% | 344.49 | 435.72 | 476.95 | 457.73 |
| CLDR JSON | 6,572,682 | 132,672 | 132,672 | 138,372 | -4.12% | 148.76 | 83.29 | 514.58 | 580.51 |
| ICU data | 3,279,984 | 365,499 | 365,499 | 366,764 | -0.34% | 82.65 | 64.57 | 211.99 | 187.05 |
| UnicodeData | 7,901,059 | 179,174 | 179,174 | 185,092 | -3.20% | 409.40 | 302.86 | 648.91 | 548.98 |
| Time zone text | 3,360,164 | 231,100 | 231,100 | 237,752 | -2.80% | 102.30 | 89.05 | 257.98 | 321.58 |
| Time zone .tar.gz | 1,803,305 | 1,730,628 | 1,730,628 | 1,731,200 | -0.03% | 38.73 | 29.22 | 44.49 | 38.12 |

### Deep numeric groups

| Case | Groups | Tried | 42 | 43 | 44 | Dyadic | Decimal | Mask | Lanes | Line | Grid | 64 bit | Saved B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C sources | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CLDR JSON | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ICU data | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| UnicodeData | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Time zone text | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Time zone .tar.gz | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Sensitivity checks

| Subset | Method | Input B | Stored B | Files MiB/s | Memory MiB/s | Files ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Without compressed distributions | 0.24 Deep | 63,998,140 | 2,767,870 | 244.33 | 445.95 | 249.80 |
| Without compressed distributions | 0.25 Deep | 63,998,140 | 2,767,870 | 245.68 | 446.42 | 248.43 |
| Without compressed distributions | 0.25 Balanced | 63,998,140 | 2,906,185 | 295.79 | 676.50 | 206.34 |
| Without compressed distributions | 0.25 Fast | 63,998,140 | 3,020,717 | 277.66 | 590.81 | 219.82 |
| Without compressed distributions | 0.25 Balanced + phrases | 63,998,140 | 2,906,185 | 290.41 | 672.33 | 210.17 |
| Without compressed distributions | TAR + XZ 9e | 63,998,140 | 2,847,564 | 219.20 | 434.22 | 278.43 |
| Without compressed distributions | TAR + Zstd 22 | 63,998,140 | 3,029,080 | 298.34 | 1,118.26 | 204.58 |
| Without compressed distributions | TAR + Zstd 6 | 63,998,140 | 10,963,352 | 273.66 | 786.30 | 223.03 |

## Earlier general corpora

Compared with TAR + XZ 9e, 0.25 Deep was smaller on 5 of 5 cases. It was both smaller and faster in 5 file comparisons and 4 memory comparisons.

These five earlier corpora also informed development. enwik9 accounts for about 77% of the original bytes. Both versions use the earlier local proposal function only on this suite.

| Reference for 0.25 Deep | Size change | File speed change | Memory speed change |
| --- | ---: | ---: | ---: |
| 0.24 Deep | -0.09% | +1.37% | +1.70% |
| TAR + XZ 9e | -10.43% | +264.41% | +42.01% |
| TAR + Zstd 22 | -13.08% | +8.24% | -69.10% |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.24 Balanced | 257,073,543 | 19.82% | 721.75 | 375.70 | 1,714.12 |
| 0.25 Balanced | 256,742,010 | 19.79% | 723.42 | 376.31 | 1,710.17 |
| 0.24 Fast | 260,716,429 | 20.10% | 775.32 | 434.94 | 1,595.68 |
| 0.25 Fast | 259,498,281 | 20.00% | 767.90 | 436.98 | 1,611.11 |
| 0.24 Deep | 241,974,736 | 18.65% | 453.78 | 189.55 | 2,726.33 |
| 0.25 Deep | 241,763,521 | 18.64% | 460.00 | 192.78 | 2,689.50 |
| 0.24 Balanced + phrases | 246,937,108 | 19.04% | 575.81 | 259.61 | 2,148.55 |
| 0.25 Balanced + phrases | 246,726,985 | 19.02% | 571.80 | 259.56 | 2,163.62 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 442.73 | 695.81 | 2,794.38 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 424.99 | 623.95 | 2,911.02 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 126.23 | 135.75 | 9,800.92 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.24 Deep B | 0.25 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 190,135,394 | 190,135,394 | 211,773,576 | -10.22% | 576.91 | 143.49 | 205.06 | 136.39 |
| Silesia | 211,938,580 | 46,401,011 | 46,189,796 | 48,408,536 | -4.58% | 395.58 | 123.97 | 135.48 | 118.06 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 521.82 | 102.65 | 214.39 | 102.26 |
| CPython | 26,921,242 | 3,083,309 | 3,083,309 | 3,429,892 | -10.10% | 162.83 | 54.71 | 236.34 | 207.03 |
| CLDR | 32,692,659 | 394,145 | 394,145 | 539,856 | -26.99% | 97.18 | 38.19 | 599.70 | 681.19 |

### Deep numeric groups

| Case | Groups | Tried | 42 | 43 | 44 | Dyadic | Decimal | Mask | Lanes | Line | Grid | 64 bit | Saved B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Silesia | 13 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| SQLite | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CPython | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CLDR | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Sensitivity checks

| Subset | Method | Input B | Stored B | Files MiB/s | Memory MiB/s | Files ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Without enwik9 | 0.24 Deep | 297,263,073 | 51,839,342 | 290.57 | 166.06 | 975.65 |
| Without enwik9 | 0.25 Deep | 297,263,073 | 51,628,127 | 273.53 | 160.45 | 1,036.43 |
| Without enwik9 | 0.25 Balanced | 297,263,073 | 53,571,193 | 397.79 | 310.21 | 712.67 |
| Without enwik9 | 0.25 Fast | 297,263,073 | 55,088,244 | 437.35 | 578.62 | 648.21 |
| Without enwik9 | 0.25 Balanced + phrases | 297,263,073 | 52,802,270 | 382.57 | 285.37 | 741.02 |
| Without enwik9 | TAR + XZ 9e | 297,263,073 | 58,136,568 | 89.86 | 133.62 | 3,154.84 |
| Without enwik9 | TAR + Zstd 22 | 297,263,073 | 64,481,803 | 187.59 | 693.42 | 1,511.20 |
| Without enwik9 | TAR + Zstd 6 | 297,263,073 | 76,229,728 | 190.14 | 740.05 | 1,490.99 |

## Measurement and verification

**File restoration** covers reading, decoding, checking and writing. ACA uses up to four group workers with a 512 MiB scheduling target. Direct XZ and Zstd baselines read the stream, check SHA-256 and write the file in process. TAR timings include bsdtar startup. Directory creation and startup can dominate small cases.

**Memory restoration** decodes preloaded data with one worker and SHA-256, with no writes. ACA expands unique groups and external references. TAR includes headers and padding. Direct streams yield just the input bytes. See `decoded_bytes` in the JSON for expanded amounts. Rates use the logical size of the inputs, including duplicated bytes.

**Aggregation** divides input MiB by the sum of per-case median restore times. Order rotates across nine rounds on each suite except the general corpora, which use five. Size and speed come from the same archive. Relative changes use the reference value as denominator. Small timing differences are sensitive to load and cache state.

**Verification** covers 4,019 file trials and 4,019 memory trials, plus 558 same-archive trials in each mode. Each run rechecks file sizes and SHA-256 outside the timer. Compatibility controls read 144 archives from 0.24 with the new extension and 144 from 0.25 without ACA kernels.

**Environment** was Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. Each ACA release used its matching extended build. The run used no external AI or trained model.

SHA-256 of the pre-download protocol including 96 component hashes `35c2b66d885cff517e60bdbec95e3ab500c7d89b75a810da091ab7614db2c6e8`

SHA-256 including build identities, the input hash module and measurement settings `25dc09e6c4a5316bedeae37601221e3ab16c0fef597c41fa466c8adba1363aba`

## Comparing readers on the same bytes

Both readers restore the very same 0.24 Balanced archive. This isolates the cost of reading existing data. Rates are in MiB/s, with changes relative to 0.24.

| Suite | Stored B | 0.24 files | 0.25 files | Δ | 0.24 memory | 0.25 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CESM-ATM · 32-bit | 54,380,302 | 343.87 | 343.94 | +0.02% | 385.12 | 381.87 | -0.84% |
| XGC · 64-bit | 124,344,143 | 743.49 | 736.95 | -0.88% | 457.81 | 458.23 | +0.09% |
| Synthetic controls | 2,975,469 | 144.88 | 144.40 | -0.34% | 255.77 | 252.72 | -1.20% |
| Earlier terrain grids | 20,651,123 | 797.07 | 804.03 | +0.87% | 373.26 | 374.52 | +0.34% |
| Version histories | 4,639,026 | 295.48 | 293.77 | -0.58% | 688.31 | 690.20 | +0.27% |

## Compression time in seconds

Totals use single wall times under concurrent load and give a cost estimate. ACA used up to four workers. Planning, canonical TAR creation and separate final checks are excluded. Of 471 archives, 358 were packed for this study. The 42 history, 35 general and 36 terrain archives retained with matching hashes use earlier pack times. Restore times were all measured again.

| Method | CESM-ATM · 32-bit | XGC · 64-bit | Synthetic controls | Earlier terrain grids | Version histories | Earlier general corpora |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.24 Balanced | 220.31 | 93.71 | 10.91 | 12.89 | 60.01 | 414.41 |
| 0.25 Balanced | 86.55 | 79.43 | 13.43 | 13.41 | 67.21 | 519.29 |
| 0.24 Fast | 207.76 | 299.09 | 9.72 | 129.82 | 50.88 | 387.69 |
| 0.25 Fast | 78.04 | 188.11 | 12.47 | 102.31 | 59.41 | 713.15 |
| 0.24 Deep | 220.08 | 95.58 | 12.25 | 183.88 | 123.36 | 3,080.42 |
| 0.25 Deep | 102.67 | 135.65 | 15.25 | 167.05 | 146.05 | 3,398.73 |
| 0.24 Balanced + phrases | 219.87 | 101.93 | 10.68 | 139.64 | 84.95 | 971.83 |
| 0.25 Balanced + phrases | 80.56 | 79.15 | 14.03 | 116.94 | 91.56 | 1,147.13 |
| TAR + Zstd 6 | 0.66 | 0.62 | 0.20 | 1.56 | 0.49 | 16.02 |
| TAR + Zstd 22 | 24.61 | 50.19 | 2.54 | 63.24 | 7.92 | 894.77 |
| TAR + XZ 9e | 33.52 | 65.24 | 2.84 | 58.69 | 18.35 | 661.54 |
| Zstd 6 | 0.55 | 0.43 | 0.13 | 1.52 | — | — |
| Zstd 22 | 24.37 | 48.94 | 2.13 | 63.75 | — | — |
| XZ 9e | 34.09 | 64.83 | 2.62 | 58.57 | — | — |

## Sources and selection

The [SDRBench catalog](https://sdrbench.github.io/datasets.html) credits Mark Taylor at SNL for the [CESM-ATM](https://huggingface.co/datasets/sdrbench/cesm-atm) climate simulation and Princeton Plasma Physics Laboratory for the [XGC](https://huggingface.co/datasets/sdrbench/xgc) fusion simulation. Consult the distribution pages for use and citation terms.

We froze the manifests and code before downloading the fields. Select indices 0, 16, 32, 48 and 64 in the 2D CESM-ATM manifest order. Include all four XGC fields at step 08100. Each link points to the exact revision. The [input definitions](../examples/field_inputs.py) include full file and manifest hashes. Each comparison uses the complete original bytes.

| Suite | File | Shape | Bytes | SHA-256 prefix |
| --- | --- | --- | ---: | ---: |
| CESM-ATM · 32-bit | [AEROD_v](https://huggingface.co/datasets/sdrbench/cesm-atm/resolve/461ce06b8ae6e00a3192b3c1d523d3e4c8668901/1800x3600/AEROD_v_1_1800_3600.f32) | 1800 × 3600 | 25,920,000 | `472f169e668049fa` |
| CESM-ATM · 32-bit | [FSDS](https://huggingface.co/datasets/sdrbench/cesm-atm/resolve/461ce06b8ae6e00a3192b3c1d523d3e4c8668901/1800x3600/FSDS_1_1800_3600.f32) | 1800 × 3600 | 25,920,000 | `4b89af52db1a06f1` |
| CESM-ATM · 32-bit | [ODV_bcar1](https://huggingface.co/datasets/sdrbench/cesm-atm/resolve/461ce06b8ae6e00a3192b3c1d523d3e4c8668901/1800x3600/ODV_bcar1_1_1800_3600.f32) | 1800 × 3600 | 25,920,000 | `420159cb156ec12a` |
| CESM-ATM · 32-bit | [PRECSC](https://huggingface.co/datasets/sdrbench/cesm-atm/resolve/461ce06b8ae6e00a3192b3c1d523d3e4c8668901/1800x3600/PRECSC_1_1800_3600.f32) | 1800 × 3600 | 25,920,000 | `b119c24e214d39d1` |
| CESM-ATM · 32-bit | [SWCF](https://huggingface.co/datasets/sdrbench/cesm-atm/resolve/461ce06b8ae6e00a3192b3c1d523d3e4c8668901/1800x3600/SWCF_1_1800_3600.f32) | 1800 × 3600 | 25,920,000 | `8b51dfa2e9ae91e4` |
| XGC · 64-bit | [dpot](https://huggingface.co/datasets/sdrbench/xgc/resolve/03a6aba01a93db8eab3fc2f41c9c17672b78f6d4/xgc/xgc.3d.08100.bp_dpot_20694x512_double) | 20694 × 512 | 84,762,624 | `f79c98f380218737` |
| XGC · 64-bit | [iden](https://huggingface.co/datasets/sdrbench/xgc/resolve/03a6aba01a93db8eab3fc2f41c9c17672b78f6d4/xgc/xgc.3d.08100.bp_iden_20694x512_double) | 20694 × 512 | 84,762,624 | `b194bfbc623981f4` |
| XGC · 64-bit | [pot0](https://huggingface.co/datasets/sdrbench/xgc/resolve/03a6aba01a93db8eab3fc2f41c9c17672b78f6d4/xgc/xgc.3d.08100.bp_pot0_20694_double) | 20694 | 165,552 | `180532c89b2c2a80` |
| XGC · 64-bit | [potm0](https://huggingface.co/datasets/sdrbench/xgc/resolve/03a6aba01a93db8eab3fc2f41c9c17672b78f6d4/xgc/xgc.3d.08100.bp_potm0_20694_double) | 20694 | 165,552 | `a2ead1e25a3a1ca2` |

The six Skadi tiles come from [0.23](PUBLIC-0.23.md). The 284 files in the version comparison come from [0.24](PUBLIC-0.24.md). The [generator](../examples/field_synthetic.py) uses seed 7781045. No datasets ship with the release. Save the following six downloads under the listed names to reproduce the general comparison.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.25.0 source root. Set `--reference` to a trusted separate installation of 0.24.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

Use separate fresh directories for fields, terrain and releases. For offline preparation replace `--fetch` with `--downloads` and the corresponding directory. Generate the synthetic controls locally.

```sh
python -m examples.field_inputs fields --fetch
python -m examples.field_synthetic controls
python -m examples.plane_inputs tiles --select terrain --fetch
python -m examples.history_inputs versions --fetch
python -m examples.compare_fields fp32 --inputs fields --reference ../ACA-0.24-install --portable --memory-test --same-archive > fp32.jsonl
python -m examples.compare_fields fp64 --inputs fields --reference ../ACA-0.24-install --portable --memory-test --same-archive > fp64.jsonl
python -m examples.compare_fields generated --inputs controls --reference ../ACA-0.24-install --portable --memory-test --same-archive > generated.jsonl
python -m examples.compare_fields terrain --inputs tiles --reference ../ACA-0.24-install --portable --memory-test --same-archive > terrain.jsonl
python -m examples.compare_fields history --inputs versions --reference ../ACA-0.24-install --portable --memory-test --same-archive > history.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca25-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_fields macro --inputs downloads --reference ../ACA-0.24-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `downloads`, `fields`, `tiles`, `versions`, `controls` and output logs stay in place.

Run `python -m unittest tests.test_results25` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
