# ACA 0.29 · Vertex data and triangle indices

[한국어](PUBLIC-0.29.ko.md) · [Interactive results](PUBLIC-0.29.html) · [Method](MESH.md) · [CSV](results/public-0.29.csv) · [All observations](results/public-0.29.json)

These seven complete binary glTF files total 44,903,348 bytes. We locked the list and algorithms before fetching the files. Four parallel glTF exports have .bin files at least half the size of the GLB. We call those geometry-heavy and the other three texture-heavy. This criterion is a proxy for their content.

Restoration includes padding, images, JSON and floating-point bits. The direct XZ and Zstd streams omit names and paths. ACA sizes include the entire archive. The folder reuses all seven files and is a separate experiment. Its XZ and Zstd controls compress identical TAR bytes.

## Key comparisons

### Geometry

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 10,019,922 | 51.86% | 267.78 | 549.71 | 68.82 |
| 0.29 Balanced | 9,424,239 | 48.77% | 284.51 | 367.32 | 64.77 |
| 0.28 Fast | 10,094,255 | 52.24% | 297.19 | 786.90 | 62.01 |
| 0.29 Fast | 9,667,542 | 50.03% | 437.87 | 733.60 | 42.09 |
| 0.28 Deep | 9,643,472 | 49.91% | 80.90 | 84.44 | 227.78 |
| 0.29 Deep | 9,059,658 | 46.89% | 62.95 | 66.87 | 292.76 |
| 0.28 Balanced + phrases + shifts | 10,029,754 | 51.91% | 268.90 | 551.60 | 68.53 |
| 0.29 Balanced + meshes + phrases + shifts | 9,424,239 | 48.77% | 283.36 | 378.16 | 65.03 |
| TAR + Zstd 6 | 11,946,395 | 61.83% | 280.11 | 744.92 | 65.79 |
| TAR + Zstd 22 | 11,345,507 | 58.72% | 265.04 | 642.02 | 69.53 |
| TAR + XZ 9e | 10,154,372 | 52.55% | 50.40 | 54.39 | 365.60 |
| Zstd 6 | 11,953,547 | 61.86% | 527.07 | 756.45 | 34.96 |
| Zstd 22 | 11,346,045 | 58.72% | 486.50 | 647.82 | 37.88 |
| XZ 9e | 10,149,296 | 52.52% | 54.16 | 54.70 | 340.27 |

### Textures

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 24,774,128 | 96.85% | 460.48 | 758.11 | 52.98 |
| 0.29 Balanced | 24,697,630 | 96.55% | 507.67 | 1,031.78 | 48.05 |
| 0.28 Fast | 24,865,157 | 97.20% | 549.31 | 1,287.75 | 44.41 |
| 0.29 Fast | 24,865,157 | 97.20% | 552.81 | 1,293.45 | 44.13 |
| 0.28 Deep | 24,437,989 | 95.53% | 42.67 | 46.24 | 571.74 |
| 0.29 Deep | 23,854,903 | 93.25% | 26.58 | 27.76 | 917.94 |
| 0.28 Balanced + phrases + shifts | 24,774,128 | 96.85% | 448.99 | 742.03 | 54.33 |
| 0.29 Balanced + meshes + phrases + shifts | 24,697,630 | 96.55% | 511.52 | 1,015.31 | 47.69 |
| TAR + Zstd 6 | 25,180,699 | 98.44% | 460.46 | 1,292.99 | 52.98 |
| TAR + Zstd 22 | 24,956,611 | 97.56% | 425.07 | 1,091.11 | 57.39 |
| TAR + XZ 9e | 24,819,368 | 97.02% | 99.12 | 103.63 | 246.13 |
| Zstd 6 | 25,178,263 | 98.43% | 700.34 | 1,342.77 | 34.83 |
| Zstd 22 | 24,956,172 | 97.56% | 640.20 | 1,145.48 | 38.11 |
| XZ 9e | 24,819,832 | 97.03% | 96.23 | 101.90 | 253.51 |

### GLB folder

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 35,206,990 | 78.41% | 707.11 | 966.69 | 60.56 |
| 0.29 Balanced | 33,896,305 | 75.49% | 316.41 | 493.17 | 135.34 |
| 0.28 Fast | 35,188,705 | 78.37% | 533.85 | 991.02 | 80.22 |
| 0.29 Fast | 35,188,705 | 78.37% | 554.67 | 959.59 | 77.21 |
| 0.28 Deep | 34,171,754 | 76.10% | 44.53 | 40.09 | 961.69 |
| 0.29 Deep | 32,958,423 | 73.40% | 31.30 | 36.01 | 1,368.12 |
| 0.28 Balanced + phrases + shifts | 35,206,990 | 78.41% | 720.99 | 969.75 | 59.40 |
| 0.29 Balanced + meshes + phrases + shifts | 33,896,305 | 75.49% | 332.75 | 484.90 | 128.70 |
| TAR + Zstd 6 | 37,115,344 | 82.66% | 832.73 | 1,000.38 | 51.43 |
| TAR + Zstd 22 | 36,264,448 | 80.76% | 662.12 | 860.13 | 64.68 |
| TAR + XZ 9e | 35,003,612 | 77.95% | 79.21 | 78.44 | 540.61 |

Negative size changes mean smaller archives. Positive speed changes mean faster restoration. Treat small timing differences as inconclusive.

## Relative changes for Deep

| Input | Reference | Size change | File rate | Memory rate |
| --- | --- | ---: | ---: | ---: |
| Geometry | 0.28 Deep | -6.05% | -22.19% | -20.81% |
| Geometry | XZ 9e | -10.74% | +16.23% | +22.24% |
| Geometry | Zstd 22 | -20.15% | -87.06% | -89.68% |
| Textures | 0.28 Deep | -2.39% | -37.71% | -39.97% |
| Textures | XZ 9e | -3.89% | -72.38% | -72.76% |
| Textures | Zstd 22 | -4.41% | -95.85% | -97.58% |
| GLB folder | 0.28 Deep | -3.55% | -29.71% | -10.19% |
| GLB folder | TAR + XZ 9e | -5.84% | -60.49% | -54.09% |
| GLB folder | TAR + Zstd 22 | -9.12% | -95.27% | -95.81% |
| Pitch | 0.28 Deep | +0.00% | +3.58% | -3.53% |
| Pitch | XZ 9e | -8.60% | +39.56% | +90.10% |
| Pitch | Zstd 22 | -14.79% | -64.20% | -66.24% |
| Velocity | 0.28 Deep | +0.00% | -0.03% | +0.20% |
| Velocity | XZ 9e | -1.61% | -17.01% | +8.93% |
| Velocity | Zstd 22 | -12.25% | -70.66% | -76.25% |
| MIDI | 0.28 Deep | +0.00% | -0.36% | -1.34% |
| MIDI | XZ 9e | +0.01% | +2.43% | +4.72% |
| MIDI | Zstd 22 | -15.53% | -69.01% | -72.55% |
| Generated | 0.28 Deep | +0.00% | +0.85% | -2.67% |
| Generated | XZ 9e | -30.38% | +342.96% | +768.25% |
| Generated | Zstd 22 | -30.16% | -58.65% | -61.02% |
| Separate files | 0.28 Deep | +0.00% | -0.53% | -0.59% |
| Separate files | XZ 9e | -8.01% | +47.88% | +49.41% |
| Separate files | Zstd 22 | -11.54% | -57.80% | -64.60% |
| One bundle | 0.28 Deep | +0.00% | -2.80% | +0.74% |
| One bundle | TAR + XZ 9e | -6.31% | +168.10% | +48.33% |
| One bundle | TAR + Zstd 22 | -9.87% | -39.06% | -64.15% |
| Earlier texts | 0.28 Deep | +0.00% | -1.17% | +0.20% |
| Earlier texts | XZ 9e | -12.94% | +38.21% | +81.66% |
| Earlier texts | Zstd 22 | -14.49% | -63.26% | -65.96% |
| Histories | 0.28 Deep | +0.00% | +1.04% | -1.09% |
| Histories | TAR + XZ 9e | -23.96% | +27.08% | +19.31% |
| Histories | TAR + Zstd 22 | -26.88% | -19.18% | -64.21% |
| General | 0.28 Deep | +0.00% | +1.47% | +0.03% |
| General | TAR + XZ 9e | -10.63% | +231.37% | +46.81% |
| General | TAR + Zstd 22 | -13.28% | -4.26% | -67.69% |

