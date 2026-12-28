# ACA 0.9 public corpus benchmark

[Raw JSON](results/public-0.9.json) · [CSV summary](results/public-0.9.csv) · [Reproduction script](../examples/compare_auto.py) · [Routing and native decoders](AUTO.md)

Five separate corpora contained 2,424 files and 1,297,263,073 bytes. **TAR + XZ 9e** made the smallest combined archives (269.910 MB). **ACA 0.9** restored the files fastest (449.2 MiB/s).

All baselines including 0.8 were rerun on the same PC. Input hashes and baseline archive lengths match the preceding study. enwik9 represents 77.1% of the input bytes. File creation can dominate the smaller corpora. These rankings depend on this hardware and workload.

## Combined results

| Method | MB | Stored | Restore s | MiB/s |
| --- | ---: | ---: | ---: | ---: |
| TAR + XZ 9e | 269.910 | 20.81% | 10.819 | 114.4 |
| ACA 0.9 Deep | 273.025 | 21.05% | 5.456 | 226.8 |
| ACA 0.8 Deep | 277.793 | 21.41% | 6.534 | 189.4 |
| TAR + Zstd 22 | 278.157 | 21.44% | 2.942 | 420.6 |
| ACA 0.9 | 284.177 | 21.91% | 2.754 | 449.2 |
| TAR + XZ 6 | 289.286 | 22.30% | 11.031 | 112.2 |
| ACA 0.8 | 290.193 | 22.37% | 2.863 | 432.2 |
| TAR + Zstd 19 LDM | 294.417 | 22.70% | 2.851 | 433.9 |
| TAR + Zstd 19 | 300.449 | 23.16% | 2.872 | 430.8 |
| TAR + Zstd 6 | 362.035 | 27.91% | 2.896 | 427.2 |
| ZIP Zstd 6 | 366.912 | 28.28% | 3.660 | 338.0 |
| ZIP Deflate 6 | 416.805 | 32.13% | 3.176 | 389.5 |

Stored percentage is archive size divided by input size. Lower is better. MB is decimal and MiB is 1,048,576 bytes. Throughput divides all input bytes by the sum of the five median wall times from three restores per condition. The CSV also records individual timing ranges.

## Changes with 0.9

Changes are relative to the first method in each row. Negative size and positive throughput changes are improvements.

| Change | MB delta | Size change | Throughput change |
| --- | ---: | ---: | ---: |
| ACA 0.8 → ACA 0.9 | -6.015 | -2.07% | +3.93% |
| ACA 0.8 Deep → ACA 0.9 Deep | -4.769 | -1.72% | +19.75% |
| TAR + Zstd 19 → ACA 0.9 | -16.272 | -5.42% | +4.27% |
| TAR + Zstd 22 → ACA 0.9 | +6.021 | +2.16% | +6.80% |
| TAR + Zstd 22 → ACA 0.9 Deep | -5.132 | -1.84% | -46.08% |
| TAR + XZ 9e → ACA 0.9 Deep | +3.115 | +1.15% | +98.30% |

enwik9 accounts for 99.5% of the regular byte savings over 0.8 and 98.7% of the Deep savings. On this input 0.9 changed 15 groups capped at 64 MiB to eight capped at 128 MiB, choosing Zstd 22 for regular and text-tuned LZMA2 for Deep. Group size and codec changed together, so their individual savings cannot be separated.

Compared with TAR + Zstd 19 LDM, the fastest external setting, regular 0.9 saved 3.48% in size and delivered 3.53% more throughput. Deep was 1.15% larger than TAR + XZ 9e and restored at 1.98 times its speed. Zstd 22 sits between the two ACA modes on both metrics.

## Per corpus

Each cell shows compressed MB / restored MiB per second. Small rank differences on short runs may change with background load and filesystem activity.

| Method | enwik9 | Silesia | SQLite | CPython C/H | CLDR JSON |
| --- | ---: | ---: | ---: | ---: | ---: |
| ACA 0.9 | 220.250 / 548.8 | 52.312 / 996.0 | 7.434 / 276.0 | 3.668 / 122.6 | 0.514 / 60.5 |
| ACA 0.8 | 226.235 / 625.7 | 52.336 / 863.5 | 7.436 / 259.4 | 3.668 / 95.4 | 0.518 / 42.1 |
| ACA 0.9 Deep | 215.294 / 261.6 | 48.471 / 267.4 | 5.276 / 86.4 | 3.510 / 105.9 | 0.473 / 59.1 |
| ACA 0.8 Deep | 220.000 / 223.3 | 48.471 / 230.3 | 5.308 / 76.8 | 3.534 / 81.9 | 0.480 / 41.4 |
| TAR + Zstd 6 | 285.806 / 720.8 | 61.231 / 770.8 | 9.653 / 477.7 | 4.543 / 59.9 | 0.803 / 37.5 |
| TAR + Zstd 19 | 235.274 / 729.2 | 52.842 / 755.6 | 8.090 / 423.2 | 3.625 / 63.6 | 0.619 / 37.3 |
| TAR + Zstd 19 LDM | 229.573 / 760.1 | 52.595 / 724.4 | 8.077 / 404.1 | 3.590 / 63.0 | 0.583 / 36.7 |
| TAR + Zstd 22 | 213.675 / 678.9 | 52.283 / 691.6 | 8.068 / 391.7 | 3.557 / 65.7 | 0.573 / 39.4 |
| TAR + XZ 6 | 230.154 / 124.0 | 49.213 / 117.4 | 5.765 / 98.2 | 3.531 / 52.3 | 0.623 / 35.4 |
| TAR + XZ 9e | 211.774 / 125.9 | 48.409 / 121.4 | 5.758 / 96.5 | 3.430 / 52.0 | 0.540 / 37.6 |
| ZIP Deflate 6 | 326.335 / 613.0 | 68.852 / 626.2 | 11.715 / 422.1 | 5.675 / 64.3 | 4.229 / 37.1 |
| ZIP Zstd 6 | 285.900 / 501.6 | 61.406 / 520.4 | 9.830 / 497.1 | 5.601 / 53.2 | 4.175 / 37.2 |

