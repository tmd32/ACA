# ACA 0.27 · Size and restore speed on public prefixes

[한국어](PUBLIC-0.27.ko.md) · [Offline comparison](PUBLIC-0.27.html) · [Tuning and limits](PHRASES.md) · [CSV](results/public-0.27.csv) · [Every trial](results/public-0.27.json)

The four inputs are 50 MiB each. On individual files ACA includes name and verification metadata. Direct XZ and Zstd compress only the contents. We also stored the same 200 MiB in one archive and compared it with compressed TAR files. Keep the two workloads separate.

Stored size and relative changes for 0.27 Deep 35,182,445 B · 0.26 Deep -0.31% · XZ 9e -6.75%. Compared with XZ 9e, the file restore rate changed by +28.09% and the memory rate by +28.02%.

Stored size and relative changes for 0.27 Deep 36,452,155 B · 0.26 Deep -0.15% · TAR + XZ 9e -3.35%. Compared with TAR + XZ 9e, the file restore rate changed by +52.23% and the memory rate by +15.23%.

The next table compares ACA with direct compression. The aggregate uses one profile on all four files. Ties show the first registered entry.

| Input | Smallest | Bytes | Files MiB/s | Fastest restore | Bytes | Files MiB/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| English | 0.27 Deep | 9,065,172 | 263.14 | 0.27 Fast | 10,605,804 | 599.38 |
| Source code | 0.27 Deep | 7,847,880 | 236.09 | Zstd 6 | 10,910,707 | 527.38 |
| DBLP XML | 0.27 Deep | 5,017,947 | 285.91 | Zstd 6 | 7,592,356 | 628.74 |
| Pitch values | 0.26 Deep | 13,251,446 | 101.92 | Zstd 6 | 16,276,204 | 439.33 |
| Aggregate | 0.27 Deep | 35,182,445 | 188.24 | Zstd 6 | 48,297,708 | 522.60 |

Use a speed floor in the [offline comparison](PUBLIC-0.27.html). The slowest-round option recalculates each speed using the maximum of the per-round time totals. The default uses a sum of per-case medians. Both describe these measurements on this machine.

## Changes in the encoder

The writer considers two candidate distances for later copies and compares the complete cost with the earlier parse, including the compressed model. The decoder sees a single ordinary stream. Large text groups with strong early results may skip full searches, which can miss smaller candidates. Fast also starts eligible large, mixed binary families at 24 MiB per group.

Path gains count bytes saved against the best original parse for the same layout on selected word-phrase groups. Whole archive changes relative to the matching 0.26 profile also reflect other transforms, grouping and metadata. Compression times were affected by concurrent jobs.

| Suite | Profile | Tried | Phrase | New paths | Kept | Path gain B | Early exits | Archive Δ | 0.26 s | 0.27 s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Separate files | 0.27 Deep | 3 | 3 | 3 | 3 | 110,784 | 0 | -0.31% | 505.49 | 497.90 |
| Separate files | 0.27 Balanced + phrases | 3 | 3 | 3 | 3 | 122,382 | 0 | -0.33% | 331.91 | 335.24 |
| One bundle | 0.27 Deep | 2 | 2 | 2 | 2 | 55,169 | 0 | -0.15% | 467.72 | 564.26 |
| One bundle | 0.27 Balanced + phrases | 2 | 2 | 2 | 2 | 65,106 | 0 | -0.17% | 293.78 | 300.87 |
| Earlier texts | 0.27 Deep | 4 | 4 | 7 | 4 | 9,456 | 0 | -0.49% | 15.47 | 17.86 |
| Earlier texts | 0.27 Balanced + phrases | 3 | 3 | 3 | 3 | 8,523 | 0 | -0.25% | 8.54 | 8.81 |
| Histories | 0.27 Deep | 3 | 2 | 3 | 2 | 17,411 | 0 | -0.47% | 164.62 | 177.26 |
| Histories | 0.27 Balanced + phrases | 2 | 1 | 1 | 1 | 16,736 | 0 | -1.61% | 123.54 | 130.79 |
| General | 0.27 Deep | 15 | 14 | 14 | 14 | 542,343 | 10 | -0.22% | 3,613.92 | 1,211.69 |
| General | 0.27 Balanced + phrases | 15 | 14 | 14 | 14 | 788,382 | 0 | -0.32% | 1,111.87 | 1,246.18 |