## Seven individual GLBs and one folder

This table uses methods available in both settings, including separate TARs and a combined TAR. Changes are relative to separate archives. Rates are MiB/s. A folder can change both sharing and startup costs.

| Method | Separate B | Folder B | Δ | Files each | Files folder | Δ | Memory each | Memory folder | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 34,794,050 | 35,206,990 | +1.19% | 351.60 | 707.11 | +101.11% | 651.78 | 966.69 | +48.32% |
| 0.29 Balanced | 34,121,869 | 33,896,305 | -0.66% | 379.56 | 316.41 | -16.64% | 580.16 | 493.17 | -14.99% |
| 0.28 Fast | 34,959,412 | 35,188,705 | +0.66% | 402.41 | 533.85 | +32.66% | 1,010.88 | 991.02 | -1.96% |
| 0.29 Fast | 34,532,699 | 35,188,705 | +1.90% | 496.70 | 554.67 | +11.67% | 973.69 | 959.59 | -1.45% |
| 0.28 Deep | 34,081,461 | 34,171,754 | +0.26% | 53.56 | 44.53 | -16.86% | 57.42 | 40.09 | -30.17% |
| 0.29 Deep | 32,914,561 | 32,958,423 | +0.13% | 35.37 | 31.30 | -11.51% | 37.10 | 36.01 | -2.92% |
| 0.28 Balanced + phrases + shifts | 34,803,882 | 35,206,990 | +1.16% | 348.54 | 720.99 | +106.86% | 646.05 | 969.75 | +50.10% |
| 0.29 Balanced + meshes + phrases + shifts | 34,121,869 | 33,896,305 | -0.66% | 379.89 | 332.75 | -12.41% | 588.58 | 484.90 | -17.61% |
| TAR + Zstd 6 | 37,127,094 | 37,115,344 | -0.03% | 360.56 | 832.73 | +130.95% | 982.06 | 1,000.38 | +1.86% |
| TAR + Zstd 22 | 36,302,118 | 36,264,448 | -0.10% | 337.40 | 662.12 | +96.24% | 838.67 | 860.13 | +2.56% |
| TAR + XZ 9e | 34,973,740 | 35,003,612 | +0.09% | 70.00 | 79.21 | +13.16% | 74.58 | 78.44 | +5.17% |

## When the encoder used geometry

The writer can rank indices, tabulate repeated records and visit vertices in triangle order. Layouts count trials. Arrays count selected transforms. Group savings use the previous candidate in that group. Use the version comparison above for changes in whole archive sizes.

| Suite | Method | Tried groups | Chosen groups | Layouts tried | Arrays | Ranked | Tables | Walks | Covered B | Group savings B |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Geometry | 0.29 Deep | 4 | 4 | 6 | 38 | 23 | 13 | 18 | 12,821,482 | 782,906 |
| Geometry | 0.29 Balanced | 4 | 4 | 6 | 37 | 21 | 13 | 12 | 12,018,070 | 688,442 |
| Geometry | 0.29 Fast | 4 | 3 | 6 | 22 | 16 | 10 | 7 | 8,897,814 | 664,964 |
| Geometry | 0.29 Balanced + meshes + phrases + shifts | 4 | 4 | 6 | 37 | 21 | 13 | 12 | 12,018,070 | 688,442 |
| Textures | 0.29 Deep | 3 | 3 | 6 | 29 | 6 | 0 | 20 | 1,414,624 | 583,086 |
| Textures | 0.29 Balanced | 3 | 3 | 4 | 26 | 6 | 0 | 6 | 1,347,232 | 76,498 |
| Textures | 0.29 Fast | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Textures | 0.29 Balanced + meshes + phrases + shifts | 3 | 3 | 4 | 26 | 6 | 0 | 6 | 1,347,232 | 76,498 |
| GLB folder | 0.29 Deep | 1 | 1 | 2 | 67 | 29 | 13 | 38 | 14,236,106 | 1,318,967 |
| GLB folder | 0.29 Balanced | 1 | 1 | 1 | 67 | 29 | 13 | 38 | 14,236,106 | 849,251 |
| GLB folder | 0.29 Fast | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| GLB folder | 0.29 Balanced + meshes + phrases + shifts | 1 | 1 | 1 | 67 | 29 | 13 | 38 | 14,236,106 | 849,251 |

## Wins on new inputs

Each file or folder counts once in its own comparison. Ties are excluded from wins. The three measures are size, file restoration speed and memory restoration speed.

