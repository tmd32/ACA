# ACA 0.24 · Compressing and restoring multiple revisions

[한국어](PUBLIC-0.24.ko.md) · [HTML](PUBLIC-0.24.html) · [CSV](results/public-0.24.csv) · [JSON](results/public-0.24.json) · [Edit model](EDITS.md)

For **284 public files**, size with 0.24 Deep changed by -0.00% versus 0.23 Deep in ordinary groups and by -2.03% with file frames. This study measures how changed positions, reordered rows and numeric edits affect compression. Recovery requires no training or original files.

**Reading the table** is easiest by row. Negative size changes mean less storage. XZ and Zstd compress a canonical TAR per case. The first two rows share the same inputs. Keep them separate. Time zone text and compressed packages cover the same releases, so a second breakdown excludes the packages.

| Suite | Input B | 0.24 Deep B | vs 0.23 | vs XZ 9e | vs Zstd 22 | Files MiB/s | Memory MiB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Public versions · grouped | 65,801,445 | 4,498,498 | -0.00% | -1.75% | -5.53% | 192.20 | 338.92 |
| Public versions · file frames | 65,801,445 | 5,164,145 | -2.03% | +12.78% | +8.45% | 185.95 | 424.99 |
| Synthetic revisions and controls | 30,205,497 | 7,743,697 | -2.34% | -5.40% | -8.06% | 305.70 | 810.53 |
| Earlier general corpora | 1,297,263,073 | 241,974,736 | +0.00% | -10.35% | -13.01% | 423.08 | 189.11 |

### Effect of closing groups at file boundaries

Each pair compares ordinary groups and `--file-frames` on identical files. Each change uses its own grouped result as reference. References to earlier groups remain possible with file frames.

| Deep | 0.23 group | 0.23 frames | Δ | 0.24 group | 0.24 frames | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C sources | 1,858,517 | 2,278,228 | +22.58% | 1,859,425 | 2,280,602 | +22.65% |
| CLDR JSON | 132,672 | 168,590 | +27.07% | 132,672 | 168,597 | +27.08% |
| ICU data | 366,772 | 542,835 | +48.00% | 365,499 | 448,888 | +22.82% |
| UnicodeData | 179,144 | 203,204 | +13.43% | 179,174 | 194,031 | +8.29% |
| Time zone text | 231,002 | 278,676 | +20.64% | 231,100 | 272,183 | +17.78% |
| Time zone .tar.gz | 1,730,608 | 1,799,842 | +4.00% | 1,730,628 | 1,799,844 | +4.00% |
| All | 4,498,715 | 5,271,375 | +17.18% | 4,498,498 | 5,164,145 | +14.80% |
| Without .tar.gz | 2,768,107 | 3,471,533 | +25.41% | 2,767,870 | 3,364,301 | +21.55% |

### Reading the edit counters

The Deep tables report groups stored with method 41, then their aligned, shifted and reordered block counts. In-group savings compare each winner with its own ordinary control. Changes in order or boundaries also affect total size, so the local savings need not equal the version difference. Z counts edit references to earlier groups. X+Y+Z includes bytes predicted by earlier methods.

**Profiles** use optimized planning with extended modules in both versions. Balanced weighs size and restore time. Fast favors decoding, Deep uses `--goal smallest --deep`, and Balanced + phrases permits additional phrase search. Timed choices can change when repacking.

## Public versions · grouped

Total size with 0.24 Deep changed by -0.00% versus 0.23 Deep and -1.75% versus TAR + XZ 9e. Of 6 cases, 1 were smaller than the earlier Deep archives and 1 tied. Of the 6 cases smaller than XZ, 5 also restored faster to files and 4 also restored faster in memory.