| Corpus | Smallest | Fastest | Regular speed¹ | Deep speed¹ |
| --- | --- | --- | ---: | ---: |
| enwik9 | TAR + XZ 9e | TAR + Zstd 19 LDM | -12.28% | +17.12% |
| Silesia | TAR + XZ 9e | ACA 0.9 | +15.34% | +16.10% |
| SQLite | ACA 0.9 Deep | ZIP Zstd 6 | +6.38% | +12.51% |
| CPython C/H | TAR + XZ 9e | ACA 0.9 | +28.54% | +29.36% |
| CLDR JSON | ACA 0.9 Deep | ACA 0.9 | +43.68% | +42.64% |

¹ Change from 0.8 to 0.9 in the same mode.

Regular throughput on enwik9 fell from 625.7 to 548.8 MiB/s. Shorter restore times on CLDR and CPython, both with many small files, offset this loss. Deep 0.9 made the smallest SQLite and CLDR archives. ZIP Zstd 6 restored SQLite fastest.

## Sensitivity to the large text corpus

To gauge the impact of enwik9 on the ranking, this breakdown combines the other four corpora using the same calculation and the same measured runs.

| Method | Four corpora MB | Stored | MiB/s |
| --- | ---: | ---: | ---: |
| ACA 0.9 Deep | 57.731 | 19.42% | 156.6 |
| ACA 0.8 Deep | 57.794 | 19.44% | 125.3 |
| TAR + XZ 9e | 58.137 | 19.56% | 87.5 |
| TAR + XZ 6 | 59.132 | 19.89% | 84.8 |
| ACA 0.9 | 63.928 | 21.51% | 278.9 |
| ACA 0.8 | 63.957 | 21.52% | 211.8 |
| TAR + Zstd 22 | 64.482 | 21.69% | 184.4 |
| TAR + Zstd 19 LDM | 64.844 | 21.81% | 177.5 |
| TAR + Zstd 19 | 65.175 | 21.93% | 181.2 |
| TAR + Zstd 6 | 76.230 | 25.64% | 180.2 |
| ZIP Zstd 6 | 81.012 | 27.25% | 161.2 |
| ZIP Deflate 6 | 90.470 | 30.43% | 174.9 |

## Encoder choices

0.9 measured size and verified inverse time on at most 384 KiB per family and competed shortlisted codecs on real groups. Counts below are final decisions. `lzma2-text` uses LZMA2 with `lc=4` and `pb=0` and can also be chosen for structured fields.

| Corpus | Kind and MiB cap | 0.9 regular | 0.9 Deep |
| --- | --- | --- | --- |
| enwik9 | text 128 | zstd-22 × 8 | lzma2-text × 8 |
| Silesia | binary 64 | zstd-19 × 2, zstd-22 × 2 | lzma2 × 4 |
| SQLite | sqlite 32 | zstd-22 × 1 | lzma2-text × 1 |
| CPython C/H | text 128 | zstd-19 × 2 | lzma2-text × 2 |
| CLDR JSON | json 32 | zstd-22 × 1 | lzma2-text × 1 |

Reversible layout programs were used on SQLite, CLDR JSON. The ten new archives contained 0 shared dictionaries in total. The JSON includes the routing decisions.

## Restore the same archive

The first two pairs read identical 0.8 archives with the old and new readers. The last two use 0.9 archives with `stream` and `auto`. Streaming retains the C layout kernels and standard-library codecs. The extended C module directly expanded all compressed groups under automatic dispatch here. Workspace estimates can affect concurrency.

| Reader change | Before MiB/s | After MiB/s | Change |
| --- | ---: | ---: | ---: |
| 0.8 → 0.9 | 432.2 | 295.3 | -31.66% |
| 0.8 Deep → 0.9 | 189.4 | 241.3 | +27.43% |
| 0.9 stream → auto | 319.9 | 449.2 | +40.42% |
| 0.9 Deep stream → auto | 164.1 | 226.8 | +38.15% |

The additional enwik9 control restricted both paths to one group in flight. The same archives and group boundaries were used. This measurement includes file writing and hashing as well as frame decoding.

