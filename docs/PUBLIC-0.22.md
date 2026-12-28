# ACA 0.22 · Measuring the 16-bit dictionary

[한국어](PUBLIC-0.22.ko.md) · [HTML](PUBLIC-0.22.html) · [CSV](results/public-0.22.csv) · [JSON](results/public-0.22.json) · [AC19](UNITS.md)

**On ten UTF-16 texts, 0.22 Deep was 2.52% smaller than 0.21 Deep and 2.75% smaller than XZ 9e.** With the same sentences in UTF-8, the gain over the previous Deep setting fell to 283 bytes. A single ID array accounted for 222,164 of the 222,487 bytes saved on synthetic arrays.

Deep in this table is 0.22. XZ 9e compresses each file directly in the four single-file suites. The larger corpora use TAR + XZ 9e. Negative size changes favor ACA. Restore rates are in MiB/s.

| Suite | Raw B | Deep B | Size vs 0.21 | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ten UTF-16 texts | 14,569,956 | 2,363,080 | -2.52% | -2.75% | 211.56 | 161.45 | 383.47 | 188.65 |
| Ten UTF-8 texts | 8,275,523 | 2,307,694 | -0.01% | -5.35% | 112.13 | 98.36 | 189.87 | 114.38 |
| Five synthetic arrays | 10,485,761 | 5,670,163 | -3.78% | -7.56% | 167.75 | 66.61 | 231.54 | 71.08 |
| Ten earlier texts | 14,541,373 | 3,388,457 | -0.07% | -11.39% | 158.58 | 113.39 | 246.57 | 127.49 |
| Five larger corpora | 1,297,263,073 | 241,762,094 | -0.10% | -10.43% | 485.75 | 130.61 | 200.00 | 142.68 |

**Scope** covers ten public sources obtained after implementation freeze, generated arrays and previously used text and larger corpora. UTF-16 and UTF-8 are paired views of the same sentences. The five suites stay separate. These results cannot estimate the footprint of a particular project.

**Profiles** use extended builds and automatic structure selection. Balanced weighs size and restore speed. Fast prioritizes restoration. Deep uses `--goal smallest --deep`. Balanced + phrases also enables phrase modeling. Timing-dependent choices can vary between runs. No external AI was used.

## Two readers on the same bytes

Both extended readers unpacked the same 0.21 Balanced archive nine times per case. Deltas measure the relative speed of the 0.22 reader. These files contain no new AC19 groups.

| Suite | Stored B | 0.21 files | 0.22 files | Δ | 0.21 memory | 0.22 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ten UTF-16 texts | 2,495,955 | 223.94 | 224.47 | +0.24% | 418.86 | 421.05 | +0.52% |
| Ten UTF-8 texts | 2,440,100 | 192.92 | 197.19 | +2.21% | 579.82 | 601.71 | +3.78% |
| Five synthetic arrays | 5,975,632 | 181.64 | 181.49 | -0.08% | 249.48 | 248.76 | -0.29% |
| Ten earlier texts | 3,599,575 | 232.08 | 239.21 | +3.07% | 463.58 | 494.74 | +6.72% |

## Ten UTF-16 texts

**0.22 Deep** used 2,363,080 bytes, -2.52% relative to 0.21 Deep and -2.75% relative to XZ 9e. It was smaller than XZ 9e on 8 of 10 inputs. File extraction measured 211.56 MiB/s for Deep and 161.45 MiB/s for XZ 9e.

