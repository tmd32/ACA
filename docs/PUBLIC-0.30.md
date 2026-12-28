# ACA 0.30 · Lossless compression of 1,150 drum performances

[한국어](PUBLIC-0.30.ko.md) · [Interactive results](PUBLIC-0.30.html) · [Method](MIDI.md) · [CSV](results/public-0.30.csv) · [All observations](results/public-0.30.json)

This study uses all 1,150 performances from the Groove MIDI Dataset. We locked the code and comparison protocol before fetching it. The original MIDI files total 5,273,095 bytes. The three official splits add 4,600 bytes of framing. A separate folder study restores the same performances individually.

Verification covers the original time encoding, omitted status bytes and event order. Direct XZ and Zstd represent one stream without paths. ACA includes the whole archive. Folder controls use identical TAR input. The split names come from the publisher. The compressor trains no external model.

## Key comparisons

### Groove splits

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 2,418,172 | 45.82% | 55.33 | 61.36 | 90.97 |
| 0.30 Balanced | 2,006,569 | 38.02% | 203.62 | 317.32 | 24.72 |
| 0.29 Fast | 2,598,210 | 49.23% | 260.79 | 489.26 | 19.30 |
| 0.30 Fast | 2,598,210 | 49.23% | 262.04 | 493.01 | 19.21 |
| 0.29 Deep | 2,418,172 | 45.82% | 56.25 | 62.16 | 89.48 |
| 0.30 Deep | 1,934,555 | 36.66% | 59.88 | 66.52 | 84.05 |
| 0.29 Balanced + phrases + shifts | 2,418,172 | 45.82% | 56.07 | 60.90 | 89.77 |
| 0.30 Balanced + phrases + shifts | 2,006,569 | 38.02% | 206.02 | 324.45 | 24.43 |
| TAR + Zstd 6 | 2,785,731 | 52.78% | 125.05 | 549.32 | 40.25 |
| TAR + Zstd 22 | 2,598,182 | 49.23% | 123.37 | 482.32 | 40.80 |
| TAR + XZ 9e | 2,418,072 | 45.82% | 44.19 | 57.52 | 113.90 |
| Zstd 6 | 2,785,725 | 52.78% | 387.55 | 546.44 | 12.99 |
| Zstd 22 | 2,597,756 | 49.22% | 355.18 | 476.93 | 14.17 |
| XZ 9e | 2,417,884 | 45.81% | 57.23 | 57.65 | 87.95 |

### Groove folder

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 2,408,804 | 45.68% | 12.79 | 61.92 | 393.05 |
| 0.30 Balanced | 2,002,587 | 37.98% | 15.65 | 321.72 | 321.32 |
| 0.29 Fast | 2,581,886 | 48.96% | 16.21 | 494.29 | 310.22 |
| 0.30 Fast | 2,581,886 | 48.96% | 16.39 | 492.67 | 306.86 |
| 0.29 Deep | 2,408,804 | 45.68% | 12.89 | 62.38 | 390.03 |
| 0.30 Deep | 1,932,647 | 36.65% | 13.16 | 66.32 | 382.06 |
| 0.29 Balanced + phrases + shifts | 2,408,804 | 45.68% | 12.71 | 62.18 | 395.55 |
| 0.30 Balanced + phrases + shifts | 2,002,587 | 37.98% | 15.79 | 322.24 | 318.51 |
| TAR + Zstd 6 | 2,783,242 | 52.78% | 13.55 | 478.59 | 371.07 |
| TAR + Zstd 22 | 2,594,416 | 49.20% | 12.73 | 445.89 | 395.03 |
| TAR + XZ 9e | 2,414,288 | 45.79% | 10.79 | 58.89 | 465.94 |

Negative size changes mean smaller archives. Positive speed changes mean faster restoration. Treat small timing differences as inconclusive.

## Relative changes for Deep

| Input | Reference | Size change | File rate | Memory rate |
| --- | --- | ---: | ---: | ---: |
| Groove splits | 0.29 Deep | -20.00% | +6.46% | +7.02% |
| Groove splits | XZ 9e | -19.99% | +4.64% | +15.39% |
| Groove splits | Zstd 22 | -25.53% | -83.14% | -86.05% |
| Groove folder | 0.29 Deep | -19.77% | +2.09% | +6.33% |
| Groove folder | TAR + XZ 9e | -19.95% | +21.95% | +12.63% |
| Groove folder | TAR + Zstd 22 | -25.51% | +3.40% | -85.13% |
| Geometry | 0.29 Deep | -0.02% | +0.57% | -0.81% |
| Geometry | XZ 9e | -10.75% | +20.51% | +22.02% |
| Geometry | Zstd 22 | -20.17% | -86.91% | -89.63% |
| Textures | 0.29 Deep | +0.00% | -0.22% | +0.29% |
| Textures | XZ 9e | -3.89% | -71.52% | -72.21% |
| Textures | Zstd 22 | -4.41% | -95.96% | -97.47% |
| GLB folder | 0.29 Deep | +0.00% | +1.07% | +0.34% |
| GLB folder | TAR + XZ 9e | -5.84% | -54.91% | -54.04% |
| GLB folder | TAR + Zstd 22 | -9.12% | -94.82% | -95.81% |
| Pitch | 0.29 Deep | +0.00% | +1.08% | +1.24% |
| Pitch | XZ 9e | -8.60% | +41.65% | +98.05% |
| Pitch | Zstd 22 | -14.79% | -64.36% | -65.86% |
| Velocity | 0.29 Deep | +0.00% | -1.95% | -0.19% |
| Velocity | XZ 9e | -1.61% | -19.52% | +9.99% |
| Velocity | Zstd 22 | -12.25% | -72.86% | -76.15% |
| MIDI | 0.29 Deep | -37.73% | +23.33% | +25.11% |
| MIDI | XZ 9e | -37.73% | +27.44% | +34.28% |
| MIDI | Zstd 22 | -47.40% | -63.04% | -65.13% |
| Generated | 0.29 Deep | +0.00% | -1.42% | -0.24% |
| Generated | XZ 9e | -30.38% | +356.16% | +796.76% |
| Generated | Zstd 22 | -30.16% | -58.76% | -60.64% |
| Separate files | 0.29 Deep | +0.00% | +0.27% | +0.58% |
| Separate files | XZ 9e | -8.01% | +47.14% | +52.99% |
| Separate files | Zstd 22 | -11.54% | -57.94% | -64.43% |
| One bundle | 0.29 Deep | +0.00% | +2.74% | -0.95% |
| One bundle | TAR + XZ 9e | -6.31% | +192.20% | +45.08% |
| One bundle | TAR + Zstd 22 | -9.87% | -33.93% | -64.85% |
| Earlier texts | 0.29 Deep | +0.00% | +0.86% | -0.49% |
| Earlier texts | XZ 9e | -12.94% | +40.91% | +71.77% |
| Earlier texts | Zstd 22 | -14.49% | -63.54% | -68.47% |
| Histories | 0.29 Deep | +0.00% | -0.18% | +0.67% |
| Histories | TAR + XZ 9e | -23.96% | +24.53% | +21.59% |
| Histories | TAR + Zstd 22 | -26.88% | -21.23% | -64.08% |
| General | 0.29 Deep | +0.00% | +0.55% | +7.13% |
| General | TAR + XZ 9e | -10.63% | +263.17% | +72.16% |
| General | TAR + Zstd 22 | -13.28% | +2.25% | -64.13% |

