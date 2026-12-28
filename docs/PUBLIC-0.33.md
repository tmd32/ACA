# ACA 0.33 · The cost of extracting a member

[Interactive calculator](PUBLIC-0.33.html) · [Receipt protocol](RECEIPTS.md) · [한국어](PUBLIC-0.33.ko.md) · [CSV](results/public-0.33.csv) · [JSON](results/public-0.33.json)

We selected 39 members across eight public datasets and tested both Deep and Fast on 16 archives. The reader could skip groups for 46 out of 78 combinations. The median ratio of default to selective 0.33 time was **1.97×** for those targets and **0.99×** for the 32 that needed every group.

With a receipt already available, 56 of 78 combinations were faster. Including one initial verification, estimated total time falls for 37 combinations after five reads and 40 after ten. The median ratio of default 0.32 to default 0.33 time was 1.00×.

**The selective check covers the requested files.** Retain the receipt separately after a trusted full verification. Run a fresh full check to detect damage outside the selection. Ordinary restoration continues to verify the entire archive.

## Starting without a receipt

Number of combinations where one verification followed by selective reads costs less than ordinary 0.33 restoration each time. Every repeat targets the same file or directory.

| Reads | 1 | 2 | 5 | 10 | 50 |
|---|---:|---:|---:|---:|---:|
| Lower estimated cost | 1 / 78 | 24 / 78 | 37 / 78 | 40 / 78 | 46 / 78 |

Let V be the median initial verification time, F the default extraction time and S the selective extraction time. The first win is the smallest positive integer n for which V + n × S < n × F. A dash means S ≥ F. These totals are estimates from measured medians.

## Verification by archive

| Case | Profile | Files | Archive B | Groups | Verify 0.32 ms | Verify 0.33 ms |
|---|---|---:|---:|---:|---:|---:|
| library | Deep | 3 | 23,111,527 | 3 | 305.692 | 303.749 |
| library | Fast | 3 | 26,482,346 | 3 | 109.040 | 108.483 |
| collection | Deep | 4 | 34,317,935 | 4 | 361.208 | 355.442 |
| collection | Fast | 4 | 38,709,985 | 4 | 181.443 | 179.714 |
| silesia | Deep | 12 | 45,941,105 | 13 | 522.758 | 515.594 |
| silesia | Fast | 12 | 49,781,134 | 9 | 98.996 | 99.713 |
| sqlite | Deep | 2 | 1,960,877 | 4 | 45.344 | 44.228 |
| sqlite | Fast | 2 | 2,028,269 | 4 | 17.261 | 16.896 |
| cpython | Deep | 959 | 3,042,078 | 2 | 58.370 | 57.449 |
| cpython | Fast | 959 | 3,248,705 | 2 | 46.564 | 46.851 |
| cldr | Deep | 1,450 | 394,145 | 1 | 70.787 | 71.240 |
| cldr | Fast | 1,450 | 417,730 | 1 | 56.573 | 56.130 |
| combined | Deep | 7 | 32,958,423 | 1 | 1171.352 | 1175.352 |
| combined | Fast | 7 | 35,188,705 | 1 | 55.065 | 53.266 |
| sessions | Deep | 1,150 | 1,932,647 | 1 | 82.320 | 83.242 |
| sessions | Fast | 1,150 | 2,581,886 | 1 | 16.451 | 16.738 |

## All targets

Times are in milliseconds. The first two time columns include full verification while writing only the selection. Selective time excludes receipt issuance. The ratio is default 0.33 divided by selective time. Above 1 means faster selection. Read share counts compressed group payload. Metadata and the full index still require inspection.

