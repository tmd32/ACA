# ACA 0.13 structural compression results

[Summary CSV](results/public-0.13.csv) · [Raw runs](results/public-0.13.json) · [Reproduction](../examples/compare_structural.py) · [Algorithm](STRUCTURAL.md)

Five public corpora contain 2,424 files and 1,297,263,073 bytes. ACA 0.13 structural archives totaled **267.586 MB** (20.63% of input). All 865,368 bytes saved over the new 0.12 compact run came from SQLite. Aggregate throughput changed from 636.3 to 626.4 MiB/s (-1.55%).

## Public workloads

| Input | 0.12 bytes | 0.13 bytes | Savings | 0.12 MiB/s | 0.13 MiB/s | Speed change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 206,812,040 | 206,812,040 | 0.00% | 755.9 | 748.0 | -1.04% |
| Silesia | 52,300,978 | 52,300,978 | 0.00% | 1275.6 | 1251.1 | -1.92% |
| SQLite | 5,340,556 | 4,475,188 | 16.20% | 325.5 | 322.9 | -0.81% |
| CPython C/H | 3,524,371 | 3,524,371 | 0.00% | 178.5 | 173.4 | -2.87% |
| CLDR JSON | 473,372 | 473,372 | 0.00% | 102.2 | 99.2 | -2.98% |
| Without enwik9 | 61,639,277 | 60,773,909 | 1.40% | 415.3 | 405.0 | -2.48% |
| All | 268,451,317 | 267,585,949 | 0.32% | 636.3 | 626.4 | -1.55% |

- SQLite split 1,290,687 local table and index leaf records across four groups. This can differ from the SQL table row count. Three groups selected Zstd and one selected LZMA2. Native throughput changed by -0.81%.
- CLDR tested 92,143 candidate objects. The prior column layout won on size. None of the public corpora selected a distant patch.
- The archives totaled 2,324,195 bytes less than the [earlier TAR + XZ 9e measurement](PUBLIC-0.10.md). Only the two ACA versions were rerun. enwik9 accounts for 77.1% of input. The corpora were also used during development.

## Times and variation

| Input | 0.12 pack s | 0.13 pack s | 0.12 restore s | 0.13 restore s | 0.12 MiB/s range | 0.13 MiB/s range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 75.67 | 74.59 | 1.2617 | 1.2750 | 503.7–806.4 | 668.3–805.0 |
| Silesia | 69.20 | 69.39 | 0.1585 | 0.1616 | 1206.0–1315.9 | 1237.2–1269.0 |
| SQLite | 13.88 | 25.46 | 0.0753 | 0.0759 | 293.1–330.6 | 311.1–329.5 |
| CPython C/H | 13.24 | 13.51 | 0.1438 | 0.1481 | 174.6–189.3 | 70.5–184.2 |
| CLDR JSON | 31.28 | 39.69 | 0.3051 | 0.3144 | 89.5–111.1 | 91.3–106.1 |

Pack times exclude planning and overlap development. Each archive was packed once. Restores ran one at a time. Ranges show the minimum and maximum throughput of five trials with the corresponding C modules. One separate portable SQLite restore passed in 6.31 seconds and is excluded from the table.

## Separate synthetic feature controls

| Input | Off bytes | On bytes | Savings | Off MiB/s | On MiB/s | Speed change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| JSON schema | 279,670 | 266,361 | 4.76% | 286.4 | 353.0 | +23.28% |
| Distant prediction | 3,703,617 | 2,967,444 | 19.88% | 2356.1 | 2198.8 | -6.68% |

Both comparisons freeze the base 0.13 plan and boundaries and toggle one feature. Content-defined chunking is off. The prediction case uses file frames. These synthetic inputs exercise specific conditions and are excluded from the public total.

- Eight JSON files contain 32,768 sensor objects with the same key order, punctuation and spaces. They shared 1 template.
- The first and last of 65 binary files start 129.75 MiB apart. Two bytes change in each 32-byte record. The prediction record used 49,943 bytes before metadata compression for a 786,432-byte target. The table reports whole archives. Restoring the last file alone without emitting the basis also passed.

## Measurement and reproduction

Windows 11, Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0 and Zstd 1.5.7. Both versions used their matching C extensions. Public inputs shared file manifests and SHA-256 digests, extension grouping, a 3 MiB sample, a local proposal function, automatic selection and compact planning. Version 0.13 enabled structural candidates. No external model was used.

Four workers and a 512 MiB soft target. Five rounds shuffled the public cases and alternated version order. Timing includes writes, internal integrity checks and publication. A separate untimed audit compared paths, lengths and SHA-256. No forced cache flush or fsync. Rates use medians per input. Aggregate rates divide input totals by the sum of those medians. ACA 0.13 also restored the five older archives. An early same-group prediction increased CLDR size. The final encoder references only closed groups. The `preliminary` records are excluded.

Run `python -m examples.compare_structural` from the source root for the synthetic controls. For the public comparison, prepare the downloads listed under `sources` in the raw JSON and a separate 0.12 installation. Install both native modules in their respective environments. Close decisions and timing can vary with load and hardware.

```sh
python -m examples.compare_structural --downloads downloads --reference ../ACA-0.12.0
```
