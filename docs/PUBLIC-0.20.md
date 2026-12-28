# ACA 0.20 · Reusing rows and shared decimal scales

[한국어](PUBLIC-0.20.ko.md) · [HTML](PUBLIC-0.20.html) · [CSV](results/public-0.20.csv) · [JSON](results/public-0.20.json) · [AC17](GRIDS.md)

**Balanced reduced the seven held-out archives from 1,104,644 to 873,257 bytes.** That is 20.95% smaller than 0.19 and 29.71% smaller than TAR + XZ 9e. File restoration went from 220.28 to 217.82 MiB/s (-1.12%). The new version was faster in 3 of nine rounds by total time.

## Seven held-out sources · 10,178,083 bytes

We fixed the source identities and hashes of the codec and native module before fetching the new data. The following sums are for seven separate archives and exclude development cases.

0.20 Deep had the smallest combined archive at 846,727 bytes. 0.19 Fast led file restoration at 245.46 MiB/s. TAR + Zstd 22 led memory decoding at 805.22 MiB/s.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.19 | 1,104,644 | 10.853% | 220.28 | 423.03 | 44.06 |
| ACA 0.20 | 873,257 | 8.580% | 217.82 | 424.60 | 44.56 |
| 0.19 Fast | 1,128,049 | 11.083% | 245.46 | 529.31 | 39.54 |
| 0.20 Fast | 897,566 | 8.819% | 239.35 | 497.73 | 40.55 |
| 0.19 Deep | 1,034,134 | 10.160% | 128.41 | 179.81 | 75.59 |
| 0.20 Deep | 846,727 | 8.319% | 144.72 | 211.61 | 67.07 |
| 0.20 (–grids) | 1,104,644 | 10.853% | 227.90 | 447.56 | 42.59 |
| TAR + Zstd 6 | 1,932,150 | 18.983% | 119.38 | 789.79 | 81.31 |
| TAR + Zstd 22 | 1,330,451 | 13.072% | 131.72 | 805.22 | 73.69 |
| TAR + XZ 9e | 1,242,332 | 12.206% | 81.47 | 164.94 | 119.14 |

Each row compares the same setting across releases. Lower size and higher speed are better.

| 0.20 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.20 | -20.95% | -1.12% | +0.37% | 3/9 |
| 0.20 Fast | -20.43% | -2.49% | -5.97% | 2/9 |
| 0.20 Deep | -18.12% | +12.70% | +17.68% | 9/9 |

- Six archives shrank and Budget stayed the same size. Disabling row references and new numeric grids on 0.20 Balanced reproduced the seven 0.19 Balanced archive sizes.
- US county borders accounted for 76.1% of the 231,387 bytes saved. The other six still shrank by 9.82% from 563,902 to 508,515 bytes. Their file throughput went from 184.29 to 189.54 MiB/s.
- The county document used 35,069 references to earlier, byte-identical rows such as coordinate pairs. A boundary can be traversed in reverse, with each matching row reused separately. The archive shrank from 540,742 to 364,742 bytes.
- Tour de France went from 156,130 to 137,842 bytes with shared precision on two numeric columns and no row copies. Among seven grid columns in 3D tiles, four used shared precision and four used binary subdivisions. One used both. Corrections and spelling information preserve every digit.
- Relative to 0.19 Deep, 0.20 Deep changed size by -18.12% and file rate by +12.70%. TAR + Zstd 22 was fastest in memory at 805.22 MiB/s. File trials also include the external TAR process startup and file writes, which can account for a larger share of small jobs.
- Against TAR + XZ 9e the change in 0.20 Balanced throughput was +167.35% for files and +157.42% in memory.

## Same bytes, two readers

The main comparison repacks every input. Here each reader restored the identical 0.19 Balanced archive nine times in both file and memory modes, giving 576 additional restores. We checked each archive SHA-256 before and after and validated every output. This isolates the reader change from AC17 encoding choices. Rates are in MiB/s.

The AC16 decimal subset includes Canada, Airports, Countries, Winds, DJI, Tour de France, 3D tiles, Ribbon, Meteorites, selected by actual use of a decimal group in 0.19. It overlaps the other rows.