Deep used a 16-bit dictionary for eight texts. The Japanese and Chinese files fell below the 64 KiB trial threshold and matched 0.21 in size. XZ 9e was smaller by 89 and 87 bytes, respectively. Five texts use LE and five use BE, with different languages in each group.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 2,495,955 | 17.13% | 221.23 | 411.70 | 62.81 |
| 0.22 Balanced | 2,422,744 | 16.63% | 291.99 | 765.00 | 47.59 |
| 0.21 Fast | 2,575,770 | 17.68% | 301.27 | 815.39 | 46.12 |
| 0.22 Fast | 2,437,124 | 16.73% | 302.33 | 809.71 | 45.96 |
| 0.21 Deep | 2,424,123 | 16.64% | 121.15 | 165.38 | 114.69 |
| 0.22 Deep | 2,363,080 | 16.22% | 211.56 | 383.47 | 65.68 |
| 0.21 Balanced + phrases | 2,495,955 | 17.13% | 219.79 | 415.85 | 63.22 |
| 0.22 Balanced + phrases | 2,422,744 | 16.63% | 294.89 | 770.11 | 47.12 |
| TAR + Zstd 6 | 3,402,750 | 23.35% | 119.44 | 723.28 | 116.33 |
| TAR + Zstd 22 | 2,576,036 | 17.68% | 127.65 | 786.49 | 108.85 |
| TAR + XZ 9e | 2,430,636 | 16.68% | 85.65 | 189.42 | 162.23 |
| Zstd 6 | 3,401,856 | 23.35% | 461.96 | 721.12 | 30.08 |
| Zstd 22 | 2,574,255 | 17.67% | 500.75 | 788.05 | 27.75 |
| XZ 9e | 2,429,980 | 16.68% | 161.45 | 188.65 | 86.06 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist LE | 216,200 | 70,830 | 69,403 | 70,740 | -1.89% | 69.78 | 67.86 | 550.56 | 96.19 |
| Korean GSD BE | 85,302 | 36,643 | 35,632 | 36,552 | -2.52% | 30.53 | 40.37 | 485.96 | 69.69 |
| Japanese GSD LE | 43,744 | 23,561 | 23,561 | 23,472 | +0.38% | 12.34 | 26.11 | 55.43 | 52.51 |
| Chinese GSD BE | 39,472 | 24,999 | 24,999 | 24,912 | +0.35% | 11.20 | 22.76 | 47.05 | 43.80 |
| Korean PUD LE | 110,220 | 44,051 | 42,746 | 43,960 | -2.76% | 38.15 | 46.77 | 518.83 | 77.49 |
| Thai PUD BE | 198,636 | 45,442 | 45,108 | 45,352 | -0.54% | 67.73 | 81.11 | 723.31 | 130.96 |
| Finnish LE | 2,390,624 | 391,678 | 386,384 | 393,020 | -1.69% | 249.81 | 164.71 | 385.31 | 187.95 |
| Spanish BE | 4,706,112 | 692,346 | 674,895 | 694,868 | -2.87% | 298.51 | 195.40 | 396.61 | 213.38 |
| Czech LE | 5,607,320 | 894,916 | 862,763 | 894,812 | -3.58% | 301.22 | 185.51 | 387.91 | 202.26 |
| Indonesian BE | 1,172,326 | 199,657 | 197,589 | 202,292 | -2.32% | 191.03 | 148.33 | 420.73 | 177.91 |

## Ten UTF-8 texts

**0.22 Deep** used 2,307,694 bytes, -0.01% relative to 0.21 Deep and -5.35% relative to XZ 9e. It was smaller than XZ 9e on 8 of 10 inputs. File extraction measured 112.13 MiB/s for Deep and 98.36 MiB/s for XZ 9e.

