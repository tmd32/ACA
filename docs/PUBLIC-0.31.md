# ACA 0.31 · Word ordering on three text slices

[한국어](PUBLIC-0.31.ko.md) · [Interactive results](PUBLIC-0.31.html) · [Method](WORD-ORDER.md) · [CSV](results/public-0.31.csv) · [All observations](results/public-0.31.json)

We compressed 50 MiB each of English, source code and DBLP XML. Development used the first 50 MiB of each. We collected the following 50 MiB after locking the compressor and the selection procedure. The individual files and the folder contain the same 150 MiB. Read those results separately.

ACA sizes include every dictionary, path and header. Direct XZ and Zstd compress the individual file contents. Folder controls use the same TAR. The tables show total bytes and both file and memory restoration rates.

## Key comparisons

### Second slices

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 25,326,891 | 16.10% | 420.90 | 534.07 | 356.38 |
| 0.31 Balanced | 25,170,593 | 16.00% | 419.22 | 532.00 | 357.81 |
| 0.30 Fast | 26,482,567 | 16.84% | 455.91 | 577.85 | 329.01 |
| 0.31 Fast | 26,482,567 | 16.84% | 457.48 | 574.72 | 327.88 |
| 0.30 Deep | 23,535,973 | 14.96% | 195.24 | 215.50 | 768.30 |
| 0.31 Deep | 23,111,748 | 14.69% | 194.73 | 218.47 | 770.32 |
| 0.30 Balanced + phrases + shifts | 24,031,216 | 15.28% | 274.12 | 318.93 | 547.21 |
| 0.31 Balanced + phrases + shifts | 23,940,969 | 15.22% | 275.17 | 319.89 | 545.11 |
| TAR + Zstd 6 | 33,438,774 | 21.26% | 734.70 | 741.58 | 204.16 |
| TAR + Zstd 22 | 26,953,534 | 17.14% | 717.82 | 728.38 | 208.97 |
| TAR + XZ 9e | 26,210,960 | 16.66% | 184.53 | 178.12 | 812.89 |
| Zstd 6 | 33,437,866 | 21.26% | 537.42 | 745.50 | 279.11 |
| Zstd 22 | 26,948,049 | 17.13% | 538.84 | 735.14 | 278.37 |
| XZ 9e | 26,196,868 | 16.66% | 161.88 | 177.48 | 926.63 |

### Second slices together

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 25,382,262 | 16.14% | 477.67 | 417.56 | 314.02 |
| 0.31 Balanced | 25,170,372 | 16.00% | 907.63 | 532.17 | 165.27 |
| 0.30 Fast | 25,812,507 | 16.41% | 538.93 | 383.67 | 278.33 |
| 0.31 Fast | 26,482,346 | 16.84% | 890.05 | 568.52 | 168.53 |
| 0.30 Deep | 24,044,057 | 15.29% | 334.79 | 208.82 | 448.04 |
| 0.31 Deep | 23,111,527 | 14.69% | 369.86 | 218.25 | 405.56 |
| 0.30 Balanced + phrases + shifts | 24,769,107 | 15.75% | 393.92 | 341.95 | 380.79 |
| 0.31 Balanced + phrases + shifts | 23,671,164 | 15.05% | 667.30 | 319.69 | 224.79 |
| TAR + Zstd 6 | 33,436,638 | 21.26% | 822.55 | 736.88 | 182.36 |
| TAR + Zstd 22 | 26,900,257 | 17.10% | 790.81 | 723.14 | 189.68 |
| TAR + XZ 9e | 26,152,468 | 16.63% | 190.85 | 176.52 | 785.95 |

Negative size changes mean smaller archives. Positive speed changes mean faster restoration. Treat small timing differences as inconclusive.

## Relative changes for Deep

| Input | Reference | Size change | File rate | Memory rate |
| --- | --- | ---: | ---: | ---: |
| Second slices | 0.30 Deep | -1.80% | -0.26% | +1.38% |
| Second slices | XZ 9e | -11.78% | +20.29% | +23.10% |
| Second slices | Zstd 22 | -14.24% | -63.86% | -70.28% |
| Second slices together | 0.30 Deep | -3.88% | +10.48% | +4.51% |
| Second slices together | TAR + XZ 9e | -11.63% | +93.79% | +23.64% |
| Second slices together | TAR + Zstd 22 | -14.08% | -53.23% | -69.82% |
| Groove splits | 0.30 Deep | +0.00% | -0.41% | +0.09% |
| Groove splits | XZ 9e | -19.99% | +6.00% | +15.74% |
| Groove splits | Zstd 22 | -25.53% | -82.74% | -86.37% |
| Groove folder | 0.30 Deep | +0.00% | +2.40% | +0.25% |
| Groove folder | TAR + XZ 9e | -19.95% | +26.45% | +14.12% |
| Groove folder | TAR + Zstd 22 | -25.51% | +4.76% | -84.63% |
| Geometry | 0.30 Deep | +0.00% | +0.20% | +0.94% |
| Geometry | XZ 9e | -10.75% | +19.17% | +23.04% |
| Geometry | Zstd 22 | -20.17% | -86.52% | -89.46% |
| Textures | 0.30 Deep | +0.00% | +0.22% | -0.30% |
| Textures | XZ 9e | -3.89% | -71.20% | -71.94% |
| Textures | Zstd 22 | -4.41% | -95.84% | -97.47% |
| GLB folder | 0.30 Deep | +0.00% | -0.33% | -0.22% |
| GLB folder | TAR + XZ 9e | -5.84% | -54.83% | -53.53% |
| GLB folder | TAR + Zstd 22 | -9.12% | -94.77% | -95.72% |
| Pitch | 0.30 Deep | +0.00% | +1.56% | -2.08% |
| Pitch | XZ 9e | -8.60% | +39.30% | +92.57% |
| Pitch | Zstd 22 | -14.79% | -62.76% | -66.89% |
| Velocity | 0.30 Deep | +0.00% | +0.18% | +0.26% |
| Velocity | XZ 9e | -1.61% | -10.66% | +7.87% |
| Velocity | Zstd 22 | -12.25% | -69.19% | -76.46% |
| MIDI | 0.30 Deep | +0.00% | -1.32% | +0.31% |
| MIDI | XZ 9e | -37.73% | +24.64% | +33.50% |
| MIDI | Zstd 22 | -47.40% | -63.38% | -64.91% |
| Generated | 0.30 Deep | +0.00% | +0.07% | -0.66% |
| Generated | XZ 9e | -30.38% | +337.77% | +782.08% |
| Generated | Zstd 22 | -30.16% | -58.91% | -61.66% |
| Separate files | 0.30 Deep | -1.12% | +1.43% | +1.81% |
| Separate files | XZ 9e | -9.04% | +48.86% | +50.92% |
| Separate files | Zstd 22 | -12.53% | -56.63% | -64.83% |
| One bundle | 0.30 Deep | -2.88% | +5.22% | +0.07% |
| One bundle | TAR + XZ 9e | -9.01% | +193.09% | +50.22% |
| One bundle | TAR + Zstd 22 | -12.47% | -31.85% | -63.52% |
| Earlier texts | 0.30 Deep | -0.73% | -0.17% | +0.48% |
| Earlier texts | XZ 9e | -13.57% | +42.24% | +85.46% |
| Earlier texts | Zstd 22 | -15.12% | -63.70% | -65.62% |
| Histories | 0.30 Deep | -1.00% | +2.45% | +0.63% |
| Histories | TAR + XZ 9e | -24.72% | +29.52% | +20.49% |
| Histories | TAR + Zstd 22 | -27.62% | -18.70% | -64.19% |
| General | 0.30 Deep | -1.58% | +1.06% | +0.19% |
| General | TAR + XZ 9e | -12.04% | +276.40% | +47.96% |
| General | TAR + Zstd 22 | -14.65% | +9.91% | -66.74% |

## Word order and group boundaries

Group savings measure reordering against the previous candidate in the same group. They exclude boundary changes and can overlap with other transform counters. Speed rejections count smaller candidates that exceeded the Balanced time limit.

