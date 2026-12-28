# ACA 0.23 · Compression of grids and short texts

[한국어](PUBLIC-0.23.ko.md) · [HTML](PUBLIC-0.23.html) · [CSV](results/public-0.23.csv) · [JSON](results/public-0.23.json) · [Grids](SURFACES.md) · [Alphabets](ALPHABETS.md)

**Stored size relative to 0.22 Deep** changed by -18.61% on six new terrain tiles. The change for ten short texts was -12.11% in UTF-8 and -5.50% in UTF-16. The grid model predicts heights from ten neighbors. The text encoder reorders its alphabet within each code width and stores gaps between values.

Deep uses the size-oriented profile in 0.23. Negative size changes favor ACA. Seven single-file suites use direct XZ 9e streams. The larger corpora use TAR + XZ 9e. Restore rates are in MiB/s.

| Suite | Raw B | Deep B | Size vs 0.22 | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Six terrain tiles | 155,606,412 | 20,621,315 | -18.61% | -43.80% | 818.24 | 102.26 | 373.90 | 107.28 |
| Ten short UTF-8 texts | 327,674 | 100,635 | -12.11% | -11.49% | 11.88 | 25.58 | 386.85 | 76.80 |
| Ten short UTF-16 texts | 316,862 | 100,408 | -5.50% | -4.71% | 11.40 | 24.65 | 439.54 | 75.21 |
| Ten earlier UTF-16 texts | 14,569,956 | 2,354,187 | -0.38% | -3.12% | 211.97 | 161.28 | 381.71 | 187.66 |
| Ten earlier UTF-8 texts | 8,275,523 | 2,293,893 | -0.60% | -5.92% | 111.56 | 97.03 | 192.61 | 114.28 |
| Five synthetic arrays | 10,485,761 | 5,610,019 | -1.06% | -8.54% | 287.36 | 67.41 | 553.39 | 71.01 |
| Ten earlier texts | 14,541,373 | 3,345,517 | -1.27% | -12.51% | 154.26 | 112.02 | 240.09 | 128.14 |
| Five larger corpora | 1,297,263,073 | 241,973,309 | +0.09% | -10.35% | 494.36 | 130.12 | 212.27 | 143.22 |

**Scope** includes six terrain tiles and two encodings of ten texts obtained after implementation freeze. Earlier suites are regression checks. The eight suites remain separate to avoid pooling two encodings of the same sentences. Some new files and earlier training splits share a project. File separation cannot rule out repeated sentences. These results do not predict the size of a specific project.

**Profiles** use extended builds and automatic selection. Balanced weighs size against restore time. Fast prioritizes restoration. Deep uses `--goal smallest --deep`. Balanced + phrases also permits phrase search. Timing-dependent choices can vary between runs. No external AI was used.

## Two readers on identical bytes

Both readers decoded the very same 0.22 Balanced archive nine times per input. Deltas measure the 0.23 reader's speed relative to 0.22. This comparison includes no AC20 groups.

| Suite | Stored B | 0.22 files | 0.23 files | Δ | 0.22 memory | 0.23 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Six terrain tiles | 26,223,892 | 350.05 | 347.60 | -0.70% | 427.96 | 429.77 | +0.42% |
| Ten short UTF-8 texts | 116,768 | 12.30 | 12.33 | +0.23% | 507.71 | 514.06 | +1.25% |
| Ten short UTF-16 texts | 107,192 | 10.87 | 10.78 | -0.81% | 98.28 | 99.84 | +1.59% |
| Ten earlier UTF-16 texts | 2,422,744 | 289.79 | 292.14 | +0.81% | 770.54 | 757.99 | -1.63% |
| Ten earlier UTF-8 texts | 2,440,100 | 192.75 | 193.80 | +0.54% | 628.56 | 628.49 | -0.01% |
| Five synthetic arrays | 5,684,862 | 187.66 | 190.37 | +1.44% | 281.21 | 279.50 | -0.61% |
| Ten earlier texts | 3,599,575 | 237.83 | 236.36 | -0.62% | 495.88 | 495.20 | -0.14% |

## Six terrain tiles

**0.23 Deep** used 20,621,315 bytes, -18.61% relative to 0.22 Deep and -43.80% relative to XZ 9e. It was smaller than XZ 9e on 6 of 6 inputs. File extraction measured 818.24 MiB/s for Deep and 102.26 MiB/s for XZ 9e.

Each latitude and longitude tile contains 25,934,402 unmodified bytes. The six tiles include mountains, cities, water and coastlines. The codec receives no explicit width or terrain label.