Balanced used the same total bytes as 0.21. No 16-bit dictionary was selected. Sentence counts, order and punctuation match the UTF-16 suite. Only the encoding differs.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 2,440,100 | 29.49% | 187.71 | 572.30 | 42.04 |
| 0.22 Balanced | 2,440,100 | 29.49% | 191.67 | 615.32 | 41.17 |
| 0.21 Fast | 2,463,828 | 29.77% | 193.03 | 621.65 | 40.89 |
| 0.22 Fast | 2,459,217 | 29.72% | 193.32 | 631.49 | 40.82 |
| 0.21 Deep | 2,307,977 | 27.89% | 107.14 | 177.45 | 73.66 |
| 0.22 Deep | 2,307,694 | 27.89% | 112.13 | 189.87 | 70.39 |
| 0.21 Balanced + phrases | 2,424,123 | 29.29% | 184.00 | 532.93 | 42.89 |
| 0.22 Balanced + phrases | 2,424,317 | 29.30% | 187.90 | 562.86 | 42.00 |
| TAR + Zstd 6 | 2,789,922 | 33.71% | 72.06 | 644.26 | 109.53 |
| TAR + Zstd 22 | 2,472,617 | 29.88% | 77.64 | 656.06 | 101.65 |
| TAR + XZ 9e | 2,438,952 | 29.47% | 49.61 | 112.23 | 159.09 |
| Zstd 6 | 2,788,855 | 33.70% | 356.93 | 639.98 | 22.11 |
| Zstd 22 | 2,471,989 | 29.87% | 369.40 | 652.36 | 21.36 |
| XZ 9e | 2,438,116 | 29.46% | 98.36 | 114.38 | 80.24 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist | 261,271 | 70,303 | 70,303 | 77,328 | -9.08% | 76.35 | 77.20 | 468.01 | 107.97 |
| Korean GSD | 102,429 | 36,923 | 36,923 | 39,652 | -6.88% | 35.80 | 47.41 | 428.63 | 79.66 |
| Japanese GSD | 62,803 | 25,882 | 25,882 | 25,796 | +0.33% | 17.75 | 35.92 | 72.82 | 70.05 |
| Chinese GSD | 54,783 | 27,211 | 27,211 | 27,124 | +0.32% | 15.59 | 30.05 | 59.07 | 56.63 |
| Korean PUD | 132,619 | 43,384 | 43,384 | 47,460 | -8.59% | 42.52 | 55.08 | 424.13 | 88.43 |
| Thai PUD | 288,628 | 45,225 | 45,225 | 50,744 | -10.88% | 92.53 | 112.54 | 805.79 | 179.33 |
| Finnish | 1,247,692 | 389,623 | 389,623 | 390,144 | -0.13% | 82.04 | 97.22 | 107.89 | 107.43 |
| Spanish | 2,399,644 | 630,752 | 628,932 | 687,988 | -8.58% | 157.75 | 109.35 | 200.51 | 122.41 |
| Czech | 3,138,759 | 860,848 | 862,191 | 893,292 | -3.48% | 180.18 | 112.69 | 228.38 | 119.02 |
| Indonesian | 586,895 | 177,826 | 178,020 | 198,588 | -10.36% | 91.81 | 79.14 | 192.35 | 96.45 |

## Five synthetic arrays

**0.22 Deep** used 5,670,163 bytes, -3.78% relative to 0.21 Deep and -7.56% relative to XZ 9e. It was smaller than XZ 9e on 4 of 5 inputs. File extraction measured 167.75 MiB/s for Deep and 66.61 MiB/s for XZ 9e.

The ID palette repeats 2,048 nonconsecutive IDs at different frequencies. The other cases use 117 small IDs, a random walk, uniform noise and an odd-length mixture with one trailing byte. Only the palette and small alphabet improved in Deep. Every ACA profile added 154 bytes to the uniform input.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 5,975,632 | 56.99% | 178.36 | 253.56 | 56.07 |
| 0.22 Balanced | 5,684,862 | 54.22% | 187.69 | 276.31 | 53.28 |
| 0.21 Fast | 6,067,828 | 57.87% | 301.71 | 602.21 | 33.14 |
| 0.22 Fast | 5,690,365 | 54.27% | 355.17 | 874.84 | 28.16 |
| 0.21 Deep | 5,892,650 | 56.20% | 111.34 | 138.70 | 89.82 |
| 0.22 Deep | 5,670,163 | 54.07% | 167.75 | 231.54 | 59.61 |
| 0.21 Balanced + phrases | 5,975,632 | 56.99% | 177.95 | 251.67 | 56.19 |
| 0.22 Balanced + phrases | 5,684,862 | 54.22% | 189.19 | 278.23 | 52.86 |
| TAR + Zstd 6 | 7,508,020 | 71.60% | 154.24 | 645.74 | 64.83 |
| TAR + Zstd 22 | 6,685,552 | 63.76% | 152.96 | 574.35 | 65.38 |
| TAR + XZ 9e | 6,135,848 | 58.52% | 52.39 | 70.71 | 190.89 |
| Zstd 6 | 7,507,191 | 71.59% | 447.05 | 649.92 | 22.37 |
| Zstd 22 | 6,684,462 | 63.75% | 421.41 | 575.28 | 23.73 |
| XZ 9e | 6,133,844 | 58.50% | 66.61 | 71.08 | 150.13 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ID palette | 2,097,152 | 1,348,617 | 1,126,453 | 1,348,524 | -16.47% | 155.45 | 52.70 | 205.48 | 55.48 |
| Small alphabet | 2,097,152 | 905,594 | 905,271 | 936,248 | -3.31% | 350.99 | 43.86 | 845.56 | 45.49 |
| Random walk | 2,097,152 | 470,236 | 470,236 | 680,948 | -30.94% | 337.33 | 60.32 | 729.13 | 63.92 |
| Uniform random | 2,097,152 | 2,097,306 | 2,097,306 | 2,097,320 | -0.00% | 463.67 | 648.09 | 2,299.91 | 1,320.48 |
| Odd byte count | 2,097,153 | 1,070,897 | 1,070,897 | 1,070,804 | +0.01% | 64.92 | 65.94 | 72.78 | 71.77 |