## When the encoder selected MIDI columns

The writer separates timing, status, pitch and velocity. It tests release order and differences between successive notes. Counts distinguish layouts tried within winning groups from events actually encoded. Group savings use each previous group candidate as the reference. The version comparison above covers all effects on archive size.

| Suite | Method | Tried groups | Chosen groups | Layouts | Events | Starts | Ends | Other | Queue groups | Group savings B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Groove splits | 0.30 Deep | 3 | 3 | 12 | 1,412,541 | 446,312 | 446,312 | 519,917 | 3 | 483,617 |
| Groove splits | 0.30 Balanced | 3 | 3 | 12 | 1,412,541 | 446,312 | 446,312 | 519,917 | 3 | 411,603 |
| Groove splits | 0.30 Fast | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Groove splits | 0.30 Balanced + phrases + shifts | 3 | 3 | 12 | 1,412,541 | 446,312 | 446,312 | 519,917 | 3 | 411,603 |
| Groove folder | 0.30 Deep | 1 | 1 | 4 | 1,411,285 | 445,949 | 445,949 | 519,387 | 1 | 476,157 |
| Groove folder | 0.30 Balanced | 1 | 1 | 4 | 1,411,285 | 445,949 | 445,949 | 519,387 | 1 | 406,217 |
| Groove folder | 0.30 Fast | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Groove folder | 0.30 Balanced + phrases + shifts | 1 | 1 | 4 | 1,411,285 | 445,949 | 445,949 | 519,387 | 1 | 406,217 |
| MIDI | 0.30 Deep | 3 | 3 | 12 | 5,613,472 | 2,575,343 | 2,571,934 | 466,195 | 3 | 1,436,059 |
| MIDI | 0.30 Balanced | 3 | 3 | 12 | 5,613,472 | 2,575,343 | 2,571,934 | 466,195 | 3 | 1,246,950 |
| MIDI | 0.30 Fast | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| MIDI | 0.30 Balanced + phrases + shifts | 3 | 3 | 12 | 5,613,472 | 2,575,343 | 2,571,934 | 466,195 | 3 | 1,246,950 |

## Wins on new inputs

Each file or folder counts once in its own comparison. Ties are excluded from wins. The three measures are size, file restoration speed and memory restoration speed.

| Suite | ACA | Reference | Smaller | Faster files | Faster memory | Size + files | Size + memory | All three |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Groove splits | 0.30 Deep | 0.29 Deep | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Groove splits | 0.30 Deep | XZ 9e | 3/3 | 1/3 | 3/3 | 1/3 | 3/3 | 1/3 |
| Groove splits | 0.30 Deep | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Deep | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Balanced | 0.29 Balanced | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Groove splits | 0.30 Balanced | XZ 9e | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Groove splits | 0.30 Balanced | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Balanced | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Fast | 0.29 Fast | 0/3 | 2/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Fast | XZ 9e | 0/3 | 3/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Fast | Zstd 22 | 0/3 | 0/3 | 3/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Fast | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Balanced + phrases + shifts | 0.29 Balanced + phrases + shifts | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Groove splits | 0.30 Balanced + phrases + shifts | XZ 9e | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Groove splits | 0.30 Balanced + phrases + shifts | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Groove splits | 0.30 Balanced + phrases + shifts | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Groove folder | 0.30 Deep | 0.29 Deep | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Deep | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Deep | TAR + Zstd 22 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Groove folder | 0.30 Deep | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Groove folder | 0.30 Balanced | 0.29 Balanced | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Balanced | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Balanced | TAR + Zstd 22 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Groove folder | 0.30 Balanced | TAR + Zstd 6 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Groove folder | 0.30 Fast | 0.29 Fast | 0/1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Groove folder | 0.30 Fast | TAR + XZ 9e | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| Groove folder | 0.30 Fast | TAR + Zstd 22 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Fast | TAR + Zstd 6 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Balanced + phrases + shifts | 0.29 Balanced + phrases + shifts | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Balanced + phrases + shifts | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Groove folder | 0.30 Balanced + phrases + shifts | TAR + Zstd 22 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Groove folder | 0.30 Balanced + phrases + shifts | TAR + Zstd 6 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |

## Groove splits

Logical input 5,277,695 B

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Groove test | 530,883 | 239,465 | 188,956 | 239,376 | -21.06% | 52.10 | 53.07 | 67.59 | 58.85 |
| Groove validation | 506,703 | 237,253 | 187,865 | 237,156 | -20.78% | 48.83 | 50.26 | 64.53 | 56.18 |
| Groove train | 4,240,109 | 1,941,454 | 1,557,734 | 1,941,352 | -19.76% | 62.75 | 58.78 | 66.64 | 57.68 |

## Groove folder

Logical input 5,273,095 B

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,150 performances | 5,273,095 | 2,408,804 | 1,932,647 | 2,414,288 | -19.95% | 13.16 | 10.79 | 66.32 | 58.89 |

## Geometry

Logical input 19,322,856 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 9,424,239 | 48.77% | 285.92 | 391.25 | 64.45 |
| 0.30 Balanced | 9,424,239 | 48.77% | 278.99 | 390.92 | 66.05 |
| 0.29 Fast | 9,667,542 | 50.03% | 435.61 | 757.64 | 42.30 |
| 0.30 Fast | 9,578,442 | 49.57% | 426.92 | 735.41 | 43.16 |
| 0.29 Deep | 9,059,658 | 46.89% | 64.57 | 69.04 | 285.41 |
| 0.30 Deep | 9,058,109 | 46.88% | 64.93 | 68.49 | 283.79 |
| 0.29 Balanced + phrases + shifts | 9,424,239 | 48.77% | 280.82 | 367.66 | 65.62 |
| 0.30 Balanced + phrases + shifts | 9,424,239 | 48.77% | 280.76 | 391.71 | 65.64 |
| TAR + Zstd 6 | 11,946,395 | 61.83% | 287.75 | 766.75 | 64.04 |
| TAR + Zstd 22 | 11,345,507 | 58.72% | 269.92 | 655.75 | 68.27 |
| TAR + XZ 9e | 10,154,372 | 52.55% | 51.77 | 55.56 | 355.96 |
| Zstd 6 | 11,953,547 | 61.86% | 550.18 | 755.83 | 33.49 |
| Zstd 22 | 11,346,045 | 58.72% | 496.16 | 660.29 | 37.14 |
| XZ 9e | 10,149,296 | 52.52% | 53.88 | 56.13 | 341.99 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| IORTestGrid | 2,628,524 | 34,387 | 32,838 | 58,856 | -44.21% | 487.74 | 394.91 | 1,380.45 | 515.00 |
| TransmissionOrderTest | 2,312,512 | 653,816 | 653,816 | 744,124 | -12.14% | 70.50 | 71.03 | 79.86 | 75.78 |
| ScatteringSkull | 8,959,408 | 4,723,975 | 4,723,975 | 5,538,888 | -14.71% | 53.98 | 42.85 | 55.37 | 44.25 |
| ToyCar | 5,422,412 | 3,647,480 | 3,647,480 | 3,807,428 | -4.20% | 58.06 | 49.16 | 60.61 | 51.07 |