| Suite | Method | Early splits | Tried groups | Chosen groups | Speed rejections | Vocabulary entries | Phrase groups | Group savings B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Second slices | 0.31 Deep | 0 | 3 | 3 | 0 | 101,174 | 2 | 424,225 |
| Second slices | 0.31 Balanced | 0 | 2 | 2 | 0 | 73,629 | 0 | 156,298 |
| Second slices | 0.31 Fast | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Second slices | 0.31 Balanced + phrases + shifts | 0 | 3 | 1 | 2 | 27,545 | 1 | 90,247 |
| Second slices together | 0.31 Deep | 2 | 3 | 3 | 0 | 101,174 | 2 | 424,225 |
| Second slices together | 0.31 Balanced | 2 | 2 | 2 | 0 | 73,629 | 0 | 156,298 |
| Second slices together | 0.31 Fast | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| Second slices together | 0.31 Balanced + phrases + shifts | 2 | 3 | 2 | 1 | 73,629 | 2 | 359,831 |
| Separate files | 0.31 Deep | 0 | 3 | 3 | 0 | 100,018 | 3 | 387,587 |
| Separate files | 0.31 Balanced | 0 | 3 | 2 | 1 | 63,622 | 0 | 69,879 |
| Separate files | 0.31 Balanced + phrases + shifts | 0 | 3 | 3 | 0 | 100,018 | 3 | 418,568 |
| One bundle | 0.31 Deep | 1 | 3 | 3 | 0 | 100,018 | 3 | 387,587 |
| One bundle | 0.31 Balanced | 3 | 3 | 3 | 0 | 100,018 | 0 | 163,280 |
| One bundle | 0.31 Fast | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| One bundle | 0.31 Balanced + phrases + shifts | 1 | 3 | 3 | 0 | 100,018 | 3 | 418,568 |
| Earlier texts | 0.31 Deep | 0 | 3 | 3 | 0 | 14,180 | 3 | 24,344 |
| Earlier texts | 0.31 Balanced | 0 | 2 | 2 | 0 | 9,411 | 0 | 13,543 |
| Earlier texts | 0.31 Balanced + phrases + shifts | 0 | 2 | 2 | 0 | 9,411 | 2 | 20,488 |
| Histories | 0.31 Deep | 0 | 2 | 2 | 0 | 22,901 | 2 | 34,973 |
| Histories | 0.31 Balanced | 0 | 1 | 1 | 0 | 17,945 | 0 | 17,248 |
| Histories | 0.31 Balanced + phrases + shifts | 0 | 1 | 1 | 0 | 17,945 | 1 | 36,028 |
| General | 0.31 Deep | 0 | 15 | 15 | 0 | 557,106 | 14 | 3,802,757 |
| General | 0.31 Balanced | 0 | 15 | 14 | 1 | 545,629 | 0 | 1,552,887 |
| General | 0.31 Balanced + phrases + shifts | 0 | 15 | 14 | 1 | 509,120 | 13 | 3,347,546 |

## Wins on new inputs

Each file or folder counts once in its own comparison. Ties are excluded from wins. The three measures are size, file restoration speed and memory restoration speed.

| Suite | ACA | Reference | Smaller | Faster files | Faster memory | Size + files | Size + memory | All three |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Second slices | 0.31 Deep | 0.30 Deep | 3/3 | 1/3 | 2/3 | 1/3 | 2/3 | 1/3 |
| Second slices | 0.31 Deep | XZ 9e | 3/3 | 2/3 | 2/3 | 2/3 | 2/3 | 2/3 |
| Second slices | 0.31 Deep | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Second slices | 0.31 Deep | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Second slices | 0.31 Balanced | 0.30 Balanced | 2/3 | 1/3 | 0/3 | 1/3 | 0/3 | 0/3 |
| Second slices | 0.31 Balanced | XZ 9e | 2/3 | 3/3 | 3/3 | 2/3 | 2/3 | 2/3 |
| Second slices | 0.31 Balanced | Zstd 22 | 2/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0/3 |
| Second slices | 0.31 Balanced | Zstd 6 | 3/3 | 1/3 | 1/3 | 1/3 | 1/3 | 1/3 |
| Second slices | 0.31 Fast | 0.30 Fast | 0/3 | 2/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Second slices | 0.31 Fast | XZ 9e | 1/3 | 3/3 | 3/3 | 1/3 | 1/3 | 1/3 |
| Second slices | 0.31 Fast | Zstd 22 | 2/3 | 2/3 | 2/3 | 1/3 | 1/3 | 1/3 |
| Second slices | 0.31 Fast | Zstd 6 | 3/3 | 2/3 | 2/3 | 2/3 | 2/3 | 2/3 |
| Second slices | 0.31 Balanced + phrases + shifts | 0.30 Balanced + phrases + shifts | 1/3 | 3/3 | 3/3 | 1/3 | 1/3 | 1/3 |
| Second slices | 0.31 Balanced + phrases + shifts | XZ 9e | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Second slices | 0.31 Balanced + phrases + shifts | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Second slices | 0.31 Balanced + phrases + shifts | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Second slices together | 0.31 Deep | 0.30 Deep | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Second slices together | 0.31 Deep | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Second slices together | 0.31 Deep | TAR + Zstd 22 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Deep | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Balanced | 0.30 Balanced | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Second slices together | 0.31 Balanced | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Second slices together | 0.31 Balanced | TAR + Zstd 22 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Balanced | TAR + Zstd 6 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Fast | 0.30 Fast | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Fast | TAR + XZ 9e | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Fast | TAR + Zstd 22 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Fast | TAR + Zstd 6 | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Balanced + phrases + shifts | 0.30 Balanced + phrases + shifts | 1/1 | 1/1 | 0/1 | 1/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Balanced + phrases + shifts | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| Second slices together | 0.31 Balanced + phrases + shifts | TAR + Zstd 22 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| Second slices together | 0.31 Balanced + phrases + shifts | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |

## Second slices

Logical input 157,286,400 B

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 52,428,800 | 10,881,437 | 10,604,309 | 12,638,692 | -16.10% | 221.03 | 129.41 | 248.50 | 140.13 |
| Source code | 52,428,800 | 7,705,600 | 7,638,174 | 7,971,496 | -4.18% | 135.96 | 160.58 | 149.26 | 173.45 |
| DBLP XML | 52,428,800 | 4,948,936 | 4,869,265 | 5,586,680 | -12.84% | 283.55 | 218.44 | 332.48 | 249.91 |

## Second slices together

Logical input 157,286,400 B

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Three slices | 157,286,400 | 24,044,057 | 23,111,527 | 26,152,468 | -11.63% | 369.86 | 190.85 | 218.25 | 176.52 |

### Three separate second slices versus one folder

Changes use the three separate archives made by each method as the reference. A single folder can share history and changes startup costs.

| Method | Separate B | Bundle B | Δ | Files each | Files bundle | Δ | Memory each | Memory bundle | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 25,326,891 | 25,382,262 | +0.22% | 420.90 | 477.67 | +13.49% | 534.07 | 417.56 | -21.82% |
| 0.31 Balanced | 25,170,593 | 25,170,372 | -0.00% | 419.22 | 907.63 | +116.50% | 532.00 | 532.17 | +0.03% |
| 0.30 Fast | 26,482,567 | 25,812,507 | -2.53% | 455.91 | 538.93 | +18.21% | 577.85 | 383.67 | -33.60% |
| 0.31 Fast | 26,482,567 | 26,482,346 | -0.00% | 457.48 | 890.05 | +94.56% | 574.72 | 568.52 | -1.08% |
| 0.30 Deep | 23,535,973 | 24,044,057 | +2.16% | 195.24 | 334.79 | +71.48% | 215.50 | 208.82 | -3.10% |
| 0.31 Deep | 23,111,748 | 23,111,527 | -0.00% | 194.73 | 369.86 | +89.94% | 218.47 | 218.25 | -0.10% |
| 0.30 Balanced + phrases + shifts | 24,031,216 | 24,769,107 | +3.07% | 274.12 | 393.92 | +43.70% | 318.93 | 341.95 | +7.22% |
| 0.31 Balanced + phrases + shifts | 23,940,969 | 23,671,164 | -1.13% | 275.17 | 667.30 | +142.50% | 319.89 | 319.69 | -0.06% |
| TAR + Zstd 6 | 33,438,774 | 33,436,638 | -0.01% | 734.70 | 822.55 | +11.96% | 741.58 | 736.88 | -0.63% |
| TAR + Zstd 22 | 26,953,534 | 26,900,257 | -0.20% | 717.82 | 790.81 | +10.17% | 728.38 | 723.14 | -0.72% |
| TAR + XZ 9e | 26,210,960 | 26,152,468 | -0.22% | 184.53 | 190.85 | +3.43% | 178.12 | 176.52 | -0.90% |

