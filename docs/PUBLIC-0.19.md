# ACA 0.19 · Exact decimal fields

[한국어](PUBLIC-0.19.ko.md) · [HTML](PUBLIC-0.19.html) · [CSV](results/public-0.19.csv) · [JSON](results/public-0.19.json) · [AC16](DECIMALS.md)

**Balanced reduced the combined archive size by 13.19% versus 0.18 on five previously unseen inputs.** Country boundaries accounted for 82.7% of the 120,446 bytes saved. File restoration went from 202.10 to 190.68 MiB/s (-5.65%). The new version was faster in 1 of nine rounds.

## Five held-out sources · 6,398,391 bytes

We fixed the encoder and native module hashes before obtaining the border, earthquake, wind, stock price and football datasets. This table excludes development cases. Each size sums the five separate archives.

0.19 Deep had the smallest combined archive at 756,354 bytes. 0.18 Fast led file restoration at 233.13 MiB/s. TAR + Zstd 6 led memory decoding at 738.16 MiB/s.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.18 | 913,019 | 14.270% | 202.10 | 442.50 | 30.19 |
| ACA 0.19 | 792,573 | 12.387% | 190.68 | 372.92 | 32.00 |
| 0.18 Fast | 927,184 | 14.491% | 233.13 | 568.06 | 26.17 |
| 0.19 Fast | 792,573 | 12.387% | 189.37 | 369.48 | 32.22 |
| 0.18 Deep | 853,163 | 13.334% | 124.77 | 185.35 | 48.91 |
| 0.19 Deep | 756,354 | 11.821% | 113.12 | 159.59 | 53.94 |
| 0.19 (–decimals) | 913,019 | 14.270% | 204.37 | 434.96 | 29.86 |
| TAR + Zstd 6 | 1,354,844 | 21.175% | 105.56 | 738.16 | 57.81 |
| TAR + Zstd 22 | 1,068,940 | 16.706% | 114.00 | 726.51 | 53.53 |
| TAR + XZ 9e | 984,564 | 15.388% | 77.07 | 170.54 | 79.18 |

Each row compares with the corresponding 0.18 setting. A smaller size and a higher rate are better.

| 0.19 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.19 | -13.19% | -5.65% | -15.72% | 1/9 |
| 0.19 Fast | -14.52% | -18.77% | -34.96% | 0/9 |
| 0.19 Deep | -11.35% | -9.34% | -13.90% | 1/9 |

- On Balanced, Countries went from 647,212 to 547,576 bytes, DJI from 56,074 to 38,011 and Winds from 99,827 to 97,080. Earthquakes and Football retained their prior methods. Disabling only decimal fields in 0.19 reproduced all five 0.18 archive sizes.
- On Countries, file restoration went from 305.51 to 234.71 MiB/s and preloaded memory decoding went from 514.29 to 326.87 MiB/s. Reconstructing the original widths and spellings carries a cost.
- In these trials 0.19 Balanced and Fast produced byte-identical archives on all nine inputs, verified by SHA-256. Any throughput differences between the two settings reflect measurement variation.
- Across these inputs, 0.19 Balanced changed size by -19.50%, file throughput by +147.43% and memory throughput by +118.67% relative to TAR + XZ 9e.

## All nine sources including development · 28,945,458 bytes

0.19 Deep had the smallest combined archive at 2,087,274 bytes. 0.18 Fast led file restoration at 387.42 MiB/s. TAR + Zstd 6 led memory decoding at 844.48 MiB/s.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.18 | 2,490,073 | 8.603% | 283.98 | 427.80 | 97.21 |
| ACA 0.19 | 2,206,406 | 7.623% | 361.17 | 619.46 | 76.43 |
| 0.18 Fast | 2,597,490 | 8.974% | 387.42 | 694.22 | 71.25 |
| 0.19 Fast | 2,206,406 | 7.623% | 360.00 | 618.01 | 76.68 |
| 0.18 Deep | 2,376,082 | 8.209% | 203.44 | 268.20 | 135.69 |
| 0.19 Deep | 2,087,274 | 7.211% | 194.14 | 249.58 | 142.19 |
| 0.19 (–decimals) | 2,497,659 | 8.629% | 294.80 | 444.21 | 93.64 |
| TAR + Zstd 6 | 4,118,080 | 14.227% | 234.31 | 844.48 | 117.81 |
| TAR + Zstd 22 | 3,320,409 | 11.471% | 245.94 | 838.38 | 112.24 |
| TAR + XZ 9e | 3,039,456 | 10.501% | 139.91 | 224.16 | 197.31 |