## Pairwise wins

Each comparison uses strict wins per case. The bundle is one observation. The last column requires a smaller archive and faster restoration on both paths.

| Suite | ACA | Reference | Smaller | Faster files | Faster memory | Size + files | Size + memory | All three |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Separate files | 0.27 Deep | 0.26 Deep | 3/4 | 1/4 | 1/4 | 0/4 | 1/4 | 0/4 |
| Separate files | 0.27 Deep | XZ 9e | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| Separate files | 0.27 Deep | Zstd 22 | 4/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| Separate files | 0.27 Deep | Zstd 6 | 4/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| Separate files | 0.27 Balanced | 0.26 Balanced | 0/4 | 1/4 | 3/4 | 0/4 | 0/4 | 0/4 |
| Separate files | 0.27 Balanced | XZ 9e | 2/4 | 4/4 | 4/4 | 2/4 | 2/4 | 2/4 |
| Separate files | 0.27 Balanced | Zstd 22 | 3/4 | 1/4 | 1/4 | 0/4 | 0/4 | 0/4 |
| Separate files | 0.27 Balanced | Zstd 6 | 4/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| Separate files | 0.27 Fast | 0.26 Fast | 0/4 | 2/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| Separate files | 0.27 Fast | XZ 9e | 1/4 | 4/4 | 4/4 | 1/4 | 1/4 | 1/4 |
| Separate files | 0.27 Fast | Zstd 22 | 3/4 | 2/4 | 2/4 | 1/4 | 1/4 | 1/4 |
| Separate files | 0.27 Fast | Zstd 6 | 4/4 | 1/4 | 1/4 | 1/4 | 1/4 | 1/4 |
| Separate files | 0.27 Balanced + phrases | 0.26 Balanced + phrases | 3/4 | 2/4 | 2/4 | 1/4 | 2/4 | 1/4 |
| Separate files | 0.27 Balanced + phrases | XZ 9e | 3/4 | 4/4 | 4/4 | 3/4 | 3/4 | 3/4 |
| Separate files | 0.27 Balanced + phrases | Zstd 22 | 3/4 | 1/4 | 1/4 | 0/4 | 0/4 | 0/4 |
| Separate files | 0.27 Balanced + phrases | Zstd 6 | 4/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| One bundle | 0.27 Deep | 0.26 Deep | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| One bundle | 0.27 Deep | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| One bundle | 0.27 Deep | TAR + Zstd 22 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Deep | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Balanced | 0.26 Balanced | 0/1 | 0/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Balanced | TAR + XZ 9e | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Balanced | TAR + Zstd 22 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| One bundle | 0.27 Balanced | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Fast | 0.26 Fast | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Fast | TAR + XZ 9e | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Fast | TAR + Zstd 22 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| One bundle | 0.27 Fast | TAR + Zstd 6 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| One bundle | 0.27 Balanced + phrases | 0.26 Balanced + phrases | 1/1 | 0/1 | 1/1 | 0/1 | 1/1 | 0/1 |
| One bundle | 0.27 Balanced + phrases | TAR + XZ 9e | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Balanced + phrases | TAR + Zstd 22 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| One bundle | 0.27 Balanced + phrases | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |

## Grouping the same four files

Changes use the separate-file totals as their denominator. Restore rates are in MiB/s. File creation and startup costs may differ between the layouts.