Each public source contributes four releases. Code and measurement settings were pinned before retrieval. Ordinary groups can share compression history across files.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 4,637,332 | 7.05% | 254.43 | 627.48 | 246.65 |
| 0.24 Balanced | 4,639,026 | 7.05% | 257.50 | 635.05 | 243.70 |
| 0.23 Fast | 4,749,660 | 7.22% | 238.46 | 543.90 | 263.16 |
| 0.24 Fast | 4,753,558 | 7.22% | 241.03 | 538.82 | 260.36 |
| 0.23 Deep | 4,498,715 | 6.84% | 172.07 | 283.00 | 364.69 |
| 0.24 Deep | 4,498,498 | 6.84% | 192.20 | 338.92 | 326.51 |
| 0.23 Balanced + phrases | 4,637,332 | 7.05% | 253.01 | 621.59 | 248.03 |
| 0.24 Balanced + phrases | 4,639,026 | 7.05% | 257.24 | 637.72 | 243.94 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 216.35 | 764.66 | 290.06 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 243.58 | 1,025.93 | 257.63 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 156.46 | 307.39 | 401.08 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.23 Deep B | 0.24 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C sources | 42,884,251 | 1,858,517 | 1,859,425 | 1,919,584 | -3.13% | 324.21 | 365.02 | 472.02 | 408.19 |
| CLDR JSON | 6,572,682 | 132,672 | 132,672 | 138,372 | -4.12% | 129.07 | 69.82 | 463.11 | 546.85 |
| ICU data | 3,279,984 | 366,772 | 365,499 | 366,764 | -0.34% | 69.46 | 54.53 | 187.84 | 173.97 |
| UnicodeData | 7,901,059 | 179,144 | 179,174 | 185,092 | -3.20% | 367.27 | 247.09 | 610.34 | 508.12 |
| Time zone text | 3,360,164 | 231,002 | 231,100 | 237,752 | -2.80% | 88.99 | 72.79 | 243.23 | 304.48 |
| Time zone .tar.gz | 1,803,305 | 1,730,608 | 1,730,628 | 1,731,200 | -0.03% | 34.23 | 25.52 | 40.17 | 34.98 |

### Deep edit counts

| Case | Groups | Edit groups | Aligned | Shifted | Reordered | Within group B | Z blocks | X+Y+Z bytes | In-group savings B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C sources | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CLDR JSON | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| ICU data | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| UnicodeData | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Time zone text | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Time zone .tar.gz | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Excluding compressed time zone packages

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 2,904,518 | 4.54% | 254.87 | 618.09 | 239.47 |
| 0.24 Balanced | 2,906,185 | 4.54% | 258.85 | 625.94 | 235.79 |
| 0.23 Fast | 3,016,846 | 4.71% | 239.10 | 534.83 | 255.27 |
| 0.24 Fast | 3,020,717 | 4.72% | 240.96 | 529.83 | 253.30 |
| 0.23 Deep | 2,768,107 | 4.33% | 193.50 | 340.97 | 315.42 |
| 0.24 Deep | 2,767,870 | 4.32% | 220.92 | 428.75 | 276.27 |
| 0.23 Balanced + phrases | 2,904,518 | 4.54% | 254.08 | 612.50 | 240.21 |
| 0.24 Balanced + phrases | 2,906,185 | 4.54% | 257.64 | 628.76 | 236.89 |
| TAR + Zstd 6 | 10,963,352 | 17.13% | 223.19 | 754.50 | 273.46 |
| TAR + Zstd 22 | 3,029,080 | 4.73% | 252.49 | 1,020.60 | 241.72 |
| TAR + XZ 9e | 2,847,564 | 4.45% | 182.90 | 393.79 | 333.70 |

## Public versions · file frames

Total size with 0.24 Deep changed by -2.03% versus 0.23 Deep and +12.78% versus TAR + XZ 9e. Of 6 cases, 3 were smaller than the earlier Deep archives and 0 tied. Of the 0 cases smaller than XZ, 0 also restored faster to files and 0 also restored faster in memory.