| 0.19 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.19 | -11.39% | +27.18% | +44.80% | 9/9 |
| 0.19 Fast | -15.06% | -7.08% | -10.98% | 0/9 |
| 0.19 Deep | -12.15% | -4.57% | -6.94% | 1/9 |

Balanced reduced Canada from 425,202 to 261,973 bytes. TAR + XZ 9e needed 377,524 bytes on the same input. Airports went from 650,423 to 642,845 bytes with a file rate of 218.84 to 517.18 MiB/s. Both were used during development. The file time saved on Airports exceeded the net improvement across all nine inputs. Excluding Airports, the other eight slowed from 328.30 to 317.70 MiB/s.

On all nine inputs, Balanced changed size by -11.39% against 0.18 and -27.41% against TAR + XZ 9e. Movies increased from 88,056 to 95,642 bytes. Both versions used value dictionaries, but timing influenced the change from LZMA2 to Zstd. File throughput went from 172.43 to 268.10 MiB/s. Movies also increased in the control without decimal fields. Deep on 0.19 retained the 88,056-byte result.

## Individual choices

AC16 groups count groups actually stored with decimal predictions over all groups in each archive. A planned candidate can lose to another method during packing.

| Data | Setting | 0.18 bytes | 0.19 bytes | Size change | 0.18 MiB/s | 0.19 MiB/s | AC16 groups |
|---|---|---:|---:|---:|---:|---:|---:|
| Canada | Balanced | 425,202 | 261,973 | -38.39% | 331.42 | 238.09 | 1/1 |
| Canada | Fast | 425,202 | 261,973 | -38.39% | 340.51 | 238.97 | 1/1 |
| Canada | Deep | 376,987 | 248,599 | -34.06% | 146.15 | 127.47 | 1/1 |
| Airports | Balanced | 650,423 | 642,845 | -1.17% | 218.84 | 517.18 | 1/1 |
| Airports | Fast | 736,089 | 642,845 | -12.67% | 423.23 | 518.73 | 1/1 |
| Airports | Deep | 650,423 | 587,145 | -9.73% | 219.59 | 250.70 | 1/1 |
| Flights 200k | Balanced | 413,373 | 413,373 | 0.00% | 700.36 | 682.68 | 0/1 |
| Flights 200k | Fast | 413,373 | 413,373 | 0.00% | 695.34 | 673.97 | 0/1 |
| Flights 200k | Deep | 407,453 | 407,120 | -0.08% | 374.30 | 321.60 | 1/1 |
| Movies | Balanced | 88,056 | 95,642 | +8.61% | 172.43 | 268.10 | 0/1 |
| Movies | Fast | 95,642 | 95,642 | 0.00% | 272.84 | 271.83 | 0/1 |
| Movies | Deep | 88,056 | 88,056 | 0.00% | 172.63 | 171.31 | 0/1 |
| Countries | Balanced | 647,212 | 547,576 | -15.39% | 305.51 | 234.71 | 1/1 |
| Countries | Fast | 647,212 | 547,576 | -15.39% | 314.11 | 231.35 | 1/1 |
| Countries | Deep | 603,802 | 528,270 | -12.51% | 123.96 | 108.49 | 1/1 |
| Earthquakes | Balanced | 92,752 | 92,752 | 0.00% | 210.23 | 210.08 | 0/1 |
| Earthquakes | Fast | 92,752 | 92,752 | 0.00% | 214.90 | 216.24 | 0/1 |
| Earthquakes | Deep | 85,799 | 85,799 | 0.00% | 140.93 | 141.83 | 0/1 |
| Winds | Balanced | 99,827 | 97,080 | -2.75% | 84.35 | 102.06 | 1/1 |
| Winds | Fast | 113,992 | 97,080 | -14.84% | 153.70 | 101.05 | 1/1 |
| Winds | Deep | 99,827 | 91,813 | -8.03% | 88.40 | 70.27 | 1/1 |
| DJI | Balanced | 56,074 | 38,011 | -32.21% | 60.36 | 54.24 | 1/1 |
| DJI | Fast | 56,074 | 38,011 | -32.21% | 60.31 | 52.66 | 1/1 |
| DJI | Deep | 48,803 | 35,540 | -27.18% | 38.09 | 39.87 | 1/1 |
| Football | Balanced | 17,154 | 17,154 | 0.00% | 277.44 | 281.74 | 0/1 |
| Football | Fast | 17,154 | 17,154 | 0.00% | 282.16 | 279.49 | 0/1 |
| Football | Deep | 14,932 | 14,932 | 0.00% | 246.69 | 248.23 | 0/1 |