## Groove splits

Logical input 5,277,695 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 2,006,569 | 38.02% | 201.18 | 325.12 | 25.02 |
| 0.31 Balanced | 2,006,569 | 38.02% | 200.37 | 323.00 | 25.12 |
| 0.30 Fast | 2,598,210 | 49.23% | 248.52 | 493.28 | 20.25 |
| 0.31 Fast | 2,598,210 | 49.23% | 255.84 | 501.43 | 19.67 |
| 0.30 Deep | 1,934,555 | 36.66% | 58.85 | 65.96 | 85.52 |
| 0.31 Deep | 1,934,555 | 36.66% | 58.61 | 66.02 | 85.87 |
| 0.30 Balanced + phrases + shifts | 2,006,569 | 38.02% | 201.22 | 316.56 | 25.01 |
| 0.31 Balanced + phrases + shifts | 2,006,569 | 38.02% | 200.12 | 325.10 | 25.15 |
| TAR + Zstd 6 | 2,785,731 | 52.78% | 126.67 | 556.82 | 39.74 |
| TAR + Zstd 22 | 2,598,182 | 49.23% | 123.32 | 488.21 | 40.82 |
| TAR + XZ 9e | 2,418,072 | 45.82% | 43.95 | 57.28 | 114.51 |
| Zstd 6 | 2,785,725 | 52.78% | 371.23 | 555.39 | 13.56 |
| Zstd 22 | 2,597,756 | 49.22% | 339.67 | 484.40 | 14.82 |
| XZ 9e | 2,417,884 | 45.81% | 55.30 | 57.04 | 91.02 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Groove test | 530,883 | 188,956 | 188,956 | 239,376 | -21.06% | 49.44 | 50.50 | 67.02 | 55.98 |
| Groove validation | 506,703 | 187,865 | 187,865 | 237,156 | -20.78% | 47.87 | 48.37 | 62.96 | 53.70 |
| Groove train | 4,240,109 | 1,557,734 | 1,557,734 | 1,941,352 | -19.76% | 61.70 | 56.95 | 66.28 | 57.60 |

## Groove folder

Logical input 5,273,095 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 2,002,587 | 37.98% | 16.37 | 311.68 | 307.24 |
| 0.31 Balanced | 2,002,587 | 37.98% | 16.12 | 317.43 | 311.94 |
| 0.30 Fast | 2,581,886 | 48.96% | 16.55 | 476.39 | 303.88 |
| 0.31 Fast | 2,581,886 | 48.96% | 17.50 | 455.08 | 287.31 |
| 0.30 Deep | 1,932,647 | 36.65% | 13.67 | 64.79 | 367.83 |
| 0.31 Deep | 1,932,647 | 36.65% | 14.00 | 64.95 | 359.21 |
| 0.30 Balanced + phrases + shifts | 2,002,587 | 37.98% | 16.32 | 296.26 | 308.16 |
| 0.31 Balanced + phrases + shifts | 2,002,587 | 37.98% | 16.34 | 310.03 | 307.83 |
| TAR + Zstd 6 | 2,783,242 | 52.78% | 13.65 | 477.57 | 368.42 |
| TAR + Zstd 22 | 2,594,416 | 49.20% | 13.36 | 422.60 | 376.32 |
| TAR + XZ 9e | 2,414,288 | 45.79% | 11.07 | 56.91 | 454.23 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,150 performances | 5,273,095 | 1,932,647 | 1,932,647 | 2,414,288 | -19.95% | 14.00 | 11.07 | 64.95 | 56.91 |

## Geometry

Logical input 19,322,856 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 9,424,239 | 48.77% | 275.56 | 384.01 | 66.87 |
| 0.31 Balanced | 9,424,239 | 48.77% | 268.69 | 381.08 | 68.58 |
| 0.30 Fast | 9,578,442 | 49.57% | 413.92 | 717.72 | 44.52 |
| 0.31 Fast | 9,556,802 | 49.46% | 388.94 | 671.45 | 47.38 |
| 0.30 Deep | 9,058,109 | 46.88% | 62.62 | 66.68 | 294.26 |
| 0.31 Deep | 9,058,109 | 46.88% | 62.75 | 67.30 | 293.67 |
| 0.30 Balanced + phrases + shifts | 9,424,239 | 48.77% | 270.31 | 376.08 | 68.17 |
| 0.31 Balanced + phrases + shifts | 9,424,239 | 48.77% | 265.93 | 374.54 | 69.29 |
| TAR + Zstd 6 | 11,946,395 | 61.83% | 271.59 | 736.78 | 67.85 |
| TAR + Zstd 22 | 11,345,507 | 58.72% | 255.28 | 646.52 | 72.19 |
| TAR + XZ 9e | 10,154,372 | 52.55% | 49.52 | 54.94 | 372.13 |
| Zstd 6 | 11,953,547 | 61.86% | 505.15 | 745.92 | 36.48 |
| Zstd 22 | 11,346,045 | 58.72% | 465.54 | 638.82 | 39.58 |
| XZ 9e | 10,149,296 | 52.52% | 52.66 | 54.70 | 349.96 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| IORTestGrid | 2,628,524 | 32,838 | 32,838 | 58,856 | -44.21% | 479.72 | 395.40 | 1,328.72 | 506.87 |
| TransmissionOrderTest | 2,312,512 | 653,816 | 653,816 | 744,124 | -12.14% | 68.67 | 69.35 | 78.07 | 73.57 |
| ScatteringSkull | 8,959,408 | 4,723,975 | 4,723,975 | 5,538,888 | -14.71% | 51.66 | 41.81 | 54.42 | 42.98 |
| ToyCar | 5,422,412 | 3,647,480 | 3,647,480 | 3,807,428 | -4.20% | 56.87 | 48.13 | 59.67 | 50.12 |

## Textures

Logical input 25,580,492 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 24,697,630 | 96.55% | 611.03 | 1,155.82 | 39.93 |
| 0.31 Balanced | 24,697,630 | 96.55% | 624.24 | 1,170.24 | 39.08 |
| 0.30 Fast | 24,737,453 | 96.70% | 664.16 | 1,393.48 | 36.73 |
| 0.31 Fast | 24,737,453 | 96.70% | 642.59 | 1,410.26 | 37.96 |
| 0.30 Deep | 23,854,903 | 93.25% | 31.45 | 32.85 | 775.65 |
| 0.31 Deep | 23,854,903 | 93.25% | 31.52 | 32.75 | 773.97 |
| 0.30 Balanced + phrases + shifts | 24,697,630 | 96.55% | 602.51 | 1,177.58 | 40.49 |
| 0.31 Balanced + phrases + shifts | 24,697,630 | 96.55% | 601.36 | 1,171.35 | 40.57 |
| TAR + Zstd 6 | 25,180,699 | 98.44% | 528.66 | 1,485.15 | 46.15 |
| TAR + Zstd 22 | 24,956,611 | 97.56% | 482.42 | 1,280.44 | 50.57 |
| TAR + XZ 9e | 24,819,368 | 97.02% | 103.99 | 118.26 | 234.60 |
| Zstd 6 | 25,178,263 | 98.43% | 817.91 | 1,465.64 | 29.83 |
| Zstd 22 | 24,956,172 | 97.56% | 757.32 | 1,295.25 | 32.21 |
| XZ 9e | 24,819,832 | 97.03% | 109.44 | 116.72 | 222.91 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SheenChair | 4,125,648 | 3,483,785 | 3,483,785 | 3,610,404 | -3.51% | 121.85 | 110.75 | 144.32 | 122.11 |
| WaterBottle | 8,966,700 | 8,290,832 | 8,290,832 | 8,795,584 | -5.74% | 27.26 | 76.38 | 28.31 | 80.16 |
| BarramundiFish | 12,488,144 | 12,080,286 | 12,080,286 | 12,413,844 | -2.69% | 27.82 | 157.90 | 28.67 | 169.90 |