## Textures

Logical input 25,580,492 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 24,697,630 | 96.55% | 607.51 | 1,179.17 | 40.16 |
| 0.30 Balanced | 24,697,630 | 96.55% | 602.26 | 1,192.53 | 40.51 |
| 0.29 Fast | 24,865,157 | 97.20% | 665.61 | 1,437.32 | 36.65 |
| 0.30 Fast | 24,737,453 | 96.70% | 662.25 | 1,413.26 | 36.84 |
| 0.29 Deep | 23,854,903 | 93.25% | 31.59 | 32.99 | 772.25 |
| 0.30 Deep | 23,854,903 | 93.25% | 31.52 | 33.08 | 773.91 |
| 0.29 Balanced + phrases + shifts | 24,697,630 | 96.55% | 588.12 | 1,191.09 | 41.48 |
| 0.30 Balanced + phrases + shifts | 24,697,630 | 96.55% | 609.38 | 1,181.47 | 40.03 |
| TAR + Zstd 6 | 25,180,699 | 98.44% | 534.57 | 1,485.04 | 45.64 |
| TAR + Zstd 22 | 24,956,611 | 97.56% | 494.84 | 1,298.52 | 49.30 |
| TAR + XZ 9e | 24,819,368 | 97.02% | 105.48 | 119.10 | 231.28 |
| Zstd 6 | 25,178,263 | 98.43% | 837.23 | 1,483.45 | 29.14 |
| Zstd 22 | 24,956,172 | 97.56% | 779.63 | 1,306.16 | 31.29 |
| XZ 9e | 24,819,832 | 97.03% | 110.69 | 119.06 | 220.40 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SheenChair | 4,125,648 | 3,483,785 | 3,483,785 | 3,610,404 | -3.51% | 122.56 | 114.35 | 144.22 | 123.71 |
| WaterBottle | 8,966,700 | 8,290,832 | 8,290,832 | 8,795,584 | -5.74% | 27.13 | 77.26 | 28.52 | 81.76 |
| BarramundiFish | 12,488,144 | 12,080,286 | 12,080,286 | 12,413,844 | -2.69% | 27.92 | 158.14 | 29.03 | 173.81 |

## GLB folder

Logical input 44,903,348 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 33,896,305 | 75.49% | 386.92 | 510.19 | 110.68 |
| 0.30 Balanced | 33,896,305 | 75.49% | 382.73 | 499.89 | 111.89 |
| 0.29 Fast | 35,188,705 | 78.37% | 607.05 | 1,000.88 | 70.54 |
| 0.30 Fast | 34,210,550 | 76.19% | 590.94 | 943.99 | 72.47 |
| 0.29 Deep | 32,958,423 | 73.40% | 35.92 | 37.01 | 1,192.08 |
| 0.30 Deep | 32,958,423 | 73.40% | 36.31 | 37.14 | 1,179.49 |
| 0.29 Balanced + phrases + shifts | 33,896,305 | 75.49% | 387.89 | 503.17 | 110.40 |
| 0.30 Balanced + phrases + shifts | 33,896,305 | 75.49% | 386.68 | 505.45 | 110.75 |
| TAR + Zstd 6 | 37,115,344 | 82.66% | 876.90 | 1,030.65 | 48.83 |
| TAR + Zstd 22 | 36,264,448 | 80.76% | 700.22 | 886.24 | 61.16 |
| TAR + XZ 9e | 35,003,612 | 77.95% | 80.52 | 80.80 | 531.82 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seven GLBs | 44,903,348 | 32,958,423 | 32,958,423 | 35,003,612 | -5.84% | 36.31 | 80.52 | 37.14 | 80.80 |

### Seven individual GLBs and one folder

Changes are relative to separate archives using the same method. The number of extractions also affects timing.

| Method | Separate B | Folder B | Δ | Files each | Files folder | Δ | Memory each | Memory folder | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 34,121,869 | 33,896,305 | -0.66% | 409.37 | 386.92 | -5.48% | 631.72 | 510.19 | -19.24% |
| 0.30 Balanced | 34,121,869 | 33,896,305 | -0.66% | 401.88 | 382.73 | -4.77% | 633.51 | 499.89 | -21.09% |
| 0.29 Fast | 34,532,699 | 35,188,705 | +1.90% | 542.37 | 607.05 | +11.92% | 1,036.99 | 1,000.88 | -3.48% |
| 0.30 Fast | 34,315,895 | 34,210,550 | -0.31% | 535.28 | 590.94 | +10.40% | 1,011.90 | 943.99 | -6.71% |
| 0.29 Deep | 32,914,561 | 32,958,423 | +0.13% | 40.49 | 35.92 | -11.28% | 42.55 | 37.01 | -13.02% |
| 0.30 Deep | 32,913,012 | 32,958,423 | +0.14% | 40.49 | 36.31 | -10.33% | 42.55 | 37.14 | -12.72% |
| 0.29 Balanced + phrases + shifts | 34,121,869 | 33,896,305 | -0.66% | 399.84 | 387.89 | -2.99% | 606.53 | 503.17 | -17.04% |
| 0.30 Balanced + phrases + shifts | 34,121,869 | 33,896,305 | -0.66% | 405.26 | 386.68 | -4.59% | 632.62 | 505.45 | -20.10% |
| TAR + Zstd 6 | 37,127,094 | 37,115,344 | -0.03% | 390.45 | 876.90 | +124.58% | 1,058.38 | 1,030.65 | -2.62% |
| TAR + Zstd 22 | 36,302,118 | 36,264,448 | -0.10% | 364.24 | 700.22 | +92.24% | 913.29 | 886.24 | -2.96% |
| TAR + XZ 9e | 34,973,740 | 35,003,612 | +0.09% | 72.92 | 80.52 | +10.42% | 79.82 | 80.80 | +1.23% |