| Suite | ACA | Reference | Smaller | Faster files | Faster memory | Size + files | Size + memory | All three |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Geometry | 0.29 Deep | 0.28 Deep | 4/4 | 3/4 | 3/4 | 3/4 | 3/4 | 3/4 |
| Geometry | 0.29 Deep | XZ 9e | 4/4 | 3/4 | 4/4 | 3/4 | 4/4 | 3/4 |
| Geometry | 0.29 Deep | Zstd 22 | 4/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| Geometry | 0.29 Deep | Zstd 6 | 4/4 | 0/4 | 0/4 | 0/4 | 0/4 | 0/4 |
| Geometry | 0.29 Balanced | 0.28 Balanced | 4/4 | 3/4 | 3/4 | 3/4 | 3/4 | 3/4 |
| Geometry | 0.29 Balanced | XZ 9e | 3/4 | 4/4 | 4/4 | 3/4 | 3/4 | 3/4 |
| Geometry | 0.29 Balanced | Zstd 22 | 4/4 | 0/4 | 2/4 | 0/4 | 2/4 | 0/4 |
| Geometry | 0.29 Balanced | Zstd 6 | 4/4 | 0/4 | 1/4 | 0/4 | 1/4 | 0/4 |
| Geometry | 0.29 Fast | 0.28 Fast | 3/4 | 3/4 | 0/4 | 2/4 | 0/4 | 0/4 |
| Geometry | 0.29 Fast | XZ 9e | 2/4 | 4/4 | 4/4 | 2/4 | 2/4 | 2/4 |
| Geometry | 0.29 Fast | Zstd 22 | 3/4 | 0/4 | 4/4 | 0/4 | 3/4 | 0/4 |
| Geometry | 0.29 Fast | Zstd 6 | 4/4 | 0/4 | 2/4 | 0/4 | 2/4 | 0/4 |
| Geometry | 0.29 Balanced + meshes + phrases + shifts | 0.28 Balanced + phrases + shifts | 4/4 | 3/4 | 3/4 | 3/4 | 3/4 | 3/4 |
| Geometry | 0.29 Balanced + meshes + phrases + shifts | XZ 9e | 3/4 | 4/4 | 4/4 | 3/4 | 3/4 | 3/4 |
| Geometry | 0.29 Balanced + meshes + phrases + shifts | Zstd 22 | 4/4 | 0/4 | 2/4 | 0/4 | 2/4 | 0/4 |
| Geometry | 0.29 Balanced + meshes + phrases + shifts | Zstd 6 | 4/4 | 0/4 | 1/4 | 0/4 | 1/4 | 0/4 |
| Textures | 0.29 Deep | 0.28 Deep | 3/3 | 2/3 | 1/3 | 2/3 | 1/3 | 1/3 |
| Textures | 0.29 Deep | XZ 9e | 3/3 | 1/3 | 1/3 | 1/3 | 1/3 | 1/3 |
| Textures | 0.29 Deep | Zstd 22 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Textures | 0.29 Deep | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Textures | 0.29 Balanced | 0.28 Balanced | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Textures | 0.29 Balanced | XZ 9e | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Textures | 0.29 Balanced | Zstd 22 | 3/3 | 0/3 | 1/3 | 0/3 | 1/3 | 0/3 |
| Textures | 0.29 Balanced | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| Textures | 0.29 Fast | 0.28 Fast | 0/3 | 2/3 | 2/3 | 0/3 | 0/3 | 0/3 |
| Textures | 0.29 Fast | XZ 9e | 2/3 | 3/3 | 3/3 | 2/3 | 2/3 | 2/3 |
| Textures | 0.29 Fast | Zstd 22 | 1/3 | 0/3 | 3/3 | 0/3 | 1/3 | 0/3 |
| Textures | 0.29 Fast | Zstd 6 | 3/3 | 0/3 | 1/3 | 0/3 | 1/3 | 0/3 |
| Textures | 0.29 Balanced + meshes + phrases + shifts | 0.28 Balanced + phrases + shifts | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Textures | 0.29 Balanced + meshes + phrases + shifts | XZ 9e | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| Textures | 0.29 Balanced + meshes + phrases + shifts | Zstd 22 | 3/3 | 0/3 | 1/3 | 0/3 | 1/3 | 0/3 |
| Textures | 0.29 Balanced + meshes + phrases + shifts | Zstd 6 | 3/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| GLB folder | 0.29 Deep | 0.28 Deep | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Deep | TAR + XZ 9e | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Deep | TAR + Zstd 22 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Deep | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Balanced | 0.28 Balanced | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Balanced | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| GLB folder | 0.29 Balanced | TAR + Zstd 22 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Balanced | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Fast | 0.28 Fast | 0/1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Fast | TAR + XZ 9e | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Fast | TAR + Zstd 22 | 1/1 | 0/1 | 1/1 | 0/1 | 1/1 | 0/1 |
| GLB folder | 0.29 Fast | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Balanced + meshes + phrases + shifts | 0.28 Balanced + phrases + shifts | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Balanced + meshes + phrases + shifts | TAR + XZ 9e | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| GLB folder | 0.29 Balanced + meshes + phrases + shifts | TAR + Zstd 22 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| GLB folder | 0.29 Balanced + meshes + phrases + shifts | TAR + Zstd 6 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |

## Geometry

Logical input 19,322,856 B

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| IORTestGrid | 2,628,524 | 58,879 | 34,387 | 58,856 | -41.57% | 430.32 | 404.94 | 1,026.90 | 503.45 |
| TransmissionOrderTest | 2,312,512 | 741,587 | 653,816 | 744,124 | -12.14% | 68.22 | 72.35 | 78.64 | 72.44 |
| ScatteringSkull | 8,959,408 | 5,035,476 | 4,723,975 | 5,538,888 | -14.71% | 52.01 | 42.87 | 53.85 | 43.50 |
| ToyCar | 5,422,412 | 3,807,530 | 3,647,480 | 3,807,428 | -4.20% | 57.25 | 49.58 | 59.84 | 49.24 |

## Textures

Logical input 25,580,492 B

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SheenChair | 4,125,648 | 3,557,944 | 3,483,785 | 3,610,404 | -3.51% | 103.72 | 93.82 | 118.20 | 103.14 |
| WaterBottle | 8,966,700 | 8,791,211 | 8,290,832 | 8,795,584 | -5.74% | 22.65 | 69.47 | 23.77 | 70.56 |
| BarramundiFish | 12,488,144 | 12,088,834 | 12,080,286 | 12,413,844 | -2.69% | 23.70 | 134.60 | 24.52 | 148.77 |

## GLB folder

Logical input 44,903,348 B

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Seven GLBs | 44,903,348 | 34,171,754 | 32,958,423 | 35,003,612 | -5.84% | 31.30 | 79.21 | 36.01 | 78.44 |

## Pitch

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 772,215 | 29.98% | 183.69 | 500.64 | 13.37 |
| 0.29 Balanced | 772,215 | 29.98% | 182.34 | 507.54 | 13.47 |
| 0.28 Fast | 772,215 | 29.98% | 185.33 | 510.05 | 13.26 |
| 0.29 Fast | 772,215 | 29.98% | 185.82 | 511.59 | 13.22 |
| 0.28 Deep | 657,603 | 25.53% | 101.85 | 169.87 | 24.12 |
| 0.29 Deep | 657,603 | 25.53% | 105.50 | 163.87 | 23.29 |
| 0.28 Balanced + phrases + shifts | 662,820 | 25.73% | 115.54 | 196.78 | 21.26 |
| 0.29 Balanced + meshes + phrases + shifts | 662,820 | 25.73% | 111.61 | 196.37 | 22.01 |
| TAR + Zstd 6 | 847,219 | 32.89% | 69.62 | 593.28 | 35.29 |
| TAR + Zstd 22 | 771,630 | 29.95% | 69.18 | 488.16 | 35.51 |
| TAR + XZ 9e | 719,836 | 27.94% | 42.76 | 85.73 | 57.45 |
| Zstd 6 | 846,743 | 32.87% | 316.26 | 579.50 | 7.77 |
| Zstd 22 | 771,767 | 29.96% | 294.70 | 485.42 | 8.34 |
| XZ 9e | 719,480 | 27.93% | 75.60 | 86.20 | 32.50 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 72,573 | 72,573 | 76,460 | -5.08% | 62.06 | 64.64 | 172.34 | 83.84 |
| validation | 226,912 | 63,103 | 63,103 | 63,588 | -0.76% | 42.81 | 58.50 | 90.08 | 79.58 |
| train | 2,069,678 | 521,927 | 521,927 | 579,432 | -9.92% | 141.61 | 79.99 | 178.74 | 87.33 |

## Velocity