## Ten earlier texts

**0.22 Deep** used 3,388,457 bytes, -0.07% relative to 0.21 Deep and -11.39% relative to XZ 9e. It was smaller than XZ 9e on 10 of 10 inputs. File extraction measured 158.58 MiB/s for Deep and 113.39 MiB/s for XZ 9e.

These are the 0.21 input files. Deep improved on five, tied on two and grew by 426, 1,620 and 813 bytes on Korean GSD, Japanese GSD and Russian GSD. Both versions used the UTF-8 phrase model with 64 contexts in these three cases.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 3,599,575 | 24.75% | 232.39 | 470.10 | 59.67 |
| 0.22 Balanced | 3,599,575 | 24.75% | 238.52 | 498.66 | 58.14 |
| 0.21 Fast | 3,835,305 | 26.38% | 243.39 | 507.78 | 56.98 |
| 0.22 Fast | 3,792,865 | 26.08% | 243.70 | 509.46 | 56.91 |
| 0.21 Deep | 3,390,807 | 23.32% | 155.94 | 234.41 | 88.93 |
| 0.22 Deep | 3,388,457 | 23.30% | 158.58 | 246.57 | 87.45 |
| 0.21 Balanced + phrases | 3,487,405 | 23.98% | 197.49 | 346.92 | 70.22 |
| 0.22 Balanced + phrases | 3,486,210 | 23.97% | 203.22 | 373.83 | 68.24 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 117.34 | 685.04 | 118.19 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 124.79 | 692.44 | 111.13 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 69.55 | 126.24 | 199.40 |
| Zstd 6 | 4,487,753 | 30.86% | 443.78 | 692.45 | 31.25 |
| Zstd 22 | 3,893,571 | 26.78% | 454.53 | 690.06 | 30.51 |
| XZ 9e | 3,824,020 | 26.30% | 113.39 | 127.49 | 122.30 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.21 Deep B | 0.22 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist | 2,698,954 | 617,161 | 616,168 | 710,696 | -13.30% | 187.48 | 119.03 | 246.76 | 132.62 |
| Korean GSD | 496,817 | 159,221 | 159,647 | 174,704 | -8.62% | 99.61 | 80.49 | 272.90 | 99.09 |
| Japanese GSD | 809,626 | 245,068 | 246,688 | 271,444 | -9.12% | 133.22 | 88.06 | 294.88 | 104.48 |
| Chinese GSD | 446,122 | 176,159 | 176,159 | 190,324 | -7.44% | 120.91 | 65.05 | 525.12 | 76.88 |
| Russian GSD | 813,539 | 180,292 | 181,105 | 194,616 | -6.94% | 157.20 | 117.55 | 367.95 | 140.70 |
| English EWT | 1,008,492 | 293,030 | 292,693 | 326,360 | -10.32% | 115.62 | 92.42 | 186.74 | 103.97 |
| German GSD | 1,614,383 | 507,038 | 505,802 | 545,164 | -7.22% | 118.87 | 94.72 | 159.73 | 104.31 |
| Vietnamese VTB | 132,648 | 38,989 | 38,989 | 40,180 | -2.96% | 42.55 | 61.52 | 400.33 | 105.09 |
| bible.txt | 4,047,392 | 741,579 | 739,578 | 885,680 | -16.50% | 219.74 | 143.52 | 277.75 | 152.72 |
| world192.txt | 2,473,400 | 432,270 | 431,628 | 484,852 | -10.98% | 182.78 | 136.57 | 247.39 | 150.68 |

## Five larger corpora