## Pitch

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 772,215 | 29.98% | 193.64 | 525.43 | 12.69 |
| 0.30 Balanced | 772,215 | 29.98% | 196.40 | 524.92 | 12.51 |
| 0.29 Fast | 772,215 | 29.98% | 199.20 | 526.95 | 12.33 |
| 0.30 Fast | 772,215 | 29.98% | 199.21 | 526.68 | 12.33 |
| 0.29 Deep | 657,603 | 25.53% | 109.70 | 171.16 | 22.39 |
| 0.30 Deep | 657,603 | 25.53% | 110.89 | 173.28 | 22.15 |
| 0.29 Balanced + phrases + shifts | 662,820 | 25.73% | 122.81 | 201.30 | 20.00 |
| 0.30 Balanced + phrases + shifts | 662,820 | 25.73% | 120.68 | 202.36 | 20.36 |
| TAR + Zstd 6 | 847,219 | 32.89% | 70.38 | 575.42 | 34.91 |
| TAR + Zstd 22 | 771,630 | 29.95% | 70.89 | 515.93 | 34.66 |
| TAR + XZ 9e | 719,836 | 27.94% | 43.10 | 87.98 | 57.00 |
| Zstd 6 | 846,743 | 32.87% | 340.29 | 605.80 | 7.22 |
| Zstd 22 | 771,767 | 29.96% | 311.17 | 507.56 | 7.90 |
| XZ 9e | 719,480 | 27.93% | 78.29 | 87.50 | 31.38 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 72,573 | 72,573 | 76,460 | -5.08% | 65.19 | 64.48 | 168.16 | 85.23 |
| validation | 226,912 | 63,103 | 63,103 | 63,588 | -0.76% | 46.24 | 60.13 | 91.00 | 83.50 |
| train | 2,069,678 | 521,927 | 521,927 | 579,432 | -9.92% | 147.44 | 83.46 | 193.24 | 88.28 |

## Velocity

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 394,738 | 15.32% | 203.14 | 536.19 | 12.09 |
| 0.30 Balanced | 394,738 | 15.32% | 207.89 | 531.50 | 11.82 |
| 0.29 Fast | 398,380 | 15.46% | 225.76 | 718.69 | 10.88 |
| 0.30 Fast | 398,380 | 15.46% | 223.00 | 719.78 | 11.02 |
| 0.29 Deep | 349,155 | 13.55% | 103.94 | 165.65 | 23.64 |
| 0.30 Deep | 349,155 | 13.55% | 101.91 | 165.33 | 24.11 |
| 0.29 Balanced + phrases + shifts | 369,138 | 14.33% | 149.86 | 275.18 | 16.39 |
| 0.30 Balanced + phrases + shifts | 369,138 | 14.33% | 149.44 | 275.70 | 16.44 |
| TAR + Zstd 6 | 435,308 | 16.90% | 75.20 | 748.44 | 32.67 |
| TAR + Zstd 22 | 397,832 | 15.44% | 74.09 | 688.07 | 33.16 |
| TAR + XZ 9e | 354,556 | 13.76% | 54.16 | 150.21 | 45.36 |
| Zstd 6 | 435,585 | 16.91% | 390.53 | 750.14 | 6.29 |
| Zstd 22 | 397,920 | 15.45% | 375.57 | 693.24 | 6.54 |
| XZ 9e | 354,856 | 13.78% | 126.63 | 150.31 | 19.40 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 35,232 | 35,232 | 35,136 | +0.27% | 69.04 | 102.26 | 174.26 | 156.97 |
| validation | 226,912 | 29,707 | 29,707 | 29,964 | -0.86% | 58.36 | 91.40 | 170.68 | 148.69 |
| train | 2,069,678 | 284,216 | 284,216 | 289,756 | -1.91% | 119.35 | 136.81 | 163.64 | 149.63 |

## MIDI

Logical input 22,743,771 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 3,805,844 | 16.73% | 128.26 | 137.34 | 169.12 |
| 0.30 Balanced | 2,558,894 | 11.25% | 326.00 | 408.15 | 66.53 |
| 0.29 Fast | 4,506,511 | 19.81% | 386.97 | 516.63 | 56.05 |
| 0.30 Fast | 4,505,789 | 19.81% | 389.13 | 523.37 | 55.74 |
| 0.29 Deep | 3,805,844 | 16.73% | 128.06 | 140.06 | 169.37 |
| 0.30 Deep | 2,369,785 | 10.42% | 157.93 | 175.23 | 137.34 |
| 0.29 Balanced + phrases + shifts | 3,805,844 | 16.73% | 128.03 | 138.61 | 169.41 |
| 0.30 Balanced + phrases + shifts | 2,558,894 | 11.25% | 319.25 | 412.47 | 67.94 |
| TAR + Zstd 6 | 5,600,004 | 24.62% | 367.71 | 598.99 | 58.99 |
| TAR + Zstd 22 | 4,504,876 | 19.81% | 311.22 | 500.14 | 69.69 |
| TAR + XZ 9e | 3,806,152 | 16.73% | 116.54 | 129.29 | 186.12 |
| Zstd 6 | 5,600,256 | 24.62% | 491.85 | 610.70 | 44.10 |
| Zstd 22 | 4,505,294 | 19.81% | 427.32 | 502.57 | 50.76 |
| XZ 9e | 3,805,524 | 16.73% | 123.93 | 130.50 | 175.02 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 2,310,707 | 380,370 | 228,613 | 380,276 | -39.88% | 144.62 | 120.14 | 175.27 | 128.24 |
| validation | 2,102,396 | 357,584 | 226,042 | 357,484 | -36.77% | 137.19 | 118.11 | 169.55 | 129.28 |
| train | 18,330,668 | 3,067,890 | 1,915,130 | 3,067,764 | -37.57% | 162.64 | 125.13 | 175.90 | 130.93 |

## Generated