## GLB folder

Logical input 44,903,348 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 33,896,305 | 75.49% | 392.88 | 509.47 | 109.00 |
| 0.31 Balanced | 33,896,305 | 75.49% | 394.54 | 509.20 | 108.54 |
| 0.30 Fast | 34,210,550 | 76.19% | 622.60 | 937.58 | 68.78 |
| 0.31 Fast | 35,188,705 | 78.37% | 617.96 | 945.61 | 69.30 |
| 0.30 Deep | 32,958,423 | 73.40% | 36.52 | 37.16 | 1,172.64 |
| 0.31 Deep | 32,958,423 | 73.40% | 36.40 | 37.08 | 1,176.48 |
| 0.30 Balanced + phrases + shifts | 33,896,305 | 75.49% | 396.13 | 508.52 | 108.10 |
| 0.31 Balanced + phrases + shifts | 33,896,305 | 75.49% | 388.30 | 506.94 | 110.28 |
| TAR + Zstd 6 | 37,115,344 | 82.66% | 878.80 | 1,037.17 | 48.73 |
| TAR + Zstd 22 | 36,264,448 | 80.76% | 695.49 | 867.43 | 61.57 |
| TAR + XZ 9e | 35,003,612 | 77.95% | 80.59 | 79.79 | 531.38 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seven GLBs | 44,903,348 | 32,958,423 | 32,958,423 | 35,003,612 | -5.84% | 36.40 | 80.59 | 37.08 | 79.79 |

### Seven individual GLBs and one folder

Changes are relative to separate archives using the same method. The number of extractions also affects timing.

| Method | Separate B | Folder B | Δ | Files each | Files folder | Δ | Memory each | Memory folder | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 34,121,869 | 33,896,305 | -0.66% | 400.97 | 392.88 | -2.02% | 619.77 | 509.47 | -17.80% |
| 0.31 Balanced | 34,121,869 | 33,896,305 | -0.66% | 397.75 | 394.54 | -0.81% | 618.80 | 509.20 | -17.71% |
| 0.30 Fast | 34,315,895 | 34,210,550 | -0.31% | 527.05 | 622.60 | +18.13% | 991.69 | 937.58 | -5.46% |
| 0.31 Fast | 34,294,255 | 35,188,705 | +2.61% | 501.77 | 617.96 | +23.16% | 957.09 | 945.61 | -1.20% |
| 0.30 Deep | 32,913,012 | 32,958,423 | +0.14% | 40.02 | 36.52 | -8.76% | 42.03 | 37.16 | -11.57% |
| 0.31 Deep | 32,913,012 | 32,958,423 | +0.14% | 40.11 | 36.40 | -9.25% | 42.04 | 37.08 | -11.79% |
| 0.30 Balanced + phrases + shifts | 34,121,869 | 33,896,305 | -0.66% | 394.09 | 396.13 | +0.52% | 614.25 | 508.52 | -17.21% |
| 0.31 Balanced + phrases + shifts | 34,121,869 | 33,896,305 | -0.66% | 389.79 | 388.30 | -0.38% | 611.52 | 506.94 | -17.10% |
| TAR + Zstd 6 | 37,127,094 | 37,115,344 | -0.03% | 375.65 | 878.80 | +133.94% | 1,033.44 | 1,037.17 | +0.36% |
| TAR + Zstd 22 | 36,302,118 | 36,264,448 | -0.10% | 348.85 | 695.49 | +99.37% | 900.49 | 867.43 | -3.67% |
| TAR + XZ 9e | 34,973,740 | 35,003,612 | +0.09% | 70.58 | 80.59 | +14.18% | 79.05 | 79.79 | +0.94% |

## Pitch

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 772,215 | 29.98% | 192.24 | 516.44 | 12.78 |
| 0.31 Balanced | 772,215 | 29.98% | 191.01 | 508.38 | 12.86 |
| 0.30 Fast | 772,215 | 29.98% | 196.27 | 494.19 | 12.52 |
| 0.31 Fast | 772,215 | 29.98% | 190.37 | 521.47 | 12.90 |
| 0.30 Deep | 657,603 | 25.53% | 107.76 | 170.19 | 22.80 |
| 0.31 Deep | 657,603 | 25.53% | 109.43 | 166.65 | 22.45 |
| 0.30 Balanced + phrases + shifts | 662,820 | 25.73% | 119.42 | 193.05 | 20.57 |
| 0.31 Balanced + phrases + shifts | 662,820 | 25.73% | 119.42 | 194.46 | 20.57 |
| TAR + Zstd 6 | 847,219 | 32.89% | 70.71 | 559.54 | 34.74 |
| TAR + Zstd 22 | 771,630 | 29.95% | 71.33 | 510.04 | 34.44 |
| TAR + XZ 9e | 719,836 | 27.94% | 43.42 | 85.47 | 56.58 |
| Zstd 6 | 846,743 | 32.87% | 325.37 | 575.66 | 7.55 |
| Zstd 22 | 771,767 | 29.96% | 293.88 | 503.36 | 8.36 |
| XZ 9e | 719,480 | 27.93% | 78.56 | 86.54 | 31.27 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 72,573 | 72,573 | 76,460 | -5.08% | 63.54 | 64.36 | 166.45 | 84.51 |
| validation | 226,912 | 63,103 | 63,103 | 63,588 | -0.76% | 45.22 | 60.01 | 85.87 | 82.65 |
| train | 2,069,678 | 521,927 | 521,927 | 579,432 | -9.92% | 146.54 | 83.90 | 185.84 | 87.27 |

## Velocity

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 394,738 | 15.32% | 193.03 | 527.45 | 12.73 |
| 0.31 Balanced | 394,738 | 15.32% | 193.63 | 529.11 | 12.69 |
| 0.30 Fast | 398,380 | 15.46% | 213.20 | 718.82 | 11.52 |
| 0.31 Fast | 398,380 | 15.46% | 217.43 | 719.72 | 11.30 |
| 0.30 Deep | 349,155 | 13.55% | 107.17 | 162.61 | 22.92 |
| 0.31 Deep | 349,155 | 13.55% | 107.36 | 163.03 | 22.88 |
| 0.30 Balanced + phrases + shifts | 369,138 | 14.33% | 142.99 | 268.96 | 17.18 |
| 0.31 Balanced + phrases + shifts | 369,138 | 14.33% | 140.34 | 270.30 | 17.51 |
| TAR + Zstd 6 | 435,308 | 16.90% | 70.63 | 739.46 | 34.78 |
| TAR + Zstd 22 | 397,832 | 15.44% | 72.45 | 676.81 | 33.91 |
| TAR + XZ 9e | 354,556 | 13.76% | 52.53 | 148.68 | 46.77 |
| Zstd 6 | 435,585 | 16.91% | 365.09 | 733.30 | 6.73 |
| Zstd 22 | 397,920 | 15.45% | 348.45 | 692.63 | 7.05 |
| XZ 9e | 354,856 | 13.78% | 120.17 | 151.13 | 20.44 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 35,232 | 35,232 | 35,136 | +0.27% | 69.30 | 94.40 | 174.69 | 156.69 |
| validation | 226,912 | 29,707 | 29,707 | 29,964 | -0.86% | 59.98 | 87.98 | 167.49 | 149.40 |
| train | 2,069,678 | 284,216 | 284,216 | 289,756 | -1.91% | 127.93 | 130.19 | 161.10 | 150.60 |

## MIDI