| Method | Separate B | Bundle B | Δ | Files each | Files bundle | Δ | Memory each | Memory bundle | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 37,597,218 | 38,464,067 | +2.31% | 382.09 | 750.88 | +96.52% | 458.26 | 487.64 | +6.41% |
| 0.27 Balanced | 37,597,218 | 38,464,067 | +2.31% | 380.16 | 750.75 | +97.48% | 460.06 | 488.69 | +6.22% |
| 0.26 Fast | 38,710,301 | 38,587,261 | -0.32% | 380.30 | 887.66 | +133.41% | 453.91 | 445.88 | -1.77% |
| 0.27 Fast | 38,710,301 | 38,587,261 | -0.32% | 378.30 | 876.12 | +131.59% | 450.99 | 444.81 | -1.37% |
| 0.26 Deep | 35,293,229 | 36,507,324 | +3.44% | 187.96 | 258.74 | +37.66% | 203.35 | 186.29 | -8.39% |
| 0.27 Deep | 35,182,445 | 36,452,155 | +3.61% | 188.24 | 259.20 | +37.70% | 203.06 | 185.98 | -8.41% |
| 0.26 Balanced + phrases | 36,584,124 | 37,900,827 | +3.60% | 316.86 | 600.80 | +89.61% | 366.24 | 408.81 | +11.62% |
| 0.27 Balanced + phrases | 36,461,742 | 37,835,721 | +3.77% | 316.82 | 593.31 | +87.27% | 366.20 | 411.95 | +12.49% |
| TAR + Zstd 6 | 48,300,141 | 48,296,108 | -0.01% | 718.08 | 811.05 | +12.95% | 690.48 | 700.94 | +1.52% |
| TAR + Zstd 22 | 39,236,688 | 39,205,740 | -0.08% | 641.56 | 720.53 | +12.31% | 646.05 | 642.57 | -0.54% |
| TAR + XZ 9e | 37,726,896 | 37,715,484 | -0.03% | 164.19 | 170.27 | +3.70% | 158.13 | 161.39 | +2.06% |

## Separate files · 209,715,200 B

New inputs, with both direct and TAR baselines.

Stored size and relative changes for 0.27 Deep 35,182,445 B · 0.26 Deep -0.31% · XZ 9e -6.75%. Compared with XZ 9e, the file restore rate changed by +28.09% and the memory rate by +28.02%.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 37,597,218 | 17.93% | 382.09 | 458.26 | 523.44 |
| 0.27 Balanced | 37,597,218 | 17.93% | 380.16 | 460.06 | 526.10 |
| 0.26 Fast | 38,710,301 | 18.46% | 380.30 | 453.91 | 525.90 |
| 0.27 Fast | 38,710,301 | 18.46% | 378.30 | 450.99 | 528.68 |
| 0.26 Deep | 35,293,229 | 16.83% | 187.96 | 203.35 | 1,064.08 |
| 0.27 Deep | 35,182,445 | 16.78% | 188.24 | 203.06 | 1,062.48 |
| 0.26 Balanced + phrases | 36,584,124 | 17.44% | 316.86 | 366.24 | 631.19 |
| 0.27 Balanced + phrases | 36,461,742 | 17.39% | 316.82 | 366.20 | 631.28 |
| TAR + Zstd 6 | 48,300,141 | 23.03% | 718.08 | 690.48 | 278.52 |
| TAR + Zstd 22 | 39,236,688 | 18.71% | 641.56 | 646.05 | 311.74 |
| TAR + XZ 9e | 37,726,896 | 17.99% | 164.19 | 158.13 | 1,218.14 |
| Zstd 6 | 48,297,708 | 23.03% | 522.60 | 691.74 | 382.70 |
| Zstd 22 | 39,234,414 | 18.71% | 494.83 | 648.05 | 404.18 |
| XZ 9e | 37,727,844 | 17.99% | 146.95 | 158.61 | 1,360.97 |

The next table uses MiB/s. Size changes are relative to the XZ column.

| Case | Input B | 0.26 Deep B | 0.27 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 52,428,800 | 9,081,612 | 9,065,172 | 10,450,292 | -13.25% | 263.14 | 159.11 | 282.44 | 173.13 |
| Source code | 52,428,800 | 7,906,521 | 7,847,880 | 8,372,116 | -6.26% | 236.09 | 162.47 | 266.82 | 176.93 |
| DBLP XML | 52,428,800 | 5,053,650 | 5,017,947 | 5,610,332 | -10.56% | 285.91 | 229.00 | 327.01 | 254.32 |
| Pitch values | 52,428,800 | 13,251,446 | 13,251,446 | 13,295,104 | -0.33% | 102.92 | 96.03 | 106.92 | 101.43 |