Compared with 0.22 Deep, 6 inputs shrank and 0 stayed the same size. On 6 of 6 inputs, the new Deep archive was both smaller and faster to extract to files than XZ 9e.

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 24 | 24 | 0 | 0 |
| 0.23 Fast | 24 | 2 | 0 | 0 |
| 0.23 Deep | 24 | 24 | 0 | 0 |
| 0.23 Balanced + phrases | 24 | 24 | 0 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 26,223,892 | 16.85% | 348.85 | 430.01 | 425.40 |
| 0.23 Balanced | 20,651,123 | 13.27% | 816.76 | 373.85 | 181.69 |
| 0.22 Fast | 26,199,125 | 16.84% | 363.07 | 445.37 | 408.73 |
| 0.23 Fast | 25,904,509 | 16.65% | 849.01 | 438.44 | 174.79 |
| 0.22 Deep | 25,336,277 | 16.28% | 131.95 | 140.58 | 1,124.66 |
| 0.23 Deep | 20,621,315 | 13.25% | 818.24 | 373.90 | 181.36 |
| 0.22 Balanced + phrases | 26,223,892 | 16.85% | 348.56 | 428.18 | 425.75 |
| 0.23 Balanced + phrases | 20,651,123 | 13.27% | 819.65 | 374.72 | 181.05 |
| TAR + Zstd 6 | 52,215,917 | 33.56% | 545.96 | 663.30 | 271.81 |
| TAR + Zstd 22 | 42,336,390 | 27.21% | 564.01 | 720.84 | 263.11 |
| TAR + XZ 9e | 36,694,316 | 23.58% | 104.72 | 107.21 | 1,417.06 |
| Zstd 6 | 52,215,277 | 33.56% | 518.21 | 658.66 | 286.36 |
| Zstd 22 | 42,335,882 | 27.21% | 566.22 | 721.04 | 262.08 |
| XZ 9e | 36,694,264 | 23.58% | 102.26 | 107.28 | 1,451.20 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N37E126 | 25,934,402 | 2,942,227 | 2,297,652 | 3,862,884 | -40.52% | 810.89 | 171.21 | 387.92 | 183.56 |
| N35E138 | 25,934,402 | 6,290,725 | 5,125,031 | 9,769,992 | -47.54% | 785.93 | 64.22 | 356.88 | 66.73 |
| N46E008 | 25,934,402 | 6,801,674 | 5,668,059 | 10,202,012 | -44.44% | 765.07 | 61.00 | 350.06 | 62.84 |
| N36W113 | 25,934,402 | 5,004,090 | 4,020,087 | 7,279,588 | -44.78% | 814.08 | 83.52 | 358.06 | 87.71 |
| N52E013 | 25,934,402 | 2,504,714 | 1,946,869 | 3,096,888 | -37.13% | 866.59 | 233.86 | 398.19 | 255.80 |
| S28E153 | 25,934,402 | 1,792,847 | 1,563,617 | 2,482,900 | -37.02% | 878.89 | 216.45 | 399.00 | 234.22 |

## Ten short UTF-8 texts

**0.23 Deep** used 100,635 bytes, -12.11% relative to 0.22 Deep and -11.49% relative to XZ 9e. It was smaller than XZ 9e on 10 of 10 inputs. File extraction measured 11.88 MiB/s for Deep and 25.58 MiB/s for XZ 9e.

The UTF-8 prefix ends at a scalar boundary within a 16–48 KiB limit. Metadata and file setup can dominate on these inputs.

Compared with 0.22 Deep, 10 inputs shrank and 0 stayed the same size. On 0 of 10 inputs, the new Deep archive was both smaller and faster to extract to files than XZ 9e.

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 10 | 0 | 10 | 0 |
| 0.23 Fast | 10 | 0 | 1 | 0 |
| 0.23 Deep | 10 | 0 | 10 | 0 |
| 0.23 Balanced + phrases | 10 | 0 | 10 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 116,768 | 35.64% | 11.63 | 477.53 | 26.86 |
| 0.23 Balanced | 100,635 | 30.71% | 11.88 | 389.74 | 26.30 |
| 0.22 Fast | 116,768 | 35.64% | 11.96 | 482.84 | 26.13 |
| 0.23 Fast | 114,824 | 35.04% | 11.87 | 461.11 | 26.33 |
| 0.22 Deep | 114,495 | 34.94% | 10.62 | 87.72 | 29.44 |
| 0.23 Deep | 100,635 | 30.71% | 11.88 | 386.85 | 26.29 |
| 0.22 Balanced + phrases | 116,768 | 35.64% | 11.98 | 482.39 | 26.08 |
| 0.23 Balanced + phrases | 100,635 | 30.71% | 11.85 | 388.05 | 26.37 |
| TAR + Zstd 6 | 125,397 | 38.27% | 3.17 | 484.41 | 98.63 |
| TAR + Zstd 22 | 116,135 | 35.44% | 3.41 | 463.57 | 91.62 |
| TAR + XZ 9e | 114,500 | 34.94% | 3.27 | 73.51 | 95.65 |
| Zstd 6 | 124,370 | 37.96% | 36.74 | 512.96 | 8.50 |
| Zstd 22 | 115,384 | 35.21% | 36.94 | 493.05 | 8.46 |
| XZ 9e | 113,700 | 34.70% | 25.58 | 76.80 | 12.22 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist | 16,384 | 6,709 | 5,584 | 6,680 | -16.41% | 6.00 | 14.60 | 297.05 | 60.80 |
| Korean GSD | 24,574 | 11,389 | 9,657 | 11,304 | -14.57% | 8.89 | 18.55 | 317.56 | 59.00 |
| Japanese | 32,767 | 14,730 | 12,615 | 14,644 | -13.86% | 11.79 | 23.64 | 338.93 | 60.55 |
| Chinese | 40,960 | 21,107 | 18,268 | 21,024 | -13.11% | 14.12 | 24.49 | 318.36 | 53.49 |
| Russian | 49,151 | 15,535 | 14,269 | 15,448 | -7.63% | 17.53 | 35.58 | 444.30 | 89.61 |
| Hindi | 16,382 | 3,501 | 2,968 | 3,416 | -13.11% | 6.21 | 16.79 | 388.63 | 99.70 |
| Arabic | 24,576 | 7,141 | 6,163 | 7,056 | -12.66% | 8.94 | 22.10 | 406.90 | 84.64 |
| Hebrew | 32,768 | 9,817 | 8,866 | 9,732 | -8.90% | 12.26 | 27.51 | 429.26 | 86.54 |
| Greek | 40,960 | 10,788 | 9,757 | 10,704 | -8.85% | 15.03 | 31.21 | 436.45 | 102.42 |
| Ukrainian | 49,152 | 13,778 | 12,488 | 13,692 | -8.79% | 17.51 | 36.86 | 464.57 | 99.90 |

## Ten short UTF-16 texts