Logical input 2,576,031 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 394,738 | 15.32% | 193.37 | 496.09 | 12.70 |
| 0.29 Balanced | 394,738 | 15.32% | 190.11 | 512.40 | 12.92 |
| 0.28 Fast | 398,380 | 15.46% | 209.29 | 684.14 | 11.74 |
| 0.29 Fast | 398,380 | 15.46% | 205.77 | 660.83 | 11.94 |
| 0.28 Deep | 349,155 | 13.55% | 101.41 | 161.02 | 24.22 |
| 0.29 Deep | 349,155 | 13.55% | 101.38 | 161.34 | 24.23 |
| 0.28 Balanced + phrases + shifts | 369,138 | 14.33% | 136.22 | 272.69 | 18.03 |
| 0.29 Balanced + meshes + phrases + shifts | 369,138 | 14.33% | 135.15 | 256.74 | 18.18 |
| TAR + Zstd 6 | 435,308 | 16.90% | 71.06 | 703.02 | 34.57 |
| TAR + Zstd 22 | 397,832 | 15.44% | 70.59 | 666.80 | 34.80 |
| TAR + XZ 9e | 354,556 | 13.76% | 52.24 | 146.19 | 47.02 |
| Zstd 6 | 435,585 | 16.91% | 363.88 | 717.85 | 6.75 |
| Zstd 22 | 397,920 | 15.45% | 345.57 | 679.43 | 7.11 |
| XZ 9e | 354,856 | 13.78% | 122.16 | 148.11 | 20.11 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 279,441 | 35,232 | 35,232 | 35,136 | +0.27% | 63.05 | 99.14 | 162.51 | 153.21 |
| validation | 226,912 | 29,707 | 29,707 | 29,964 | -0.86% | 56.02 | 87.66 | 163.20 | 151.02 |
| train | 2,069,678 | 284,216 | 284,216 | 289,756 | -1.91% | 122.27 | 131.99 | 160.98 | 147.13 |

## MIDI

Logical input 22,743,771 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 3,805,844 | 16.73% | 126.83 | 140.40 | 171.01 |
| 0.29 Balanced | 3,805,844 | 16.73% | 125.87 | 137.22 | 172.32 |
| 0.28 Fast | 4,505,789 | 19.81% | 371.29 | 515.28 | 58.42 |
| 0.29 Fast | 4,506,511 | 19.81% | 385.38 | 520.45 | 56.28 |
| 0.28 Deep | 3,805,844 | 16.73% | 126.32 | 139.08 | 171.71 |
| 0.29 Deep | 3,805,844 | 16.73% | 125.86 | 137.22 | 172.34 |
| 0.28 Balanced + phrases + shifts | 3,805,844 | 16.73% | 124.07 | 139.14 | 174.83 |
| 0.29 Balanced + meshes + phrases + shifts | 3,805,844 | 16.73% | 123.93 | 139.78 | 175.02 |
| TAR + Zstd 6 | 5,600,004 | 24.62% | 360.77 | 585.12 | 60.12 |
| TAR + Zstd 22 | 4,504,876 | 19.81% | 311.91 | 498.10 | 69.54 |
| TAR + XZ 9e | 3,806,152 | 16.73% | 115.95 | 128.70 | 187.07 |
| Zstd 6 | 5,600,256 | 24.62% | 477.59 | 582.49 | 45.42 |
| Zstd 22 | 4,505,294 | 19.81% | 406.07 | 499.89 | 53.42 |
| XZ 9e | 3,805,524 | 16.73% | 122.87 | 131.03 | 176.52 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| test | 2,310,707 | 380,370 | 380,370 | 380,276 | +0.02% | 113.26 | 117.90 | 142.26 | 131.69 |
| validation | 2,102,396 | 357,584 | 357,584 | 357,484 | +0.03% | 112.76 | 117.37 | 137.62 | 126.60 |
| train | 18,330,668 | 3,067,890 | 3,067,890 | 3,067,764 | +0.00% | 129.39 | 124.20 | 136.56 | 131.48 |

## Generated

Logical input 4,194,304 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 3,083,027 | 73.51% | 230.29 | 817.34 | 17.37 |
| 0.29 Balanced | 3,083,027 | 73.51% | 233.11 | 826.77 | 17.16 |
| 0.28 Fast | 3,523,289 | 84.00% | 250.28 | 1,045.51 | 15.98 |
| 0.29 Fast | 3,523,289 | 84.00% | 251.16 | 1,091.41 | 15.93 |
| 0.28 Deep | 2,460,408 | 58.66% | 177.40 | 386.70 | 22.55 |
| 0.29 Deep | 2,460,408 | 58.66% | 178.90 | 376.39 | 22.36 |
| 0.28 Balanced + phrases + shifts | 2,461,137 | 58.68% | 181.66 | 392.01 | 22.02 |
| 0.29 Balanced + meshes + phrases + shifts | 2,461,137 | 58.68% | 178.66 | 385.72 | 22.39 |
| TAR + Zstd 6 | 3,661,334 | 87.29% | 87.54 | 1,087.70 | 45.69 |
| TAR + Zstd 22 | 3,523,785 | 84.01% | 87.97 | 966.11 | 45.47 |
| TAR + XZ 9e | 3,536,240 | 84.31% | 29.68 | 42.04 | 134.79 |
| Zstd 6 | 3,665,102 | 87.38% | 447.53 | 1,066.52 | 8.94 |
| Zstd 22 | 3,522,759 | 83.99% | 432.66 | 965.51 | 9.25 |
| XZ 9e | 3,534,128 | 84.26% | 40.39 | 43.35 | 99.04 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed offsets | 1,048,576 | 69,776 | 69,776 | 790,348 | -91.17% | 241.03 | 33.30 | 673.36 | 35.32 |
| Perturbed offsets | 1,048,576 | 555,148 | 555,148 | 890,896 | -37.69% | 100.57 | 30.60 | 149.01 | 33.07 |
| 64 random symbols | 1,048,576 | 786,763 | 786,763 | 804,196 | -2.17% | 201.25 | 29.47 | 503.75 | 30.48 |
| 256 random symbols | 1,048,576 | 1,048,721 | 1,048,721 | 1,048,688 | +0.00% | 303.31 | 416.60 | 2,240.65 | 1,099.75 |