## One bundle · 209,715,200 B

This directory holds all four previous inputs.

Stored size and relative changes for 0.27 Deep 36,452,155 B · 0.26 Deep -0.15% · TAR + XZ 9e -3.35%. Compared with TAR + XZ 9e, the file restore rate changed by +52.23% and the memory rate by +15.23%.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 38,464,067 | 18.34% | 750.88 | 487.64 | 266.35 |
| 0.27 Balanced | 38,464,067 | 18.34% | 750.75 | 488.69 | 266.40 |
| 0.26 Fast | 38,587,261 | 18.40% | 887.66 | 445.88 | 225.31 |
| 0.27 Fast | 38,587,261 | 18.40% | 876.12 | 444.81 | 228.28 |
| 0.26 Deep | 36,507,324 | 17.41% | 258.74 | 186.29 | 772.99 |
| 0.27 Deep | 36,452,155 | 17.38% | 259.20 | 185.98 | 771.60 |
| 0.26 Balanced + phrases | 37,900,827 | 18.07% | 600.80 | 408.81 | 332.89 |
| 0.27 Balanced + phrases | 37,835,721 | 18.04% | 593.31 | 411.95 | 337.09 |
| TAR + Zstd 6 | 48,296,108 | 23.03% | 811.05 | 700.94 | 246.59 |
| TAR + Zstd 22 | 39,205,740 | 18.69% | 720.53 | 642.57 | 277.57 |
| TAR + XZ 9e | 37,715,484 | 17.98% | 170.27 | 161.39 | 1,174.63 |

The next table uses MiB/s. Size changes are relative to the XZ column.

| Case | Input B | 0.26 Deep B | 0.27 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Four-file bundle | 209,715,200 | 36,507,324 | 36,452,155 | 37,715,484 | -3.35% | 259.20 | 170.27 | 185.98 | 161.39 |

## Earlier texts · 14,541,373 B

Earlier multilingual texts and two classic compression inputs.

Stored size and relative changes for 0.27 Deep 3,329,280 B · 0.26 Deep -0.49% · XZ 9e -12.94%. Compared with XZ 9e, the file restore rate changed by +37.60% and the memory rate by +84.09%.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 3,584,520 | 24.65% | 234.55 | 473.71 | 59.13 |
| 0.27 Balanced | 3,584,520 | 24.65% | 233.83 | 473.31 | 59.31 |
| 0.26 Fast | 3,739,525 | 25.72% | 236.32 | 480.40 | 58.68 |
| 0.27 Fast | 3,739,525 | 25.72% | 234.62 | 479.72 | 59.11 |
| 0.26 Deep | 3,345,517 | 23.01% | 154.05 | 233.44 | 90.02 |
| 0.27 Deep | 3,329,280 | 22.90% | 154.77 | 231.54 | 89.60 |
| 0.26 Balanced + phrases | 3,471,155 | 23.87% | 201.32 | 357.50 | 68.88 |
| 0.27 Balanced + phrases | 3,462,632 | 23.81% | 201.30 | 356.09 | 68.89 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 108.52 | 652.42 | 127.78 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 113.39 | 660.09 | 122.30 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 66.33 | 124.94 | 209.08 |
| Zstd 6 | 4,487,753 | 30.86% | 408.31 | 658.41 | 33.96 |
| Zstd 22 | 3,893,571 | 26.78% | 414.12 | 663.20 | 33.49 |
| XZ 9e | 3,824,020 | 26.30% | 112.48 | 125.77 | 123.29 |

The next table uses MiB/s. Size changes are relative to the XZ column.