**0.23 Deep** used 100,408 bytes, -5.50% relative to 0.22 Deep and -4.71% relative to XZ 9e. It was smaller than XZ 9e on 10 of 10 inputs. File extraction measured 11.40 MiB/s for Deep and 24.65 MiB/s for XZ 9e.

These are the same prefixes in UTF-16, including a BOM. The five texts per byte order differ in language and length.

Compared with 0.22 Deep, 10 inputs shrank and 0 stayed the same size. On 0 of 10 inputs, the new Deep archive was both smaller and faster to extract to files than XZ 9e.

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 10 | 0 | 10 | 0 |
| 0.23 Fast | 10 | 0 | 5 | 0 |
| 0.23 Deep | 10 | 0 | 10 | 0 |
| 0.23 Balanced + phrases | 10 | 0 | 10 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 107,192 | 33.83% | 10.23 | 99.12 | 29.52 |
| 0.23 Balanced | 100,408 | 31.69% | 11.38 | 443.73 | 26.55 |
| 0.22 Fast | 114,546 | 36.15% | 11.56 | 511.14 | 26.14 |
| 0.23 Fast | 107,929 | 34.06% | 11.48 | 521.19 | 26.33 |
| 0.22 Deep | 106,257 | 33.53% | 10.28 | 84.21 | 29.40 |
| 0.23 Deep | 100,408 | 31.69% | 11.40 | 439.54 | 26.51 |
| 0.22 Balanced + phrases | 107,192 | 33.83% | 10.56 | 99.99 | 28.62 |
| 0.23 Balanced + phrases | 100,408 | 31.69% | 11.60 | 444.19 | 26.06 |
| TAR + Zstd 6 | 122,032 | 38.51% | 3.07 | 488.10 | 98.48 |
| TAR + Zstd 22 | 113,870 | 35.94% | 3.28 | 486.45 | 92.11 |
| TAR + XZ 9e | 106,312 | 33.55% | 3.17 | 70.65 | 95.33 |
| Zstd 6 | 121,083 | 38.21% | 34.80 | 515.85 | 8.68 |
| Zstd 22 | 113,126 | 35.70% | 35.27 | 516.82 | 8.57 |
| XZ 9e | 105,372 | 33.25% | 24.65 | 75.21 | 12.26 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist LE | 13,278 | 6,219 | 5,570 | 6,132 | -9.17% | 4.85 | 12.22 | 206.91 | 51.25 |
| Korean GSD BE | 20,788 | 10,648 | 9,598 | 10,560 | -9.11% | 7.27 | 16.56 | 268.27 | 51.12 |
| Japanese LE | 22,900 | 13,486 | 12,542 | 13,396 | -6.38% | 8.19 | 16.59 | 275.75 | 44.84 |
| Chinese BE | 29,268 | 19,417 | 18,129 | 19,328 | -6.20% | 10.62 | 18.56 | 297.25 | 40.53 |
| Russian LE | 55,142 | 14,652 | 14,280 | 14,564 | -1.95% | 19.83 | 37.11 | 626.79 | 96.49 |
| Hindi BE | 12,726 | 3,164 | 2,975 | 3,076 | -3.28% | 4.68 | 12.91 | 354.87 | 79.27 |
| Arabic LE | 27,342 | 6,626 | 6,174 | 6,536 | -5.54% | 10.02 | 23.21 | 568.09 | 91.91 |
| Hebrew BE | 36,634 | 9,217 | 8,875 | 9,128 | -2.77% | 13.42 | 29.68 | 583.25 | 95.88 |
| Greek LE | 44,916 | 10,152 | 9,767 | 10,064 | -2.95% | 16.01 | 34.45 | 590.02 | 109.64 |
| Ukrainian BE | 53,868 | 12,676 | 12,498 | 12,588 | -0.71% | 18.63 | 39.35 | 620.44 | 109.16 |

## Ten earlier UTF-16 texts

**0.23 Deep** used 2,354,187 bytes, -0.38% relative to 0.22 Deep and -3.12% relative to XZ 9e. It was smaller than XZ 9e on 10 of 10 inputs. File extraction measured 211.97 MiB/s for Deep and 161.28 MiB/s for XZ 9e.

These are the 0.22 evaluation files. The Japanese and Chinese texts fell below the old 64 KiB screen and can qualify under the new policy.