## Separate files

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 37,597,218 | 17.93% | 358.49 | 444.51 | 557.90 |
| 0.29 Balanced | 37,597,218 | 17.93% | 364.88 | 442.95 | 548.12 |
| 0.28 Fast | 38,710,301 | 18.46% | 359.85 | 445.58 | 555.79 |
| 0.29 Fast | 38,710,301 | 18.46% | 354.14 | 443.32 | 564.75 |
| 0.28 Deep | 34,705,838 | 16.55% | 202.94 | 225.68 | 985.52 |
| 0.29 Deep | 34,705,838 | 16.55% | 201.87 | 224.35 | 990.75 |
| 0.28 Balanced + phrases + shifts | 35,156,134 | 16.76% | 221.22 | 247.93 | 904.08 |
| 0.29 Balanced + meshes + phrases + shifts | 35,156,134 | 16.76% | 221.41 | 249.85 | 903.31 |
| TAR + Zstd 6 | 48,300,141 | 23.03% | 710.17 | 678.80 | 281.62 |
| TAR + Zstd 22 | 39,236,688 | 18.71% | 631.55 | 634.47 | 316.68 |
| TAR + XZ 9e | 37,726,896 | 17.99% | 156.76 | 149.99 | 1,275.83 |
| Zstd 6 | 48,297,708 | 23.03% | 498.57 | 686.49 | 401.15 |
| Zstd 22 | 39,234,414 | 18.71% | 478.36 | 633.75 | 418.10 |
| XZ 9e | 37,727,844 | 17.99% | 136.51 | 150.16 | 1,465.13 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 52,428,800 | 9,065,172 | 9,065,172 | 10,450,292 | -13.25% | 238.32 | 148.53 | 258.36 | 161.24 |
| Source code | 52,428,800 | 7,847,880 | 7,847,880 | 8,372,116 | -6.26% | 223.56 | 144.19 | 252.12 | 166.41 |
| DBLP XML | 52,428,800 | 5,017,947 | 5,017,947 | 5,610,332 | -10.56% | 266.73 | 217.52 | 311.96 | 246.42 |
| Pitch values | 52,428,800 | 12,774,839 | 12,774,839 | 13,295,104 | -3.91% | 135.19 | 90.60 | 147.35 | 96.44 |

## One bundle

Logical input 209,715,200 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 38,464,067 | 18.34% | 602.04 | 472.74 | 332.20 |
| 0.29 Balanced | 38,464,067 | 18.34% | 607.08 | 476.30 | 329.45 |
| 0.28 Fast | 38,587,261 | 18.40% | 744.08 | 434.78 | 268.79 |
| 0.29 Fast | 38,587,261 | 18.40% | 756.59 | 435.75 | 264.35 |
| 0.28 Deep | 35,337,265 | 16.85% | 444.44 | 225.27 | 450.00 |
| 0.29 Deep | 35,337,265 | 16.85% | 432.00 | 226.94 | 462.97 |
| 0.28 Balanced + phrases + shifts | 35,785,488 | 17.06% | 460.75 | 245.31 | 434.07 |
| 0.29 Balanced + meshes + phrases + shifts | 35,785,488 | 17.06% | 465.29 | 245.39 | 429.84 |
| TAR + Zstd 6 | 48,296,108 | 23.03% | 782.34 | 690.40 | 255.64 |
| TAR + Zstd 22 | 39,205,740 | 18.69% | 708.86 | 632.97 | 282.14 |
| TAR + XZ 9e | 37,715,484 | 17.98% | 161.13 | 153.00 | 1,241.21 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Four-file bundle | 209,715,200 | 35,337,265 | 35,337,265 | 37,715,484 | -6.31% | 432.00 | 161.13 | 226.94 | 153.00 |

### Separate archives and a bundle of the same four files

Bundling changes both shared history and startup costs. The separate totals are the reference.

| Method | Separate B | Bundle B | Δ | Files each | Files bundle | Δ | Memory each | Memory bundle | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 37,597,218 | 38,464,067 | +2.31% | 358.49 | 602.04 | +67.94% | 444.51 | 472.74 | +6.35% |
| 0.29 Balanced | 37,597,218 | 38,464,067 | +2.31% | 364.88 | 607.08 | +66.38% | 442.95 | 476.30 | +7.53% |
| 0.28 Fast | 38,710,301 | 38,587,261 | -0.32% | 359.85 | 744.08 | +106.77% | 445.58 | 434.78 | -2.42% |
| 0.29 Fast | 38,710,301 | 38,587,261 | -0.32% | 354.14 | 756.59 | +113.64% | 443.32 | 435.75 | -1.71% |
| 0.28 Deep | 34,705,838 | 35,337,265 | +1.82% | 202.94 | 444.44 | +119.00% | 225.68 | 225.27 | -0.18% |
| 0.29 Deep | 34,705,838 | 35,337,265 | +1.82% | 201.87 | 432.00 | +114.00% | 224.35 | 226.94 | +1.15% |
| 0.28 Balanced + phrases + shifts | 35,156,134 | 35,785,488 | +1.79% | 221.22 | 460.75 | +108.28% | 247.93 | 245.31 | -1.06% |
| 0.29 Balanced + meshes + phrases + shifts | 35,156,134 | 35,785,488 | +1.79% | 221.41 | 465.29 | +110.15% | 249.85 | 245.39 | -1.79% |
| TAR + Zstd 6 | 48,300,141 | 48,296,108 | -0.01% | 710.17 | 782.34 | +10.16% | 678.80 | 690.40 | +1.71% |
| TAR + Zstd 22 | 39,236,688 | 39,205,740 | -0.08% | 631.55 | 708.86 | +12.24% | 634.47 | 632.97 | -0.24% |
| TAR + XZ 9e | 37,726,896 | 37,715,484 | -0.03% | 156.76 | 161.13 | +2.79% | 149.99 | 153.00 | +2.01% |

## Earlier texts

Logical input 14,541,373 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 3,584,520 | 24.65% | 228.31 | 463.15 | 60.74 |
| 0.29 Balanced | 3,584,520 | 24.65% | 230.25 | 468.33 | 60.23 |
| 0.28 Fast | 3,709,074 | 25.51% | 231.07 | 461.64 | 60.02 |
| 0.29 Fast | 3,787,859 | 26.05% | 229.34 | 471.01 | 60.47 |
| 0.28 Deep | 3,329,280 | 22.90% | 148.41 | 218.90 | 93.44 |
| 0.29 Deep | 3,329,280 | 22.90% | 146.68 | 219.35 | 94.54 |
| 0.28 Balanced + phrases + shifts | 3,462,632 | 23.81% | 194.31 | 335.49 | 71.37 |
| 0.29 Balanced + meshes + phrases + shifts | 3,462,632 | 23.81% | 193.16 | 342.60 | 71.79 |
| TAR + Zstd 6 | 4,488,979 | 30.87% | 107.69 | 631.68 | 128.77 |
| TAR + Zstd 22 | 3,894,071 | 26.78% | 112.61 | 640.78 | 123.14 |
| TAR + XZ 9e | 3,825,280 | 26.31% | 65.67 | 120.18 | 211.17 |
| Zstd 6 | 4,487,753 | 30.86% | 395.13 | 650.87 | 35.10 |
| Zstd 22 | 3,893,571 | 26.78% | 399.25 | 644.35 | 34.73 |
| XZ 9e | 3,824,020 | 26.30% | 106.12 | 120.75 | 130.67 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Korean KAIST | 2,698,954 | 606,634 | 606,634 | 710,696 | -14.64% | 178.36 | 111.67 | 226.30 | 124.75 |
| Korean GSD | 496,817 | 151,206 | 151,206 | 174,704 | -13.45% | 96.42 | 75.86 | 233.70 | 93.36 |
| Japanese GSD | 809,626 | 233,408 | 233,408 | 271,444 | -14.01% | 130.10 | 83.50 | 274.06 | 95.58 |
| Chinese GSD | 446,122 | 167,859 | 167,859 | 190,324 | -11.80% | 91.05 | 61.28 | 235.28 | 74.74 |
| Russian GSD | 813,539 | 173,606 | 173,606 | 194,616 | -10.80% | 150.08 | 106.74 | 305.04 | 128.16 |
| English EWT | 1,008,492 | 291,095 | 291,095 | 326,360 | -10.81% | 110.44 | 84.70 | 172.00 | 97.04 |
| German GSD | 1,614,383 | 503,339 | 503,339 | 545,164 | -7.67% | 116.44 | 90.37 | 147.67 | 100.12 |
| Vietnamese VTB | 132,648 | 36,322 | 36,322 | 40,180 | -9.60% | 37.58 | 56.40 | 178.98 | 99.10 |
| bible.txt | 4,047,392 | 737,126 | 737,126 | 885,680 | -16.77% | 194.75 | 134.03 | 257.67 | 145.80 |
| world192.txt | 2,473,400 | 428,685 | 428,685 | 484,852 | -11.58% | 164.88 | 127.58 | 215.45 | 144.93 |

