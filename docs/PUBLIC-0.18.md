# ACA 0.18 · JSON value dictionaries

[한국어](PUBLIC-0.18.ko.md) · [HTML](PUBLIC-0.18.html) · [CSV](results/public-0.18.csv) · [JSON](results/public-0.18.json) · [AC15](VALUES.md)

**Movies accounted for the entire reduction across four previously unseen inputs.** Balanced produced 1,172,429 bytes on 0.18 versus 1,187,655 on 0.17 (-1.28%). File restoration went from 239.97 to 232.09 MiB/s (-3.28%). The new version was faster in 1 of nine rounds.

## Four held-out sources · 14,410,379 bytes

The encoder and native reader were frozen before obtaining Airports, Canada, the CITM catalog and Movies. Flights and CLDR were used during development and are excluded from this table.

0.18 Deep had the smallest combined archive at 1,124,214 bytes. 0.18 Fast led file restoration at 374.89 MiB/s. TAR + Zstd 22 led memory decoding at 925.34 MiB/s.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.17 | 1,187,655 | 8.242% | 239.97 | 327.57 | 57.27 |
| ACA 0.18 | 1,172,429 | 8.136% | 232.09 | 313.09 | 59.21 |
| 0.17 Fast | 1,274,266 | 8.843% | 368.17 | 625.21 | 37.33 |
| 0.18 Fast | 1,266,626 | 8.790% | 374.89 | 641.80 | 36.66 |
| 0.17 Deep | 1,131,348 | 7.851% | 202.89 | 261.98 | 67.73 |
| 0.18 Deep | 1,124,214 | 7.801% | 203.89 | 265.59 | 67.40 |
| 0.18 (–values) | 1,179,563 | 8.186% | 229.04 | 310.51 | 60.00 |
| TAR + Zstd 6 | 1,830,203 | 12.701% | 254.98 | 917.23 | 53.90 |
| TAR + Zstd 22 | 1,520,296 | 10.550% | 266.28 | 925.34 | 51.61 |
| TAR + XZ 9e | 1,358,764 | 9.429% | 155.00 | 254.00 | 88.67 |

| 0.18 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.18 | -1.28% | -3.28% | -4.42% | 1/9 |
| 0.18 Fast | -0.60% | +1.83% | +2.65% | 8/9 |
| 0.18 Deep | -0.63% | +0.49% | +1.38% | 5/9 |

- On Movies, 0.17 chose key coding with Zstd at 103,282 bytes. ACA 0.18 chose value dictionaries with LZMA2 at 88,056 bytes. Disabling dictionaries on 0.18 selected key coding with LZMA2 at 95,190 bytes. The within-version saving was 7,134 bytes or -0.60% over all four. Timed codec choice also contributed to the version-to-version difference. Movies slowed from 240.01 to 176.49 MiB/s for file restores. On 0.18 Fast the same input took 95,642 bytes at 286.16 MiB/s.
- The three other sizes stayed unchanged. Canada took 425,202 bytes with Balanced, larger than TAR + XZ 9e at 377,524 bytes. Deep used 376,987 bytes.
- Across the four inputs, 0.18 Balanced changed archive size by -13.71% and file rate by +49.74% relative to TAR + XZ 9e. File and memory tests can rank codecs differently.

## All six sources including development · 56,966,930 bytes

0.18 Deep had the smallest combined archive at 1,924,136 bytes. 0.18 Fast led file restoration at 158.02 MiB/s. TAR + Zstd 22 led memory decoding at 1,113.12 MiB/s.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.17 | 2,075,597 | 3.644% | 137.47 | 475.82 | 395.20 |
| ACA 0.18 | 1,978,271 | 3.473% | 146.23 | 521.09 | 371.53 |
| 0.17 Fast | 2,185,587 | 3.837% | 143.69 | 673.84 | 378.09 |
| 0.18 Fast | 2,095,847 | 3.679% | 158.02 | 799.41 | 343.81 |
| 0.17 Deep | 2,009,742 | 3.528% | 136.29 | 403.11 | 398.61 |
| 0.18 Deep | 1,924,136 | 3.378% | 136.92 | 438.16 | 396.77 |
| 0.18 (–values) | 2,067,505 | 3.629% | 142.14 | 465.73 | 382.21 |
| TAR + Zstd 6 | 3,577,623 | 6.280% | 65.59 | 1,101.06 | 828.33 |
| TAR + Zstd 22 | 2,834,292 | 4.975% | 63.87 | 1,113.12 | 850.54 |
| TAR + XZ 9e | 2,604,092 | 4.571% | 59.70 | 405.49 | 910.07 |