Compared with 0.22 Deep, 9 inputs shrank and 1 stayed the same size. On 5 of 10 inputs, the new Deep archive was both smaller and faster to extract to files than XZ 9e.

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 10 | 0 | 10 | 0 |
| 0.23 Fast | 10 | 0 | 4 | 0 |
| 0.23 Deep | 10 | 0 | 6 | 3 |
| 0.23 Balanced + phrases | 10 | 0 | 10 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 2,422,744 | 16.63% | 286.27 | 767.99 | 48.54 |
| 0.23 Balanced | 2,412,508 | 16.56% | 295.10 | 800.19 | 47.09 |
| 0.22 Fast | 2,437,124 | 16.73% | 294.47 | 807.04 | 47.19 |
| 0.23 Fast | 2,432,593 | 16.70% | 295.58 | 806.77 | 47.01 |
| 0.22 Deep | 2,363,080 | 16.22% | 210.49 | 385.50 | 66.01 |
| 0.23 Deep | 2,354,187 | 16.16% | 211.97 | 381.71 | 65.55 |
| 0.22 Balanced + phrases | 2,422,744 | 16.63% | 289.85 | 771.87 | 47.94 |
| 0.23 Balanced + phrases | 2,412,508 | 16.56% | 294.50 | 802.25 | 47.18 |
| TAR + Zstd 6 | 3,402,750 | 23.35% | 116.24 | 726.57 | 119.53 |
| TAR + Zstd 22 | 2,576,036 | 17.68% | 123.82 | 790.00 | 112.22 |
| TAR + XZ 9e | 2,430,636 | 16.68% | 83.05 | 187.80 | 167.30 |
| Zstd 6 | 3,401,856 | 23.35% | 456.59 | 726.74 | 30.43 |
| Zstd 22 | 2,574,255 | 17.67% | 494.95 | 787.44 | 28.07 |
| XZ 9e | 2,429,980 | 16.68% | 161.28 | 187.66 | 86.15 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist LE | 216,200 | 69,403 | 68,093 | 70,740 | -3.74% | 68.00 | 66.96 | 566.44 | 95.36 |
| Korean GSD BE | 85,302 | 35,632 | 34,367 | 36,552 | -5.98% | 30.16 | 39.18 | 476.01 | 68.28 |
| Japanese GSD LE | 43,744 | 23,561 | 22,155 | 23,472 | -5.61% | 15.85 | 25.56 | 368.20 | 51.81 |
| Chinese GSD BE | 39,472 | 24,999 | 23,600 | 24,912 | -5.27% | 14.67 | 22.29 | 331.08 | 43.17 |
| Korean PUD LE | 110,220 | 42,746 | 41,465 | 43,960 | -5.68% | 37.16 | 45.67 | 498.41 | 76.32 |
| Thai PUD BE | 198,636 | 45,108 | 44,933 | 45,352 | -0.92% | 65.78 | 78.99 | 716.74 | 130.18 |
| Finnish LE | 2,390,624 | 386,384 | 385,541 | 393,020 | -1.90% | 242.05 | 166.27 | 357.89 | 184.94 |
| Spanish BE | 4,706,112 | 674,895 | 674,700 | 694,868 | -2.90% | 289.34 | 194.56 | 384.25 | 212.94 |
| Czech LE | 5,607,320 | 862,763 | 861,744 | 894,812 | -3.70% | 293.57 | 186.98 | 371.42 | 201.92 |
| Indonesian BE | 1,172,326 | 197,589 | 197,589 | 202,292 | -2.32% | 193.74 | 147.15 | 411.52 | 177.74 |

## Ten earlier UTF-8 texts

**0.23 Deep** used 2,293,893 bytes, -0.60% relative to 0.22 Deep and -5.92% relative to XZ 9e. It was smaller than XZ 9e on 10 of 10 inputs. File extraction measured 111.56 MiB/s for Deep and 97.03 MiB/s for XZ 9e.

These are the earlier UTF-16 sentences in the same order, encoded as UTF-8.

Compared with 0.22 Deep, 7 inputs shrank and 3 stayed the same size. On 3 of 10 inputs, the new Deep archive was both smaller and faster to extract to files than XZ 9e.

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 10 | 0 | 6 | 0 |
| 0.23 Fast | 10 | 0 | 0 | 0 |
| 0.23 Deep | 10 | 0 | 5 | 2 |
| 0.23 Balanced + phrases | 10 | 0 | 6 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 2,440,100 | 29.49% | 187.73 | 618.20 | 42.04 |
| 0.23 Balanced | 2,426,076 | 29.32% | 189.27 | 607.60 | 41.70 |
| 0.22 Fast | 2,459,217 | 29.72% | 191.52 | 623.36 | 41.21 |
| 0.23 Fast | 2,453,251 | 29.64% | 189.50 | 616.69 | 41.65 |
| 0.22 Deep | 2,307,694 | 27.89% | 111.02 | 187.67 | 71.09 |
| 0.23 Deep | 2,293,893 | 27.72% | 111.56 | 192.61 | 70.74 |
| 0.22 Balanced + phrases | 2,424,317 | 29.30% | 182.90 | 564.37 | 43.15 |
| 0.23 Balanced + phrases | 2,410,293 | 29.13% | 185.12 | 562.57 | 42.63 |
| TAR + Zstd 6 | 2,789,922 | 33.71% | 69.81 | 645.54 | 113.06 |
| TAR + Zstd 22 | 2,472,617 | 29.88% | 74.02 | 650.43 | 106.62 |
| TAR + XZ 9e | 2,438,952 | 29.47% | 48.18 | 113.62 | 163.79 |
| Zstd 6 | 2,788,855 | 33.70% | 356.74 | 647.07 | 22.12 |
| Zstd 22 | 2,471,989 | 29.87% | 363.18 | 667.12 | 21.73 |
| XZ 9e | 2,438,116 | 29.46% | 97.03 | 114.28 | 81.34 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist | 261,271 | 70,303 | 68,289 | 77,328 | -11.69% | 68.11 | 77.72 | 241.56 | 108.32 |
| Korean GSD | 102,429 | 36,923 | 34,698 | 39,652 | -12.49% | 32.80 | 45.61 | 427.88 | 80.52 |
| Japanese GSD | 62,803 | 25,882 | 22,287 | 25,796 | -13.60% | 22.32 | 35.46 | 401.43 | 69.94 |
| Chinese GSD | 54,783 | 27,211 | 23,736 | 27,124 | -12.49% | 19.09 | 28.65 | 332.98 | 56.56 |
| Korean PUD | 132,619 | 43,384 | 41,734 | 47,460 | -12.06% | 44.92 | 54.74 | 446.12 | 86.60 |
| Thai PUD | 288,628 | 45,225 | 44,918 | 50,744 | -11.48% | 90.32 | 110.46 | 768.02 | 177.76 |
| Finnish | 1,247,692 | 389,623 | 389,623 | 390,144 | -0.13% | 80.87 | 95.85 | 106.25 | 108.75 |
| Spanish | 2,399,644 | 628,932 | 628,932 | 687,988 | -8.58% | 154.37 | 108.26 | 205.18 | 119.17 |
| Czech | 3,138,759 | 862,191 | 861,656 | 893,292 | -3.54% | 173.53 | 111.05 | 221.94 | 120.69 |
| Indonesian | 586,895 | 178,020 | 178,020 | 198,588 | -10.36% | 92.76 | 78.10 | 191.27 | 96.28 |