## Histories

Logical input 65,801,445 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 3,686,060 | 5.60% | 289.68 | 630.62 | 216.63 |
| 0.29 Balanced | 3,684,900 | 5.60% | 284.23 | 617.84 | 220.78 |
| 0.28 Fast | 4,753,305 | 7.22% | 270.46 | 523.63 | 232.02 |
| 0.29 Fast | 4,753,305 | 7.22% | 257.03 | 525.68 | 244.14 |
| 0.28 Deep | 3,481,816 | 5.29% | 229.84 | 403.05 | 273.03 |
| 0.29 Deep | 3,481,816 | 5.29% | 232.23 | 398.67 | 270.23 |
| 0.28 Balanced + phrases + shifts | 3,626,586 | 5.51% | 280.87 | 565.63 | 223.43 |
| 0.29 Balanced + meshes + phrases + shifts | 3,626,586 | 5.51% | 279.49 | 562.71 | 224.53 |
| TAR + Zstd 6 | 12,767,016 | 19.40% | 260.30 | 787.98 | 241.08 |
| TAR + Zstd 22 | 4,761,945 | 7.24% | 287.34 | 1,113.78 | 218.39 |
| TAR + XZ 9e | 4,578,764 | 6.96% | 182.74 | 334.15 | 343.40 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SQLite C | 42,884,251 | 1,844,738 | 1,844,738 | 1,919,584 | -3.90% | 350.12 | 426.09 | 508.80 | 460.96 |
| CLDR JSON | 6,572,682 | 132,672 | 132,672 | 138,372 | -4.12% | 134.70 | 83.12 | 508.75 | 572.32 |
| ICU resources | 3,279,984 | 365,499 | 365,499 | 366,764 | -0.34% | 103.15 | 62.81 | 204.69 | 181.87 |
| UnicodeData | 7,901,059 | 179,174 | 179,174 | 185,092 | -3.20% | 382.55 | 299.77 | 642.30 | 537.05 |
| Time zone text | 3,360,164 | 229,214 | 229,214 | 237,752 | -3.59% | 146.62 | 86.19 | 439.17 | 315.81 |
| Time zone .tar.gz | 1,803,305 | 730,519 | 730,519 | 1,731,200 | -57.80% | 49.13 | 28.71 | 56.58 | 36.79 |

### Excluding the gzip distribution

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 2,906,185 | 4.54% | 299.71 | 660.65 | 203.64 |
| 0.29 Balanced | 2,905,025 | 4.54% | 293.71 | 646.88 | 207.80 |
| 0.28 Fast | 3,020,464 | 4.72% | 271.15 | 514.56 | 225.09 |
| 0.29 Fast | 3,020,464 | 4.72% | 257.33 | 516.71 | 237.18 |
| 0.28 Deep | 2,751,297 | 4.30% | 257.23 | 484.35 | 237.27 |
| 0.29 Deep | 2,751,297 | 4.30% | 259.47 | 480.53 | 235.22 |
| 0.28 Balanced + phrases + shifts | 2,846,711 | 4.45% | 291.22 | 589.46 | 209.58 |
| 0.29 Balanced + meshes + phrases + shifts | 2,846,711 | 4.45% | 287.91 | 584.75 | 211.99 |
| TAR + Zstd 6 | 10,963,352 | 17.13% | 269.30 | 777.37 | 226.64 |
| TAR + Zstd 22 | 3,029,080 | 4.73% | 299.03 | 1,110.73 | 204.10 |
| TAR + XZ 9e | 2,847,564 | 4.45% | 215.28 | 432.70 | 283.51 |

## General

Logical input 1,297,263,073 B

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 256,735,219 | 19.79% | 630.64 | 368.02 | 1,961.77 |
| 0.29 Balanced | 256,742,164 | 19.79% | 612.18 | 372.26 | 2,020.93 |
| 0.28 Fast | 259,877,715 | 20.03% | 675.40 | 434.14 | 1,831.76 |
| 0.29 Fast | 259,877,174 | 20.03% | 681.72 | 433.43 | 1,814.76 |
| 0.28 Deep | 241,221,178 | 18.59% | 401.03 | 198.92 | 3,084.99 |
| 0.29 Deep | 241,221,178 | 18.59% | 406.91 | 198.98 | 3,040.36 |
| 0.28 Balanced + phrases + shifts | 245,938,603 | 18.96% | 491.59 | 265.14 | 2,516.68 |
| 0.29 Balanced + meshes + phrases + shifts | 245,938,603 | 18.96% | 494.87 | 265.66 | 2,500.00 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 438.82 | 688.16 | 2,819.27 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 425.00 | 615.88 | 2,910.96 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 122.80 | 135.53 | 10,074.75 |

Per-case speeds are MiB/s. Size changes use XZ 9e as the reference.

| Case | Input B | 0.28 Deep B | 0.29 Deep B | TAR + XZ 9e B | Size vs XZ | Deep files | XZ files | Deep memory | XZ memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1,000,000,000 | 189,638,859 | 189,638,859 | 211,773,576 | -10.45% | 508.18 | 138.62 | 215.95 | 136.35 |
| Silesia | 211,938,580 | 46,157,324 | 46,157,324 | 48,408,536 | -4.65% | 341.03 | 123.22 | 133.49 | 117.97 |
| SQLite | 25,710,592 | 1,960,877 | 1,960,877 | 5,758,284 | -65.95% | 431.16 | 99.81 | 210.01 | 98.66 |
| CPython | 26,921,242 | 3,069,973 | 3,069,973 | 3,429,892 | -10.49% | 145.46 | 53.68 | 219.85 | 203.06 |
| CLDR | 32,692,659 | 394,145 | 394,145 | 539,856 | -26.99% | 92.33 | 37.53 | 578.64 | 680.57 |

### Excluding enwik9