| enwik9 | Serial stream MiB/s | Serial auto MiB/s | Serial change | Default in flight |
| --- | ---: | ---: | ---: | ---: |
| ACA 0.9 | 262.3 | 273.0 | +4.10% | 2 → 3 |
| ACA 0.9 Deep | 95.0 | 93.4 | -1.63% | 2 → 3 |

Full-run differences include frame decoding, group concurrency, parallel small-file output, hashing and filesystem activity. Holding concurrency constant controls one factor while retaining end-to-end I/O.

Both modes increased enwik9 concurrency from two to three groups at the default target. With one group in flight the direct path was about 4% faster in regular mode and about 2% slower in Deep. These results do not establish a universal speed advantage for the C routine itself.

## Follow-up on the 0.8 enwik9 archive

Reading the 0.8 regular enwik9 archive with 0.9 slowed down in the main run. After the primary and compatibility trials we reran three readers three times each on that archive in shuffled order. These nine post-hoc trials are separate from the ranking. See `followup_runs` in the JSON.

| Reader | In flight | Median s | MiB/s |
| --- | ---: | ---: | ---: |
| ACA 0.8 | 3 | 1.562 | 610.6 |
| ACA 0.9 auto | 4 | 2.885 | 330.6 |
| ACA 0.9 stream | 3 | 1.559 | 611.9 |

Automatic throughput varied from 283.0 to 759.3 MiB/s versus 597.0 to 613.8 MiB/s for streaming. The cause of the variation is unknown. For existing regular archives with slower automatic restores, try `--decoder stream` before repacking. This follow-up covers only the original enwik9 regular archive.

## Restore memory

Each condition ran once more in a fresh process for Windows peak working set including interpreter, index and I/O buffers. The default 512 MiB scheduling target is soft. A single group can exceed it.

| Reader configuration | enwik9 MiB | Silesia MiB |
| --- | ---: | ---: |
| ACA 0.8 | 510.6 | 493.9 |
| 0.8 → 0.9 | 348.8 | 260.3 |
| ACA 0.8 Deep | 507.1 | 433.1 |
| 0.8 Deep → 0.9 | 347.5 | 239.5 |
| 0.9 stream | 413.0 | 494.2 |
| ACA 0.9 | 505.6 | 260.2 |
| 0.9 Deep stream | 533.6 | 446.3 |
| ACA 0.9 Deep | 503.7 | 239.9 |

## Method

- Windows 11 build 26300, Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0 and Zstd 1.5.7. Both ACA versions used matching native modules, with extended frame support for 0.9.

- Both versions used extension grouping, up to 3 MiB of samples, three generations and the same local proposal callback. We checked that layout programs matched. No remote AI ran. Restore requires no model or training data. Planning used samples from the measured inputs, with no separate unseen test corpus.

- 0.8 enabled shared dictionary trials and added LZMA2 for Deep. 0.9 used `--auto --goal balanced` and `--auto --deep --goal smallest` respectively. Packing used four workers. Default restore allows up to four groups in flight. Probe times may change automatic decisions on a rerun.

- Sorted PAX TAR with fixed timestamps used one Zstd frame with checksum or one XZ stream. LDM used a 64 MiB window. ZIP used per-file compression. Sizes include container and metadata overhead and exclude executables.

- Windows bsdtar 3.8.9 handled TAR and ZIP Deflate. ZIP Zstd used Python zipfile. ACA and zipfile ran in process. Times include directory creation, reads, internal checks, file output and bsdtar startup. Thread counts and built-in verification differ.

- After all packing finished, each round ran 80 conditions in shuffled order, one at a time. There was no cache purge or fsync. Packing jobs overlapped, so encoding speed is excluded.

- All 297 restores matched the original paths, directories, file lengths and SHA-256 hashes. Checks ran outside the timer. There were 240 timed restores, 12 single-group controls, 16 memory trials, 20 compatibility restores and nine follow-up trials. Each of the ten new archives was read with 0.8 and with 0.9 without its optional extension.

## Inputs and reproduction

Inputs cover all of enwik9 and Silesia, both SQLite databases, CPython 3.13.2 C and header files under Objects, Include, Parser, Modules and Python, and all main JSON files in CLDR Numbers 46.1.0. The inputs are excluded from distribution.

| Corpus | Files | Input bytes | Sources |
| --- | ---: | ---: | --- |
| enwik9 | 1 | 1,000,000,000 | [enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) |
| Silesia | 12 | 211,938,580 | [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) |
| SQLite | 2 | 25,710,592 | [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) |
| CPython C/H | 959 | 26,921,242 | [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) |
| CLDR JSON | 1,450 | 32,692,659 | [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz) |

Save each file in `downloads` under its displayed name. The script checks SHA-256. Install the extended 0.9 module and supply a trusted folder containing 0.8 and its matching C module. Run from the source root. Omit `--profile` outside Windows. Temporary files are cleaned up and user-supplied downloads are kept. The separate compatibility checks are excluded from speed results.

```sh
python -m examples.compare_auto downloads --reference ../ACA-0.8.0 --controls --profile
```