## Five synthetic arrays

**0.23 Deep** used 5,610,019 bytes, -1.06% relative to 0.22 Deep and -8.54% relative to XZ 9e. It was smaller than XZ 9e on 5 of 5 inputs. File extraction measured 287.36 MiB/s for Deep and 67.41 MiB/s for XZ 9e.

The synthetic cases include repeated IDs, 117 small values, a random walk, uniform noise and an odd-length mixture.

Compared with 0.22 Deep, 2 inputs shrank and 3 stayed the same size. On 4 of 5 inputs, the new Deep archive was both smaller and faster to extract to files than XZ 9e.

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 5 | 0 | 2 | 0 |
| 0.23 Fast | 5 | 0 | 2 | 0 |
| 0.23 Deep | 5 | 0 | 2 | 0 |
| 0.23 Balanced + phrases | 5 | 0 | 2 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 5,684,862 | 54.22% | 189.82 | 280.14 | 52.68 |
| 0.23 Balanced | 5,624,718 | 53.64% | 354.96 | 854.70 | 28.17 |
| 0.22 Fast | 5,690,365 | 54.27% | 358.87 | 873.18 | 27.87 |
| 0.23 Fast | 5,624,718 | 53.64% | 353.24 | 852.51 | 28.31 |
| 0.22 Deep | 5,670,163 | 54.07% | 167.67 | 235.39 | 59.64 |
| 0.23 Deep | 5,610,019 | 53.50% | 287.36 | 553.39 | 34.80 |
| 0.22 Balanced + phrases | 5,684,862 | 54.22% | 188.84 | 278.63 | 52.95 |
| 0.23 Balanced + phrases | 5,624,718 | 53.64% | 353.21 | 856.58 | 28.31 |
| TAR + Zstd 6 | 7,508,020 | 71.60% | 149.59 | 648.65 | 66.85 |
| TAR + Zstd 22 | 6,685,552 | 63.76% | 149.19 | 577.07 | 67.03 |
| TAR + XZ 9e | 6,135,848 | 58.52% | 51.89 | 70.59 | 192.70 |
| Zstd 6 | 7,507,191 | 71.59% | 445.86 | 650.47 | 22.43 |
| Zstd 22 | 6,684,462 | 63.75% | 414.24 | 583.82 | 24.14 |
| XZ 9e | 6,133,844 | 58.50% | 67.41 | 71.01 | 148.35 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ID palette | 2,097,152 | 1,126,453 | 1,126,453 | 1,348,524 | -16.47% | 153.60 | 53.07 | 215.88 | 55.19 |
| Small alphabet | 2,097,152 | 905,271 | 904,961 | 936,248 | -3.34% | 346.36 | 44.31 | 835.18 | 45.95 |
| Random walk | 2,097,152 | 470,236 | 470,236 | 680,948 | -30.94% | 344.52 | 61.51 | 729.37 | 63.71 |
| Uniform random | 2,097,152 | 2,097,306 | 2,097,306 | 2,097,320 | -0.00% | 474.11 | 628.08 | 2,303.09 | 1,292.16 |
| Odd byte count | 2,097,153 | 1,070,897 | 1,011,063 | 1,070,804 | -5.58% | 334.37 | 67.04 | 714.11 | 71.14 |

## Ten earlier texts

**0.23 Deep** used 3,345,517 bytes, -1.27% relative to 0.22 Deep and -12.51% relative to XZ 9e. It was smaller than XZ 9e on 10 of 10 inputs. File extraction measured 154.26 MiB/s for Deep and 112.02 MiB/s for XZ 9e.

These files were used from 0.21 onward, including during development of the new text methods.

Compared with 0.22 Deep, 6 inputs shrank and 4 stayed the same size. On 9 of 10 inputs, the new Deep archive was both smaller and faster to extract to files than XZ 9e.

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 10 | 0 | 6 | 0 |
| 0.23 Fast | 10 | 0 | 0 | 0 |
| 0.23 Deep | 10 | 0 | 0 | 6 |
| 0.23 Balanced + phrases | 10 | 0 | 6 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 3,599,575 | 24.75% | 236.35 | 502.10 | 58.67 |
| 0.23 Balanced | 3,584,520 | 24.65% | 239.62 | 501.44 | 57.87 |
| 0.22 Fast | 3,792,865 | 26.08% | 239.81 | 513.16 | 57.83 |
| 0.23 Fast | 3,770,968 | 25.93% | 239.12 | 519.24 | 57.99 |
| 0.22 Deep | 3,388,457 | 23.30% | 158.36 | 250.11 | 87.57 |
| 0.23 Deep | 3,345,517 | 23.01% | 154.26 | 240.09 | 89.90 |
| 0.22 Balanced + phrases | 3,486,210 | 23.97% | 203.62 | 370.30 | 68.10 |
| 0.23 Balanced + phrases | 3,471,155 | 23.87% | 203.66 | 372.42 | 68.09 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 113.32 | 691.24 | 122.38 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 119.00 | 696.03 | 116.53 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 67.82 | 126.55 | 204.47 |
| Zstd 6 | 4,487,753 | 30.86% | 442.03 | 690.56 | 31.37 |
| Zstd 22 | 3,893,571 | 26.78% | 449.19 | 702.13 | 30.87 |
| XZ 9e | 3,824,020 | 26.30% | 112.02 | 128.14 | 123.80 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean Kaist | 2,698,954 | 616,168 | 609,452 | 710,696 | -14.25% | 181.77 | 119.88 | 246.35 | 131.67 |
| Korean GSD | 496,817 | 159,647 | 152,109 | 174,704 | -12.93% | 95.38 | 79.56 | 253.70 | 98.61 |
| Japanese GSD | 809,626 | 246,688 | 234,644 | 271,444 | -13.56% | 136.04 | 85.88 | 288.36 | 103.51 |
| Chinese GSD | 446,122 | 176,159 | 168,753 | 190,324 | -11.33% | 93.42 | 65.94 | 249.34 | 78.88 |
| Russian GSD | 813,539 | 181,105 | 174,254 | 194,616 | -10.46% | 151.26 | 111.80 | 337.24 | 139.47 |
| English EWT | 1,008,492 | 292,693 | 292,693 | 326,360 | -10.32% | 115.94 | 90.73 | 186.54 | 104.22 |
| German GSD | 1,614,383 | 505,802 | 505,802 | 545,164 | -7.22% | 118.77 | 93.08 | 163.35 | 104.56 |
| Vietnamese VTB | 132,648 | 38,989 | 36,604 | 40,180 | -8.90% | 37.36 | 61.49 | 191.09 | 104.51 |
| bible.txt | 4,047,392 | 739,578 | 739,578 | 885,680 | -16.50% | 217.87 | 139.01 | 275.02 | 154.98 |
| world192.txt | 2,473,400 | 431,628 | 431,628 | 484,852 | -10.98% | 180.72 | 138.58 | 248.75 | 153.29 |