Logical input 22,743,771 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 2,558,894 | 11.25% | 322.27 | 404.99 | 67.30 |
| 0.31 Balanced | 2,558,894 | 11.25% | 321.00 | 398.41 | 67.57 |
| 0.30 Fast | 4,505,789 | 19.81% | 382.74 | 518.11 | 56.67 |
| 0.31 Fast | 4,506,425 | 19.81% | 381.74 | 513.41 | 56.82 |
| 0.30 Deep | 2,369,785 | 10.42% | 155.75 | 174.00 | 139.27 |
| 0.31 Deep | 2,369,785 | 10.42% | 153.68 | 174.54 | 141.13 |
| 0.30 Balanced + phrases + shifts | 2,558,894 | 11.25% | 321.32 | 402.08 | 67.50 |
| 0.31 Balanced + phrases + shifts | 2,558,894 | 11.25% | 320.16 | 406.15 | 67.75 |
| TAR + Zstd 6 | 5,600,004 | 24.62% | 363.90 | 596.83 | 59.60 |
| TAR + Zstd 22 | 4,504,876 | 19.81% | 318.20 | 503.38 | 68.16 |
| TAR + XZ 9e | 3,806,152 | 16.73% | 115.37 | 130.70 | 188.00 |
| Zstd 6 | 5,600,256 | 24.62% | 484.18 | 597.19 | 44.80 |
| Zstd 22 | 4,505,294 | 19.81% | 419.66 | 497.43 | 51.68 |
| XZ 9e | 3,805,524 | 16.73% | 123.30 | 130.74 | 175.91 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 2,310,707 | 228,613 | 228,613 | 380,276 | -39.88% | 140.50 | 118.64 | 176.44 | 129.50 |
| validation | 2,102,396 | 226,042 | 226,042 | 357,484 | -36.77% | 126.03 | 117.98 | 169.08 | 128.25 |
| train | 18,330,668 | 1,915,130 | 1,915,130 | 3,067,764 | -37.57% | 159.59 | 124.56 | 174.96 | 131.19 |

## Generated

Logical input 4,194,304 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 3,083,027 | 73.51% | 242.36 | 866.68 | 16.50 |
| 0.31 Balanced | 3,083,027 | 73.51% | 246.06 | 851.93 | 16.26 |
| 0.30 Fast | 3,523,289 | 84.00% | 257.12 | 1,097.85 | 15.56 |
| 0.31 Fast | 3,523,289 | 84.00% | 257.00 | 1,090.60 | 15.56 |
| 0.30 Deep | 2,460,408 | 58.66% | 181.25 | 382.84 | 22.07 |
| 0.31 Deep | 2,460,408 | 58.66% | 181.37 | 380.30 | 22.05 |
| 0.30 Balanced + phrases + shifts | 2,461,137 | 58.68% | 181.21 | 367.99 | 22.07 |
| 0.31 Balanced + phrases + shifts | 2,461,137 | 58.68% | 186.02 | 398.23 | 21.50 |
| TAR + Zstd 6 | 3,661,334 | 87.29% | 87.58 | 1,093.02 | 45.67 |
| TAR + Zstd 22 | 3,523,785 | 84.01% | 89.62 | 1,005.20 | 44.63 |
| TAR + XZ 9e | 3,536,240 | 84.31% | 29.97 | 39.82 | 133.45 |
| Zstd 6 | 3,665,102 | 87.38% | 429.57 | 1,110.28 | 9.31 |
| Zstd 22 | 3,522,759 | 83.99% | 441.42 | 991.82 | 9.06 |
| XZ 9e | 3,534,128 | 84.26% | 41.43 | 43.11 | 96.55 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed offsets | 1,048,576 | 69,776 | 69,776 | 790,348 | -91.17% | 241.98 | 33.63 | 730.03 | 35.13 |
| Perturbed offsets | 1,048,576 | 555,148 | 555,148 | 890,896 | -37.69% | 103.66 | 31.91 | 147.96 | 32.37 |
| 64 random symbols | 1,048,576 | 786,763 | 786,763 | 804,196 | -2.17% | 206.53 | 30.07 | 517.06 | 30.73 |
| 256 random symbols | 1,048,576 | 1,048,721 | 1,048,721 | 1,048,688 | +0.00% | 291.30 | 450.73 | 2,194.91 | 1,145.08 |

## Separate files

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 37,597,218 | 17.93% | 364.08 | 428.71 | 549.33 |
| 0.31 Balanced | 37,527,339 | 17.89% | 362.33 | 432.61 | 551.98 |
| 0.30 Fast | 38,710,301 | 18.46% | 357.55 | 427.53 | 559.37 |
| 0.31 Fast | 38,710,301 | 18.46% | 360.64 | 434.95 | 554.56 |
| 0.30 Deep | 34,705,838 | 16.55% | 201.08 | 213.84 | 994.65 |
| 0.31 Deep | 34,318,251 | 16.36% | 203.96 | 217.71 | 980.59 |
| 0.30 Balanced + phrases + shifts | 35,156,134 | 16.76% | 214.44 | 242.47 | 932.65 |
| 0.31 Balanced + phrases + shifts | 34,737,566 | 16.56% | 222.19 | 239.34 | 900.14 |
| TAR + Zstd 6 | 48,300,141 | 23.03% | 709.34 | 664.49 | 281.95 |
| TAR + Zstd 22 | 39,236,688 | 18.71% | 627.34 | 608.13 | 318.80 |
| TAR + XZ 9e | 37,726,896 | 17.99% | 156.42 | 147.51 | 1,278.61 |
| Zstd 6 | 48,297,708 | 23.03% | 495.40 | 666.17 | 403.72 |
| Zstd 22 | 39,234,414 | 18.71% | 470.23 | 619.07 | 425.32 |
| XZ 9e | 37,727,844 | 17.99% | 137.02 | 144.26 | 1,459.69 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 52,428,800 | 9,065,172 | 8,845,216 | 10,450,292 | -15.36% | 242.84 | 150.44 | 262.31 | 153.61 |
| Source code | 52,428,800 | 7,847,880 | 7,761,823 | 8,372,116 | -7.29% | 223.90 | 151.31 | 234.30 | 161.88 |
| DBLP XML | 52,428,800 | 5,017,947 | 4,936,373 | 5,610,332 | -12.01% | 268.63 | 215.13 | 307.74 | 239.55 |
| Pitch values | 52,428,800 | 12,774,839 | 12,774,839 | 13,295,104 | -3.91% | 136.89 | 88.58 | 141.98 | 92.03 |

## One bundle

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 38,464,067 | 18.34% | 662.03 | 478.55 | 302.10 |
| 0.31 Balanced | 37,433,622 | 17.85% | 997.00 | 452.67 | 200.60 |
| 0.30 Fast | 38,587,261 | 18.40% | 766.68 | 443.68 | 260.86 |
| 0.31 Fast | 38,709,985 | 18.46% | 845.05 | 448.66 | 236.67 |
| 0.30 Deep | 35,337,265 | 16.85% | 454.07 | 232.44 | 440.47 |
| 0.31 Deep | 34,317,935 | 16.36% | 477.76 | 232.61 | 418.62 |
| 0.30 Balanced + phrases + shifts | 35,785,488 | 17.06% | 468.90 | 250.03 | 426.53 |
| 0.31 Balanced + phrases + shifts | 34,737,250 | 16.56% | 491.56 | 255.53 | 406.87 |
| TAR + Zstd 6 | 48,296,108 | 23.03% | 808.47 | 700.01 | 247.38 |
| TAR + Zstd 22 | 39,205,740 | 18.69% | 701.01 | 637.58 | 285.30 |
| TAR + XZ 9e | 37,715,484 | 17.98% | 163.01 | 154.85 | 1,226.94 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Four-file bundle | 209,715,200 | 35,337,265 | 34,317,935 | 37,715,484 | -9.01% | 477.76 | 163.01 | 232.61 | 154.85 |

### Separate archives and a bundle of the same four files

Bundling changes both shared history and startup costs. The separate totals are the reference.