| Case | Input B | 0.26 Deep B | 0.27 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean KAIST | 2,698,954 | 609,452 | 606,634 | 710,696 | -14.64% | 187.56 | 120.24 | 240.48 | 128.12 |
| Korean GSD | 496,817 | 152,109 | 151,206 | 174,704 | -13.45% | 106.00 | 79.07 | 252.98 | 96.61 |
| Japanese GSD | 809,626 | 234,644 | 233,408 | 271,444 | -14.01% | 129.87 | 89.18 | 280.82 | 101.63 |
| Chinese GSD | 446,122 | 168,753 | 167,859 | 190,324 | -11.80% | 99.43 | 64.69 | 249.40 | 77.38 |
| Russian GSD | 813,539 | 174,254 | 173,606 | 194,616 | -10.80% | 146.76 | 113.34 | 338.33 | 140.77 |
| English EWT | 1,008,492 | 292,693 | 291,095 | 326,360 | -10.81% | 112.89 | 89.57 | 182.51 | 101.04 |
| German GSD | 1,614,383 | 505,802 | 503,339 | 545,164 | -7.67% | 119.33 | 95.23 | 155.72 | 103.81 |
| Vietnamese VTB | 132,648 | 36,604 | 36,322 | 40,180 | -9.60% | 42.79 | 57.93 | 198.37 | 104.01 |
| bible.txt | 4,047,392 | 739,578 | 737,126 | 885,680 | -16.77% | 217.42 | 140.55 | 266.45 | 151.92 |
| world192.txt | 2,473,400 | 431,628 | 428,685 | 484,852 | -11.58% | 171.36 | 136.69 | 229.27 | 150.38 |

## Histories · 65,801,445 B

We retested 284 files from multiple releases.

Stored size and relative changes for 0.27 Deep 3,481,816 B · 0.26 Deep -0.47% · TAR + XZ 9e -23.96%. Compared with TAR + XZ 9e, the file restore rate changed by +32.26% and the memory rate by +18.81%.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 3,686,060 | 5.60% | 314.21 | 642.33 | 199.72 |
| 0.27 Balanced | 3,686,060 | 5.60% | 315.77 | 643.59 | 198.73 |
| 0.26 Fast | 4,753,558 | 7.22% | 289.11 | 545.47 | 217.05 |
| 0.27 Fast | 4,753,305 | 7.22% | 288.08 | 546.01 | 217.83 |
| 0.26 Deep | 3,498,389 | 5.32% | 244.67 | 398.81 | 256.48 |
| 0.27 Deep | 3,481,816 | 5.29% | 247.92 | 411.38 | 253.12 |
| 0.26 Balanced + phrases | 3,686,060 | 5.60% | 311.97 | 653.18 | 201.15 |
| 0.27 Balanced + phrases | 3,626,586 | 5.51% | 294.53 | 580.78 | 213.06 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 267.09 | 795.80 | 234.95 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 294.35 | 1,132.47 | 213.19 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 187.45 | 346.25 | 334.77 |

The next table uses MiB/s. Size changes are relative to the XZ column.

| Case | Input B | 0.26 Deep B | 0.27 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C | 42,884,251 | 1,859,425 | 1,844,738 | 1,919,584 | -3.90% | 368.14 | 441.65 | 523.04 | 477.20 |
| CLDR JSON | 6,572,682 | 132,672 | 132,672 | 138,372 | -4.12% | 145.97 | 84.21 | 524.60 | 593.62 |
| ICU resources | 3,279,984 | 365,499 | 365,499 | 366,764 | -0.34% | 112.56 | 63.79 | 209.17 | 188.85 |
| UnicodeData | 7,901,059 | 179,174 | 179,174 | 185,092 | -3.20% | 422.91 | 303.50 | 667.28 | 554.47 |
| Time zone text | 3,360,164 | 231,100 | 229,214 | 237,752 | -3.59% | 165.75 | 89.92 | 450.67 | 328.55 |
| Time zone .tar.gz | 1,803,305 | 730,519 | 730,519 | 1,731,200 | -57.80% | 50.36 | 29.53 | 59.21 | 38.16 |