Only the ACA group boundary option changes on these files. The TAR references retain their normal layout. Their identical bytes were timed again.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 5,435,016 | 8.26% | 203.92 | 592.03 | 307.73 |
| 0.24 Balanced | 5,323,107 | 8.09% | 203.97 | 632.11 | 307.66 |
| 0.23 Fast | 5,542,988 | 8.42% | 200.35 | 651.88 | 313.22 |
| 0.24 Fast | 5,413,149 | 8.23% | 200.08 | 678.00 | 313.64 |
| 0.23 Deep | 5,271,375 | 8.01% | 185.78 | 401.29 | 337.77 |
| 0.24 Deep | 5,164,145 | 7.85% | 185.95 | 424.99 | 337.47 |
| 0.23 Balanced + phrases | 5,363,935 | 8.15% | 198.61 | 527.77 | 315.96 |
| 0.24 Balanced + phrases | 5,256,229 | 7.99% | 194.53 | 554.84 | 322.59 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 222.98 | 710.36 | 281.43 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 236.74 | 1,036.35 | 265.07 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 155.89 | 304.93 | 402.54 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.23 Deep B | 0.24 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C sources | 42,884,251 | 2,278,228 | 2,280,602 | 1,919,584 | +18.81% | 190.66 | 360.97 | 456.08 | 415.54 |
| CLDR JSON | 6,572,682 | 168,590 | 168,597 | 138,372 | +21.84% | 164.42 | 70.39 | 536.03 | 562.25 |
| ICU data | 3,279,984 | 542,835 | 448,888 | 366,764 | +22.39% | 153.13 | 51.67 | 182.52 | 163.80 |
| UnicodeData | 7,901,059 | 203,204 | 194,031 | 185,092 | +4.83% | 185.33 | 254.68 | 508.72 | 474.06 |
| Time zone text | 3,360,164 | 278,676 | 272,183 | 237,752 | +14.48% | 186.90 | 75.03 | 245.54 | 299.05 |
| Time zone .tar.gz | 1,803,305 | 1,799,842 | 1,799,844 | 1,731,200 | +3.97% | 260.24 | 25.54 | 1,333.05 | 34.04 |

### Deep edit counts

| Case | Groups | Edit groups | Aligned | Shifted | Reordered | Within group B | Z blocks | X+Y+Z bytes | In-group savings B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C sources | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 30,214,299 | 0 |
| CLDR JSON | 63 | 0 | 0 | 0 | 0 | 0 | 6 | 4,908,756 | 0 |
| ICU data | 28 | 0 | 0 | 0 | 0 | 0 | 17 | 1,552,064 | 0 |
| UnicodeData | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 5,925,056 | 0 |
| Time zone text | 10 | 0 | 0 | 0 | 0 | 0 | 3 | 2,495,312 | 0 |
| Time zone .tar.gz | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Excluding compressed time zone packages

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 3,635,174 | 5.68% | 202.70 | 582.14 | 301.10 |
| 0.24 Balanced | 3,523,263 | 5.51% | 202.87 | 622.89 | 300.85 |
| 0.23 Fast | 3,743,146 | 5.85% | 199.25 | 642.33 | 306.31 |
| 0.24 Fast | 3,613,305 | 5.65% | 199.09 | 668.68 | 306.56 |
| 0.23 Deep | 3,471,533 | 5.42% | 184.69 | 393.52 | 330.46 |
| 0.24 Deep | 3,364,301 | 5.26% | 184.47 | 416.99 | 330.86 |
| 0.23 Balanced + phrases | 3,564,093 | 5.57% | 197.74 | 518.61 | 308.65 |
| 0.24 Balanced + phrases | 3,456,385 | 5.40% | 193.02 | 545.86 | 316.20 |
| TAR + Zstd 6 | 10,963,352 | 17.13% | 230.42 | 700.44 | 264.88 |
| TAR + Zstd 22 | 3,029,080 | 4.73% | 247.61 | 1,032.64 | 246.49 |
| TAR + XZ 9e | 2,847,564 | 4.45% | 182.08 | 393.06 | 335.19 |

## Synthetic revisions and controls

Total size with 0.24 Deep changed by -2.34% versus 0.23 Deep and -5.40% versus TAR + XZ 9e. Of 8 cases, 6 were smaller than the earlier Deep archives and 2 tied. Of the 6 cases smaller than XZ, 6 also restored faster to files and 6 also restored faster in memory.