| Inputs | Files 0.19 | Files 0.20 | Change | Faster rounds | Memory 0.19 | Memory 0.20 | Change |
|---|---:|---:|---:|---:|---:|---:|---:|
| Seven new | 222.40 | 228.01 | +2.52% | 8/9 | 420.27 | 437.82 | +4.17% |
| Nine development | 368.87 | 372.93 | +1.10% | 8/9 | 615.46 | 638.05 | +3.67% |
| All 16 | 314.91 | 320.02 | +1.62% | 8/9 | 549.12 | 570.21 | +3.84% |
| AC16 decimal (9) | 265.48 | 274.59 | +3.43% | 8/9 | 425.53 | 449.76 | +5.70% |

For the fixed 0.19 archives, held-out file throughput rose from 222.40 to 228.01 MiB/s. With fresh archives, the median file time on Counties increased from 8.04 to 9.54 ms, while Tour de France fell from 9.40 to 8.86 ms. The faster version on the combined held-out set varied across file rounds. Small shifts need confirmation on other systems.

## All 16 sources including nine development cases · 39,123,541 bytes

0.20 Deep had the smallest combined archive at 2,717,377 bytes. 0.20 Fast led file restoration at 330.63 MiB/s. TAR + Zstd 22 led memory decoding at 840.18 MiB/s.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.19 | 3,311,050 | 8.463% | 311.69 | 552.79 | 119.71 |
| ACA 0.20 | 2,858,833 | 7.307% | 315.81 | 574.42 | 118.14 |
| 0.19 Fast | 3,334,455 | 8.523% | 325.32 | 597.82 | 114.69 |
| 0.20 Fast | 2,900,169 | 7.413% | 330.63 | 606.37 | 112.85 |
| 0.19 Deep | 3,121,408 | 7.978% | 171.65 | 227.06 | 217.37 |
| 0.20 Deep | 2,717,377 | 6.946% | 183.01 | 247.16 | 203.87 |
| 0.20 (–grids) | 3,311,050 | 8.463% | 320.21 | 576.64 | 116.52 |
| TAR + Zstd 6 | 6,050,230 | 15.464% | 190.25 | 824.83 | 196.12 |
| TAR + Zstd 22 | 4,650,860 | 11.888% | 202.85 | 840.18 | 183.94 |
| TAR + XZ 9e | 4,281,788 | 10.944% | 118.43 | 206.03 | 315.05 |

| 0.20 setting | Size change | File rate | Memory rate | Faster file rounds |
|---|---:|---:|---:|---:|
| ACA 0.20 | -13.66% | +1.32% | +3.91% | 9/9 |
| 0.20 Fast | -13.02% | +1.63% | +1.43% | 4/9 |
| 0.20 Deep | -12.94% | +6.62% | +8.85% | 9/9 |

On Balanced, 10 archives shrank and 6 kept the same size. No archive grew. Total size changed by -13.66% against 0.19 and -33.23% against TAR + XZ 9e. Balanced considers actual decode times when candidates are close in size. Results can vary on a subsequent pack.

## Features used on 0.20 Balanced

Copied input bytes measure the span covered by references. The second column gives the actual change in archive bytes. One numeric column can use both shared precision and binary steps.

| Data | Byte change vs 0.19 | Row references | Copied input bytes | New columns | Shared precision | Binary steps |
|---|---:|---:|---:|---:|---:|---:|
| Counties | -176,000 | 35,069 | 877,558 | 5 | 5 | 0 |
| Amsterdam | -22,173 | 1,364 | 71,991 | 4 | 4 | 0 |
| Tour de France | -18,288 | 0 | 0 | 2 | 2 | 0 |
| 3D tiles | -10,850 | 0 | 0 | 7 | 4 | 4 |
| Ribbon | -349 | 5,598 | 495,708 | 2 | 2 | 0 |
| Meteorites | -3,727 | 13,937 | 124,542 | 3 | 3 | 0 |
| Budget | +0 | 0 | 0 | 0 | 0 | 0 |
| Canada | -5,220 | 0 | 0 | 3 | 3 | 0 |
| Airports | +0 | 0 | 0 | 0 | 0 | 0 |
| Flights 200k | +0 | 0 | 0 | 0 | 0 | 0 |
| Movies | +0 | 0 | 0 | 0 | 0 | 0 |
| Countries | -203,803 | 19,471 | 428,386 | 4 | 4 | 4 |
| Earthquakes | +0 | 0 | 0 | 0 | 0 | 0 |
| Winds | -10,379 | 0 | 0 | 2 | 2 | 0 |
| DJI | -1,428 | 0 | 0 | 4 | 4 | 0 |
| Football | +0 | 0 | 0 | 0 | 0 | 0 |