Logical input 4,194,304 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 3,083,027 | 73.51% | 243.80 | 884.64 | 16.41 |
| 0.30 Balanced | 3,083,027 | 73.51% | 249.38 | 887.51 | 16.04 |
| 0.29 Fast | 3,523,289 | 84.00% | 266.89 | 1,121.89 | 14.99 |
| 0.30 Fast | 3,523,289 | 84.00% | 271.44 | 1,120.57 | 14.74 |
| 0.29 Deep | 2,460,408 | 58.66% | 190.50 | 398.99 | 21.00 |
| 0.30 Deep | 2,460,408 | 58.66% | 187.79 | 398.02 | 21.30 |
| 0.29 Balanced + phrases + shifts | 2,461,137 | 58.68% | 191.53 | 412.32 | 20.88 |
| 0.30 Balanced + phrases + shifts | 2,461,137 | 58.68% | 184.69 | 412.93 | 21.66 |
| TAR + Zstd 6 | 3,661,334 | 87.29% | 91.54 | 1,115.54 | 43.69 |
| TAR + Zstd 22 | 3,523,785 | 84.01% | 93.41 | 1,014.48 | 42.82 |
| TAR + XZ 9e | 3,536,240 | 84.31% | 30.72 | 42.81 | 130.22 |
| Zstd 6 | 3,665,102 | 87.38% | 462.17 | 1,123.44 | 8.65 |
| Zstd 22 | 3,522,759 | 83.99% | 455.40 | 1,011.22 | 8.78 |
| XZ 9e | 3,534,128 | 84.26% | 41.17 | 44.38 | 97.16 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed offsets | 1,048,576 | 69,776 | 69,776 | 790,348 | -91.17% | 266.25 | 32.85 | 744.27 | 35.94 |
| Perturbed offsets | 1,048,576 | 555,148 | 555,148 | 890,896 | -37.69% | 102.74 | 31.80 | 155.73 | 33.59 |
| 64 random symbols | 1,048,576 | 786,763 | 786,763 | 804,196 | -2.17% | 216.43 | 30.32 | 546.15 | 31.57 |
| 256 random symbols | 1,048,576 | 1,048,721 | 1,048,721 | 1,048,688 | +0.00% | 313.42 | 436.93 | 2,202.64 | 1,167.13 |

## Separate files

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 37,597,218 | 17.93% | 370.21 | 452.43 | 540.24 |
| 0.30 Balanced | 37,597,218 | 17.93% | 370.07 | 450.03 | 540.43 |
| 0.29 Fast | 38,710,301 | 18.46% | 364.21 | 447.24 | 549.13 |
| 0.30 Fast | 38,710,301 | 18.46% | 369.93 | 448.70 | 540.64 |
| 0.29 Deep | 34,705,838 | 16.55% | 206.19 | 227.37 | 969.97 |
| 0.30 Deep | 34,705,838 | 16.55% | 206.76 | 228.70 | 967.32 |
| 0.29 Balanced + phrases + shifts | 35,156,134 | 16.76% | 224.75 | 248.98 | 889.89 |
| 0.30 Balanced + phrases + shifts | 35,156,134 | 16.76% | 223.03 | 251.86 | 896.75 |
| TAR + Zstd 6 | 48,300,141 | 23.03% | 718.74 | 688.73 | 278.26 |
| TAR + Zstd 22 | 39,236,688 | 18.71% | 644.34 | 640.70 | 310.39 |
| TAR + XZ 9e | 37,726,896 | 17.99% | 159.29 | 150.94 | 1,255.59 |
| Zstd 6 | 48,297,708 | 23.03% | 514.31 | 694.41 | 388.87 |
| Zstd 22 | 39,234,414 | 18.71% | 491.63 | 643.00 | 406.81 |
| XZ 9e | 37,727,844 | 17.99% | 140.52 | 149.48 | 1,423.31 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 52,428,800 | 9,065,172 | 9,065,172 | 10,450,292 | -13.25% | 248.34 | 151.73 | 270.22 | 162.02 |
| Source code | 52,428,800 | 7,847,880 | 7,847,880 | 8,372,116 | -6.26% | 222.85 | 156.90 | 253.89 | 166.14 |
| DBLP XML | 52,428,800 | 5,017,947 | 5,017,947 | 5,610,332 | -10.56% | 273.79 | 219.45 | 318.01 | 244.62 |
| Pitch values | 52,428,800 | 12,774,839 | 12,774,839 | 13,295,104 | -3.91% | 139.27 | 91.36 | 149.11 | 95.42 |

## One bundle

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 38,464,067 | 18.34% | 653.95 | 484.29 | 305.83 |
| 0.30 Balanced | 38,464,067 | 18.34% | 667.86 | 482.25 | 299.46 |
| 0.29 Fast | 38,587,261 | 18.40% | 770.43 | 439.53 | 259.60 |
| 0.30 Fast | 38,587,261 | 18.40% | 768.46 | 435.36 | 260.26 |
| 0.29 Deep | 35,337,265 | 16.85% | 459.34 | 226.46 | 435.41 |
| 0.30 Deep | 35,337,265 | 16.85% | 471.93 | 224.30 | 423.80 |
| 0.29 Balanced + phrases + shifts | 35,785,488 | 17.06% | 484.21 | 243.37 | 413.05 |
| 0.30 Balanced + phrases + shifts | 35,785,488 | 17.06% | 485.46 | 245.34 | 411.98 |
| TAR + Zstd 6 | 48,296,108 | 23.03% | 799.33 | 700.93 | 250.21 |
| TAR + Zstd 22 | 39,205,740 | 18.69% | 714.29 | 638.18 | 280.00 |
| TAR + XZ 9e | 37,715,484 | 17.98% | 161.51 | 154.61 | 1,238.31 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Four-file bundle | 209,715,200 | 35,337,265 | 35,337,265 | 37,715,484 | -6.31% | 471.93 | 161.51 | 224.30 | 154.61 |

### Separate archives and a bundle of the same four files

Bundling changes both shared history and startup costs. The separate totals are the reference.

| Method | Separate B | Bundle B | Δ | Files each | Files bundle | Δ | Memory each | Memory bundle | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 37,597,218 | 38,464,067 | +2.31% | 370.21 | 653.95 | +76.65% | 452.43 | 484.29 | +7.04% |
| 0.30 Balanced | 37,597,218 | 38,464,067 | +2.31% | 370.07 | 667.86 | +80.47% | 450.03 | 482.25 | +7.16% |
| 0.29 Fast | 38,710,301 | 38,587,261 | -0.32% | 364.21 | 770.43 | +111.53% | 447.24 | 439.53 | -1.72% |
| 0.30 Fast | 38,710,301 | 38,587,261 | -0.32% | 369.93 | 768.46 | +107.73% | 448.70 | 435.36 | -2.97% |
| 0.29 Deep | 34,705,838 | 35,337,265 | +1.82% | 206.19 | 459.34 | +122.77% | 227.37 | 226.46 | -0.40% |
| 0.30 Deep | 34,705,838 | 35,337,265 | +1.82% | 206.76 | 471.93 | +128.25% | 228.70 | 224.30 | -1.92% |
| 0.29 Balanced + phrases + shifts | 35,156,134 | 35,785,488 | +1.79% | 224.75 | 484.21 | +115.45% | 248.98 | 243.37 | -2.25% |
| 0.30 Balanced + phrases + shifts | 35,156,134 | 35,785,488 | +1.79% | 223.03 | 485.46 | +117.67% | 251.86 | 245.34 | -2.59% |
| TAR + Zstd 6 | 48,300,141 | 48,296,108 | -0.01% | 718.74 | 799.33 | +11.21% | 688.73 | 700.93 | +1.77% |
| TAR + Zstd 22 | 39,236,688 | 39,205,740 | -0.08% | 644.34 | 714.29 | +10.86% | 640.70 | 638.18 | -0.39% |
| TAR + XZ 9e | 37,726,896 | 37,715,484 | -0.03% | 159.29 | 161.51 | +1.40% | 150.94 | 154.61 | +2.43% |