### Without the gzip releases

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 2,906,185 | 4.54% | 325.20 | 672.89 | 187.68 |
| 0.27 Balanced | 2,906,185 | 4.54% | 326.82 | 675.80 | 186.75 |
| 0.26 Fast | 3,020,717 | 4.72% | 289.37 | 536.08 | 210.92 |
| 0.27 Fast | 3,020,464 | 4.72% | 288.38 | 536.63 | 211.65 |
| 0.26 Deep | 2,767,870 | 4.32% | 274.64 | 478.58 | 222.23 |
| 0.27 Deep | 2,751,297 | 4.30% | 278.72 | 494.21 | 218.97 |
| 0.26 Balanced + phrases | 2,906,185 | 4.54% | 322.79 | 686.13 | 189.08 |
| 0.27 Balanced + phrases | 2,846,711 | 4.45% | 303.62 | 605.30 | 201.02 |
| TAR + Zstd 6 | 10,963,352 | 17.13% | 276.37 | 784.94 | 220.84 |
| TAR + Zstd 22 | 3,029,080 | 4.73% | 306.71 | 1,127.59 | 198.99 |
| TAR + XZ 9e | 2,847,564 | 4.45% | 220.71 | 448.22 | 276.53 |

## General · 1,297,263,073 B

Earlier regression inputs. We report the other four separately because enwik9 dominates the input size.

Stored size and relative changes for 0.27 Deep 241,221,178 B · 0.26 Deep -0.22% · TAR + XZ 9e -10.63%. Compared with TAR + XZ 9e, the file restore rate changed by +263.11% and the memory rate by +39.80%.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 256,743,372 | 19.79% | 736.53 | 371.71 | 1,679.72 |
| 0.27 Balanced | 256,735,219 | 19.79% | 728.66 | 373.60 | 1,697.86 |
| 0.26 Fast | 259,498,281 | 20.00% | 770.52 | 426.19 | 1,605.62 |
| 0.27 Fast | 259,877,057 | 20.03% | 800.94 | 434.25 | 1,544.65 |
| 0.26 Deep | 241,763,521 | 18.64% | 483.69 | 198.08 | 2,557.76 |
| 0.27 Deep | 241,221,178 | 18.59% | 480.93 | 194.85 | 2,572.45 |
| 0.26 Balanced + phrases | 246,726,985 | 19.02% | 595.87 | 260.42 | 2,076.25 |
| 0.27 Balanced + phrases | 245,938,603 | 18.96% | 592.03 | 272.52 | 2,089.70 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 453.70 | 673.78 | 2,726.81 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 439.88 | 622.09 | 2,812.54 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 132.45 | 139.38 | 9,340.84 |

The next table uses MiB/s. Size changes are relative to the XZ column.

| Case | Input B | 0.26 Deep B | 0.27 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 190,135,394 | 189,638,859 | 211,773,576 | -10.45% | 613.64 | 152.39 | 209.66 | 140.10 |
| Silesia | 211,938,580 | 46,189,796 | 46,157,324 | 48,408,536 | -4.65% | 406.99 | 128.67 | 133.55 | 122.42 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 524.09 | 102.66 | 207.19 | 98.03 |
| CPython | 26,921,242 | 3,083,309 | 3,069,973 | 3,429,892 | -10.49% | 158.82 | 55.61 | 220.90 | 208.09 |
| CLDR | 32,692,659 | 394,145 | 394,145 | 539,856 | -26.99% | 99.52 | 38.43 | 591.26 | 693.29 |

### Without enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 53,572,555 | 18.02% | 407.39 | 303.46 | 695.87 |
| 0.27 Balanced | 53,564,402 | 18.02% | 400.72 | 302.59 | 707.46 |
| 0.26 Fast | 55,088,244 | 18.53% | 438.54 | 558.72 | 646.45 |
| 0.27 Fast | 55,467,020 | 18.66% | 476.36 | 577.51 | 595.13 |
| 0.26 Deep | 51,628,127 | 17.37% | 277.05 | 158.47 | 1,023.27 |
| 0.27 Deep | 51,582,319 | 17.35% | 278.39 | 157.43 | 1,018.34 |
| 0.26 Balanced + phrases | 52,802,270 | 17.76% | 387.92 | 280.46 | 730.81 |
| 0.27 Balanced + phrases | 52,746,013 | 17.74% | 392.98 | 280.57 | 721.40 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 195.89 | 722.44 | 1,447.17 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 192.23 | 680.85 | 1,474.74 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 91.96 | 136.99 | 3,082.77 |