| 0.18 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.18 | -4.69% | +6.37% | +9.51% | 8/9 |
| 0.18 Fast | -4.11% | +9.97% | +18.64% | 7/9 |
| 0.18 Deep | -4.26% | +0.46% | +8.69% | 7/9 |

Flights contributed 82,100 of the 97,326 bytes saved (84.36%). Restoring CLDR meant creating 1,450 files. It accounted for 80.4% of the summed median file time on 0.18 Balanced. Results for a single large file can differ substantially.

## Individual choices

AC15 groups count groups actually stored with the new dictionaries over the total number of groups in each archive.

| Data | Setting | 0.17 bytes | 0.18 bytes | Size change | 0.17 MiB/s | 0.18 MiB/s | AC15 groups |
|---|---|---:|---:|---:|---:|---:|---:|
| Flights 200k | Balanced | 495,473 | 413,373 | -16.57% | 370.86 | 698.18 | 1/1 |
| Flights 200k | Fast | 495,473 | 413,373 | -16.57% | 372.25 | 680.77 | 1/1 |
| Flights 200k | Deep | 485,925 | 407,453 | -16.15% | 264.70 | 366.33 | 1/1 |
| CLDR | Balanced | 392,469 | 392,469 | 0.00% | 99.75 | 104.33 | 0/1 |
| CLDR | Fast | 415,848 | 415,848 | 0.00% | 98.82 | 106.29 | 0/1 |
| CLDR | Deep | 392,469 | 392,469 | 0.00% | 105.57 | 102.66 | 0/1 |
| Airports | Balanced | 650,423 | 650,423 | 0.00% | 216.11 | 215.08 | 0/1 |
| Airports | Fast | 736,089 | 736,089 | 0.00% | 413.29 | 410.25 | 0/1 |
| Airports | Deep | 650,423 | 650,423 | 0.00% | 216.97 | 216.66 | 0/1 |
| Canada | Balanced | 425,202 | 425,202 | 0.00% | 328.70 | 330.15 | 0/1 |
| Canada | Fast | 425,202 | 425,202 | 0.00% | 336.49 | 334.79 | 0/1 |
| Canada | Deep | 376,987 | 376,987 | 0.00% | 146.32 | 147.04 | 0/1 |
| CITM | Balanced | 8,748 | 8,748 | 0.00% | 309.73 | 323.23 | 0/1 |
| CITM | Fast | 9,693 | 9,693 | 0.00% | 353.86 | 359.32 | 0/1 |
| CITM | Deep | 8,748 | 8,748 | 0.00% | 326.12 | 308.01 | 0/1 |
| Movies | Balanced | 103,282 | 88,056 | -14.74% | 240.01 | 176.49 | 1/1 |
| Movies | Fast | 103,282 | 95,642 | -7.40% | 244.92 | 286.16 | 1/1 |
| Movies | Deep | 95,190 | 88,056 | -7.49% | 160.65 | 173.40 | 1/1 |

## Encoding cost

The columns sum the six single observations for planning and packing, respectively. Background workloads were active. These figures are unsuitable for ranking encoder speeds. TAR construction time was excluded.

| Method | Plan (s) | Pack (s) |
|---|---:|---:|
| ACA 0.17 | 39.77 | 125.44 |
| ACA 0.18 | 40.49 | 127.06 |
| 0.17 Fast | 23.98 | 71.22 |
| 0.18 Fast | 24.51 | 72.30 |
| 0.17 Deep | 58.64 | 157.42 |
| 0.18 Deep | 58.90 | 158.97 |
| 0.18 (–values) | 39.79 | 126.03 |
| TAR + Zstd 6 | — | 0.21 |
| TAR + Zstd 22 | — | 13.68 |
| TAR + XZ 9e | — | 14.20 |