| Method | Stored bytes | Of input | Files MiB/s | Memory MiB/s | Files ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 53,564,402 | 18.02% | 354.12 | 297.27 | 800.55 |
| 0.29 Balanced | 53,571,347 | 18.02% | 343.18 | 301.09 | 826.08 |
| 0.28 Fast | 55,467,678 | 18.66% | 422.74 | 587.68 | 670.61 |
| 0.29 Fast | 55,467,137 | 18.66% | 408.29 | 584.76 | 694.34 |
| 0.28 Deep | 51,582,319 | 17.35% | 236.94 | 156.86 | 1,196.45 |
| 0.29 Deep | 51,582,319 | 17.35% | 243.61 | 157.36 | 1,163.74 |
| 0.28 Balanced + phrases + shifts | 52,746,013 | 17.74% | 337.32 | 276.77 | 840.44 |
| 0.29 Balanced + meshes + phrases + shifts | 52,746,013 | 17.74% | 348.05 | 278.15 | 814.51 |
| TAR + Zstd 6 | 76,229,728 | 25.64% | 189.38 | 743.31 | 1,496.98 |
| TAR + Zstd 22 | 64,481,803 | 21.69% | 184.07 | 696.99 | 1,540.09 |
| TAR + XZ 9e | 58,136,568 | 19.56% | 88.73 | 132.84 | 3,194.93 |

## Measurement and verification

**Benchmark correction**. The bundle TAR exceeds the 128 MiB ACA frame limit. The Zstd 6 and 22 memory controls use the existing standalone large-TAR decoder. The JSON records the two driver hashes in `frozen.control_correction`. The inputs, compressors and archives are unchanged.

**File restoration** covers reading, decoding, checking and writing. ACA uses up to four group workers with a 512 MiB scheduling target. Direct XZ and Zstd baselines read the stream, check SHA-256 and write the file in process. TAR timings include bsdtar startup. Directory creation and startup can dominate small cases.

**Memory restoration** decodes preloaded data with one worker and SHA-256, with no writes. ACA expands unique groups and external references. TAR includes headers and padding. Direct streams yield just the input bytes. See `decoded_bytes` in the JSON for expanded amounts. Rates use the logical size of the inputs, including duplicated bytes.

**Aggregation** divides input MiB by the sum of per-case median restore times. Order rotates across nine rounds on each suite except the general corpora, which use five. Size and speed come from the same archive. Relative changes use the reference value as denominator. Small timing differences are sensitive to load and cache state.

**Verification** covers 5,351 file trials and 5,351 memory trials, plus 756 same-archive trials in each mode. Each run rechecks file sizes and SHA-256 outside the timer. Compatibility controls read 188 archives from 0.28 with the new extension and 188 from 0.29 without ACA kernels.

**Environment** was Windows 11, AMD Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. Each ACA release used its matching extended build. The run used no external AI or trained model.

SHA-256 of the pre-download protocol including 125 component hashes `cdf7d07fc1c080ff92c639ae817e360f9ccb18c57f491c5d4045eb06567b0bbf`

SHA-256 including build identities, the input hash module and measurement settings `386d8fa3b6f0b6b215394aad108a7a54a9703c69e357aa2360aede2927004846`

## Comparing readers on the same bytes

Both readers restore the very same 0.28 Balanced archive. This isolates the cost of reading existing data. Rates are in MiB/s, with changes relative to 0.28.

| Suite | Stored B | 0.28 files | 0.29 files | Δ | 0.28 memory | 0.29 memory | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Geometry | 10,019,922 | 274.28 | 271.89 | -0.87% | 571.07 | 566.29 | -0.84% |
| Textures | 24,774,128 | 534.52 | 538.25 | +0.70% | 864.38 | 852.23 | -1.41% |
| GLB folder | 35,206,990 | 769.42 | 765.80 | -0.47% | 1,008.21 | 1,011.10 | +0.29% |
| Pitch | 772,215 | 193.90 | 195.44 | +0.79% | 509.48 | 528.31 | +3.70% |
| Velocity | 394,738 | 197.38 | 196.38 | -0.51% | 511.68 | 525.41 | +2.68% |
| MIDI | 3,805,844 | 128.11 | 129.08 | +0.76% | 139.46 | 140.55 | +0.78% |
| Generated | 3,083,027 | 250.31 | 246.69 | -1.45% | 894.45 | 884.94 | -1.06% |
| Separate files | 37,597,218 | 365.62 | 368.51 | +0.79% | 451.68 | 453.35 | +0.37% |
| One bundle | 38,464,067 | 606.17 | 606.25 | +0.01% | 481.08 | 483.25 | +0.45% |
| Earlier texts | 3,584,520 | 236.63 | 234.36 | -0.96% | 458.42 | 456.93 | -0.33% |
| Histories | 3,686,060 | 286.96 | 289.09 | +0.74% | 634.21 | 636.75 | +0.40% |

## Compression time in seconds

Compression totals use one wall time per archive under concurrent load. ACA used up to four workers. Times exclude planning, canonical TAR creation and separate final checks. We created 265 of the 619 archives in this study. We checked input and archive hashes for the remaining 354 against the previous report and retained their historical pack times. All restore times were measured again.

| Method | Geometry | Textures | GLB folder | Pitch | Velocity | MIDI | Generated | Separate files | One bundle | Earlier texts | Histories | General |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.28 Balanced | 13.04 | 36.42 | 59.94 | 2.04 | 2.28 | 33.43 | 1.05 | 202.79 | 173.36 | 7.71 | 66.28 | 476.81 |
| 0.29 Balanced | 32.45 | 46.52 | 118.64 | 2.35 | 2.55 | 40.19 | 1.54 | 233.60 | 190.46 | 11.00 | 69.80 | 471.11 |
| 0.28 Fast | 11.39 | 35.38 | 92.85 | 1.97 | 2.23 | 34.00 | 1.07 | 198.93 | 171.33 | 7.83 | 54.83 | 402.52 |
| 0.29 Fast | 33.94 | 52.51 | 126.73 | 2.46 | 2.48 | 38.50 | 1.35 | 227.12 | 181.29 | 11.04 | 59.41 | 434.62 |
| 0.28 Deep | 15.88 | 97.05 | 160.04 | 7.65 | 8.68 | 33.27 | 7.08 | 533.28 | 605.98 | 18.10 | 144.60 | 1,024.08 |
| 0.29 Deep | 57.72 | 196.35 | 408.07 | 9.51 | 10.57 | 40.41 | 8.88 | 590.58 | 727.28 | 24.11 | 156.42 | 1,154.84 |
| 0.28 Balanced + phrases + shifts | 12.91 | 35.70 | 57.46 | 7.02 | 8.45 | 33.56 | 6.80 | 378.68 | 496.21 | 8.93 | 103.32 | 927.66 |
| 0.29 Balanced + meshes + phrases + shifts | 31.25 | 47.80 | 104.61 | 8.47 | 9.11 | 39.25 | 8.67 | 393.81 | 423.37 | 12.47 | 110.71 | 1,094.30 |
| TAR + Zstd 6 | 0.16 | 0.11 | 0.26 | 0.04 | 0.03 | 0.20 | 0.04 | 2.24 | 2.23 | 0.27 | 0.49 | 16.02 |
| TAR + Zstd 22 | 2.65 | 4.07 | 9.55 | 0.69 | 0.97 | 6.39 | 0.44 | 110.92 | 129.34 | 4.55 | 7.92 | 894.77 |
| TAR + XZ 9e | 3.07 | 5.56 | 13.18 | 0.43 | 0.60 | 4.41 | 0.73 | 94.30 | 101.62 | 4.67 | 18.35 | 661.54 |
| Zstd 6 | 0.12 | 0.08 | — | 0.03 | 0.02 | 0.20 | 0.02 | 2.22 | — | 0.21 | — | — |
| Zstd 22 | 2.54 | 3.94 | — | 0.69 | 0.97 | 6.42 | 0.36 | 112.05 | — | 4.46 | — | — |
| XZ 9e | 3.24 | 5.33 | — | 0.42 | 0.58 | 4.41 | 0.71 | 99.79 | — | 4.45 | — | — |