Generated controls include changed records, inserted and deleted rows, JSON reordering, SQLite updates, block permutations and byte insertions. We report all cases and a subset without independent data and exact duplicates. Project savings require a separate measurement.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 7,981,083 | 26.42% | 324.31 | 963.60 | 88.82 |
| 0.24 Balanced | 7,745,782 | 25.64% | 318.66 | 898.27 | 90.40 |
| 0.23 Fast | 8,011,239 | 26.52% | 342.61 | 1,209.60 | 84.08 |
| 0.24 Fast | 7,911,807 | 26.19% | 350.40 | 1,273.26 | 82.21 |
| 0.23 Deep | 7,929,558 | 26.25% | 243.14 | 489.39 | 118.47 |
| 0.24 Deep | 7,743,697 | 25.64% | 305.70 | 810.53 | 94.23 |
| 0.23 Balanced + phrases | 7,980,563 | 26.42% | 322.57 | 949.15 | 89.30 |
| 0.24 Balanced + phrases | 7,745,005 | 25.64% | 321.45 | 894.89 | 89.61 |
| TAR + Zstd 6 | 9,100,949 | 30.13% | 189.40 | 1,183.94 | 152.09 |
| TAR + Zstd 22 | 8,422,673 | 27.88% | 184.67 | 1,126.63 | 155.99 |
| TAR + XZ 9e | 8,185,536 | 27.10% | 119.14 | 245.68 | 241.79 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.23 Deep B | 0.24 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed records | 3,932,000 | 548,619 | 510,542 | 650,464 | -21.51% | 287.10 | 83.44 | 762.69 | 128.02 |
| Inserted and deleted rows | 3,931,760 | 607,881 | 548,488 | 781,184 | -29.79% | 273.05 | 64.31 | 604.08 | 91.07 |
| Reordered JSON | 3,807,420 | 252,320 | 165,759 | 226,976 | -26.97% | 227.87 | 132.83 | 397.21 | 296.04 |
| SQLite database | 2,805,760 | 171,900 | 171,872 | 170,308 | +0.92% | 172.89 | 106.03 | 319.42 | 270.32 |
| Shuffled blocks | 3,932,160 | 818,037 | 817,390 | 817,352 | +0.00% | 393.66 | 168.56 | 1,539.28 | 575.50 |
| Inserted bytes | 3,932,077 | 811,825 | 810,670 | 815,064 | -0.54% | 387.60 | 163.77 | 1,550.58 | 574.75 |
| Unrelated bytes | 3,932,160 | 3,932,357 | 3,932,357 | 3,935,760 | -0.09% | 384.75 | 184.30 | 2,213.96 | 637.07 |
| Exact copies | 3,932,160 | 786,619 | 786,619 | 788,428 | -0.23% | 529.83 | 183.10 | 10,729.61 | 658.32 |

### Deep edit counts

| Case | Groups | Edit groups | Aligned | Shifted | Reordered | Within group B | Z blocks | X+Y+Z bytes | In-group savings B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed records | 1 | 1 | 4 | 0 | 0 | 3,145,600 | 0 | 0 | 37,653 |
| Inserted and deleted rows | 1 | 1 | 0 | 4 | 0 | 3,145,360 | 0 | 0 | 51,939 |
| Reordered JSON | 1 | 1 | 0 | 0 | 4 | 3,043,607 | 0 | 0 | 60,452 |
| SQLite database | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Shuffled blocks | 1 | 1 | 0 | 0 | 4 | 3,145,728 | 0 | 0 | 647 |
| Inserted bytes | 1 | 1 | 0 | 4 | 0 | 3,145,645 | 0 | 0 | 945 |
| Unrelated bytes | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Exact copies | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Six edited sets

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 3,262,107 | 14.60% | 292.19 | 765.56 | 72.92 |
| 0.24 Balanced | 3,026,806 | 13.55% | 289.01 | 709.54 | 73.72 |
| 0.23 Fast | 3,292,263 | 14.74% | 319.08 | 979.29 | 66.77 |
| 0.24 Fast | 3,192,831 | 14.29% | 328.76 | 1,035.95 | 64.81 |
| 0.23 Deep | 3,210,582 | 14.37% | 210.67 | 375.05 | 101.14 |
| 0.24 Deep | 3,024,721 | 13.54% | 275.25 | 636.07 | 77.41 |
| 0.23 Balanced + phrases | 3,261,587 | 14.60% | 294.41 | 752.87 | 72.37 |
| 0.24 Balanced + phrases | 3,026,029 | 13.54% | 294.01 | 706.77 | 72.47 |
| TAR + Zstd 6 | 4,378,797 | 19.60% | 186.89 | 1,109.55 | 114.00 |
| TAR + Zstd 22 | 3,700,542 | 16.56% | 180.19 | 1,059.15 | 118.24 |
| TAR + XZ 9e | 3,461,348 | 15.49% | 106.02 | 201.64 | 200.96 |