### library

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `dblp.xml.second.50MB` | Deep | 310.600 | 311.392 | 140.818 | 2.21× | 1/3 | 21.07% | 2 |
| `english.second.50MB` | Deep | 309.435 | 310.865 | 196.137 | 1.58× | 1/3 | 45.88% | 3 |
| `sources.second.50MB` | Deep | 330.179 | 329.798 | 316.232 | 1.04× | 1/3 | 33.05% | 23 |
| `dblp.xml.second.50MB` | Fast | 136.119 | 132.525 | 129.301 | 1.02× | 1/3 | 20.34% | 34 |
| `english.second.50MB` | Fast | 111.600 | 110.763 | 93.438 | 1.19× | 1/3 | 48.32% | 7 |
| `sources.second.50MB` | Fast | 110.348 | 109.719 | 88.132 | 1.24× | 1/3 | 31.33% | 6 |

### collection

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `dblp.xml.50MB` | Deep | 368.002 | 370.810 | 136.887 | 2.71× | 1/4 | 14.38% | 2 |
| `english.50MB` | Deep | 365.320 | 366.123 | 167.550 | 2.19× | 1/4 | 25.77% | 2 |
| `pitches.50MB` | Deep | 386.886 | 384.851 | 378.950 | 1.02× | 1/4 | 37.23% | 61 |
| `sources.50MB` | Deep | 364.915 | 367.088 | 165.869 | 2.21× | 1/4 | 22.62% | 2 |
| `dblp.xml.50MB` | Fast | 177.209 | 178.321 | 130.813 | 1.36× | 1/4 | 14.04% | 4 |
| `english.50MB` | Fast | 182.421 | 180.259 | 86.706 | 2.08× | 1/4 | 27.40% | 2 |
| `pitches.50MB` | Fast | 180.782 | 175.975 | 128.219 | 1.37× | 1/4 | 36.37% | 4 |
| `sources.50MB` | Fast | 199.010 | 199.981 | 142.264 | 1.41× | 1/4 | 22.19% | 4 |

### silesia

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `xml` | Deep | 517.611 | 511.204 | 171.044 | 2.99× | 2/13 | 15.32% | 2 |
| `ooffice` | Deep | 513.800 | 518.653 | 165.899 | 3.13× | 1/13 | 9.56% | 2 |
| `reymont` | Deep | 517.168 | 510.277 | 179.755 | 2.84× | 1/13 | 11.33% | 2 |
| `sao` | Deep | 519.980 | 525.891 | 218.501 | 2.41× | 2/13 | 24.83% | 2 |
| `x-ray` | Deep | 523.581 | 523.291 | 214.701 | 2.44× | 1/13 | 13.50% | 2 |
| `mr` | Deep | 511.910 | 514.839 | 120.954 | 4.26× | 1/13 | 5.76% | 2 |
| `osdb` | Deep | 514.079 | 522.095 | 183.303 | 2.85× | 2/13 | 14.64% | 2 |
| `dickens` | Deep | 522.174 | 519.098 | 72.856 | 7.13× | 1/13 | 7.65% | 2 |
| `samba` | Deep | 535.988 | 527.159 | 199.269 | 2.65× | 2/13 | 18.87% | 2 |
| `nci` | Deep | 522.005 | 525.623 | 124.861 | 4.21× | 3/13 | 10.73% | 2 |
| `webster` | Deep | 566.355 | 610.499 | 501.919 | 1.22× | 4/13 | 27.63% | 5 |
| `mozilla` | Deep | 517.596 | 524.909 | 200.492 | 2.62× | 4/13 | 36.81% | 2 |
| `xml` | Fast | 105.136 | 100.567 | 54.759 | 1.84× | 1/9 | 10.41% | 3 |
| `ooffice` | Fast | 102.187 | 100.831 | 54.849 | 1.84× | 1/9 | 10.41% | 3 |
| `reymont` | Fast | 102.142 | 102.054 | 40.895 | 2.50× | 1/9 | 13.43% | 2 |
| `sao` | Fast | 105.134 | 103.150 | 45.035 | 2.29× | 2/9 | 26.24% | 2 |
| `x-ray` | Fast | 101.206 | 100.512 | 30.864 | 3.26× | 1/9 | 12.81% | 2 |
| `mr` | Fast | 99.208 | 100.115 | 54.033 | 1.85× | 1/9 | 10.41% | 3 |
| `osdb` | Fast | 100.504 | 101.561 | 42.326 | 2.40× | 1/9 | 13.43% | 2 |
| `dickens` | Fast | 103.323 | 103.892 | 41.255 | 2.52× | 1/9 | 11.87% | 2 |
| `samba` | Fast | 104.546 | 102.915 | 41.819 | 2.46× | 1/9 | 9.80% | 2 |
| `nci` | Fast | 107.022 | 109.964 | 58.900 | 1.87× | 3/9 | 26.21% | 2 |
| `webster` | Fast | 212.824 | 160.655 | 57.091 | 2.81× | 3/9 | 32.06% | 1 |
| `mozilla` | Fast | 110.077 | 109.774 | 66.710 | 1.65× | 3/9 | 38.73% | 3 |