**0.22 Deep** used 241,762,094 bytes, -0.10% relative to 0.21 Deep and -10.43% relative to TAR + XZ 9e. It was smaller than TAR + XZ 9e on 5 of 5 inputs. File extraction measured 485.75 MiB/s for Deep and 130.61 MiB/s for TAR + XZ 9e.

enwik9 accounts for about 77% of the input. Across the other four cases, Deep saved 20,917 bytes over 0.21. Silesia and CPython saved 16,691 and 4,226 bytes. SQLite and CLDR sizes were unchanged.

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 256,733,658 | 19.79% | 737.39 | 381.60 | 1,677.76 |
| 0.22 Balanced | 256,733,658 | 19.79% | 721.52 | 387.83 | 1,714.66 |
| 0.21 Fast | 259,496,514 | 20.00% | 785.01 | 439.34 | 1,575.99 |
| 0.22 Fast | 259,496,514 | 20.00% | 778.23 | 438.83 | 1,589.73 |
| 0.21 Deep | 241,998,207 | 18.65% | 480.79 | 198.74 | 2,573.20 |
| 0.22 Deep | 241,762,094 | 18.64% | 485.75 | 200.00 | 2,546.92 |
| 0.21 Balanced + phrases | 246,631,371 | 19.01% | 580.87 | 257.41 | 2,129.85 |
| 0.22 Balanced + phrases | 246,725,457 | 19.02% | 590.35 | 275.02 | 2,095.66 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 454.31 | 695.59 | 2,723.15 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 437.99 | 633.00 | 2,824.65 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 130.61 | 142.68 | 9,471.88 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.21 Deep B | 0.22 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 190,350,590 | 190,135,394 | 211,773,576 | -10.22% | 623.01 | 150.05 | 216.26 | 144.42 |
| Silesia | 211,938,580 | 46,206,487 | 46,189,796 | 48,408,536 | -4.58% | 404.83 | 125.33 | 134.64 | 121.85 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 532.80 | 101.08 | 214.52 | 101.23 |
| CPython | 26,921,242 | 3,087,784 | 3,083,558 | 3,429,892 | -10.10% | 162.43 | 56.58 | 238.65 | 210.10 |
| CLDR | 32,692,659 | 392,469 | 392,469 | 539,856 | -27.30% | 99.67 | 38.63 | 588.82 | 702.14 |

### Four corpora excluding enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 53,562,841 | 18.02% | 402.24 | 311.90 | 704.79 |
| 0.22 Balanced | 53,562,841 | 18.02% | 409.46 | 312.44 | 692.36 |
| 0.21 Fast | 55,086,477 | 18.53% | 436.11 | 579.53 | 650.04 |
| 0.22 Fast | 55,086,477 | 18.53% | 444.52 | 580.72 | 637.75 |
| 0.21 Deep | 51,647,617 | 17.37% | 280.17 | 156.46 | 1,011.86 |
| 0.22 Deep | 51,626,700 | 17.37% | 278.98 | 159.62 | 1,016.17 |
| 0.21 Balanced + phrases | 52,805,634 | 17.76% | 391.34 | 278.53 | 724.41 |
| 0.22 Balanced + phrases | 52,800,742 | 17.76% | 392.90 | 285.83 | 721.55 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 195.95 | 744.01 | 1,446.77 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 194.05 | 699.12 | 1,460.92 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 90.98 | 137.11 | 3,116.15 |

## Interpreting the restore rates

**Files** includes reading, restoring, publishing output and built-in checks. ACA uses up to four group workers and a 512 MiB scheduling target. The TAR comparison includes bsdtar startup. Direct streams run in process, including read, decode, SHA-256, directory creation and write. They receive the output name and expected digest for free.

**Memory** uses one worker on preloaded groups or streams with SHA-256 and no file writes. A TAR stream includes headers and padding. ACA expands unique group bytes for deduplicated inputs. All rates use original file bytes. Actual expansion is in the JSON. Zstd decodes one contiguous stream in native code. The separate large TAR reader has a 1,000,007,680-byte cap. XZ uses Python LZMADecompressor with a 256 MiB memory limit.

**Aggregation** divides logical input MiB by the sum of per-case median seconds. Method order rotates across nine rounds for single files and five rounds for larger corpora. Each row uses the same archives for size and speed. Size differences use the reference compressed size as denominator. Small timing differences are sensitive to system load and cache state.