## Earlier general corpora

Total size with 0.24 Deep changed by +0.00% versus 0.23 Deep and -10.35% versus TAR + XZ 9e. Of 5 cases, 1 were smaller than the earlier Deep archives and 3 tied. Of the 5 cases smaller than XZ, 5 also restored faster to files and 4 also restored faster in memory.

These earlier corpora also informed development. enwik9 contributes about 77% of the original bytes. Both versions use the earlier local proposal function only on this suite.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 257,078,927 | 19.82% | 633.07 | 364.54 | 1,954.24 |
| 0.24 Balanced | 257,073,543 | 19.82% | 620.27 | 362.50 | 1,994.55 |
| 0.23 Fast | 260,712,998 | 20.10% | 685.87 | 432.67 | 1,803.79 |
| 0.24 Fast | 260,716,429 | 20.10% | 741.95 | 416.98 | 1,667.44 |
| 0.23 Deep | 241,973,309 | 18.65% | 422.75 | 187.84 | 2,926.49 |
| 0.24 Deep | 241,974,736 | 18.65% | 423.08 | 189.11 | 2,924.16 |
| 0.23 Balanced + phrases | 246,935,580 | 19.04% | 315.73 | 271.43 | 3,918.49 |
| 0.24 Balanced + phrases | 246,937,108 | 19.04% | 511.11 | 274.69 | 2,420.56 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 393.47 | 667.32 | 3,144.22 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 375.02 | 616.33 | 3,298.94 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 108.31 | 135.24 | 11,422.90 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.23 Deep B | 0.24 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 190,135,394 | 190,135,394 | 211,773,576 | -10.22% | 520.21 | 123.47 | 202.15 | 135.42 |
| Silesia | 211,938,580 | 46,401,011 | 46,401,011 | 48,408,536 | -4.15% | 398.35 | 107.62 | 131.46 | 119.43 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 469.78 | 89.69 | 205.33 | 100.03 |
| CPython | 26,921,242 | 3,083,558 | 3,083,309 | 3,429,892 | -10.10% | 154.40 | 47.21 | 227.56 | 207.30 |
| CLDR | 32,692,659 | 392,469 | 394,145 | 539,856 | -26.99% | 85.41 | 31.06 | 569.66 | 695.44 |

### Deep edit counts

| Case | Groups | Edit groups | Aligned | Shifted | Reordered | Within group B | Z blocks | X+Y+Z bytes | In-group savings B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Silesia | 26 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| SQLite | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CPython | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| CLDR | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Excluding enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 53,908,110 | 18.13% | 362.93 | 301.43 | 781.11 |
| 0.24 Balanced | 53,902,726 | 18.13% | 341.38 | 293.97 | 830.43 |
| 0.23 Fast | 56,302,961 | 18.94% | 429.88 | 568.59 | 659.47 |
| 0.24 Fast | 56,306,392 | 18.94% | 422.02 | 581.65 | 671.74 |
| 0.23 Deep | 51,837,915 | 17.44% | 263.45 | 161.49 | 1,076.08 |
| 0.24 Deep | 51,839,342 | 17.44% | 259.87 | 155.38 | 1,090.91 |
| 0.23 Balanced + phrases | 53,010,865 | 17.83% | 331.83 | 272.55 | 854.32 |
| 0.24 Balanced + phrases | 53,012,393 | 17.83% | 330.12 | 274.98 | 858.76 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 167.53 | 734.02 | 1,692.17 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 159.93 | 686.04 | 1,772.59 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 76.64 | 134.60 | 3,698.85 |

## Measurement and verification

**File restoration** includes reading, decoding, publishing output and built-in checks. ACA uses up to four group workers with a 512 MiB scheduling target. TAR timings include bsdtar startup. File counts and startup cost matter on small inputs.