## Inputs and credits

The seven models come from KhronosGroup’s [glTF Sample Assets](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/6927e3f720516e33929f0361d564a2c075f4b3d2). Every legal entry in their individual metadata identifies CC0-1.0. The [preparer](../examples/geometry_inputs.py) pins the revision, Git objects and metadata hashes. We recorded the [GLB hashes](../examples/geometry_digests.json) on download. The release contains no models.

| Model | GLB B | Parallel .bin B | Credits | SHA-256 |
| --- | ---: | ---: | ---: | ---: |
| [IORTestGrid](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/IORTestGrid/glTF-Binary/IORTestGrid.glb) | 2,628,524 | 2,599,860 | [CC0-1.0](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/IORTestGrid/metadata.json) | 863cf24d0e48892ec830a7c712e4eb8bf5c0fd6cc2ae2f34d213b216f0bd6c12 |
| [TransmissionOrderTest](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/TransmissionOrderTest/glTF-Binary/TransmissionOrderTest.glb) | 2,312,512 | 2,291,932 | [CC0-1.0](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/TransmissionOrderTest/metadata.json) | d904b6cd6c83792fd4a4d9ad4f0366bde76a63e347541c465f2ad4c5baf22a21 |
| [ScatteringSkull](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/ScatteringSkull/glTF-Binary/ScatteringSkull.glb) | 8,959,408 | 6,964,692 | [CC0-1.0](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/ScatteringSkull/metadata.json) | 88a385136eb874ca1b598965e0d673c055e2860e135408a8cd40b586e46f0c3a |
| [ToyCar](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/ToyCar/glTF-Binary/ToyCar.glb) | 5,422,412 | 3,664,368 | [CC0-1.0](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/ToyCar/metadata.json) | 01a60862de55cd4b9f3acfab0b0def86451800f9c42467fcd61052c16cb9838c |
| [SheenChair](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/SheenChair/glTF-Binary/SheenChair.glb) | 4,125,648 | 1,137,976 | [CC0-1.0](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/SheenChair/metadata.json) | f0af2a2b102d28d540236306ae19f8fb36842df76bd38cf76f063f9bd2853399 |
| [WaterBottle](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/WaterBottle/glTF-Binary/WaterBottle.glb) | 8,966,700 | 149,412 | [CC0-1.0](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/WaterBottle/metadata.json) | b337e526fd6a162013c2984aeec163f5fbb4f717252724dfc3f3458bd51df94b |
| [BarramundiFish](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/BarramundiFish/glTF-Binary/BarramundiFish.glb) | 12,488,144 | 128,208 | [CC0-1.0](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/BarramundiFish/metadata.json) | ecc3bafb6b00f2c8b810863c388e3768a7b7ea0d0335e8cb8c574c266e571f4a |

Development used three other files, DirectionalLight, TransmissionTest and DiffuseTransmissionTeacup. The [0.28 study](PUBLIC-0.28.md) documents the earlier 39 cases. We kept the original MIDI, projections, generated controls and the single-file and bundled views of the same four prefixes separate. These six downloads supply the general corpora.

[enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) · [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) · [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) · [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz)

## Reproduction

Use CPython 3.14+ with the [extended native build](../CONTRIBUTING.md#extended-decoder-build). Run from the 0.29.0 source root. Set `--reference` to a trusted separate installation of 0.28.0 with its matching extended module. The comparison executes code from both. Provide a TAR reader supporting Zstd and XZ, optionally with `--tar`.

Create a fresh GLB directory. If you already have all seven originals, replace `--fetch` with `--downloads` and their directory. These commands run the 3D comparisons before preparing prior cases. Output is JSON Lines.

```sh
python -m examples.geometry_inputs glbs --fetch
python -m examples.compare_geometry models --inputs glbs --reference ../ACA-0.28-install --portable --memory-test --same-archive > models.jsonl
python -m examples.compare_geometry textures --inputs glbs --reference ../ACA-0.28-install --portable --memory-test --same-archive > textures.jsonl
python -m examples.compare_geometry gallery --inputs glbs --reference ../ACA-0.28-install --portable --memory-test --same-archive > gallery.jsonl
```

Use Python 3.14 and the following additional packages to prepare the earlier MIDI cases. The decoder works without those packages.

```sh
python -m pip install pyarrow==27.0.0 mido==1.3.3
python -m examples.sequence_inputs sequences --fetch
python -m examples.prefix_inputs prefixes --fetch
python -m examples.fetch_texts texts
python -m examples.history_inputs versions --fetch
python -m examples.compare_geometry pitch --inputs sequences --reference ../ACA-0.28-install --portable --memory-test --same-archive > pitch.jsonl
python -m examples.compare_geometry velocity --inputs sequences --reference ../ACA-0.28-install --portable --memory-test --same-archive > velocity.jsonl
python -m examples.compare_geometry midi --inputs sequences --reference ../ACA-0.28-install --portable --memory-test --same-archive > midi.jsonl
python -m examples.compare_geometry generated --inputs sequences --reference ../ACA-0.28-install --portable --memory-test --same-archive > generated.jsonl
python -m examples.compare_geometry prefixes --inputs prefixes --reference ../ACA-0.28-install --portable --memory-test --same-archive > prefixes.jsonl
python -m examples.compare_geometry texts --inputs texts --reference ../ACA-0.28-install --portable --memory-test --same-archive > texts.jsonl
python -m examples.compare_geometry history --inputs versions --reference ../ACA-0.28-install --portable --memory-test --same-archive > history.jsonl
```

Save the six files listed above under their indicated names in `downloads`. For the full TAR memory control, use a fresh build directory, a C compiler and setuptools. The commands fetch checked library sources and build the standalone reader. For file-only runs, omit `--memory-test` and skip the helper build.

```powershell
$helper = (New-Item -ItemType Directory -Path ../aca29-zstd-helper).FullName
Copy-Item -LiteralPath native/fetch_sources.py,examples/build_zstd.py,examples/bench_zstd.c -Destination $helper
Push-Location $helper
try {
    python fetch_sources.py
    python build_zstd.py build_ext --inplace
} finally { Pop-Location }
$before = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $helper + [IO.Path]::PathSeparator + $before
    python -m examples.compare_geometry bundle --inputs prefixes --reference ../ACA-0.28-install --portable --memory-test --same-archive > bundle.jsonl
    python -m examples.compare_geometry macro --inputs downloads --reference ../ACA-0.28-install --portable --memory-test > corpora.jsonl
} finally { $env:PYTHONPATH = $before }
```

Allow space for the original trees, TARs, every compressed archive and one extraction. Choose an existing parent directory with `--scratch`. The comparison removes its private temporary directory on exit. Prepared `glbs`, `downloads`, `sequences`, `prefixes`, `texts`, `versions` and output logs stay in place.

Run `python -m unittest tests.test_results29` to recompute the comparisons and verify the offline page. The JSON includes archive sizes and hashes, individual timings, transform choices, the frozen input list and code hashes.