## Five larger corpora

**0.23 Deep** used 241,973,309 bytes, +0.09% relative to 0.22 Deep and -10.35% relative to TAR + XZ 9e. It was smaller than TAR + XZ 9e on 5 of 5 inputs. File extraction measured 494.36 MiB/s for Deep and 130.12 MiB/s for TAR + XZ 9e.

enwik9 accounts for about 77% of the input. A separate table excludes it. Some inputs including mr and x-ray in Silesia also informed development.

Compared with 0.22 Deep, 0 inputs shrank and 4 stayed the same size. On 5 of 5 inputs, the new Deep archive was both smaller and faster to extract to files than TAR + XZ 9e. Sizes grew on Silesia (+211,215 B).

| Profile | All groups | surfaces_ans | alphabets_zstd | alphabets_ans |
| --- | ---: | ---: | ---: | ---: |
| 0.23 Balanced | 43 | 0 | 0 | 0 |
| 0.23 Fast | 45 | 0 | 0 | 0 |
| 0.23 Deep | 43 | 1 | 0 | 0 |
| 0.23 Balanced + phrases | 43 | 0 | 0 | 0 |

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 256,733,658 | 19.79% | 737.00 | 388.74 | 1,678.64 |
| 0.23 Balanced | 257,078,927 | 19.82% | 726.58 | 383.96 | 1,702.73 |
| 0.22 Fast | 259,496,514 | 20.00% | 778.57 | 449.68 | 1,589.01 |
| 0.23 Fast | 260,712,998 | 20.10% | 798.15 | 447.77 | 1,550.05 |
| 0.22 Deep | 241,762,094 | 18.64% | 478.12 | 210.17 | 2,587.57 |
| 0.23 Deep | 241,973,309 | 18.65% | 494.36 | 212.27 | 2,502.57 |
| 0.22 Balanced + phrases | 246,725,457 | 19.02% | 602.01 | 280.99 | 2,055.05 |
| 0.23 Balanced + phrases | 246,935,580 | 19.04% | 572.90 | 279.25 | 2,159.46 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 449.92 | 703.56 | 2,749.75 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 438.57 | 646.12 | 2,820.93 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 130.12 | 143.22 | 9,507.53 |

### Individual cases · rates in MiB/s

| Case | Input B | 0.22 Deep B | 0.23 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 190,135,394 | 190,135,394 | 211,773,576 | -10.22% | 623.06 | 149.48 | 229.84 | 144.60 |
| Silesia | 211,938,580 | 46,189,796 | 46,401,011 | 48,408,536 | -4.15% | 451.21 | 125.21 | 143.73 | 123.40 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 524.80 | 100.71 | 216.67 | 102.53 |
| CPython | 26,921,242 | 3,083,558 | 3,083,558 | 3,429,892 | -10.10% | 162.69 | 55.32 | 239.39 | 211.39 |
| CLDR | 32,692,659 | 392,469 | 392,469 | 539,856 | -27.30% | 97.59 | 38.70 | 597.77 | 703.53 |

### Four corpora excluding enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 53,562,841 | 18.02% | 402.73 | 313.82 | 703.93 |
| 0.23 Balanced | 53,908,110 | 18.13% | 383.28 | 306.39 | 739.65 |
| 0.22 Fast | 55,086,477 | 18.53% | 432.97 | 585.15 | 654.77 |
| 0.23 Fast | 56,302,961 | 18.94% | 470.32 | 591.19 | 602.77 |
| 0.22 Deep | 51,626,700 | 17.37% | 279.48 | 163.09 | 1,014.37 |
| 0.23 Deep | 51,837,915 | 17.44% | 291.67 | 168.87 | 971.95 |
| 0.22 Balanced + phrases | 52,800,742 | 17.76% | 397.16 | 289.49 | 713.80 |
| 0.23 Balanced + phrases | 53,010,865 | 17.83% | 363.23 | 284.22 | 780.47 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 190.92 | 746.01 | 1,484.85 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 191.75 | 708.11 | 1,478.47 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 90.65 | 138.78 | 3,127.41 |

## Interpreting the restore rates