## Earlier texts

Logical input 14,541,373 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 3,584,520 | 24.65% | 231.08 | 473.21 | 60.01 |
| 0.30 Balanced | 3,584,520 | 24.65% | 238.32 | 472.58 | 58.19 |
| 0.29 Fast | 3,787,859 | 26.05% | 239.97 | 482.56 | 57.79 |
| 0.30 Fast | 3,633,594 | 24.99% | 227.75 | 449.27 | 60.89 |
| 0.29 Deep | 3,329,280 | 22.90% | 150.92 | 210.94 | 91.89 |
| 0.30 Deep | 3,329,280 | 22.90% | 152.22 | 209.91 | 91.10 |
| 0.29 Balanced + phrases + shifts | 3,462,632 | 23.81% | 201.37 | 344.78 | 68.87 |
| 0.30 Balanced + phrases + shifts | 3,462,632 | 23.81% | 202.66 | 340.19 | 68.43 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 111.53 | 661.57 | 124.34 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 116.54 | 669.17 | 119.00 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 66.55 | 121.87 | 208.38 |
| Zstd 6 | 4,487,753 | 30.86% | 411.73 | 663.40 | 33.68 |
| Zstd 22 | 3,893,571 | 26.78% | 417.50 | 665.64 | 33.22 |
| XZ 9e | 3,824,020 | 26.30% | 108.03 | 122.21 | 128.37 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean KAIST | 2,698,954 | 606,634 | 606,634 | 710,696 | -14.64% | 173.22 | 117.12 | 204.11 | 126.90 |
| Korean GSD | 496,817 | 151,206 | 151,206 | 174,704 | -13.45% | 103.60 | 76.56 | 242.94 | 93.74 |
| Japanese GSD | 809,626 | 233,408 | 233,408 | 271,444 | -14.01% | 140.52 | 85.85 | 270.54 | 97.92 |
| Chinese GSD | 446,122 | 167,859 | 167,859 | 190,324 | -11.80% | 99.52 | 62.27 | 239.75 | 75.11 |
| Russian GSD | 813,539 | 173,606 | 173,606 | 194,616 | -10.80% | 155.34 | 110.77 | 329.74 | 133.00 |
| English EWT | 1,008,492 | 291,095 | 291,095 | 326,360 | -10.81% | 115.41 | 87.21 | 172.57 | 99.44 |
| German GSD | 1,614,383 | 503,339 | 503,339 | 545,164 | -7.67% | 116.17 | 91.51 | 145.35 | 99.98 |
| Vietnamese VTB | 132,648 | 36,322 | 36,322 | 40,180 | -9.60% | 38.50 | 58.27 | 192.25 | 98.38 |
| bible.txt | 4,047,392 | 737,126 | 737,126 | 885,680 | -16.77% | 212.50 | 133.15 | 228.09 | 147.43 |
| world192.txt | 2,473,400 | 428,685 | 428,685 | 484,852 | -11.58% | 170.08 | 128.48 | 218.86 | 145.44 |

## Histories

Logical input 65,801,445 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 3,684,900 | 5.60% | 293.02 | 605.97 | 214.16 |
| 0.30 Balanced | 3,686,060 | 5.60% | 295.50 | 623.76 | 212.36 |
| 0.29 Fast | 4,753,305 | 7.22% | 267.09 | 522.09 | 234.95 |
| 0.30 Fast | 4,753,305 | 7.22% | 272.47 | 506.76 | 230.31 |
| 0.29 Deep | 3,481,816 | 5.29% | 228.44 | 389.85 | 274.70 |
| 0.30 Deep | 3,481,816 | 5.29% | 228.03 | 392.45 | 275.20 |
| 0.29 Balanced + phrases + shifts | 3,626,586 | 5.51% | 282.85 | 557.38 | 221.86 |
| 0.30 Balanced + phrases + shifts | 3,626,586 | 5.51% | 280.13 | 554.75 | 224.01 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 263.81 | 790.72 | 237.88 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 289.49 | 1,092.51 | 216.77 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 183.11 | 322.76 | 342.71 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C | 42,884,251 | 1,844,738 | 1,844,738 | 1,919,584 | -3.90% | 332.40 | 429.17 | 495.92 | 435.27 |
| CLDR JSON | 6,572,682 | 132,672 | 132,672 | 138,372 | -4.12% | 138.43 | 80.94 | 500.73 | 566.06 |
| ICU resources | 3,279,984 | 365,499 | 365,499 | 366,764 | -0.34% | 101.23 | 62.89 | 203.65 | 180.67 |
| UnicodeData | 7,901,059 | 179,174 | 179,174 | 185,092 | -3.20% | 374.76 | 306.55 | 646.17 | 525.54 |
| Time zone text | 3,360,164 | 229,214 | 229,214 | 237,752 | -3.59% | 154.65 | 89.10 | 440.38 | 310.20 |
| Time zone .tar.gz | 1,803,305 | 730,519 | 730,519 | 1,731,200 | -57.80% | 48.91 | 28.81 | 56.17 | 36.27 |

### Excluding the gzip distribution

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 2,905,025 | 4.54% | 302.26 | 634.07 | 201.93 |
| 0.30 Balanced | 2,906,185 | 4.54% | 305.76 | 653.44 | 199.61 |
| 0.29 Fast | 3,020,464 | 4.72% | 267.78 | 513.14 | 227.92 |
| 0.30 Fast | 3,020,464 | 4.72% | 273.19 | 498.10 | 223.41 |
| 0.29 Deep | 2,751,297 | 4.30% | 254.64 | 467.34 | 239.68 |
| 0.30 Deep | 2,751,297 | 4.30% | 254.26 | 472.09 | 240.04 |
| 0.29 Balanced + phrases + shifts | 2,846,711 | 4.45% | 291.40 | 580.01 | 209.45 |
| 0.30 Balanced + phrases + shifts | 2,846,711 | 4.45% | 288.54 | 577.39 | 211.52 |
| TAR + Zstd 6 | 10,963,352 | 17.13% | 272.82 | 781.42 | 223.72 |
| TAR + Zstd 22 | 3,029,080 | 4.73% | 300.85 | 1,088.43 | 202.87 |
| TAR + XZ 9e | 2,847,564 | 4.45% | 215.65 | 415.15 | 283.02 |

## General

