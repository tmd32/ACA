# ACA 0.8 measured on public data

[Run data](results/public-0.8.json) · [Summary CSV](results/public-0.8.csv) · [Reproduction script](../examples/public_bench.py)

Five separate collections contain 2,424 files and 1,297,263,073 source bytes. These local archive measurements are independent of any official leaderboard.

**TAR + XZ 9e** had the smallest total archive size. **TAR + Zstd 19 LDM** finished writing the five restored trees in the least total time. enwik9 accounts for 77.1% of input bytes. Check per-collection results as well.

The ACA 0.8 rows enable `by_extension`, `evolve=3` and `shared_dict`. Deep additionally tests LZMA2 on the same plan. The CLI requires explicit configuration to enable these features.

## Combined results

| Method | MB | Stored | Restore seconds | Restore MiB/s |
|---|---:|---:|---:|---:|
| TAR + XZ 9e | 269.910 | 20.81% | 11.472 | 107.8 |
| ACA 0.8 Deep | 277.793 | 21.41% | 6.261 | 197.6 |
| TAR + Zstd 22 | 278.157 | 21.44% | 3.055 | 404.9 |
| ACA 0.7 | 287.023 | 22.13% | 2.969 | 416.6 |
| TAR + XZ 6 | 289.286 | 22.30% | 10.971 | 112.8 |
| ACA 0.8 | 290.193 | 22.37% | 2.985 | 414.4 |
| TAR + Zstd 19 LDM | 294.417 | 22.70% | 2.866 | 431.6 |
| TAR + Zstd 19 | 300.449 | 23.16% | 2.867 | 431.5 |
| TAR + Zstd 6 | 362.035 | 27.91% | 2.923 | 423.3 |
| ZIP Zstd 6 | 366.912 | 28.28% | 3.733 | 331.4 |
| ZIP Deflate 6 | 416.805 | 32.13% | 3.169 | 390.4 |

MB means 1,000,000 bytes. A smaller stored percentage is better. Throughput divides total input MiB (1,048,576 bytes each) by the sum of five median wall times, three runs per case.

ACA's regular mode stored 3.41% fewer bytes than Zstd 19. Deep saved 363,255 bytes (0.13%) over Zstd 22. Deep was 2.92% larger than XZ 9e and delivered 1.83 times its restore throughput.

## Results by collection

Cells show archive MB / restored MiB per second.

| Method | enwik9 | Silesia | SQLite | CPython C/H | CLDR JSON |
|---|---:|---:|---:|---:|---:|
| ACA 0.8 | 226.235 / 621.6 | 52.336 / 871.2 | 7.436 / 250.0 | 3.668 / 87.2 | 0.518 / 37.7 |
| ACA 0.8 Deep | 220.000 / 239.4 | 48.471 / 230.2 | 5.308 / 73.7 | 3.534 / 80.2 | 0.480 / 41.7 |
| ACA 0.7 | 222.467 / 779.7 | 52.251 / 551.8 | 8.063 / 269.2 | 3.668 / 59.0 | 0.574 / 36.5 |
| TAR + Zstd 6 | 285.806 / 704.1 | 61.231 / 757.3 | 9.653 / 489.1 | 4.543 / 64.4 | 0.803 / 36.6 |
| TAR + Zstd 19 | 235.274 / 730.5 | 52.842 / 750.6 | 8.090 / 423.0 | 3.625 / 63.0 | 0.619 / 37.7 |
| TAR + Zstd 19 LDM | 229.573 / 751.8 | 52.595 / 684.9 | 8.077 / 396.4 | 3.590 / 65.6 | 0.583 / 36.7 |
| TAR + Zstd 22 | 213.675 / 657.4 | 52.283 / 699.0 | 8.068 / 385.6 | 3.557 / 63.6 | 0.573 / 36.8 |
| TAR + XZ 6 | 230.154 / 123.9 | 49.213 / 120.0 | 5.765 / 98.5 | 3.531 / 51.4 | 0.623 / 37.1 |
| TAR + XZ 9e | 211.774 / 116.8 | 48.409 / 119.0 | 5.758 / 98.7 | 3.430 / 50.8 | 0.540 / 36.6 |
| ZIP Deflate 6 | 326.335 / 609.5 | 68.852 / 642.4 | 11.715 / 438.5 | 5.675 / 64.6 | 4.229 / 37.3 |
| ZIP Zstd 6 | 285.900 / 503.1 | 61.406 / 540.4 | 9.830 / 421.8 | 5.601 / 49.5 | 4.175 / 35.1 |

The CSV gives exact byte counts and the shortest and longest restore times. Short runs under one second are sensitive to filesystem and background activity.

ACA Deep produced the smallest SQLite and CLDR archives. XZ 9e led on enwik9, Silesia and the CPython selection. Deep chose mapped LZMA2 after SQLite page separation and JSON value grouping, respectively.

Among the 11 modes tested on every collection, ACA Deep was both smallest and fastest to restore on CLDR. The regular ACA 0.8 mode was fastest on Silesia and CPython. On Silesia it stored 0.96% fewer bytes and restored at 16.1% higher throughput than Zstd 19. On SQLite, ACA Deep was smallest and Zstd 6 restored fastest.

## Layout and dictionary controls

A frozen proposal callback and local search used up to three rounds per family within a 3 MiB planning budget per collection. No live model was called. Training and validation subsets were disjoint. Zstd 6 trial costs include inverse descriptions. Accepted candidates competed again against plain compression on complete groups. Validation influenced selection and the archive includes the planning sample. These measurements do not establish performance on unseen corpora.