| Method | Separate B | Bundle B | Δ | Files each | Files bundle | Δ | Memory each | Memory bundle | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 37,597,218 | 38,464,067 | +2.31% | 364.08 | 662.03 | +81.84% | 428.71 | 478.55 | +11.63% |
| 0.31 Balanced | 37,527,339 | 37,433,622 | -0.25% | 362.33 | 997.00 | +175.16% | 432.61 | 452.67 | +4.64% |
| 0.30 Fast | 38,710,301 | 38,587,261 | -0.32% | 357.55 | 766.68 | +114.43% | 427.53 | 443.68 | +3.78% |
| 0.31 Fast | 38,710,301 | 38,709,985 | -0.00% | 360.64 | 845.05 | +134.32% | 434.95 | 448.66 | +3.15% |
| 0.30 Deep | 34,705,838 | 35,337,265 | +1.82% | 201.08 | 454.07 | +125.82% | 213.84 | 232.44 | +8.70% |
| 0.31 Deep | 34,318,251 | 34,317,935 | -0.00% | 203.96 | 477.76 | +134.24% | 217.71 | 232.61 | +6.84% |
| 0.30 Balanced + phrases + shifts | 35,156,134 | 35,785,488 | +1.79% | 214.44 | 468.90 | +118.66% | 242.47 | 250.03 | +3.12% |
| 0.31 Balanced + phrases + shifts | 34,737,566 | 34,737,250 | -0.00% | 222.19 | 491.56 | +121.24% | 239.34 | 255.53 | +6.76% |
| TAR + Zstd 6 | 48,300,141 | 48,296,108 | -0.01% | 709.34 | 808.47 | +13.97% | 664.49 | 700.01 | +5.35% |
| TAR + Zstd 22 | 39,236,688 | 39,205,740 | -0.08% | 627.34 | 701.01 | +11.74% | 608.13 | 637.58 | +4.84% |
| TAR + XZ 9e | 37,726,896 | 37,715,484 | -0.03% | 156.42 | 163.01 | +4.21% | 147.51 | 154.85 | +4.97% |

## Earlier texts

Logical input 14,541,373 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 3,584,520 | 24.65% | 240.38 | 468.27 | 57.69 |
| 0.31 Balanced | 3,570,977 | 24.56% | 241.93 | 449.71 | 57.32 |
| 0.30 Fast | 3,633,594 | 24.99% | 232.82 | 444.42 | 59.56 |
| 0.31 Fast | 3,728,977 | 25.64% | 239.79 | 475.53 | 57.83 |
| 0.30 Deep | 3,329,280 | 22.90% | 156.64 | 223.77 | 88.53 |
| 0.31 Deep | 3,304,936 | 22.73% | 156.38 | 224.84 | 88.68 |
| 0.30 Balanced + phrases + shifts | 3,462,632 | 23.81% | 203.75 | 347.77 | 68.06 |
| 0.31 Balanced + phrases + shifts | 3,442,144 | 23.67% | 207.75 | 348.65 | 66.75 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 111.11 | 659.81 | 124.81 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 117.26 | 676.38 | 118.26 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 68.17 | 118.46 | 203.42 |
| Zstd 6 | 4,487,753 | 30.86% | 419.43 | 661.68 | 33.06 |
| Zstd 22 | 3,893,571 | 26.78% | 430.82 | 653.90 | 32.19 |
| XZ 9e | 3,824,020 | 26.30% | 109.94 | 121.23 | 126.14 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean KAIST | 2,698,954 | 606,634 | 606,634 | 710,696 | -14.64% | 180.78 | 118.45 | 227.48 | 124.83 |
| Korean GSD | 496,817 | 151,206 | 151,206 | 174,704 | -13.45% | 105.72 | 79.74 | 246.23 | 94.49 |
| Japanese GSD | 809,626 | 233,408 | 233,408 | 271,444 | -14.01% | 141.61 | 82.60 | 269.05 | 98.43 |
| Chinese GSD | 446,122 | 167,859 | 167,859 | 190,324 | -11.80% | 99.28 | 63.72 | 241.26 | 74.69 |
| Russian GSD | 813,539 | 173,606 | 173,606 | 194,616 | -10.80% | 151.62 | 112.73 | 323.33 | 126.68 |
| English EWT | 1,008,492 | 291,095 | 291,095 | 326,360 | -10.81% | 116.18 | 89.47 | 178.72 | 96.03 |
| German GSD | 1,614,383 | 503,339 | 496,789 | 545,164 | -8.87% | 117.04 | 86.59 | 153.73 | 97.90 |
| Vietnamese VTB | 132,648 | 36,322 | 36,322 | 40,180 | -9.60% | 44.47 | 57.59 | 186.94 | 94.72 |
| bible.txt | 4,047,392 | 737,126 | 722,016 | 885,680 | -18.48% | 220.88 | 138.87 | 275.29 | 149.22 |
| world192.txt | 2,473,400 | 428,685 | 426,001 | 484,852 | -12.14% | 176.63 | 138.40 | 208.51 | 146.10 |

## Histories

Logical input 65,801,445 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 3,686,060 | 5.60% | 301.57 | 645.01 | 208.09 |
| 0.31 Balanced | 3,668,812 | 5.58% | 298.87 | 641.40 | 209.97 |
| 0.30 Fast | 4,753,305 | 7.22% | 273.52 | 542.47 | 229.43 |
| 0.31 Fast | 4,753,305 | 7.22% | 269.90 | 544.88 | 232.50 |
| 0.30 Deep | 3,481,816 | 5.29% | 234.48 | 408.93 | 267.63 |
| 0.31 Deep | 3,446,843 | 5.24% | 240.23 | 411.49 | 261.22 |
| 0.30 Balanced + phrases + shifts | 3,626,586 | 5.51% | 284.51 | 578.98 | 220.57 |
| 0.31 Balanced + phrases + shifts | 3,590,558 | 5.46% | 285.93 | 575.78 | 219.47 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 268.39 | 810.31 | 233.82 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 295.48 | 1,149.02 | 212.38 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 185.48 | 341.51 | 338.33 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C | 42,884,251 | 1,844,738 | 1,813,066 | 1,919,584 | -5.55% | 362.56 | 436.83 | 529.43 | 470.23 |
| CLDR JSON | 6,572,682 | 132,672 | 132,672 | 138,372 | -4.12% | 143.12 | 83.88 | 521.44 | 596.62 |
| ICU resources | 3,279,984 | 365,499 | 365,499 | 366,764 | -0.34% | 102.70 | 61.83 | 205.56 | 183.21 |
| UnicodeData | 7,901,059 | 179,174 | 179,174 | 185,092 | -3.20% | 409.50 | 307.59 | 658.49 | 559.00 |
| Time zone text | 3,360,164 | 229,214 | 225,913 | 237,752 | -4.98% | 151.27 | 88.67 | 444.27 | 321.37 |
| Time zone .tar.gz | 1,803,305 | 730,519 | 730,519 | 1,731,200 | -57.80% | 49.73 | 29.27 | 58.57 | 37.59 |

### Excluding the gzip distribution

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 2,906,185 | 4.54% | 311.33 | 675.91 | 196.04 |
| 0.31 Balanced | 2,888,937 | 4.51% | 308.57 | 673.68 | 197.79 |
| 0.30 Fast | 3,020,464 | 4.72% | 273.75 | 533.13 | 222.96 |
| 0.31 Fast | 3,020,464 | 4.72% | 270.50 | 535.40 | 225.63 |
| 0.30 Deep | 2,751,297 | 4.30% | 262.99 | 489.97 | 232.07 |
| 0.31 Deep | 2,716,324 | 4.24% | 269.29 | 495.64 | 226.64 |
| 0.30 Balanced + phrases + shifts | 2,846,711 | 4.45% | 292.94 | 602.48 | 208.35 |
| 0.31 Balanced + phrases + shifts | 2,810,683 | 4.39% | 294.53 | 599.50 | 207.23 |
| TAR + Zstd 6 | 10,963,352 | 17.13% | 278.35 | 799.12 | 219.27 |
| TAR + Zstd 22 | 3,029,080 | 4.73% | 307.62 | 1,144.50 | 198.41 |
| TAR + XZ 9e | 2,847,564 | 4.45% | 218.31 | 442.26 | 279.58 |