Logical input 1,297,263,073 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 256,742,164 | 19.79% | 615.51 | 341.74 | 2,009.99 |
| 0.30 Balanced | 256,735,219 | 19.79% | 632.47 | 349.06 | 1,956.09 |
| 0.29 Fast | 259,877,174 | 20.03% | 693.29 | 408.95 | 1,784.50 |
| 0.30 Fast | 259,877,723 | 20.03% | 692.45 | 416.66 | 1,786.65 |
| 0.29 Deep | 241,221,178 | 18.59% | 406.73 | 189.15 | 3,041.72 |
| 0.30 Deep | 241,221,178 | 18.59% | 408.98 | 202.64 | 3,024.99 |
| 0.29 Balanced + phrases + shifts | 245,938,603 | 18.96% | 499.95 | 267.01 | 2,474.57 |
| 0.30 Balanced + phrases + shifts | 245,938,603 | 18.96% | 502.64 | 262.79 | 2,461.32 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 404.36 | 615.80 | 3,059.59 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 400.00 | 564.89 | 3,092.92 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 112.61 | 117.70 | 10,986.00 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.29 Deep B | 0.30 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 189,638,859 | 189,638,859 | 211,773,576 | -10.45% | 509.09 | 125.14 | 223.83 | 117.10 |
| Silesia | 211,938,580 | 46,157,324 | 46,157,324 | 48,408,536 | -4.65% | 352.50 | 118.60 | 131.45 | 104.88 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 460.90 | 97.54 | 201.24 | 92.23 |
| CPython | 26,921,242 | 3,069,973 | 3,069,973 | 3,429,892 | -10.49% | 142.98 | 51.92 | 201.17 | 200.35 |
| CLDR | 32,692,659 | 394,145 | 394,145 | 539,856 | -26.99% | 90.23 | 34.08 | 542.07 | 680.09 |

### Excluding enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 53,571,347 | 18.02% | 356.81 | 260.58 | 794.51 |
| 0.30 Balanced | 53,564,402 | 18.02% | 346.40 | 285.40 | 818.39 |
| 0.29 Fast | 55,467,137 | 18.66% | 419.10 | 514.53 | 676.43 |
| 0.30 Fast | 55,467,686 | 18.66% | 414.62 | 543.63 | 683.74 |
| 0.29 Deep | 51,582,319 | 17.35% | 245.88 | 150.55 | 1,152.97 |
| 0.30 Deep | 51,582,319 | 17.35% | 246.15 | 153.69 | 1,151.69 |
| 0.29 Balanced + phrases + shifts | 52,746,013 | 17.74% | 333.91 | 272.47 | 849.01 |
| 0.30 Balanced + phrases + shifts | 52,746,013 | 17.74% | 339.16 | 275.37 | 835.87 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 165.92 | 729.42 | 1,708.62 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 171.11 | 630.25 | 1,656.73 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 84.25 | 119.77 | 3,364.88 |

## Measurement and verification

**Benchmark correction**. The bundle TAR exceeds the 128 MiB ACA frame limit. The Zstd 6 and 22 memory controls use the existing standalone large-TAR decoder. The JSON records the two driver hashes in `frozen.control_correction`. The inputs, compressors and archives are unchanged.

**File restoration** covers reading, decoding, checking and writing. ACA uses up to four group workers with a 512 MiB scheduling target. Direct XZ and Zstd baselines read the stream, check SHA-256 and write the file in process. TAR timings include bsdtar startup. Directory creation and startup can dominate small cases.

**Memory restoration** decodes preloaded data with one worker and SHA-256, with no writes. ACA expands unique groups and external references. TAR includes headers and padding. Direct streams yield just the input bytes. See `decoded_bytes` in the JSON for expanded amounts. Rates use the logical size of the inputs, including duplicated bytes.

**Aggregation** divides input MiB by the sum of per-case median restore times. Order rotates across nine rounds on each suite except the general corpora, which use five. Size and speed come from the same archive. Relative changes use the reference value as denominator. Small timing differences are sensitive to load and cache state.

**Verification** covers 5,828 file trials and 5,828 memory trials, plus 828 same-archive trials in each mode. Each run rechecks file sizes and SHA-256 outside the timer. Compatibility controls read 204 archives from 0.29 with the new extension and 204 from 0.30 without ACA kernels.

**Environment** was Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. Each ACA release used its matching extended build. The run used no external AI or trained model.

SHA-256 of the pre-download protocol including 131 component hashes `837a6a34b787be4fd7f6ab3390f5740c93b2d444bed4270ee4b410582ace2e4a`

SHA-256 including build identities, the input hash module and measurement settings `a654c31f84437fc4461fdb48ed70d5c2405eea49dd2bfa6ed45b9de9313f3338`

## Comparing readers on the same bytes

Both readers restore the very same 0.29 Balanced archive. This isolates the cost of reading existing data. Rates are in MiB/s, with changes relative to 0.29.

| Suite | Stored B | 0.29 files | 0.30 files | Δ | 0.29 memory | 0.30 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Groove splits | 2,418,172 | 55.81 | 56.00 | +0.35% | 62.16 | 61.97 | -0.31% |
| Groove folder | 2,408,804 | 13.83 | 13.30 | -3.79% | 61.94 | 61.79 | -0.24% |
| Geometry | 9,424,239 | 284.06 | 284.20 | +0.05% | 376.19 | 376.99 | +0.21% |
| Textures | 24,697,630 | 582.15 | 578.50 | -0.63% | 1,134.42 | 1,134.41 | -0.00% |
| GLB folder | 33,896,305 | 378.29 | 347.93 | -8.03% | 389.03 | 391.88 | +0.73% |
| Pitch | 772,215 | 168.32 | 158.39 | -5.90% | 402.72 | 370.00 | -8.12% |
| Velocity | 394,738 | 167.06 | 177.48 | +6.24% | 413.63 | 414.26 | +0.15% |
| MIDI | 3,805,844 | 103.15 | 102.97 | -0.17% | 113.72 | 113.95 | +0.21% |
| Generated | 3,083,027 | 206.94 | 209.16 | +1.07% | 649.51 | 662.88 | +2.06% |
| Separate files | 37,597,218 | 300.90 | 301.46 | +0.19% | 355.45 | 358.37 | +0.82% |
| One bundle | 38,464,067 | 610.23 | 607.35 | -0.47% | 364.36 | 371.03 | +1.83% |
| Earlier texts | 3,584,520 | 186.81 | 181.75 | -2.71% | 332.92 | 337.10 | +1.26% |
| Histories | 3,684,900 | 262.15 | 266.13 | +1.52% | 512.82 | 506.71 | -1.19% |

## Compression time in seconds

Compression totals use one wall time per archive under concurrent load. ACA used up to four workers. Times exclude planning, canonical TAR creation and separate final checks. We created 241 of the 672 archives in this study. We checked input and archive hashes for the remaining 431 against the previous report and retained their historical pack times. All restore times were measured again.