## Earlier selection during encoding

We replayed the same 0.19 routes and transform plans on the four development documents, alternating order for three trials per setting. We varied only the early selection switch. Times cover in-memory group compression and exclude planning, disk I/O and the subsequent independent restoration check. A large advantage for a field model in the lower-cost comparisons allows ACA to skip the most expensive controls.

The sum of per-document medians was 75.191 seconds with the switch off and 19.445 seconds with it on (-74.14%). Early selection occurred in 9 of 12 eligible runs. For 4 out of four documents all six encoded bodies had the same SHA-256. Body sizes exclude archive headers. Internal timing can change the selected frame.

| Development input | On (s) | Off (s) | Early selections | Unique bodies | Byte range |
|---|---:|---:|---:|---:|---:|
| Canada | 1.976 | 2.833 | 3/3 | 1 | 261,818 |
| Airports | 5.665 | 50.172 | 3/3 | 1 | 642,672 |
| Flights 200k | 8.444 | 18.968 | 3/3 | 1 | 413,193 |
| Movies | 3.360 | 3.217 | 0/3 | 1 | 95,489 |

## Overall encoding cost

The columns sum the nine single observations for planning and packing, respectively. Background workloads were active. These figures are unsuitable for ranking encoder speeds. TAR construction time was excluded.

| Method | Plan (s) | Pack (s) |
|---|---:|---:|
| ACA 0.18 | 45.07 | 79.22 |
| ACA 0.19 | 34.50 | 31.02 |
| 0.18 Fast | 28.76 | 48.26 |
| 0.19 Fast | 26.52 | 25.95 |
| 0.18 Deep | 64.04 | 100.55 |
| 0.19 Deep | 75.12 | 112.77 |
| 0.19 (–decimals) | 42.45 | 68.66 |
| TAR + Zstd 6 | — | 0.20 |
| TAR + Zstd 22 | — | 9.83 |
| TAR + XZ 9e | — | 8.58 |

## Measurement scope

- Windows 11, Ryzen 7 7800X3D, 64 GiB RAM, Python 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. One MiB equals 1,048,576 bytes.
- ACA used per-extension planning with a 3 MiB sample budget, `--optimize` and at most four pack workers. No external AI was involved. Fast used `--goal fast` and Deep used `--goal smallest --deep`. The –decimals control disabled only decimal lanes on 0.19 Balanced. All 90 archives were freshly packed.
- We rotated the order through nine warm-cache rounds. Rates divide total logical MiB by the sum of per-input median restore times. Wins count rounds with a shorter total file time than the corresponding 0.18 setting. Small differences can reflect noise.
- The 810 file runs timed ACA restoration through integrity checks and publication, or the complete external TAR command. ACA used up to four restore workers with a 512 MiB memory target and a single group per input. External tools used their default concurrency. We checked names, lengths and SHA-256 after every run.
- The 810 preloaded memory runs timed serial decoding with SHA-256. TAR includes headers and padding. Rates use logical bytes. Each record gives physical expansion in `decoded_bytes`. Additional file checks followed each run. The file and memory workloads differ.
- ACA 0.19 read nine 0.18 default archives and pure Python restored nine new default archives. All matched. These single-document experiments cannot predict performance on a large mixed project or cold storage.