### sqlite

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `Chinook.sqlite` | Deep | 46.613 | 45.889 | 45.750 | 1.00× | 1/4 | 46.93% | 318 |
| `northwind.sqlite` | Deep | 51.404 | 51.709 | 51.618 | 1.00× | 4/4 | 100.00% | 487 |
| `Chinook.sqlite` | Fast | 19.617 | 18.401 | 16.443 | 1.12× | 1/4 | 47.39% | 9 |
| `northwind.sqlite` | Fast | 25.675 | 24.752 | 24.173 | 1.02× | 4/4 | 100.00% | 30 |

### cpython

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `Modules/_ctypes/_ctypes_test.h` | Deep | 61.431 | 63.976 | 45.098 | 1.42× | 1/2 | 33.75% | 4 |
| `Objects/clinic/typeobject.c.h` | Deep | 61.367 | 61.306 | 45.981 | 1.33× | 1/2 | 33.75% | 4 |
| `Parser/parser.c` | Deep | 61.405 | 60.944 | 60.509 | 1.01× | 1/2 | 66.25% | 133 |
| `Modules` | Deep | 118.187 | 121.002 | 125.170 | 0.97× | 2/2 | 100.00% | — |
| `Modules/_ctypes/_ctypes_test.h` | Fast | 48.406 | 49.508 | 37.439 | 1.32× | 1/2 | 32.90% | 4 |
| `Objects/clinic/typeobject.c.h` | Fast | 48.177 | 48.664 | 36.947 | 1.32× | 1/2 | 32.90% | 4 |
| `Parser/parser.c` | Fast | 48.867 | 49.292 | 47.929 | 1.03× | 1/2 | 67.10% | 35 |
| `Modules` | Fast | 106.263 | 105.379 | 106.307 | 0.99× | 2/2 | 100.00% | — |

### cldr

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `main/cy/currencies.json` | Deep | 73.277 | 72.757 | 73.471 | 0.99× | 1/1 | 100.00% | — |
| `main/mni-Mtei/currencies.json` | Deep | 72.399 | 73.246 | 72.855 | 1.01× | 1/1 | 100.00% | 183 |
| `main/tok/numbers.json` | Deep | 73.512 | 72.139 | 72.704 | 0.99× | 1/1 | 100.00% | — |
| `main/cy` | Deep | 73.566 | 73.536 | 73.248 | 1.00× | 1/1 | 100.00% | 248 |
| `main/cy/currencies.json` | Fast | 58.193 | 59.133 | 58.880 | 1.00× | 1/1 | 100.00% | 222 |
| `main/mni-Mtei/currencies.json` | Fast | 58.765 | 58.503 | 58.073 | 1.01× | 1/1 | 100.00% | 131 |
| `main/tok/numbers.json` | Fast | 59.187 | 59.056 | 59.535 | 0.99× | 1/1 | 100.00% | — |
| `main/cy` | Fast | 58.808 | 59.406 | 59.430 | 1.00× | 1/1 | 100.00% | — |