## Measurement scope

- Windows 11, Ryzen 7 7800X3D, 64 GiB RAM, Python 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. One MiB equals 1,048,576 bytes.
- ACA used per-extension planning with a 3 MiB sample budget, `--optimize` and at most four pack workers. No external AI was involved. Fast used `--goal fast` and Deep used `--goal smallest --deep`. The –values control disabled only the JSON dictionaries on 0.18 Balanced. All 60 archives were freshly packed.
- We rotated the order through nine warm-cache rounds. Rates divide total logical MiB by the sum of the per-input median restore times. Wins count rounds with a shorter total file time than the corresponding 0.17 setting. Small differences can reflect noise.
- The 540 file runs timed ACA restoration through integrity checks and publication, or the complete external TAR command. ACA used up to four restore workers and a 512 MiB memory target. External tools used their default concurrency. We checked names, lengths and SHA-256 after every run.
- The 540 preloaded memory controls timed serial frame decoding with SHA-256. TAR includes padding. ACA decodes shared CLDR extents once. Rates count logical bytes. See `decoded_bytes` in each record for physical expansion. Additional file checks followed each run. The two experiments differ in work and concurrency.
- ACA 0.18 read six 0.17 default archives and pure Python restored six new default archives. All matched. The results cannot predict the size of a different project or cold-storage performance.

## Reproduction

Place the six downloads below in an empty `inputs` folder using the listed names. The runner checks `cldr.tgz` before extracting the 1,450 JSON files under `package/main`. Their expanded size of 32,692,659 bytes counts toward logical input.

Use the 0.18.0 source with its extended kernel. Put a trusted 0.17.0 installation and its matching extended kernel in `installed-017`. Use bsdtar with XZ and Zstd support. The first command builds fresh archives. Decisions based on measured costs can change the codec and size across runs. The second command redraws the dashboard from the saved records.

```sh
python -m examples.compare_values --inputs inputs --reference installed-017 --rounds 9 --portable --memory-test > trials.jsonl
python -m examples.value_dashboard rebuilt.html
python -m unittest tests.test_values tests.test_compare_values tests.test_results18
```

- [flights-200k.json](https://cdn.jsdelivr.net/npm/vega-datasets@3/data/flights-200k.json) · 9,863,892 B · `82c60682ccdec1a9cf1102b2a011bef789243053f1ac01a531580c72be3d8bc0`
- [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz) · 2,976,547 B · `aa4ec9fe41f43452bc2eaeb28e81535a6a6e3f803f5774f5d41398c644c66873`
- [airports.json](https://raw.githubusercontent.com/mwgg/Airports/a89e4e0dda9d9878337e2da190ebe1ef1d6af705/airports.json) · 9,032,143 B · `a7754cbe722ea21f0f9ab1ef07f4f07ee1e85b9cc99191ebde0b49fabb3c149a`
- [canada.json](https://raw.githubusercontent.com/miloyip/nativejson-benchmark/478d5727c2a4048e835a29c65adecc7d795360d5/data/canada.json) · 2,251,051 B · `f83b3b354030d5dd58740c68ac4fecef64cb730a0d12a90362a7f23077f50d78`
- [citm_catalog.json](https://raw.githubusercontent.com/miloyip/nativejson-benchmark/478d5727c2a4048e835a29c65adecc7d795360d5/data/citm_catalog.json) · 1,727,204 B · `a73e7a883f6ea8de113dff59702975e60119b4b58d451d518a929f31c92e2059`
- [movies.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/movies.json) · 1,399,981 B · `e63c499759e3b07b49563e036f55290f87feb56def8703ec049ca305ab1523d3`

Sources include Vega Datasets for [flights](https://vega.github.io/vega-datasets/datasets/flights_200k/) and [movies](https://vega.github.io/vega-datasets/datasets/movies/), [Unicode CLDR](https://github.com/unicode-org/cldr-json), [mwgg/Airports](https://github.com/mwgg/Airports) and [nativejson-benchmark](https://github.com/miloyip/nativejson-benchmark) for Canada and CITM. See the original distributors for terms. Only measurement records are included here.