**Validation** covers 4,685 file runs, 4,685 memory runs and 630 additional same-archive trials in each mode. Each includes independent per-file size and SHA-256 checks outside timing. Of 320 compatibility controls, 160 read 0.21 output with the 0.22 extension and 160 read 0.22 output without ACA kernels.

**System** used Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. An application estimate would need the target data mix, storage and workload.

SHA-256 of the frozen implementation, comparison code, planned sources and measurement design `3b76ef77380e7fc9fd47ea6ab02329fc4b5cfcc47ccfdbcde1c53df3890c480d`

## Compression time in seconds

The table sums single elapsed runs. ACA used four workers. Planning, canonical TAR creation and final verification are excluded. Of 545 archives and streams, 440 were newly packed. We retained 105 verified 0.21 and TAR files along with their original pack times for earlier inputs. All restore measurements are new.

For 0.22 Balanced on the earlier KAIST text and 0.22 Deep on enwik9 and Silesia, we timed replays after a logging error. All three replays matched the original sizes and SHA-256 hashes. The packing runs overlapped other work, so times indicate rough cost. Restore testing followed the packing runs.

| Method | UTF-16 | UTF-8 | Arrays | Earlier texts | Larger corpora |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.21 Balanced | 14.99 | 4.25 | 4.69 | 7.04 | 376.86 |
| 0.22 Balanced | 18.90 | 5.20 | 5.54 | 7.28 | 355.29 |
| 0.21 Fast | 14.80 | 4.27 | 4.14 | 7.20 | 542.86 |
| 0.22 Fast | 18.14 | 5.62 | 4.90 | 7.58 | 618.66 |
| 0.21 Deep | 15.60 | 7.54 | 4.93 | 15.44 | 2,875.44 |
| 0.22 Deep | 23.77 | 8.35 | 7.66 | 13.74 | 2,693.41 |
| 0.21 Balanced + phrases | 16.28 | 4.38 | 4.55 | 9.05 | 908.58 |
| 0.22 Balanced + phrases | 19.85 | 5.35 | 5.15 | 7.90 | 776.14 |
| TAR + Zstd 6 | 0.15 | 0.11 | 0.12 | 0.23 | 16.02 |
| TAR + Zstd 22 | 4.61 | 1.85 | 1.53 | 3.83 | 894.77 |
| TAR + XZ 9e | 4.43 | 2.04 | 1.94 | 3.89 | 661.54 |
| Zstd 6 | 0.14 | 0.10 | 0.11 | 0.16 | — |
| Zstd 22 | 4.68 | 1.79 | 1.50 | 3.27 | — |
| XZ 9e | 4.47 | 2.07 | 1.96 | 3.50 | — |

## Public sources and contributors

From each Universal Dependencies r2.15 file, take the lines starting with `# text =`, remove that prefix and at most one following space, and append LF to each sentence in order. Preserve Unicode spelling. Encode the same text in UTF-8 and in UTF-16 with a BOM. The [input pins](../examples/unit_digests.py) and JSON contain source and derived sizes, SHA-256 hashes and sentence counts.