| Method | Groove splits | Groove folder | Geometry | Textures | GLB folder | Pitch | Velocity | MIDI | Generated | Separate files | One bundle | Earlier texts | Histories | General |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.29 Balanced | 3.20 | 4.85 | 32.45 | 46.52 | 118.64 | 2.35 | 2.55 | 40.19 | 1.54 | 233.60 | 190.46 | 11.00 | 69.80 | 471.11 |
| 0.30 Balanced | 14.66 | 19.20 | 35.20 | 50.27 | 144.71 | 2.94 | 3.24 | 110.13 | 1.67 | 264.97 | 221.68 | 11.66 | 76.10 | 550.05 |
| 0.29 Fast | 2.92 | 5.49 | 33.94 | 52.51 | 126.73 | 2.46 | 2.48 | 38.50 | 1.35 | 227.12 | 181.29 | 11.04 | 59.41 | 434.62 |
| 0.30 Fast | 9.10 | 12.41 | 33.83 | 59.93 | 163.98 | 2.95 | 3.02 | 75.41 | 1.45 | 275.78 | 242.82 | 12.19 | 65.85 | 518.95 |
| 0.29 Deep | 3.98 | 5.66 | 57.72 | 196.35 | 408.07 | 9.51 | 10.57 | 40.41 | 8.88 | 590.58 | 727.28 | 24.11 | 156.42 | 1,154.84 |
| 0.30 Deep | 24.59 | 26.78 | 103.95 | 281.88 | 636.26 | 11.81 | 11.65 | 159.36 | 9.77 | 708.38 | 812.04 | 27.55 | 178.53 | 1,300.96 |
| 0.29 Balanced + phrases + shifts | 3.57 | 6.23 | 31.25 | 47.80 | 104.61 | 8.47 | 9.11 | 39.25 | 8.67 | 393.81 | 423.37 | 12.47 | 110.71 | 1,094.30 |
| 0.30 Balanced + phrases + shifts | 13.97 | 18.82 | 36.69 | 53.56 | 142.08 | 10.56 | 9.77 | 110.54 | 8.88 | 537.72 | 624.45 | 13.88 | 124.92 | 1,217.34 |
| TAR + Zstd 6 | 0.08 | 0.11 | 0.16 | 0.11 | 0.26 | 0.04 | 0.03 | 0.20 | 0.04 | 2.24 | 2.23 | 0.27 | 0.49 | 16.02 |
| TAR + Zstd 22 | 1.31 | 2.75 | 2.65 | 4.07 | 9.55 | 0.69 | 0.97 | 6.39 | 0.44 | 110.92 | 129.34 | 4.55 | 7.92 | 894.77 |
| TAR + XZ 9e | 1.50 | 2.50 | 3.07 | 5.56 | 13.18 | 0.43 | 0.60 | 4.41 | 0.73 | 94.30 | 101.62 | 4.67 | 18.35 | 661.54 |
| Zstd 6 | 0.09 | — | 0.12 | 0.08 | — | 0.03 | 0.02 | 0.20 | 0.02 | 2.22 | — | 0.21 | — | — |
| Zstd 22 | 1.55 | — | 2.54 | 3.94 | — | 0.69 | 0.97 | 6.42 | 0.36 | 112.05 | — | 4.46 | — | — |
| XZ 9e | 1.77 | — | 3.24 | 5.33 | — | 0.42 | 0.58 | 4.41 | 0.71 | 99.79 | — | 4.45 | — | — |

## Source credits and input preparation

Google LLC · [Groove MIDI Dataset v1.0.0](https://magenta.tensorflow.org/datasets/groove) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · Jon Gillick, Adam Roberts, Jesse Engel, Douglas Eck, David Bamman. *Learning to Groove with Inverse Sequence Transformations*. ICML 2019.

The official [MIDI ZIP](https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip) has SHA-256 `651cbc524ffb891be1a3e46d89dc82a1cecb09a57c748c7b45b844c4841dcc1e`. The [preparation code](../examples/groove_inputs.py) reads the original MIDI files in CSV order and assigns numeric file names. Each single stream prefixes every original file with a four-byte little-endian length. The source distribution contains no audio or MIDI files.

The earlier 47 comparisons follow the [0.29 study](PUBLIC-0.29.md). IMSLP MIDI data and the GLBs were available during development. Interpret each table separately because the original files, derived streams and folder workloads overlap.

General workload downloads

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.30.0 source root. Set `--reference` to a trusted separate installation of 0.29.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

Prepare a fresh Groove folder. To use a local MIDI ZIP replace `--fetch` with `--downloads` and the folder containing the ZIP. Output uses JSON Lines.

```sh
python -m examples.groove_inputs groove --fetch
python -m examples.compare_groove drums --inputs groove --reference ../ACA-0.29-install --portable --memory-test --same-archive > drums.jsonl
python -m examples.compare_groove takes --inputs groove --reference ../ACA-0.29-install --portable --memory-test --same-archive > takes.jsonl
python -m examples.geometry_inputs glbs --fetch
python -m examples.compare_groove models --inputs glbs --reference ../ACA-0.29-install --portable --memory-test --same-archive > models.jsonl
python -m examples.compare_groove textures --inputs glbs --reference ../ACA-0.29-install --portable --memory-test --same-archive > textures.jsonl
python -m examples.compare_groove gallery --inputs glbs --reference ../ACA-0.29-install --portable --memory-test --same-archive > gallery.jsonl
```

Use Python 3.14 and the following additional packages to prepare the earlier MIDI cases. The decoder works without those packages.

```sh
python -m pip install pyarrow==27.0.0 mido==1.3.3
python -m examples.sequence_inputs sequences --fetch
python -m examples.prefix_inputs prefixes --fetch
python -m examples.fetch_texts texts
python -m examples.history_inputs versions --fetch
python -m examples.compare_groove pitch --inputs sequences --reference ../ACA-0.29-install --portable --memory-test --same-archive > pitch.jsonl
python -m examples.compare_groove velocity --inputs sequences --reference ../ACA-0.29-install --portable --memory-test --same-archive > velocity.jsonl
python -m examples.compare_groove midi --inputs sequences --reference ../ACA-0.29-install --portable --memory-test --same-archive > midi.jsonl
python -m examples.compare_groove generated --inputs sequences --reference ../ACA-0.29-install --portable --memory-test --same-archive > generated.jsonl
python -m examples.compare_groove prefixes --inputs prefixes --reference ../ACA-0.29-install --portable --memory-test --same-archive > prefixes.jsonl
python -m examples.compare_groove texts --inputs texts --reference ../ACA-0.29-install --portable --memory-test --same-archive > texts.jsonl
python -m examples.compare_groove history --inputs versions --reference ../ACA-0.29-install --portable --memory-test --same-archive > history.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca30-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_groove bundle --inputs prefixes --reference ../ACA-0.29-install --portable --memory-test --same-archive > bundle.jsonl
    python -m examples.compare_groove macro --inputs downloads --reference ../ACA-0.29-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `groove`, `glbs`, `downloads`, `sequences`, `prefixes`, `texts`, `versions` and output logs stay in place.

Run `python -m unittest tests.test_results30` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