## Individual settings

AC17 groups count actual use of new methods over all groups. A candidate selected by the planner can lose during packing.

| Data | Setting | 0.19 bytes | 0.20 bytes | Size change | 0.19 MiB/s | 0.20 MiB/s | AC17 groups |
|---|---|---:|---:|---:|---:|---:|---:|
| Canada | Balanced | 261,973 | 256,753 | -1.99% | 245.01 | 247.04 | 1/1 |
| Canada | Fast | 261,973 | 261,973 | 0.00% | 242.14 | 247.16 | 0/1 |
| Canada | Deep | 248,599 | 243,946 | -1.87% | 126.12 | 128.07 | 1/1 |
| Airports | Balanced | 642,845 | 642,845 | 0.00% | 526.13 | 506.93 | 0/1 |
| Airports | Fast | 642,845 | 642,845 | 0.00% | 527.26 | 518.97 | 0/1 |
| Airports | Deep | 587,145 | 587,145 | 0.00% | 250.03 | 248.41 | 0/1 |
| Flights 200k | Balanced | 413,373 | 413,373 | 0.00% | 679.89 | 675.01 | 0/1 |
| Flights 200k | Fast | 413,373 | 413,373 | 0.00% | 703.75 | 690.07 | 0/1 |
| Flights 200k | Deep | 407,120 | 405,976 | -0.28% | 318.14 | 302.73 | 1/1 |
| Movies | Balanced | 95,642 | 95,642 | 0.00% | 273.09 | 276.46 | 0/1 |
| Movies | Fast | 95,642 | 95,642 | 0.00% | 277.97 | 286.43 | 0/1 |
| Movies | Deep | 88,056 | 88,056 | 0.00% | 179.35 | 177.80 | 0/1 |
| Countries | Balanced | 547,576 | 343,773 | -37.22% | 235.79 | 259.99 | 1/1 |
| Countries | Fast | 547,576 | 343,773 | -37.22% | 230.18 | 272.26 | 1/1 |
| Countries | Deep | 528,270 | 328,103 | -37.89% | 109.81 | 137.59 | 1/1 |
| Earthquakes | Balanced | 92,752 | 92,752 | 0.00% | 215.79 | 222.91 | 0/1 |
| Earthquakes | Fast | 92,752 | 92,752 | 0.00% | 223.85 | 219.35 | 0/1 |
| Earthquakes | Deep | 85,799 | 85,799 | 0.00% | 145.31 | 141.79 | 0/1 |
| Winds | Balanced | 97,080 | 86,701 | -10.69% | 102.80 | 122.52 | 1/1 |
| Winds | Fast | 97,080 | 97,080 | 0.00% | 101.77 | 122.48 | 0/1 |
| Winds | Deep | 91,813 | 82,333 | -10.33% | 69.49 | 81.09 | 1/1 |
| DJI | Balanced | 38,011 | 36,583 | -3.76% | 54.29 | 57.09 | 1/1 |
| DJI | Fast | 38,011 | 38,011 | 0.00% | 55.59 | 57.68 | 0/1 |
| DJI | Deep | 35,540 | 34,360 | -3.32% | 41.16 | 40.60 | 1/1 |
| Football | Balanced | 17,154 | 17,154 | 0.00% | 279.33 | 286.79 | 0/1 |
| Football | Fast | 17,154 | 17,154 | 0.00% | 286.77 | 284.00 | 0/1 |
| Football | Deep | 14,932 | 14,932 | 0.00% | 253.63 | 252.96 | 0/1 |
| Counties | Balanced | 540,742 | 364,742 | -32.55% | 381.55 | 321.70 | 1/1 |
| Counties | Fast | 540,742 | 364,742 | -32.55% | 384.18 | 318.58 | 1/1 |
| Counties | Deep | 488,082 | 350,682 | -28.15% | 114.92 | 148.77 | 1/1 |
| Amsterdam | Balanced | 143,783 | 121,610 | -15.42% | 190.11 | 179.53 | 1/1 |
| Amsterdam | Fast | 143,783 | 121,610 | -15.42% | 200.29 | 176.42 | 1/1 |
| Amsterdam | Deep | 135,441 | 118,687 | -12.37% | 86.91 | 89.16 | 1/1 |
| Tour de France | Balanced | 156,130 | 137,842 | -11.71% | 205.59 | 217.97 | 1/1 |
| Tour de France | Fast | 156,130 | 137,842 | -11.71% | 202.25 | 227.39 | 1/1 |
| Tour de France | Deep | 151,648 | 134,129 | -11.55% | 140.03 | 155.96 | 1/1 |
| 3D tiles | Balanced | 140,705 | 129,855 | -7.71% | 199.37 | 199.26 | 1/1 |
| 3D tiles | Fast | 140,705 | 140,705 | 0.00% | 201.28 | 199.36 | 0/1 |
| 3D tiles | Deep | 135,767 | 125,281 | -7.72% | 113.21 | 110.76 | 1/1 |
| Ribbon | Balanced | 9,338 | 8,989 | -3.74% | 208.76 | 228.49 | 1/1 |
| Ribbon | Fast | 9,338 | 8,989 | -3.74% | 213.44 | 228.09 | 1/1 |
| Ribbon | Deep | 9,250 | 8,831 | -4.53% | 195.89 | 211.62 | 1/1 |
| Meteorites | Balanced | 95,031 | 91,304 | -3.92% | 180.06 | 186.74 | 1/1 |
| Meteorites | Fast | 116,585 | 102,912 | -11.73% | 279.39 | 273.49 | 1/1 |
| Meteorites | Deep | 95,031 | 90,202 | -5.08% | 177.95 | 189.82 | 1/1 |
| Budget | Balanced | 18,915 | 18,915 | 0.00% | 95.94 | 95.63 | 0/1 |
| Budget | Fast | 20,766 | 20,766 | 0.00% | 113.76 | 113.95 | 0/1 |
| Budget | Deep | 18,915 | 18,915 | 0.00% | 95.92 | 97.57 | 0/1 |