**Files** includes reading, restoring, publishing output and built-in checks. ACA uses up to four group workers and a 512 MiB scheduling target. The TAR comparison includes bsdtar startup. Direct streams run in process, including read, decode, SHA-256, directory creation and write. They receive the output name and expected digest for free.

**Memory** uses one worker on preloaded groups or streams with SHA-256 and no file writes. A TAR stream includes headers and padding. ACA expands unique group bytes for deduplicated inputs. All rates use original file bytes. Actual expansion is in the JSON. Zstd decodes one contiguous stream in native code. The separate large TAR reader has a 1,000,007,680-byte cap. XZ uses Python LZMADecompressor with a 256 MiB memory limit.

**Aggregation** divides logical input MiB by the sum of per-case median seconds. Method order rotates across nine rounds for single files and five rounds for larger corpora. Each row uses the same archives for size and speed. Size differences use the reference compressed size as denominator. Small timing differences are sensitive to system load and cache state.

**Validation** covers 7,961 file runs, 7,961 memory runs and 1,098 additional same-archive trials in each mode. Each includes independent per-file size and SHA-256 checks outside timing. Of 528 compatibility controls, 264 read 0.22 output with the 0.23 extension and 264 read 0.23 output without ACA kernels.

**System** used Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. An application estimate would need the target data mix, storage and workload.

SHA-256 of the frozen implementation, comparison code, planned sources and measurement design `34d22a8c97043865c6b217ff1c1cf83fccc6928f444036c788e7cd9d2e128de1`

## Compression time in seconds

The table sums single elapsed runs. ACA used four workers. Planning, canonical TAR creation and final verification are excluded. Of 909 archives and streams, 524 were newly packed. We retained 385 verified 0.22 and reference files along with their original pack times for earlier inputs. All restore measurements are new.

For 0.22 Balanced on the earlier KAIST text and 0.22 Deep on enwik9 and Silesia, the 0.22 study timed replays after a logging error. All three replays matched the original sizes and SHA-256 hashes. The packing runs overlapped other work, so times indicate rough cost. Restore testing followed the packing runs.

| Method | Terrain | Short UTF-8 | Short UTF-16 | UTF-16 | UTF-8 | Arrays | Earlier texts | Larger corpora |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.22 Balanced | 353.78 | 0.22 | 0.25 | 18.90 | 5.20 | 5.54 | 7.28 | 355.29 |
| 0.23 Balanced | 9.70 | 0.36 | 0.38 | 25.54 | 6.91 | 6.27 | 8.40 | 362.25 |
| 0.22 Fast | 331.62 | 0.23 | 0.24 | 18.14 | 5.62 | 4.90 | 7.58 | 618.66 |
| 0.23 Fast | 83.86 | 0.45 | 0.41 | 24.45 | 8.13 | 5.42 | 8.79 | 303.62 |
| 0.22 Deep | 361.95 | 0.23 | 0.24 | 23.77 | 8.35 | 7.66 | 13.74 | 2,693.41 |
| 0.23 Deep | 121.70 | 0.42 | 0.52 | 31.82 | 12.72 | 10.34 | 17.47 | 2,702.73 |
| 0.22 Balanced + phrases | 335.80 | 0.22 | 0.27 | 19.85 | 5.35 | 5.15 | 7.90 | 776.14 |
| 0.23 Balanced + phrases | 91.16 | 0.42 | 0.40 | 25.12 | 7.57 | 6.18 | 9.16 | 774.72 |
| TAR + Zstd 6 | 1.56 | 0.01 | 0.01 | 0.15 | 0.11 | 0.12 | 0.23 | 16.02 |
| TAR + Zstd 22 | 63.24 | 0.10 | 0.10 | 4.61 | 1.85 | 1.53 | 3.83 | 894.77 |
| TAR + XZ 9e | 58.69 | 0.15 | 0.15 | 4.43 | 2.04 | 1.94 | 3.89 | 661.54 |
| Zstd 6 | 1.52 | 0.01 | 0.01 | 0.14 | 0.10 | 0.11 | 0.16 | — |
| Zstd 22 | 63.75 | 0.08 | 0.10 | 4.68 | 1.79 | 1.50 | 3.27 | — |
| XZ 9e | 58.57 | 0.15 | 0.14 | 4.47 | 2.07 | 1.96 | 3.50 | — |

## Public inputs and contributors