## Measurement and verification

**Benchmark correction**. The bundle TAR exceeds the 128 MiB ACA frame limit. The Zstd 6 and 22 memory controls use the existing standalone large-TAR decoder. The JSON records the two driver hashes in `frozen.control_correction`. The inputs, compressors and archives are unchanged. We excluded four rows from the interrupted first round and repeated the complete 99-trial bundle memory run.

**File restoration** covers reading, decoding, checking and writing. ACA uses up to four group workers with a 512 MiB scheduling target. Direct XZ and Zstd baselines read the stream, check SHA-256 and write the file in process. TAR timings include bsdtar startup. Directory creation and startup can dominate small cases.

**Memory restoration** decodes preloaded data with one worker and SHA-256, with no writes. ACA expands unique groups and external references. TAR includes headers and padding. Direct streams yield just the input bytes. See `decoded_bytes` in the JSON for expanded amounts. Rates use the logical size of the inputs, including duplicated bytes.

**Aggregation** divides input MiB by the sum of per-case median restore times. Order rotates across nine rounds on each suite except the general corpora, which use five. Size and speed come from the same archive. Relative changes use the reference value as denominator. Small timing differences are sensitive to load and cache state.

**Verification** covers 2,732 file trials and 2,732 memory trials, plus 378 same-archive trials in each mode. Each run rechecks file sizes and SHA-256 outside the timer. Compatibility controls read 104 archives from 0.26 with the new extension and 104 from 0.27 without ACA kernels.

**Environment** was Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. Each ACA release used its matching extended build. The run used no external AI or trained model.

SHA-256 of the pre-download protocol including 104 component hashes `aa2fba88bc8ef58353df13ebfa752444d2074d8c7cecb86c4617e3f109a45393`

SHA-256 including build identities, the input hash module and measurement settings `640b9414efa46b71892dd9660819104f64ce9b00d4d1370864cc8ae82d424ae8`

## Comparing readers on the same bytes

Both readers restore the very same 0.26 Balanced archive. This isolates the cost of reading existing data. Rates are in MiB/s, with changes relative to 0.26.

| Suite | Stored B | 0.26 files | 0.27 files | Δ | 0.26 memory | 0.27 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Separate files | 37,597,218 | 374.14 | 374.65 | +0.14% | 455.54 | 453.62 | -0.42% |
| One bundle | 38,464,067 | 651.92 | 613.15 | -5.95% | 474.18 | 471.11 | -0.65% |
| Earlier texts | 3,584,520 | 233.40 | 233.27 | -0.05% | 460.91 | 465.26 | +0.94% |
| Histories | 3,686,060 | 312.87 | 310.32 | -0.82% | 645.50 | 640.78 | -0.73% |

## Compression time in seconds

Compression totals use one wall time per archive under concurrent load. ACA used up to four workers. Times exclude planning, canonical TAR creation and separate final checks. We created 251 of 328 archives and verified digests and earlier pack times for 42 history and 35 general archives. All restore times were measured again.