## General

Logical input 1,297,263,073 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 256,735,219 | 19.79% | 722.48 | 378.60 | 1,712.38 |
| 0.31 Balanced | 255,182,332 | 19.67% | 736.98 | 380.66 | 1,678.70 |
| 0.30 Fast | 259,877,723 | 20.03% | 808.16 | 434.72 | 1,530.84 |
| 0.31 Fast | 259,885,875 | 20.03% | 786.19 | 444.34 | 1,573.62 |
| 0.30 Deep | 241,221,178 | 18.59% | 471.79 | 206.95 | 2,622.29 |
| 0.31 Deep | 237,418,421 | 18.30% | 476.81 | 207.34 | 2,594.67 |
| 0.30 Balanced + phrases + shifts | 245,938,603 | 18.96% | 579.89 | 277.19 | 2,133.46 |
| 0.31 Balanced + phrases + shifts | 242,591,057 | 18.70% | 581.97 | 275.05 | 2,125.83 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 446.86 | 696.07 | 2,768.55 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 433.83 | 623.47 | 2,851.70 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 126.68 | 140.13 | 9,766.39 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.30 Deep B | 0.31 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 189,638,859 | 186,080,216 | 211,773,576 | -12.13% | 613.24 | 144.29 | 229.18 | 141.98 |
| Silesia | 211,938,580 | 46,157,324 | 45,941,105 | 48,408,536 | -5.10% | 400.52 | 124.95 | 132.90 | 119.00 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 513.52 | 102.08 | 213.51 | 101.55 |
| CPython | 26,921,242 | 3,069,973 | 3,042,078 | 3,429,892 | -11.31% | 160.12 | 55.46 | 218.92 | 202.88 |
| CLDR | 32,692,659 | 394,145 | 394,145 | 539,856 | -26.99% | 95.41 | 37.28 | 590.69 | 682.14 |

### Excluding enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 53,564,402 | 18.02% | 392.97 | 301.18 | 721.40 |
| 0.31 Balanced | 53,479,037 | 17.99% | 398.50 | 306.21 | 711.40 |
| 0.30 Fast | 55,467,686 | 18.66% | 464.74 | 592.72 | 610.00 |
| 0.31 Fast | 55,475,838 | 18.66% | 461.60 | 592.41 | 614.15 |
| 0.30 Deep | 51,582,319 | 17.35% | 275.63 | 159.54 | 1,028.54 |
| 0.31 Deep | 51,338,205 | 17.27% | 272.71 | 157.00 | 1,039.53 |
| 0.30 Balanced + phrases + shifts | 52,746,013 | 17.74% | 385.83 | 280.90 | 734.76 |
| 0.31 Balanced + phrases + shifts | 52,492,743 | 17.66% | 383.05 | 277.24 | 740.09 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 194.04 | 745.70 | 1,461.00 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 192.14 | 699.52 | 1,475.48 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 89.80 | 134.22 | 3,157.05 |

## Measurement and verification

A **benchmark correction** affects only the Zstd 6 and 22 memory controls on the new folder. Its 150 MiB TAR exceeds the 128 MiB group limit. We routed it to the existing standalone Zstd 1.5.7 control after registration and before packing the new ACA archives or starting timed restore trials. See `frozen.control_correction` for both source hashes.

**File restoration** covers reading, decoding, checking and writing. ACA uses up to four group workers with a 512 MiB scheduling target. Direct XZ and Zstd baselines read the stream, check SHA-256 and write the file in process. TAR timings include bsdtar startup. Directory creation and startup can dominate small cases.

**Memory restoration** decodes preloaded data with one worker and SHA-256, with no writes. ACA expands unique groups and external references. TAR includes headers and padding. Direct streams yield just the input bytes. See `decoded_bytes` in the JSON for expanded amounts. Rates use the logical size of the inputs, including duplicated bytes.

**Aggregation** divides input MiB by the sum of per-case median restore times. Order rotates across nine rounds on each suite except the general corpora, which use five. Size and speed come from the same archive. Relative changes use the reference value as denominator. Small timing differences are sensitive to load and cache state.

**Verification** covers 6,305 trials per mode and 900 additional trials per mode on identical archives. Each run checks file sizes and SHA-256 outside the timer. We opened 220 archives from 0.30 with 0.31. We also opened all 220 new ACA archives with both 0.30 and portable 0.31. These 660 compatibility controls are excluded from throughput.

**Environment** was Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. Each ACA release used its matching extended build. The run used no external AI or trained model.

SHA-256 of the pre-download protocol including 136 component hashes `7035309c6d5e50fff99d36a97f1385c59d9d0437a1cae21608a7ebaaeaf63f9e`

SHA-256 including build identities, the input hash module and measurement settings `2eee7958848c6447fc1366213f88c7bda6eb09b11395f4b199929e918d0956f2`

## Comparing readers on the same bytes

Both readers restore the very same 0.30 Balanced archive. This isolates the cost of reading existing data. Rates are in MiB/s, with changes relative to 0.30.

| Suite | Stored B | 0.30 files | 0.31 files | Δ | 0.30 memory | 0.31 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Second slices | 25,326,891 | 431.77 | 432.89 | +0.26% | 543.75 | 543.38 | -0.07% |
| Second slices together | 25,382,262 | 558.06 | 563.01 | +0.89% | 429.52 | 429.94 | +0.10% |
| Groove splits | 2,006,569 | 207.92 | 207.28 | -0.31% | 330.34 | 334.59 | +1.29% |
| Groove folder | 2,002,587 | 17.65 | 17.75 | +0.60% | 317.67 | 318.88 | +0.38% |
| Geometry | 9,424,239 | 289.96 | 293.95 | +1.38% | 393.25 | 392.67 | -0.15% |
| Textures | 24,697,630 | 618.97 | 618.06 | -0.15% | 1,152.19 | 1,144.08 | -0.70% |
| GLB folder | 33,896,305 | 402.37 | 400.20 | -0.54% | 519.40 | 519.21 | -0.04% |
| Pitch | 772,215 | 204.36 | 201.72 | -1.29% | 536.67 | 529.08 | -1.41% |
| Velocity | 394,738 | 209.78 | 212.82 | +1.45% | 542.02 | 530.32 | -2.16% |
| MIDI | 2,558,894 | 327.93 | 330.37 | +0.74% | 408.82 | 408.21 | -0.15% |
| Generated | 3,083,027 | 258.96 | 255.61 | -1.29% | 878.72 | 825.64 | -6.04% |
| Separate files | 37,597,218 | 369.19 | 369.68 | +0.13% | 442.80 | 443.42 | +0.14% |
| One bundle | 38,464,067 | 723.58 | 725.58 | +0.28% | 477.41 | 481.05 | +0.76% |
| Earlier texts | 3,584,520 | 236.42 | 235.00 | -0.60% | 463.51 | 459.77 | -0.81% |
| Histories | 3,686,060 | 290.94 | 284.97 | -2.05% | 624.70 | 623.22 | -0.24% |

## Compression time in seconds

Compression totals use one wall time per archive under concurrent load. ACA used up to four workers. Times exclude planning, canonical TAR creation and separate final checks. We created 257 of the 725 archives in this study. We checked input and archive hashes for the remaining 468 against the previous report and retained their historical pack times. All restore times were measured again.