Across the six families, 125 layouts were tested. Only SQLite and CLDR accepted new layouts. In the main grouped runs no dictionary earned back its storage cost. File boundary controls show where the dictionaries did pay off.

| Collection | Switch | Off MB / MiB/s | On MB / MiB/s | Net reduction |
|---|---|---:|---:|---:|
| SQLite | Search | 8.063 / 260.4 | 7.436 / 250.0 | 7.78% |
| CLDR JSON | Search | 0.574 / 40.9 | 0.518 / 37.7 | 9.78% |
| CLDR JSON | Dictionary with file frames | 3.162 / 51.6 | 2.705 / 51.7 | 14.46% |
| CPython C/H | Dictionary with file frames | 4.939 / 101.4 | 4.473 / 100.2 | 9.44% |

Both dictionary controls use the same rules and file boundaries. Stored sizes include full dictionaries and reference costs. Chunk reuse still crosses file boundaries. Even with a dictionary both collections were smaller in the main grouped runs.

## Restore working set

Each condition was restored once more in a fresh process to collect Windows peak working set. Speeds use the separate three-run medians. 0.7 → 0.8 reads the exact 0.7 archive with the new reader.

| Reader | enwik9 MiB | enwik9 MiB/s | Silesia MiB | Silesia MiB/s |
|---|---:|---:|---:|---:|
| ACA 0.7 | 1283.5 | 779.7 | 479.7 | 551.8 |
| ACA 0.7 → 0.8 | 413.5 | 316.9 | 483.2 | 575.2 |
| ACA 0.8 | 509.9 | 621.6 | 491.0 | 871.2 |
| ACA 0.8 / 1 MiB | 188.9 | 176.6 | 189.8 | 361.1 |
| ACA 0.8 / 0 MiB | 669.4 | 695.4 | 492.8 | 885.3 |
| ACA 0.8 Deep | 506.4 | 239.4 | 437.5 | 230.2 |

The 0.8 default targets 512 MiB of concurrent workspace. A 1 MiB target serializes these large groups. Zero permits up to four without budgeting. One group can itself exceed the target. Peak working set includes the interpreter and indexes.

On enwik9 the reader change alone reduced peak working set by 67.8% and achieved 40.6% of the prior throughput. Repacking with the 0.8 settings lowered peak working set by 60.3% relative to 0.7 and increased archive size by 1.69%.

Peak working set on Silesia rose slightly from 479.7 to 491.0 MiB. The number and size of concurrent groups matter. Smaller groups do not guarantee a lower peak for every corpus.

## Protocol

- Windows 11 build 26300, Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and the ACA native extension.
- ACA 0.7 used 128 MiB groups and plain Zstd 19. ACA 0.8 used 64 MiB groups, extension families, chunk reuse and optional embedded dictionaries. Deep added raw LZMA2 preset 9 extreme with up to 64 MiB of history to the same frozen layouts. ACA can restore up to four groups concurrently.
- Zstd and XZ compressed a deterministic sorted PAX TAR for each corpus as a single stream. Zstd enabled checksums. LDM used a 64 MiB window and long-distance matching. ZIP compressed files individually. Sizes include archive metadata and exclude decoder executables.
- Windows bsdtar 3.8.9 extracted TAR and ZIP Deflate. Python zipfile extracted ZIP Zstd. Timing includes creating a new output tree, reading, built-in verification, writing files and starting bsdtar. ACA and zipfile ran inside an existing Python process. Thread counts and built-in validation differ.
- After all compression ended, 70 conditions ran sequentially in a shuffled order per round. OS caches were left intact and no fsync was requested. Compression jobs overlapped and are excluded from speed comparisons.
- After timing, each restored directory tree, relative path, length and SHA-256 was compared with the original manifest. All 210 timed and 12 additional memory runs passed.
- The runner stopped once after 202 recorded restores. The underlying error was unavailable. The run resumed at the first unrecorded condition, CLDR file frames without a dictionary. It passed on resumption and in three additional checks. The incomplete attempt and extra checks are excluded from the medians.

## Inputs and reproduction

Inputs are excluded from the release. Supply these downloads in one directory with the listed names. If an upstream URL changes, consult the recorded SHA-256 in the JSON.

| Corpus | Files | Input bytes | Downloads |
|---|---:|---:|---|
| enwik9 | 1 | 1,000,000,000 | [enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) |
| Silesia | 12 | 211,938,580 | [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) |
| SQLite | 2 | 25,710,592 | [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) |
| CPython C/H | 959 | 26,921,242 | [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) |
| CLDR JSON | 1,450 | 32,692,659 | [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz) |

Inputs cover all of [Silesia](https://sun.aei.polsl.pl/~sdeor/index.php?page=silesia) and [enwik9](https://mattmahoney.net/dc/text.html), [CPython 3.13.2](https://www.python.org/downloads/release/python-3132/) .c and .h files under Objects, Python, Include, Modules and Parser, [Chinook](https://github.com/lerocha/chinook-database) and [Northwind](https://github.com/jpwhite3/northwind-SQLite3) SQLite copies and all JSON under main from [CLDR](https://github.com/unicode-org/cldr-json) Numbers 46.1.0.

Run from the checkout. The script removes its temporary work directory and preserves the supplied downloads. The first command compares 0.8 with the external codecs. The second runs Python code from a trusted ACA 0.7 checkout and includes the controls and isolated Windows memory measurements.

```sh
python -m examples.public_bench downloads --tar tar
python -m examples.public_bench downloads --reference ../ACA-0.7.0 --controls --profile
python -m examples.public_bench downloads --cases cldr cpython --methods file_dict file_plain
python -m examples.public_bench downloads --cases sqlite cldr --methods aca8 no_evolve
```