## Reproduction

Put all nine files below into an empty `inputs` directory using the listed names and verify their SHA-256 digests. Each test contains one file.

Use the 0.19.0 source with its extended kernel and bsdtar with XZ and Zstd support. Put a trusted 0.18.0 installation with the corresponding extended kernel in `installed-018`. The first command builds fresh archives. Timed choices can change the codec and size on a new run. The second isolates early selection using the recorded 0.19 plans. The third redraws the dashboard from the bundled evidence.

```sh
python -m examples.compare_decimals --inputs inputs --reference installed-018 --rounds 9 --portable --memory-test > trials.jsonl
python -m examples.field_screen --inputs inputs --rounds 3 > screen.jsonl
python -m examples.decimal_dashboard rebuilt.html
python -m unittest tests.test_decimals tests.test_compare_decimals tests.test_results19
```

- [canada.json](https://raw.githubusercontent.com/miloyip/nativejson-benchmark/478d5727c2a4048e835a29c65adecc7d795360d5/data/canada.json) · 2,251,051 B · `f83b3b354030d5dd58740c68ac4fecef64cb730a0d12a90362a7f23077f50d78`
- [airports.json](https://raw.githubusercontent.com/mwgg/Airports/a89e4e0dda9d9878337e2da190ebe1ef1d6af705/airports.json) · 9,032,143 B · `a7754cbe722ea21f0f9ab1ef07f4f07ee1e85b9cc99191ebde0b49fabb3c149a`
- [flights-200k.json](https://cdn.jsdelivr.net/npm/vega-datasets@3/data/flights-200k.json) · 9,863,892 B · `82c60682ccdec1a9cf1102b2a011bef789243053f1ac01a531580c72be3d8bc0`
- [movies.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/movies.json) · 1,399,981 B · `e63c499759e3b07b49563e036f55290f87feb56def8703ec049ca305ab1523d3`
- [ne_50m_admin_0_countries.geojson](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/ca96624a56bd078437bca8184e78163e5039ad19/geojson/ne_50m_admin_0_countries.geojson) · 3,083,490 B · `3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb`
- [earthquakes.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/earthquakes.json) · 1,219,853 B · `a42702a83ffbae679f95d1fa53e2cae0bae13b21e599a68cdd50a44fc52129f7`
- [winds.json](https://raw.githubusercontent.com/apache/echarts-examples/d28faadbb524af6bc9c267f1ef34479e35fd273f/public/data-gl/asset/data/winds.json) · 699,510 B · `4698360142cde148ecb14f4a4aacfc6f355301d49568c23824d551ee1567182c`
- [stock-DJI.json](https://raw.githubusercontent.com/apache/echarts-examples/d28faadbb524af6bc9c267f1ef34479e35fd273f/public/data/asset/data/stock-DJI.json) · 188,358 B · `04b669ab66e218641963078db8c70fc7496dddfff1dd2f7fbdd64fd1939c5f51`
- [football.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/football.json) · 1,207,180 B · `89db986ec1fe0c2ef88cc56f6c7bfb22a4928735c4d6fc0055fc2745af316f3a`

Sources include [Natural Earth](https://github.com/nvkelso/natural-earth-vector) for borders, [Apache ECharts examples](https://github.com/apache/echarts-examples) for wind and prices, Vega Datasets for [earthquakes](https://vega.github.io/vega-datasets/datasets/earthquakes/), [football](https://vega.github.io/vega-datasets/datasets/football/), [flights](https://vega.github.io/vega-datasets/datasets/flights_200k/) and [movies](https://vega.github.io/vega-datasets/datasets/movies/), [mwgg/Airports](https://github.com/mwgg/Airports) and [nativejson-benchmark](https://github.com/miloyip/nativejson-benchmark) for Canada. See the original distributors for terms. Only measurement records are bundled.