| Method | Second slices | Second slices together | Groove splits | Groove folder | Geometry | Textures | GLB folder | Pitch | Velocity | MIDI | Generated | Separate files | One bundle | Earlier texts | Histories | General |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.30 Balanced | 236.58 | 183.14 | 14.66 | 19.20 | 35.20 | 50.27 | 144.71 | 2.94 | 3.24 | 110.13 | 1.67 | 264.97 | 221.68 | 11.66 | 76.10 | 550.05 |
| 0.31 Balanced | 252.25 | 233.70 | 15.84 | 16.46 | 38.02 | 59.54 | 122.33 | 2.55 | 3.07 | 111.56 | 1.13 | 300.18 | 251.25 | 9.24 | 64.80 | 1,195.67 |
| 0.30 Fast | 237.10 | 152.38 | 9.10 | 12.41 | 33.83 | 59.93 | 163.98 | 2.95 | 3.02 | 75.41 | 1.45 | 275.78 | 242.82 | 12.19 | 65.85 | 518.95 |
| 0.31 Fast | 220.65 | 138.30 | 9.78 | 11.08 | 38.29 | 70.15 | 125.16 | 2.64 | 3.09 | 74.71 | 1.02 | 255.34 | 204.11 | 8.78 | 53.12 | 537.65 |
| 0.30 Deep | 440.13 | 554.25 | 24.59 | 26.78 | 103.95 | 281.88 | 636.26 | 11.81 | 11.65 | 159.36 | 9.77 | 708.38 | 812.04 | 27.55 | 178.53 | 1,300.96 |
| 0.31 Deep | 503.65 | 552.55 | 27.03 | 30.68 | 110.39 | 309.93 | 535.57 | 11.22 | 14.44 | 174.56 | 7.02 | 715.53 | 909.59 | 24.31 | 145.57 | 1,886.28 |
| 0.30 Balanced + phrases + shifts | 305.58 | 375.83 | 13.97 | 18.82 | 36.69 | 53.56 | 142.08 | 10.56 | 9.77 | 110.54 | 8.88 | 537.72 | 624.45 | 13.88 | 124.92 | 1,217.34 |
| 0.31 Balanced + phrases + shifts | 362.11 | 409.74 | 15.76 | 16.41 | 38.90 | 55.59 | 115.48 | 10.21 | 10.84 | 94.35 | 6.53 | 503.86 | 493.98 | 11.33 | 109.59 | 1,787.94 |
| TAR + Zstd 6 | 2.01 | 1.84 | 0.08 | 0.11 | 0.16 | 0.11 | 0.26 | 0.04 | 0.03 | 0.20 | 0.04 | 2.24 | 2.23 | 0.27 | 0.49 | 16.02 |
| TAR + Zstd 22 | 101.52 | 112.96 | 1.31 | 2.75 | 2.65 | 4.07 | 9.55 | 0.69 | 0.97 | 6.39 | 0.44 | 110.92 | 129.34 | 4.55 | 7.92 | 894.77 |
| TAR + XZ 9e | 90.51 | 92.66 | 1.50 | 2.50 | 3.07 | 5.56 | 13.18 | 0.43 | 0.60 | 4.41 | 0.73 | 94.30 | 101.62 | 4.67 | 18.35 | 661.54 |
| Zstd 6 | 1.84 | — | 0.09 | — | 0.12 | 0.08 | — | 0.03 | 0.02 | 0.20 | 0.02 | 2.22 | — | 0.21 | — | — |
| Zstd 22 | 101.06 | — | 1.55 | — | 2.54 | 3.94 | — | 0.69 | 0.97 | 6.42 | 0.36 | 112.05 | — | 4.46 | — | — |
| XZ 9e | 90.51 | — | 1.77 | — | 3.24 | 5.33 | — | 0.42 | 0.58 | 4.41 | 0.71 | 99.79 | — | 4.45 | — | — |

## Source credits and input preparation

Use the three 100 MiB prefixes at the University of Chile [Pizza & Chili corpus](https://pizzachili.dcc.uchile.cl/texts.html). The [preparation script](../examples/slice_inputs.py) verifies the first half against the earlier digest after gzip expansion and keeps the second 50 MiB. Both digests for each download and retained slice are in the [catalog](../examples/slice_digests.json).

[English](https://pizzachili.dcc.uchile.cl/texts/nlang/english.100MB.gz) · [Source code](https://pizzachili.dcc.uchile.cl/texts/code/sources.100MB.gz) · [DBLP XML](https://pizzachili.dcc.uchile.cl/texts/xml/dblp.xml.100MB.gz)

Google LLC · [Groove MIDI Dataset v1.0.0](https://magenta.tensorflow.org/datasets/groove) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · Jon Gillick, Adam Roberts, Jesse Engel, Douglas Eck, David Bamman. *Learning to Groove with Inverse Sequence Transformations*. ICML 2019.

The official [MIDI ZIP](https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip) has SHA-256 `651cbc524ffb891be1a3e46d89dc82a1cecb09a57c748c7b45b844c4841dcc1e`. The [preparation code](../examples/groove_inputs.py) reads the original MIDI files in CSV order and assigns numeric file names. Each single stream prefixes every original file with a four-byte little-endian length. The source distribution contains no audio or MIDI files.

The 51 earlier comparisons use inputs from the [0.30 study](PUBLIC-0.30.md). The first 50 MiB and some large datasets were visible during development. The new slices are adjacent to those earlier prefixes. Generalization to unrelated sources remains untested.

General workload downloads

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.31.0 source root. Set `--reference` to a trusted separate installation of 0.30.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

Prepare the slices and regression inputs separately. For local gzip files or a local Groove ZIP use `--downloads` and the folder in place of `--fetch`. Here `--portable` adds both portable and previous-version controls. The logs use JSON Lines.

```sh
python -m examples.slice_inputs slices --fetch
python -m examples.compare_slices slices --inputs slices --reference ../ACA-0.30-install --portable --memory-test --same-archive > slices.jsonl
python -m examples.groove_inputs groove --fetch
python -m examples.compare_slices drums --inputs groove --reference ../ACA-0.30-install --portable --memory-test --same-archive > drums.jsonl
python -m examples.compare_slices takes --inputs groove --reference ../ACA-0.30-install --portable --memory-test --same-archive > takes.jsonl
python -m examples.geometry_inputs glbs --fetch
python -m examples.compare_slices models --inputs glbs --reference ../ACA-0.30-install --portable --memory-test --same-archive > models.jsonl
python -m examples.compare_slices textures --inputs glbs --reference ../ACA-0.30-install --portable --memory-test --same-archive > textures.jsonl
python -m examples.compare_slices gallery --inputs glbs --reference ../ACA-0.30-install --portable --memory-test --same-archive > gallery.jsonl
```

Use Python 3.14 and the following additional packages to prepare the earlier MIDI cases. The decoder works without those packages.

```sh
python -m pip install pyarrow==27.0.0 mido==1.3.3
python -m examples.sequence_inputs sequences --fetch
python -m examples.prefix_inputs prefixes --fetch
python -m examples.fetch_texts texts
python -m examples.history_inputs versions --fetch
python -m examples.compare_slices pitch --inputs sequences --reference ../ACA-0.30-install --portable --memory-test --same-archive > pitch.jsonl
python -m examples.compare_slices velocity --inputs sequences --reference ../ACA-0.30-install --portable --memory-test --same-archive > velocity.jsonl
python -m examples.compare_slices midi --inputs sequences --reference ../ACA-0.30-install --portable --memory-test --same-archive > midi.jsonl
python -m examples.compare_slices generated --inputs sequences --reference ../ACA-0.30-install --portable --memory-test --same-archive > generated.jsonl
python -m examples.compare_slices prefixes --inputs prefixes --reference ../ACA-0.30-install --portable --memory-test --same-archive > prefixes.jsonl
python -m examples.compare_slices texts --inputs texts --reference ../ACA-0.30-install --portable --memory-test --same-archive > texts.jsonl
python -m examples.compare_slices history --inputs versions --reference ../ACA-0.30-install --portable --memory-test --same-archive > history.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca31-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_slices volume --inputs slices --reference ../ACA-0.30-install --portable --memory-test --same-archive > volume.jsonl
    python -m examples.compare_slices bundle --inputs prefixes --reference ../ACA-0.30-install --portable --memory-test --same-archive > bundle.jsonl
    python -m examples.compare_slices macro --inputs downloads --reference ../ACA-0.30-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `slices`, `groove`, `glbs`, `downloads`, `sequences`, `prefixes`, `texts`, `versions` and output logs stay in place.

Run `python -m unittest tests.test_results31` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