| Method | Separate files | One bundle | Earlier texts | Histories | General |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.26 Balanced | 272.40 | 254.46 | 7.70 | 84.41 | 489.01 |
| 0.27 Balanced | 272.78 | 185.74 | 7.51 | 83.97 | 532.26 |
| 0.26 Fast | 267.45 | 191.12 | 8.11 | 70.64 | 798.28 |
| 0.27 Fast | 276.95 | 179.80 | 7.86 | 74.50 | 523.51 |
| 0.26 Deep | 505.49 | 467.72 | 15.47 | 164.62 | 3,613.92 |
| 0.27 Deep | 497.90 | 564.26 | 17.86 | 177.26 | 1,211.69 |
| 0.26 Balanced + phrases | 331.91 | 293.78 | 8.54 | 123.54 | 1,111.87 |
| 0.27 Balanced + phrases | 335.24 | 300.87 | 8.81 | 130.79 | 1,246.18 |
| TAR + Zstd 6 | 2.24 | 2.23 | 0.27 | 0.49 | 16.02 |
| TAR + Zstd 22 | 110.92 | 129.34 | 4.55 | 7.92 | 894.77 |
| TAR + XZ 9e | 94.30 | 101.62 | 4.67 | 18.35 | 661.54 |
| Zstd 6 | 2.22 | — | 0.21 | — | — |
| Zstd 22 | 112.05 | — | 4.46 | — | — |
| XZ 9e | 99.79 | — | 4.45 | — | — |

## Sources and selection

We chose the four published 50MB files for natural language, code, XML and musical pitches from [Pizza & Chili](https://pizzachili.dcc.uchile.cl/texts.html). We fixed the source names and lengths, settings and component hashes before downloading. Each gzip member produced 50 MiB. A separate [manifest](../examples/prefix_digests.json) records both compressed and original digests before the compression trials. Inputs are excluded from the release. Check the source terms before reuse.

| Content | Download | gzip B | Input B | Input SHA-256 |
| --- | --- | ---: | ---: | ---: |
| English | [english.50MB.gz](https://pizzachili.dcc.uchile.cl/texts/nlang/english.50MB.gz) | 19,672,355 | 52,428,800 | `93564400c7aea529c953d8286b6aa6f6d4ef2075f308ef4e6941f05d771bf62d` |
| Source code | [sources.50MB.gz](https://pizzachili.dcc.uchile.cl/texts/code/sources.50MB.gz) | 12,213,188 | 52,428,800 | `ec2e9d51890ebce056c6dc008e7115a5b9307bf00cce21b8905d62259e9e4a7a` |
| DBLP XML | [dblp.xml.50MB.gz](https://pizzachili.dcc.uchile.cl/texts/xml/dblp.xml.50MB.gz) | 9,034,902 | 52,428,800 | `97475aa3ec88db5eec7bac04de373f95ac5534354225dae30aafd7d299665e7c` |
| Pitch values | [pitches.50MB.gz](https://pizzachili.dcc.uchile.cl/texts/music/pitches.50MB.gz) | 16,040,370 | 52,428,800 | `f1f469d72b88f230e6e2886d212790c2521fc35d500aed61426f4ee38dade478` |

Regression suites use [ten earlier texts with attribution and licenses](PUBLIC-0.21.md) and the [0.24 source and compressed histories](PUBLIC-0.24.md). The general corpora use these six downloads.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.27.0 source root. Set `--reference` to a trusted separate installation of 0.26.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

Prepare each suite in a fresh directory. If you already have the four source gzip files, replace `--fetch` in the first command with `--downloads` and their directory. The driver produces JSON Lines.

```sh
python -m examples.prefix_inputs prefixes --fetch
python -m examples.fetch_texts texts
python -m examples.history_inputs versions --fetch
python -m examples.compare_prefixes prefixes --inputs prefixes --reference ../ACA-0.26-install --portable --memory-test --same-archive > prefixes.jsonl
python -m examples.compare_prefixes texts --inputs texts --reference ../ACA-0.26-install --portable --memory-test --same-archive > texts.jsonl
python -m examples.compare_prefixes history --inputs versions --reference ../ACA-0.26-install --portable --memory-test --same-archive > history.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca27-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_prefixes bundle --inputs prefixes --reference ../ACA-0.26-install --portable --memory-test --same-archive > bundle.jsonl
    python -m examples.compare_prefixes macro --inputs downloads --reference ../ACA-0.26-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `downloads`, `prefixes`, `texts`, `versions` and output logs stay in place.

Run `python -m unittest tests.test_results27` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
