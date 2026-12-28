# ACA 0.15 public compression tests

[CSV](results/public-0.15.csv) · [JSON](results/public-0.15.json) · [Reference runner](../examples/compare_tables.py) · [Columns](TABLES.md) · [Format](FORMAT.md#ac12-columns) · [Interactive report](PUBLIC-0.15.html) · [한국어](PUBLIC-0.15.ko.md)

**On four delimited and JSON files, 189,309,161 bytes became 6,954,860 bytes.** ACA 0.15 Balanced used 55.10% fewer bytes than TAR + XZ 9e and restored files at 4.18× its throughput. On the two inputs set aside before tuning, the gain over ACA 0.14 was 12.50% in size, with a 2.90% drop in throughput.

Keep the original files and test a stable copy before estimating storage or restore time for a larger project. Input mixes differ. These results do not predict the size of a 600 GB project.

## Four table and JSON inputs

| Method | Stored bytes | Remaining | Sum of medians (ms) | Files (MiB/s) | Serial RAM (MiB/s) |
|  ---  |  ---:  |  ---:  |  ---:  |  ---:  |  ---:  |
| ACA 0.14 | 17,228,645 | 9.10% | 495.43 | 364.41 | 427.64 |
| ACA 0.15 | 6,954,860 | 3.67% | 252.55 | 714.85 | 412.21 |
| TAR + Zstd 6 | 25,239,098 | 13.33% | 338.94 | 532.66 | 564.02 |
| TAR + Zstd 22 | 17,325,827 | 9.15% | 423.97 | 425.83 | 520.79 |
| TAR + XZ 9e | 15,488,448 | 8.18% | 1055.22 | 171.09 | 165.71 |
| ACA 0.15 Deep | 6,733,036 | 3.56% | 328.22 | 550.06 | 258.20 |

The file test used up to four ACA group workers. Across nine complete rounds ACA 0.15 finished sooner than ACA 0.14 in 9 and TAR + XZ in 9. The RAM test has one worker, preloaded frames and an output digest. ACA 0.15 was slower there than ACA 0.14 and Zstd 6. The speedup on disk relies on parallel work.

Each cell gives complete archive bytes / file restore MiB/s. Each dataset was archived on its own.

| Input | ACA 0.14 | ACA 0.15 | ACA 0.15 Deep | TAR + XZ 9e |
|  ---  |  ---:  |  ---:  |  ---:  |  ---:  |
| GHCN 1890 | 3,115,655 / 221.1 | 841,941 / 720.6 | 834,195 / 693.5 | 2,540,652 / 235.0 |
| UCI Power | 13,402,185 / 495.8 | 5,490,950 / 855.5 | 5,295,628 / 628.4 | 12,056,128 / 161.3 |
| UCI Air Quality | 215,332 / 124.0 | 126,496 / 98.1 | 117,288 / 58.1 | 186,196 / 27.0 |
| Vega Flights | 495,473 / 257.3 | 495,473 / 259.6 | 485,925 / 185.6 | 705,472 / 167.6 |

| Input | TAR + Zstd 6 | TAR + Zstd 22 |
|  ---  |  ---:  |  ---:  |
| GHCN 1890 | 4,983,768 / 510.1 | 3,088,557 / 448.3 |
| UCI Power | 19,069,880 / 597.8 | 13,280,091 / 450.2 |
| UCI Air Quality | 240,865 / 47.6 | 216,258 / 44.4 |
| Vega Flights | 944,585 / 366.4 | 740,921 / 333.5 |

## What transferred to unseen inputs

| Set and method | Input bytes | Stored bytes | Remaining | MiB/s |
|  ---  |  ---:  |  ---:  |  ---:  |  ---:  |
| Development · ACA 0.14 | 178,660,204 | 16,517,840 | 9.25% | 376.26 |
| Development · ACA 0.15 | 178,660,204 | 6,332,891 | 3.54% | 816.44 |
| Development · ACA 0.15 Deep | 178,660,204 | 6,129,823 | 3.43% | 643.83 |
| Development · TAR + XZ 9e | 178,660,204 | 14,596,780 | 8.17% | 175.41 |
| Holdout · ACA 0.14 | 10,648,957 | 710,805 | 6.67% | 238.44 |
| Holdout · ACA 0.15 | 10,648,957 | 621,969 | 5.84% | 231.53 |
| Holdout · ACA 0.15 Deep | 10,648,957 | 603,213 | 5.66% | 159.74 |
| Holdout · TAR + XZ 9e | 10,648,957 | 891,668 | 8.37% | 121.08 |

Development used weather and power consumption. The AC12 transform, C reader and probe functions were hashed before downloading air quality and flights. The new automatic route activated for air quality. On flights it retained the existing JSON key stream. Both Balanced versions used the same byte count on that file.

| Input | Probe bytes | Control | Columns | Route |
|  ---  |  ---:  |  ---:  |  ---:  |  ---:  |
| GHCN 1890 | 196,608 | 19,264 | 13,912 | table |
| UCI Power | 196,608 | 30,130 | 12,810 | table |
| UCI Air Quality | 196,608 | 62,578 | 30,300 | table |
| Vega Flights | 196,608 | 11,835 | 14,508 | json |

The replayed planner samples disjoint blocks, then compares compressed probes under Zstd 6. A table layout must beat the control by at least 10%. These are screening measurements. Only a full pack accounts for all groups, headers, literal spans and hashes.

## Which steps saved bytes

Each stage reuses the same cuts and Zstd 22. The smallest complete payload among plain and eligible transformed candidates is counted in each group. Each candidate is inverted and checked. Row counts refer to parsed rows and can exclude headers and fragments.

| Cumulative stage | GHCN 1890 | UCI Power |
|  ---  |  ---:  |  ---:  |
| Plain | 3,105,437 | 13,684,153 |
| Separate columns | 1,047,046 | 7,993,726 |
| Local dictionaries | 1,035,914 | 7,691,733 |
| Numeric differences | 963,106 | 6,570,393 |
| Common factors | 963,106 | 5,789,871 |
| Related columns | 963,106 | 5,513,380 |
| Partition rows | 890,488 | 5,513,380 |
| Keyed history | 861,062 | 5,513,380 |
| Sparse outliers | 841,503 | 5,489,980 |
| Fixed archive bytes | 438 | 970 |
| Final bytes | 841,941 | 5,490,950 |

Keyed histories retain previous values in a bounded table. Large residuals can use a separate stream to avoid reserving a second byte for every row. Power consumption benefited from normalization and linear prediction across columns. Keyed histories did not help that file. The effect of each stage depends on the preceding stages and input.

## Observed encoding time in seconds

| Input | ACA 0.14 | ACA 0.15 | ACA 0.15 Deep | TAR + Zstd 22 | TAR + XZ 9e |
|  ---  |  ---:  |  ---:  |  ---:  |  ---:  |  ---:  |
| GHCN 1890 | 78.77 | 24.76 | 37.01 | 71.49 | 80.64 |
| UCI Power | 166.20 | 68.69 | 119.91 | 217.75 | 219.81 |
| UCI Air Quality | 0.33 | 0.98 | 1.84 | 0.22 | 0.23 |
| Vega Flights | 23.12 | 17.11 | 27.89 | 5.65 | 5.24 |

One observation per archive with variable background load. Some compression and development jobs overlapped. The numbers exclude ACA planning and construction of the uncompressed TAR. Use these as cost indications. The repeated restore rounds ran separately from our other timed or compute-heavy jobs.

## The previous five public workloads

These 1,297,263,073 bytes are separate from the four newer inputs. The 0.14 and external archives were reused after matching their previous SHA-256 digests. The 0.15 archives were packed in this run. Each of the five readers or settings was timed again in seven rotations.

| Method | Stored bytes | Remaining | Sum of medians (ms) | Files (MiB/s) |
|  ---  |  ---:  |  ---:  |  ---:  |  ---:  |
| ACA 0.14 | 257,904,217 | 19.88% | 2053.86 | 602.36 |
| ACA 0.15 | 257,597,579 | 19.86% | 2050.28 | 603.41 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 2932.11 | 421.94 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 3064.16 | 403.75 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 10657.90 | 116.08 |

| Input | ACA 0.14 | ACA 0.15 | TAR + XZ 9e |
|  ---  |  ---:  |  ---:  |  ---:  |
| enwik9 | 203,170,817 / 816.1 | 203,170,817 / 789.9 | 211,773,576 / 131.5 |
| Silesia | 48,149,428 / 606.1 | 47,893,283 / 728.7 | 48,408,536 / 115.9 |
| SQLite | 2,942,683 / 781.4 | 2,892,190 / 438.5 | 5,758,284 / 88.0 |
| CPython | 3,248,820 / 166.4 | 3,248,820 / 162.6 | 3,429,892 / 49.4 |
| CLDR | 392,469 / 85.2 | 392,469 / 88.6 | 539,856 / 36.2 |

| Input | TAR + Zstd 6 | TAR + Zstd 22 |
|  ---  |  ---:  |  ---:  |
| enwik9 | 285,805,577 / 698.9 | 213,674,948 / 664.7 |
| Silesia | 61,231,477 / 728.4 | 52,283,216 / 678.1 |
| SQLite | 9,652,692 / 473.1 | 8,068,196 / 396.5 |
| CPython | 4,542,724 / 67.6 | 3,557,316 / 62.0 |
| CLDR | 802,835 / 36.3 | 573,075 / 36.5 |

The enwik9 file supplies 77.1% of the input. Excluding it, ACA 0.14 restored at 320.23 MiB/s and ACA 0.15 at 336.31 MiB/s. A new balanced plan can select a different method even on identical input because its close-call decisions include measured inverse costs.

ACA 0.15 measured lower file throughput than 0.14 on enwik9, SQLite, CPython. Check the raw repeats for variance. Small differences in identical streams can reflect host load.

Byte-identical archives across the two releases occurred on enwik9, CPython, CLDR.

Silesia had no new table groups. A large mixed binary family used 16 MiB groups. The encoder reconsidered three text-heavy groups and saved 690,423 bytes relative to their same-boundary fallback frames. The net size difference also includes the cost of smaller groups. SQLite selected one LZMA2 row group and three Zstd row groups. Its 0.14 control used four Zstd row groups.

## Separate Silesia experiments

These exploratory runs used development readers. Each comparison alternated or rotated order and verified every restored tree. Compare within a row. These runs have different host loads from the main comparison.

| Change | Rounds | Before MiB/s | After MiB/s | In 0.15 |
|  ---  |  ---:  |  ---:  |  ---:  |  ---:  |
| Delay early lightweight work | 12 | 574.8 | 380.3 | No |
| Move costly groups forward on disk | 9 | 546.2 | 275.4 | No |
| Reuse handles for split files | 9 | 428.9 | 595.2 | Yes |

The release reuses at most 32 handles in a bounded set of split files. Per-file locks protect the file position. This does not change archive bytes. The original dispatch order is retained.

## Scope and verification

Windows-11-10.0.26300-SP0 · AMD Ryzen 7 7800X3D · 64 GiB · CPython 3.15.0 · Zstd 1.5.7 · bsdtar 3.8.9

- A complete file test reconstructs the destination under a new temporary directory. ACA runs in-process with its matching extended native module, a 512 MiB concurrency target and up to four group workers. The external reader is a fresh Windows TAR process. Its startup time is included, which matters for small inputs. The host file cache was not flushed.
- Both paths include writes. The timer includes ACA's normal integrity checks and final publication. External runs use normalized PAX TAR archives with Zstd 6, Zstd 22 or XZ preset 9 extreme. An independent tree comparison after each run checks relative names, exact sizes and SHA-256. Archives are hashed before and after each series.
- Median times are computed for each dataset and method. Combine datasets by dividing total input MiB by the sum of these medians. The JSON also records the time of each run and every full-round total. MiB means 1,048,576 bytes. Archive sizes include the entire container.
- The memory control runs serially. It preloads independent frames and excludes file I/O, index construction and process startup. ACA expands and hashes each group. External readers expand and hash the canonical TAR, including its small header and padding. The Zstd control uses the same native frame reader as ACA. The XZ control uses Python's liblzma binding. Every output is checked against the original file again outside the timer.
- The main comparisons completed 216 + 175 file restores and 216 serial memory checks. The current reader also restored nine older archives and the portable reader restored the four new table-suite archives. All 404 full restores and 216 serial checks passed. A further 96 Silesia pilot restores are recorded separately. This is a single-host observation, with no statistical significance claim.

## Public sources

The reference runner checks the extracted file hashes. No corpus files are redistributed. NOAA's by-year files can change. A later download can require the exact archived revision to reproduce these results.

- NOAA NCEI, GHCN-Daily [1890 CSV](https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_year/1890.csv.gz) · [field definitions](https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme-by_year.txt).
- Hebrail, G. & Berard, A. (2006). [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Vito, S. (2008). [Air Quality](https://doi.org/10.24432/C59K5F). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See also De Vito et al., *Sensors and Actuators B*, 129(2), 2008, as requested by the [dataset record](https://archive.ics.uci.edu/dataset/360/air+quality).
- U.S. Bureau of Transportation Statistics via [Vega Datasets, 200,000 flights](https://vega.github.io/vega-datasets/datasets/flights_200k_json/). [JSON file](https://cdn.jsdelivr.net/npm/vega-datasets@3/data/flights-200k.json).

| Source file | Bytes | SHA-256 |
|  ---  |  ---:  |  ---:  |
| 1890.csv | 45,699,449 | `d06eb41f50aa7886b01a76c6c6b1a63cb4b1fdcbe36f410ec799ca91d7c4d209` |
| household_power_consumption.txt | 132,960,755 | `4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7` |
| AirQualityUCI.csv | 785,065 | `13277ae5d8581e80b7be09d47c7d3d06fe9b8e957078f2cf6e859f955e62f996` |
| flights-200k.json | 9,863,892 | `82c60682ccdec1a9cf1102b2a011bef789243053f1ac01a531580c72be3d8bc0` |

The five classic inputs use the [previous corpus definitions](BENCHMARKS.md) and [pinned inputs](results/public-0.14.json). These include SQLite example databases and subsets of CPython and CLDR.

## Reproduction

Run from the 0.15 source root with its extended native build. Set up a separate trusted 0.14 installation with its own native build. Place the four unmodified extracted files directly under `tables` and the pinned classic downloads under `downloads`. Use a TAR reader with XZ and Zstd support. The runner uses fresh temporary directories and requires Python assertions.

```sh
python -m examples.compare_tables --inputs tables --reference ../ACA-0.14-install --rounds 9 --deep --memory-test --portable --study > tables.jsonl
python -m examples.compare_tables --suite classic --inputs downloads --reference ../ACA-0.14-install --rounds 7 > classic.jsonl
```

The scripts rebuild the controls. An adaptive plan or system load can change a codec choice or timing. All input identities, per-run observations, stage totals, and measured controls are in the linked JSON.