We used [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) on 28 December 2026. Each [Skadi](https://github.com/tilezen/joerd/blob/master/docs/formats.md) tile was decompressed from gzip into 3,601 × 3,601 two-byte big-endian samples, totaling 25,934,402 bytes per tile. The experiment preserves heights and missing values exactly.

[N37E126.hgt.gz](https://elevation-tiles-prod.s3.amazonaws.com/skadi/N37/N37E126.hgt.gz) · [N35E138.hgt.gz](https://elevation-tiles-prod.s3.amazonaws.com/skadi/N35/N35E138.hgt.gz) · [N46E008.hgt.gz](https://elevation-tiles-prod.s3.amazonaws.com/skadi/N46/N46E008.hgt.gz) · [N36W113.hgt.gz](https://elevation-tiles-prod.s3.amazonaws.com/skadi/N36/N36W113.hgt.gz) · [N52E013.hgt.gz](https://elevation-tiles-prod.s3.amazonaws.com/skadi/N52/N52E013.hgt.gz) · [S28E153.hgt.gz](https://elevation-tiles-prod.s3.amazonaws.com/skadi/S28/S28E153.hgt.gz)

[Terrain credits and terms](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) · USGS (3DEP, GMTED2010 and SRTM), NASA/NGA (SRTM), NOAA (ETOPO1), © Commonwealth of Australia (Geoscience Australia) 2017. European terrain uses EU-DEM layers and Copernicus information funded by the European Union.

From each Universal Dependencies r2.15 development split, select lines beginning with `# text =`. Remove that prefix and at most one following space, append LF per sentence and truncate at a UTF-8 scalar boundary within the indicated KiB limit. Also encode this prefix in UTF-16 with a BOM. The [file pins](../examples/plane_digests.py) and JSON document the sizes and SHA-256 values for both sources and derived files.

| Treebank | Source | Terms | Contributors | KiB |
| --- | --- | --- | --- | ---: |
| [Korean-Kaist](https://universaldependencies.org/treebanks/ko_kaist/index.html) | [ko_kaist-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-Kaist/r2.15/ko_kaist-ud-dev.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun. | 16 |
| [Korean-GSD](https://universaldependencies.org/treebanks/ko_gsd/index.html) | [ko_gsd-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Korean-GSD/r2.15/ko_gsd-ud-dev.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Ryan McDonald, Joakim Nivre, Daniel Zeman, Jinho Choi, Na-Rae Han, Jena Hwang, Jayeol Chun. | 24 |
| [Japanese-GSD](https://universaldependencies.org/treebanks/ja_gsd/index.html) | [ja_gsd-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Japanese-GSD/r2.15/ja_gsd-ud-dev.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Mai Omura, Yusuke Miyao, Hiroshi Kanayama, Hiroshi Matsuda, Aya Wakasa, Kayo Yamashita, Masayuki Asahara, Takaaki Tanaka, Yugo Murawaki, Yuji Matsumoto, Shinsuke Mori, Sumire Uematsu, Ryan McDonald, Joakim Nivre, Daniel Zeman. | 32 |
| [Chinese-GSD](https://universaldependencies.org/treebanks/zh_gsd/index.html) | [zh_gsd-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Chinese-GSD/r2.15/zh_gsd-ud-dev.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Mo Shen, Ryan McDonald, Daniel Zeman, Peng Qi. | 40 |
| [Russian-GSD](https://universaldependencies.org/treebanks/ru_gsd/index.html) | [ru_gsd-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Russian-GSD/r2.15/ru_gsd-ud-dev.conllu) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Ryan McDonald, Vitaly Nikolaev, Olga Lyashevskaya. | 48 |
| [Hindi-HDTB](https://universaldependencies.org/treebanks/hi_hdtb/index.html) | [hi_hdtb-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Hindi-HDTB/r2.15/hi_hdtb-ud-dev.conllu) | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | Riyaz Ahmad Bhat, Daniel Zeman. | 16 |
| [Arabic-PADT](https://universaldependencies.org/treebanks/ar_padt/index.html) | [ar_padt-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Arabic-PADT/r2.15/ar_padt-ud-dev.conllu) | [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) | Daniel Zeman, Zdeněk Žabokrtský, Shadi Saleh. | 24 |
| [Hebrew-HTB](https://universaldependencies.org/treebanks/he_htb/index.html) | [he_htb-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Hebrew-HTB/r2.15/he_htb-ud-dev.conllu) | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | Yoav Goldberg, Reut Tsarfaty, Amir More, Shoval Sadde, Victoria Basmov, Yuval Pinter. | 32 |
| [Greek-GDT](https://universaldependencies.org/treebanks/el_gdt/index.html) | [el_gdt-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Greek-GDT/r2.15/el_gdt-ud-dev.conllu) | [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) | Prokopis Prokopidis. | 40 |
| [Ukrainian-IU](https://universaldependencies.org/treebanks/uk_iu/index.html) | [uk_iu-ud-dev.conllu](https://raw.githubusercontent.com/UniversalDependencies/UD_Ukrainian-IU/r2.15/uk_iu-ud-dev.conllu) | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | Natalia Kotsyba, Bohdan Moskalevskyi, Mykhailo Romanenko. | 48 |

The package includes no source datasets or derived samples. Some inputs carry noncommercial terms. Review each source's terms before downloading or reusing it. Use `--select terrain` to fetch terrain alone.

See the [0.22 input record](PUBLIC-0.22.md) for earlier text credits, generated controls and full corpus preparation. The following sources for the large corpora are pinned by name and hash.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.23.0 source root. Set `--reference` to a trusted separate installation of 0.22.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

The first command verifies 16 downloads and prepares six height tiles and 20 texts in a new `planes` folder. The command for the earlier inputs checks ten downloads and creates 20 texts and five arrays totaling 33,331,240 bytes in a new `units` folder. To use local files, replace `--fetch` with `--downloads downloads`. Use `--arrays-only` for just the synthetic arrays.

```powershell
python -m examples.plane_inputs planes --fetch
python -m examples.compare_planes terrain --inputs planes --reference ../ACA-0.22-install --portable --memory-test --same-archive > terrain.jsonl
python -m examples.compare_planes short8 --inputs planes --reference ../ACA-0.22-install --portable --memory-test --same-archive > short8.jsonl
python -m examples.compare_planes short16 --inputs planes --reference ../ACA-0.22-install --portable --memory-test --same-archive > short16.jsonl
python -m examples.unit_inputs units --fetch
python -m examples.compare_planes utf16 --inputs units --reference ../ACA-0.22-install --portable --memory-test --same-archive > utf16.jsonl
python -m examples.compare_planes utf8 --inputs units --reference ../ACA-0.22-install --portable --memory-test --same-archive > utf8.jsonl
python -m examples.compare_planes arrays --inputs units --reference ../ACA-0.22-install --portable --memory-test --same-archive > arrays.jsonl
python -m examples.fetch_texts texts
python -m examples.compare_planes prior --inputs texts --reference ../ACA-0.22-install --portable --memory-test --same-archive > prior.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca23-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_planes macro --inputs downloads --reference ../ACA-0.22-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `downloads`, `planes`, `units`, `texts` and output logs stay in place.

Run `python -m unittest tests.test_results23` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