## Encoding time

The columns sum 16 single observations for planning and packing. Other work overlapped these observations, limiting their use for ranking encoding speed. We excluded TAR construction time.

| Method | Plan (s) | Pack (s) |
|---|---:|---:|
| ACA 0.19 | 63.42 | 51.76 |
| ACA 0.20 | 85.79 | 65.00 |
| 0.19 Fast | 48.04 | 41.17 |
| 0.20 Fast | 70.54 | 55.57 |
| 0.19 Deep | 119.83 | 143.72 |
| 0.20 Deep | 162.76 | 181.21 |
| 0.20 (–grids) | 63.49 | 51.02 |
| TAR + Zstd 6 | — | 0.29 |
| TAR + Zstd 22 | — | 12.77 |
| TAR + XZ 9e | — | 11.26 |

## Measurement scope

- Windows 11, Ryzen 7 7800X3D, 64 GiB RAM, Python 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. One MiB equals 1,048,576 bytes.
- ACA used per-extension planning with a 3 MiB sample budget, `--optimize` and at most four pack workers. No external AI was involved. Fast used `--goal fast` and Deep used `--goal smallest --deep`. The –grids control disabled only grid prediction and row references on 0.20 Balanced. All 160 archives were freshly packed.
- We rotated the order through nine warm-cache rounds. Rates divide total logical MiB by the sum of per-input median restore times. Wins count rounds with a shorter total file time than the corresponding 0.19 setting. Small differences can reflect noise.
- The 1,440 file runs timed ACA restoration through integrity checks and publication, or the complete external TAR command. ACA used up to four restore workers with a 512 MiB memory target and a single group per input. External tools used their default concurrency. We checked names, lengths and SHA-256 after every run.
- The 1,440 preloaded memory runs timed serial decoding with SHA-256. TAR includes headers and padding. Rates use logical bytes. Each record gives physical expansion in `decoded_bytes`. Additional file checks followed each run. The file and memory workloads differ.
- ACA 0.20 read sixteen 0.19 default archives and pure Python restored sixteen new default archives. All matched. These single-document experiments cannot predict performance on a large mixed project or cold storage.

## Reproduction

Put all 16 files below into an empty `inputs` directory using the listed names and verify their SHA-256 digests. Each test contains one file.