| Treebank | Source | License | Contributors | Sentences |
| --- | --- | --- | --- | ---: |
| [Korean-Kaist](https://universaldependencies.org/treebanks/ko_kaist/index.html) | [ko_kaist-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-Kaist/r2.15/ko_kaist-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun. | 2,287 |
| [Korean-GSD](https://universaldependencies.org/treebanks/ko_gsd/index.html) | [ko_gsd-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-GSD/r2.15/ko_gsd-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Ryan McDonald, Joakim Nivre, Daniel Zeman, Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun. | 989 |
| [Japanese-GSD](https://universaldependencies.org/treebanks/ja_gsd/index.html) | [ja_gsd-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Japanese-GSD/r2.15/ja_gsd-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Mai Omura, Yusuke Miyao, Hiroshi Kanayama, Hiroshi Matsuda, Aya Wakasa, Kayo Yamashita, Masayuki Asahara, Takaaki Tanaka, Yugo Murawaki, Yuji Matsumoto, Shinsuke Mori, Sumire Uematsu, Ryan McDonald, Joakim Nivre, Daniel Zeman. | 543 |
| [Chinese-GSD](https://universaldependencies.org/treebanks/zh_gsd/index.html) | [zh_gsd-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Chinese-GSD/r2.15/zh_gsd-ud-test.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Mo Shen, Ryan McDonald, Daniel Zeman, Peng Qi. | 500 |
| [Korean-PUD](https://universaldependencies.org/treebanks/ko_pud/index.html) | [ko_pud-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-PUD/r2.15/ko_pud-ud-test.conllu) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | Hans Uszkoreit, Vivien Macketanz, Aljoscha Burchardt, Kim Harris, Katrin Marheinecke, Slav Petrov, Tolga Kayadelen, Mohammed Attia, Ali Elkahky, Zhuoran Yu, Emily Pitler, Saran Lertpradit, Sookyoung Kwak, Yongseok Cho, Martin Popel, Daniel Zeman. | 1,000 |
| [Thai-PUD](https://universaldependencies.org/treebanks/th_pud/index.html) | [th_pud-ud-test.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Thai-PUD/r2.15/th_pud-ud-test.conllu) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | Hans Uszkoreit, Vivien Macketanz, Aljoscha Burchardt, Kim Harris, Katrin Marheinecke, Slav Petrov, Tolga Kayadelen, Mohammed Attia, Ali Elkahky, Zhuoran Yu, Emily Pitler, Saran Lertpradit, Rattima Nitisaroj, Yanin Sawanakunanon, Martin Popel, Daniel Zeman. | 1,000 |
| [Finnish-TDT](https://universaldependencies.org/treebanks/fi_tdt/index.html) | [fi_tdt-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Finnish-TDT/r2.15/fi_tdt-ud-train.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Filip Ginter, Jenna Kanerva, Veronika Laippala, Niko Miekka, Anna Missilä, Stina Ojala, Sampo Pyysalo. | 12,217 |
| [Spanish-AnCora](https://universaldependencies.org/treebanks/es_ancora/index.html) | [es_ancora-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Spanish-AnCora/r2.15/es_ancora-ud-train.conllu) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Héctor Martínez Alonso, Daniel Zeman. | 14,287 |
| [Czech-CAC](https://universaldependencies.org/treebanks/cs_cac/index.html) | [cs_cac-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Czech-CAC/r2.15/cs_cac-ud-train.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Barbora Hladká, Daniel Zeman. | 23,478 |
| [Indonesian-GSD](https://universaldependencies.org/treebanks/id_gsd/index.html) | [id_gsd-ud-train.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Indonesian-GSD/r2.15/id_gsd-ud-train.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Ryan McDonald, Joakim Nivre, Daniel Zeman, Septina Dian Larasati, Ika Alfina. | 4,482 |

Several sources have non-commercial terms. The MIT license for ACA covers the code. Each input retains its own terms. The source package omits the texts and their archives. See the [0.21 comparison](PUBLIC-0.21.md) for attribution, terms and preparation of the earlier ten texts.

These six downloads supply the five larger corpora. If upstream bytes change, use copies matching the SHA-256 hashes in the JSON.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.22.0 source root. Set `--reference` to a trusted separate installation of 0.21.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

The online preparation command checks ten downloads and creates 20 texts and five arrays totaling 33,331,240 bytes in a new `units` folder. To use local files, replace `--fetch` with `--downloads downloads`. Use `--arrays-only` for just the synthetic arrays.

```powershell
python -m examples.unit_inputs units --fetch
python -m examples.compare_units utf16 --inputs units --reference ../ACA-0.21-install --portable --memory-test --same-archive > utf16.jsonl
python -m examples.compare_units utf8 --inputs units --reference ../ACA-0.21-install --portable --memory-test --same-archive > utf8.jsonl
python -m examples.compare_units arrays --inputs units --reference ../ACA-0.21-install --portable --memory-test --same-archive > arrays.jsonl
python -m examples.fetch_texts texts
python -m examples.compare_units prior --inputs texts --reference ../ACA-0.21-install --portable --memory-test --same-archive > prior.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca22-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_units macro --inputs downloads --reference ../ACA-0.21-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `downloads`, `units`, `texts` and output logs stay in place.

Run `python -m unittest tests.test_results22` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