### combined

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `TransmissionOrderTest.glb` | Deep | 1194.963 | 1180.311 | 1199.274 | 0.98× | 1/1 | 100.00% | — |
| `IORTestGrid.glb` | Deep | 1196.382 | 1177.060 | 1201.546 | 0.98× | 1/1 | 100.00% | — |
| `SheenChair.glb` | Deep | 1194.928 | 1185.293 | 1185.582 | 1.00× | 1/1 | 100.00% | — |
| `ToyCar.glb` | Deep | 1185.367 | 1187.912 | 1203.450 | 0.99× | 1/1 | 100.00% | — |
| `ScatteringSkull.glb` | Deep | 1184.827 | 1176.708 | 1198.306 | 0.98× | 1/1 | 100.00% | — |
| `WaterBottle.glb` | Deep | 1186.980 | 1183.947 | 1182.817 | 1.00× | 1/1 | 100.00% | 1041 |
| `BarramundiFish.glb` | Deep | 1189.839 | 1188.241 | 1212.038 | 0.98× | 1/1 | 100.00% | — |
| `TransmissionOrderTest.glb` | Fast | 56.338 | 55.207 | 56.414 | 0.98× | 1/1 | 100.00% | — |
| `IORTestGrid.glb` | Fast | 55.151 | 56.325 | 57.215 | 0.98× | 1/1 | 100.00% | — |
| `SheenChair.glb` | Fast | 56.703 | 56.388 | 57.726 | 0.98× | 1/1 | 100.00% | — |
| `ToyCar.glb` | Fast | 56.683 | 58.767 | 56.501 | 1.04× | 1/1 | 100.00% | 24 |
| `ScatteringSkull.glb` | Fast | 60.212 | 57.480 | 57.934 | 0.99× | 1/1 | 100.00% | — |
| `WaterBottle.glb` | Fast | 58.761 | 59.806 | 57.829 | 1.03× | 1/1 | 100.00% | 27 |
| `BarramundiFish.glb` | Fast | 59.122 | 58.022 | 58.807 | 0.99× | 1/1 | 100.00% | — |

### sessions

| Member | Profile | 0.32 | 0.33 | Selective | Ratio | Groups read | Read share | First win |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `take0200.mid` | Deep | 85.097 | 86.720 | 87.748 | 0.99× | 1/1 | 100.00% | — |
| `take0505.mid` | Deep | 85.496 | 84.695 | 86.898 | 0.97× | 1/1 | 100.00% | — |
| `take0598.mid` | Deep | 86.193 | 84.478 | 84.694 | 1.00× | 1/1 | 100.00% | — |
| `take0200.mid` | Fast | 18.266 | 18.018 | 18.145 | 0.99× | 1/1 | 100.00% | — |
| `take0505.mid` | Fast | 17.989 | 17.951 | 18.482 | 0.97× | 1/1 | 100.00% | — |
| `take0598.mid` | Fast | 17.959 | 18.148 | 18.134 | 1.00× | 1/1 | 100.00% | 1231 |

## Method and reproduction

These are the exact 0.31 archives from the [0.32 study](PUBLIC-0.32.md). Only the reader changed. See the earlier report for compressed sizes and full extraction rates. This study concerns member extraction. These public cases were previously used during development.

For up to 12 files we used every file. Otherwise we sorted nonempty files by size and path, taking the first, middle and last. We also used the largest directory by bytes containing at least two files and fewer than the whole case, where available.

Each archive had a warm-up and seven rounds. We alternated full verification order, then rotated targets and the three extraction methods. There were 224 verifications and 1,638 extractions for 1,862 observations. We included publication to a fresh folder and checked every path, directory, size and SHA-256 against public source manifests outside the timer.

Same host, up to four workers, a 512 MiB estimated workspace budget and automatic decoding. Filesystem caches remained warm. Each member and profile has equal weight in the summaries regardless of size. Small differences when every group is required cannot be attributed to skipped groups.

[Reproduction commands](RECEIPTS.md) · [Measurement](../examples/member_study.py) · [Offline analysis](../examples/member_dashboard.py)

Registration SHA-256 `dda93c850aca0a7ed07aef0a365ecd482c84a1aaaf4c589c526e30c36616a28f`  
Frozen configuration SHA-256 `9bede6b558b702c869de63b1f6797e34c01a1bcc9256ac8c58595c20ea0d045d`
