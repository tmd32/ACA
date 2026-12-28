# ACA 0.16.0 on public SQLite snapshots

[한국어](PUBLIC-0.16.ko.md) · [HTML](PUBLIC-0.16.html) · [CSV](results/public-0.16.csv) · [JSON](results/public-0.16.json) · [AC13](INDEXES.md)

**For frequent file restores, Fast led on this workload.** It compressed 100,802,560 bytes into 12,422,916 bytes and restored at 841.49 MiB/s. Deep made the smallest archives at 10,649,289 bytes and restored at 395.98 MiB/s. Zstd 6 led the serial memory test.

## All four files

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.15 | 12,012,301 | 11.917% | 517.35 | 255.10 | 185.82 |
| ACA 0.16 | 11,162,170 | 11.073% | 547.17 | 256.58 | 175.69 |
| 0.16 AC12 | 11,822,496 | 11.728% | 474.82 | 212.14 | 202.46 |
| 0.16 Fast | 12,422,916 | 12.324% | 841.49 | 400.81 | 114.24 |
| 0.16 Deep | 10,649,289 | 10.565% | 395.98 | 163.47 | 242.77 |
| TAR + Zstd 6 | 30,825,710 | 30.580% | 587.55 | 618.34 | 163.62 |
| TAR + Zstd 22 | 25,426,682 | 25.224% | 505.34 | 547.28 | 190.23 |
| TAR + XZ 9e | 19,556,424 | 19.401% | 115.31 | 111.81 | 833.71 |

The default saved 7.08% against 0.15 and improved file throughput by 5.77%. Against TAR + XZ 9e, it produced 42.92% fewer bytes and delivered 4.75 times the file throughput. Against Zstd 6, it saved 63.79% while trailing by 6.87% in file throughput and 58.50% in serial memory throughput.

## Two holdouts

This subset excludes Chinook and Northwind, the development pair. Hashes of the transform, selection code and native kernel were recorded before acquiring Sakila and Lahman 2022. See `suite.frozen` in the JSON.

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.15 | 9,095,582 | 12.113% | 498.21 | 235.86 | 143.74 |
| ACA 0.16 | 9,091,111 | 12.107% | 484.70 | 222.71 | 147.75 |
| 0.16 AC12 | 8,905,777 | 11.860% | 443.65 | 187.59 | 161.42 |
| 0.16 Fast | 10,351,857 | 13.786% | 826.20 | 384.27 | 86.68 |
| 0.16 Deep | 8,651,465 | 11.521% | 378.05 | 153.17 | 189.43 |
| TAR + Zstd 6 | 21,173,018 | 28.196% | 623.27 | 647.91 | 114.90 |
| TAR + Zstd 22 | 17,358,486 | 23.116% | 543.19 | 576.58 | 131.84 |
| TAR + XZ 9e | 13,798,140 | 18.375% | 122.43 | 117.55 | 584.94 |

The default saved just **4,471 bytes (0.05%)** versus 0.15. File throughput fell 2.71% and memory throughput fell 5.58%. Fast led file restores on these two inputs and Zstd 6 led the serial control. The development gains depend on the database layout.

## Individual cases

- On Chinook and Northwind, AC13 represented 605,677 index rows by their sorted positions. All four groups used Zstd. Disabling the new index feature matched the size of the 0.15 archives. This pair accounted for 845,660 of the 850,131 bytes saved.
- On Sakila, 40,927 rows used field maps and 8,955 used ranks. Both default encoders chose LZMA2. The size fell 0.76%.
- On Lahman, the default retained the earlier record model. Both versions used seven LZMA2 and five Zstd groups for 8,504,486 bytes. With indexing disabled, 0.16 selected nine LZMA2 groups, trading speed for size. Changes in measured codec choices contribute to the comparison.

### Chinook + Northwind · 25,710,592 B

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.15 | 2,916,719 | 11.344% | 582.73 | 334.91 | 42.08 |
| ACA 0.16 | 2,071,059 | 8.055% | 877.55 | 461.66 | 27.94 |
| 0.16 AC12 | 2,916,719 | 11.344% | 597.40 | 343.37 | 41.04 |
| 0.16 Fast | 2,071,059 | 8.055% | 889.58 | 458.45 | 27.56 |
| 0.16 Deep | 1,997,824 | 7.770% | 459.63 | 203.44 | 53.35 |
| TAR + Zstd 6 | 9,652,692 | 37.544% | 503.29 | 545.62 | 48.72 |
| TAR + Zstd 22 | 8,068,196 | 31.381% | 419.90 | 476.56 | 58.39 |
| TAR + XZ 9e | 5,758,284 | 22.397% | 98.56 | 97.86 | 248.77 |

### Sakila · 5,791,744 B

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.15 | 591,096 | 10.206% | 159.22 | 189.67 | 34.69 |
| ACA 0.16 | 586,625 | 10.129% | 159.90 | 180.34 | 34.54 |
| 0.16 AC12 | 591,096 | 10.206% | 163.75 | 184.95 | 33.73 |
| 0.16 Fast | 659,450 | 11.386% | 341.95 | 456.38 | 16.15 |
| 0.16 Deep | 586,625 | 10.129% | 160.36 | 186.07 | 34.44 |
| TAR + Zstd 6 | 1,534,226 | 26.490% | 312.36 | 657.10 | 17.68 |
| TAR + Zstd 22 | 1,269,224 | 21.914% | 308.54 | 632.36 | 17.90 |
| TAR + XZ 9e | 985,520 | 17.016% | 108.91 | 128.64 | 50.71 |