**Memory restoration** times a single worker decoding preloaded data with SHA-256 and no writes. ACA expands unique groups and applies external X, Y and Z references. The TAR path expands the complete stream including headers and padding. The JSON field `decoded_bytes` gives the expanded size. Rates use logical input bytes, including reused bytes. The exact-copy rate therefore cannot be read as physical memory bandwidth.

**Aggregation** divides input MiB by the sum of per-case median restore times. Order rotates for nine rounds on version sets and five on general corpora. Size and speed always come from the same archive. Relative changes use the reference value as denominator. Small timing differences are sensitive to load and cache state.

**Verification** covers 2,255 file trials, 2,255 memory trials and 360 additional same-archive trials per mode. Each run rechecks per-file sizes and SHA-256 outside the timer. Compatibility controls read 100 archives from 0.23 with the new extension and 100 from 0.24 without ACA kernels.

**Environment** was Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. Each ACA release used its matching extended build. The run used no external AI or trained model.

SHA-256 of the pre-download protocol including 88 component hashes `70684cbed44910ada8525c10936df5473d2f03bfda76941edd3c4c5089e17783`

SHA-256 including build identities, the input hash module and measurement settings `23f71729a90845d445982643a08ac7dab2b7340cb271697bdbebd77702084966`

## Comparing readers on the same bytes

Both readers restore the very same 0.23 Balanced archive. This isolates the cost of reading existing data. Rates are in MiB/s, with changes relative to 0.23.

| Suite | Stored B | 0.23 files | 0.24 files | Δ | 0.23 memory | 0.24 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Public versions · grouped | 4,637,332 | 285.23 | 285.16 | -0.03% | 683.36 | 676.83 | -0.95% |
| Public versions · file frames | 5,435,016 | 230.72 | 230.52 | -0.09% | 631.69 | 624.71 | -1.10% |
| Synthetic revisions and controls | 7,981,083 | 367.51 | 365.32 | -0.60% | 1,002.93 | 999.11 | -0.38% |

## Compression time in seconds

Sums of single pack times under concurrent load give a cost estimate. ACA used up to four workers. Planning, canonical TAR creation and separate final checks are excluded. Among 275 comparisons, 222 archives were made for this study. The 35 retained general results use earlier pack times. The 18 TAR references for file frames use the same archives as grouped versions. Restore times were all measured again.

| Method | Public versions · grouped | Public versions · file frames | Synthetic revisions and controls | Earlier general corpora |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 39.21 | 15.09 | 39.49 | 362.25 |
| 0.24 Balanced | 60.01 | 17.40 | 48.29 | 414.41 |
| 0.23 Fast | 32.79 | 14.66 | 37.04 | 303.62 |
| 0.24 Fast | 50.88 | 16.34 | 43.01 | 387.69 |
| 0.23 Deep | 73.30 | 22.60 | 44.89 | 2,702.73 |
| 0.24 Deep | 123.36 | 26.52 | 57.48 | 3,080.42 |
| 0.23 Balanced + phrases | 51.68 | 18.76 | 43.33 | 774.72 |
| 0.24 Balanced + phrases | 84.95 | 19.44 | 50.06 | 971.83 |
| TAR + Zstd 6 | 0.49 | — | 0.12 | 16.02 |
| TAR + Zstd 22 | 7.92 | — | 13.75 | 894.77 |
| TAR + XZ 9e | 18.35 | — | 5.32 | 661.54 |

## Source files and preparation

We pinned lengths and SHA-256 hashes for 20 downloads. The links identify the actual releases. SQLite identifiers follow the distribution ZIP names. Place releases in chronological order under `r0` through `r3`, with member bytes unchanged.