Use the 0.20.0 source with its extended kernel and bsdtar with XZ and Zstd support. Put a trusted 0.19.0 installation with the corresponding extended kernel in `installed-019`. The first command builds fresh archives. Timed choices can change the codec and size on a new run. The second builds one 0.19 Balanced archive per input and tests both readers on that archive. In the published trials we reused the 0.19 archives from the first experiment. The third redraws the dashboard from the bundled evidence.

```sh
python -m examples.compare_grids --inputs inputs --reference installed-019 --rounds 9 --portable --memory-test > trials.jsonl
python -m examples.same_archive --inputs inputs --reference installed-019 --rounds 9 > readers.jsonl
python -m examples.grid_dashboard rebuilt.html
python -m unittest tests.test_grids tests.test_compare_grids tests.test_results20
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
- [geojson-counties-fips.json](https://raw.githubusercontent.com/plotly/datasets/0c447c47b757ad74edecab31f0d72f849d2e67c2/geojson-counties-fips.json) · 3,216,816 B · `e540149b7525e71ee6b6cab6dea2a95205f11e0c3e7374d27a7c9c47ea96e8c0`
- [amsterdam.geojson](https://raw.githubusercontent.com/codeforgermany/click_that_hood/48ba05ad4c6969e3b3c25735492169227ae411f1/public/data/amsterdam.geojson) · 733,575 B · `1a46521edb8c624661daf7b616cc6e992c63476c8394effa1424186105eeeb9f`
- [tour_de_france_2023_mountain_stages.json](https://raw.githubusercontent.com/visgl/deck.gl-data/ab67a55191af06cd65a9880930109d1a31d4ba4f/examples/terrain/tour_de_france_2023_mountain_stages.json) · 2,026,160 B · `b9290d14b4f83ee199e1c4371fe6e098846ee0e3fb8f0d65b181b773ad150be8`
- [tileset.json](https://raw.githubusercontent.com/visgl/deck.gl-data/ab67a55191af06cd65a9880930109d1a31d4ba4f/3d-tiles/555Market/tileset.json) · 1,024,599 B · `f8aa32d3181ea26d388805464fff05331071c42a14b5c039c0bfa47e5a4fea75`
- [3d-ribbon.json](https://raw.githubusercontent.com/plotly/datasets/0c447c47b757ad74edecab31f0d72f849d2e67c2/3d-ribbon.json) · 823,218 B · `fd0aeda5c6c567d3149cf4e6fa1ea71a2cf10c884f55df45a1c269f00eb88cdd`
- [meteorites.json](https://raw.githubusercontent.com/visgl/deck.gl-data/ab67a55191af06cd65a9880930109d1a31d4ba4f/examples/icon/meteorites.json) · 1,962,362 B · `ed83647c889ff9b985ab1dab806f6fd58cd41211ee6868574f095d1f686fb282`
- [budget.json](https://raw.githubusercontent.com/vega/vega-datasets/26a83be04c055de257b9807d189a8ee409a14935/data/budget.json) · 391,353 B · `13eeecc0993fc767df37eac8e151522a5bdaee78adcd3e7e37fe10c9ca71ea96`

New inputs came from [Plotly](https://github.com/plotly/datasets) for [US counties](https://plotly.com/python/choropleth-maps/) and 3D ribbon, [Click That ’Hood](https://github.com/codeforgermany/click_that_hood) for Amsterdam, [deck.gl data](https://github.com/visgl/deck.gl-data) for cycling, 3D tiles and meteorites, and [Vega](https://vega.github.io/vega-datasets/datasets/budget/) for budget data. Development sources include [Natural Earth](https://github.com/nvkelso/natural-earth-vector) for borders, [Apache ECharts examples](https://github.com/apache/echarts-examples) for wind and prices, Vega Datasets for [earthquakes](https://vega.github.io/vega-datasets/datasets/earthquakes/), [football](https://vega.github.io/vega-datasets/datasets/football/), [flights](https://vega.github.io/vega-datasets/datasets/flights_200k/) and [movies](https://vega.github.io/vega-datasets/datasets/movies/), [mwgg/Airports](https://github.com/mwgg/Airports) and [nativejson-benchmark](https://github.com/miloyip/nativejson-benchmark) for Canada. See the original distributors for terms. Only measurement records are bundled.