### Lahman 2022 · 69,300,224 B

| Method | Archive bytes | % of input | Files MiB/s | Memory MiB/s | Files ms |
|---|---:|---:|---:|---:|---:|
| ACA 0.15 | 8,504,486 | 12.272% | 606.05 | 240.76 | 109.05 |
| ACA 0.16 | 8,504,486 | 12.272% | 583.80 | 227.17 | 113.21 |
| 0.16 AC12 | 8,314,681 | 11.998% | 517.59 | 187.82 | 127.69 |
| 0.16 Fast | 9,692,407 | 13.986% | 937.11 | 379.26 | 70.53 |
| 0.16 Deep | 8,064,840 | 11.638% | 426.44 | 150.94 | 154.98 |
| TAR + Zstd 6 | 19,638,792 | 28.339% | 679.83 | 647.15 | 97.22 |
| TAR + Zstd 22 | 16,089,262 | 23.217% | 580.06 | 572.36 | 113.94 |
| TAR + XZ 9e | 12,812,620 | 18.489% | 123.71 | 116.71 | 534.23 |

## Encoding cost

| Method | Plan (s) | Pack (s) |
|---|---:|---:|
| ACA 0.15 | 33.86 | 109.53 |
| ACA 0.16 | 37.97 | 128.84 |
| 0.16 AC12 | 34.64 | 116.48 |
| 0.16 Fast | 17.01 | 70.56 |
| 0.16 Deep | 37.59 | 123.62 |
| TAR + Zstd 6 | — | 0.96 |
| TAR + Zstd 22 | — | 37.41 |
| TAR + XZ 9e | — | 30.54 |

These are sums of single observations per case. Pack times exclude planning and TAR construction and may vary with background activity and codec selection. The 0.16 default took 128.84 seconds to pack and 37.97 seconds to plan. Account for this upfront cost when deciding how often the archive will be read.

## Method and limitations

- Windows 11, Ryzen 7 7800X3D, 64 GiB RAM, Python 3.15.0, Zstd 1.5.7 and bsdtar 3.8.9. One MiB is 1,048,576 bytes. Sizes include the complete archives, metadata and integrity information.
- Default ACA uses `--optimize` with the balanced goal. AC12 restricts 0.16 to the 0.15 feature set. Fast uses `--goal fast` and Deep uses `--goal smallest --deep`. Each planner uses a 3 MiB sample budget and local deterministic SQLite proposals. No external AI service was involved. Both readers use their respective extended kernels.
- Each case and method was measured nine times in rotating order. Throughput divides total original MiB by the sum of the case medians. OS caches were left warm. Small differences may be noise.
- The 216 file runs include staged ACA restoration and verification or the external tar command. ACA used up to four workers with a 512 MiB restore target. External tools used their own defaults. Every run was followed by an untimed check of file names, sizes and SHA-256 values.
- The 216 serial controls timed preloaded frame decoding and SHA-256. External codecs decoded the complete TAR. File contents were checked again afterward. Worker count, metadata handling and I/O differ from the file test.
- All six additional restores passed. The 0.16 reader opened all three 0.15 archives and the pure Python 0.16 reader restored all three new default archives. Three external archives for the development case were reused after verifying their identities. All other archives were freshly packed. Input and archive hashes were checked before and after measurements.
- The results apply to four public SQLite files. They cannot predict mixed workloads, cold-storage performance or entire project sizes. Use a consistent snapshot when working with live databases.

## Reproduction

Place the four raw inputs below in an empty `inputs` directory, using the listed names and SHA-256 values. Install a trusted 0.15.0 reader and its matching extended kernel together into `installed-015`. Use the 0.16.0 source checkout with the extended 0.16 kernel, Python 3.14 or later and bsdtar supporting XZ and Zstd. This run used Python 3.15.0. A fresh pack may select different codecs as the encoder measures local restore times.

```sh
python -m examples.compare_indexes --inputs inputs --reference installed-015 --rounds 9 --memory-test --portable > trials.jsonl
python -m examples.index_dashboard rebuilt.html
python -m unittest tests.test_indexes tests.test_cost tests.test_compare_indexes tests.test_results16
```

- [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · 1,007,616 B · `7651ba378ac2fcd0dfc3c66fb101f7a7eed3ba39a612ec642b96e20702061f15`
- [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) · 24,702,976 B · `2f4f5c68dfcd33ba27373eae48c7a4869800c68095ee0f9f0da494f83382a877`
- [sakila_master.db](https://raw.githubusercontent.com/bradleygrant/sakila-sqlite3/9394b42d13888c3d3d3d56cd7e9c84fadafb71c7/sakila_master.db) · 5,791,744 B · `88c91a4a1a6b61f9d3f35904c0a173c887b25e73f20c3c2fdb073818c06f4268`
- [lahman_1871-2022.sqlite](https://github.com/jknecht/baseball-archive-sqlite/releases/download/2022/lahman_1871-2022.sqlite) · 69,300,224 B · `d688f51113bfce19d7314f9824ea0d080c074b5d106493bfea2ac8d3bfb8d3e2`

The [Sakila conversion](https://github.com/bradleygrant/sakila-sqlite3) uses a pinned commit. [Lahman 2022](https://github.com/jknecht/baseball-archive-sqlite/releases/tag/2022) is Sean Lahman’s baseball data. The [SQLite distribution](https://github.com/jknecht/baseball-archive-sqlite) lists CC BY-SA 3.0. See each upstream source for terms. This repository contains no input databases or their archives.