| Source | Releases | Selection | Files | Input B |
| --- | --- | --- | ---: | ---: |
| [SQLite](https://www.sqlite.org/chronology.html) | [3450000](https://www.sqlite.org/2024/sqlite-amalgamation-3450000.zip) · [3450300](https://www.sqlite.org/2024/sqlite-amalgamation-3450300.zip) · [3460100](https://www.sqlite.org/2024/sqlite-amalgamation-3460100.zip) · [3470200](https://www.sqlite.org/2024/sqlite-amalgamation-3470200.zip) | sqlite3.c, shell.c, two headers | 16 | 42,884,251 |
| [CLDR JSON](https://github.com/unicode-org/cldr-json) | [43.1.0](https://registry.npmjs.org/cldr-core/-/cldr-core-43.1.0.tgz) · [44.1.0](https://registry.npmjs.org/cldr-core/-/cldr-core-44.1.0.tgz) · [45.0.0](https://registry.npmjs.org/cldr-core/-/cldr-core-45.0.0.tgz) · [46.0.0](https://registry.npmjs.org/cldr-core/-/cldr-core-46.0.0.tgz) | All package JSON files | 156 | 6,572,682 |
| [ICU4J](https://unicode-org.github.io/icu/userguide/icu_data/) | [72.1](https://repo.maven.apache.org/maven2/com/ibm/icu/icu4j/72.1/icu4j-72.1.jar) · [73.2](https://repo.maven.apache.org/maven2/com/ibm/icu/icu4j/73.2/icu4j-73.2.jar) · [74.2](https://repo.maven.apache.org/maven2/com/ibm/icu/icu4j/74.2/icu4j-74.2.jar) · [75.1](https://repo.maven.apache.org/maven2/com/ibm/icu/icu4j/75.1/icu4j-75.1.jar) | Locale resources and normalization and collation data | 60 | 3,279,984 |
| [UCD](https://www.unicode.org/Public/) | [14.0.0](https://www.unicode.org/Public/14.0.0/ucd/UnicodeData.txt) · [15.0.0](https://www.unicode.org/Public/15.0.0/ucd/UnicodeData.txt) · [15.1.0](https://www.unicode.org/Public/15.1.0/ucd/UnicodeData.txt) · [16.0.0](https://www.unicode.org/Public/16.0.0/ucd/UnicodeData.txt) | UnicodeData.txt | 4 | 7,901,059 |
| [IANA](https://data.iana.org/time-zones/releases/) | [2023a](https://data.iana.org/time-zones/releases/tzdata2023a.tar.gz) · [2023d](https://data.iana.org/time-zones/releases/tzdata2023d.tar.gz) · [2024a](https://data.iana.org/time-zones/releases/tzdata2024a.tar.gz) · [2024b](https://data.iana.org/time-zones/releases/tzdata2024b.tar.gz) | 11 rule and zone files | 44 | 3,360,164 |
| [IANA gzip](https://data.iana.org/time-zones/releases/) | [2023a](https://data.iana.org/time-zones/releases/tzdata2023a.tar.gz) · [2023d](https://data.iana.org/time-zones/releases/tzdata2023d.tar.gz) · [2024a](https://data.iana.org/time-zones/releases/tzdata2024a.tar.gz) · [2024b](https://data.iana.org/time-zones/releases/tzdata2024b.tar.gz) | Unchanged time zone packages | 4 | 1,803,305 |

After validating downloads, the [selection script](../examples/history_inputs.py) reads only the specified data. [File identities](../examples/history_digests.py) cover both releases and individual inputs. The source package includes no benchmark datasets. Check each project's terms before reuse.

The [fixed generator](../examples/history_synthetic.py) creates five versions per case with seed 1729183. SQLite serialization can vary by library. The run used SQLite 3.53.4. Input preparation stops if file hashes differ.

See the [preceding study](PUBLIC-0.23.md) for general corpus credits and preparation. Six downloads use the earlier SHA-256 values.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.24.0 source root. Set `--reference` to a trusted separate installation of 0.23.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

Use `--fetch` to prepare the public versions, or pass `--downloads downloads` for existing releases. Reuse the same input directory for `history` and `frames`. The generator works offline.

```sh
python -m examples.history_inputs versions --fetch
python -m examples.history_inputs controls --suite generated
python -m examples.compare_edits history --inputs versions --reference ../ACA-0.23-install --portable --memory-test --same-archive > history.jsonl
python -m examples.compare_edits frames --inputs versions --reference ../ACA-0.23-install --portable --memory-test --same-archive > frames.jsonl
python -m examples.compare_edits generated --inputs controls --reference ../ACA-0.23-install --portable --memory-test --same-archive > generated.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca24-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_edits macro --inputs downloads --reference ../ACA-0.23-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `downloads`, `versions`, `controls` and output logs stay in place.

Run `python -m unittest tests.test_results24` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
