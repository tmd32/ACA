# ACA 0.11 and 0.10 compression and restore performance

[Summary CSV](results/public-0.11.csv) · [Measurements](results/public-0.11.json) · [Reproduction](../examples/compare_performance.py) · [Algorithm](COMPACT.md)

One balanced 0.11 pack per corpus produced **268.474 MB** in total. This saved 2.120 MB from the fresh balanced 0.10 run. Restore throughput changed by +25.28% at the default setting and -1.23% at the larger setting.

These archives were 1,435,663 bytes smaller than TAR + XZ 9e and 31,734 bytes larger than 0.10 Fit in the [preceding study](PUBLIC-0.10.md). These two reference sizes are historical. Ordinary 0.11 needs no size target or second complete archive. Savings over XZ depend on the input.

## Five public corpora

The inputs contain 2,424 files and 1,297,263,073 bytes. The two reader settings are 512 MiB with up to four groups and 1,280 MiB with up to eight. Workspace targets are soft scheduling estimates. MB is decimal. Rates use MiB/s.

| Profile | MB | Stored | 512 time (s) | 512 rate (MiB/s) | 1280 time (s) | 1280 rate (MiB/s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ACA 0.10 | 270.594 | 20.86% | 2.841 | 435.5 | 1.794 | 689.7 |
| ACA 0.10 + SQLite Deep | 268.436 | 20.69% | 3.007 | 411.4 | 1.964 | 630.0 |
| ACA 0.11 | 268.474 | 20.70% | 2.267 | 545.6 | 1.816 | 681.3 |
| ACA 0.11 + enwik9 96 MiB | 270.502 | 20.85% | 1.803 | 686.0 | 1.752 | 706.2 |

The SQLite Deep row uses 0.10 Deep for SQLite to mirror the previous Fit choice. The 96 MiB row uses smaller 0.11 groups for enwik9. Both reuse the four other measurements from their respective regular profiles. The fitter was not rerun.

Against the newly measured 0.10 mix, 0.11 changed archive size by +38,897 bytes and default throughput by +32.63%. The regular 0.10 and 0.11 enwik9 archives had identical SHA-256 digests.

At the default memory target the 96 MiB enwik9 variant reached 686.0 MiB/s and exceeded the prior XZ 9e size by 592,214 bytes. Three trials on one machine give limited precision for small changes.

## Per corpus

| Corpus | Files | 0.10 MB | 0.11 MB | 0.10 MiB/s | 0.11 MiB/s | Rate change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 1 | 206.812 | 206.812 | 467.1 | 656.4 | +40.52% |
| Silesia | 12 | 52.309 | 52.301 | 1243.0 | 1288.9 | +3.69% |
| SQLite | 2 | 7.434 | 5.323 | 340.0 | 275.0 | -19.12% |
| CPython C/H | 959 | 3.524 | 3.524 | 132.5 | 150.6 | +13.61% |
| CLDR JSON | 1450 | 0.514 | 0.514 | 84.1 | 78.4 | -6.89% |

Per-corpus rates use the default settings. A timing-sensitive Zstd level decision differed on Silesia. Since enwik9 accounts for 77.1% of input bytes, the following table also reports the other four corpora.

## Excluding enwik9

| Profile | MB | Stored | 512 time (s) | 512 rate (MiB/s) | 1280 time (s) | 1280 rate (MiB/s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ACA 0.10 | 63.782 | 21.46% | 0.799 | 354.8 | 0.889 | 319.1 |
| ACA 0.10 + SQLite Deep | 61.624 | 20.73% | 0.966 | 293.6 | 1.059 | 267.8 |
| ACA 0.11 | 61.662 | 20.74% | 0.814 | 348.1 | 0.815 | 347.8 |
| ACA 0.11 + enwik9 96 MiB | 61.662 | 20.74% | 0.814 | 348.1 | 0.815 | 347.8 |

## Run-to-run variation

| enwik9 | Target MiB | Run 1 (s) | Run 2 (s) | Run 3 (s) |
| --- | ---: | ---: | ---: | ---: |
| ACA 0.10 | 512 | 2.042 | 3.179 | 1.869 |
| ACA 0.11 | 512 | 1.245 | 1.963 | 1.453 |
| ACA 0.11 + enwik9 96 MiB | 512 | 0.963 | 0.996 | 0.989 |
| ACA 0.10 | 1280 | 0.905 | 0.734 | 1.082 |
| ACA 0.11 | 1280 | 0.939 | 1.001 | 2.276 |
| ACA 0.11 + enwik9 96 MiB | 1280 | 0.792 | 3.772 | 0.937 |

## Paired reads of a single enwik9 archive

Variation in the main experiment prompted 24 additional restores of the same 0.10 enwik9 file. Six paired rounds alternate both reader order and workspace order. These observations are separate from the main totals. The ranges are the observed minima and maxima.

| Target MiB | 0.10 MiB/s (range) | 0.11 MiB/s (range) | Rate change | Rounds won by 0.11 |
| --- | ---: | ---: | ---: | ---: |
| 512 | 438.8 (319.9–443.9) | 792.8 (594.0–817.4) | +80.70% | 6/6 |
| 1280 | 1167.6 (352.2–1288.9) | 1094.3 (608.9–1360.7) | -6.28% | 4/6 |

## Restoring a file in batches

If each selected group writes one range into the same file and the worker or memory limit requires multiple batches, 0.11 reuses one output handle. Workers decode and verify in parallel and serialize seek plus write. Independent handles remain in use for a single batch or multiple outputs. The `shared_output` field records the decision.

The initial 0.11 build without handle reuse reached 407.8 MiB/s on the five corpora at the default workspace target. The primary, cross-version and paired checks were repeated with the final implementation. Preliminary observations are archived in `pre_shared_output` and excluded from all reported totals.

## Encoding speed and scope

The first 16 MiB of enwik9 were compressed as one in-memory group in alternating order three times per version. Median times were 9.502 s for 0.10 and 2.286 s for 0.11, a speed ratio of 4.16×. All six payloads had identical SHA-256 digests. The timer includes vocabulary construction, competing plain candidates and frame compression. It excludes planning, disk I/O and post-encode validation.

All eight regular enwik9 groups passed the sample and full Zstd 6 control, skipping the plain Zstd 22 trial. Whole-file packing overlapped other work. Its times of 460.7 s and 96.2 s are observations only. The heuristic can miss a smaller plain level 22 frame. Deep retains the full competition.

## Changes in this release

1. An optional C encoder builds ACA9 word streams. The inverse packs short prefix expansions into 16 bytes.
2. SQLite produced four groups with an 8 MiB limit and selected the LZMA2 page configuration. It moved from 7.434 MB on regular 0.10 to 5.323 MB.
3. Frame decoding overlaps the stream checksum. Groups with at least 384 single-extent files use up to eight file-writing lanes.
4. Using 96 MiB groups on enwik9 instead of 128 MiB added 2,027,877 bytes. To try this, plan with `--group-mib 96`.

## Method and limitations

Tests ran on Windows 11 with a Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0, Zstd 1.5.7 and the version-matched native modules. The same enwik9, Silesia, two SQLite databases, CPython 3.13.2 C/H files and CLDR Numbers 46.1.0 JSON matched the previous paths, byte lengths and SHA-256 manifests. These inputs informed tuning. Results may differ on new data.

Each encode used `--compact --by-extension --evolve 3 --sample-mib 3` and the same local proposal callback. Only SQLite Deep added `--deep --goal smallest`. No external model was used. After packing, 24 conditions were shuffled in each of three rounds. Each serial timing included archive reads, internal verification, writing actual files and publishing the staged directory. No cache purge or fsync was used.

All 108 restores (72 primary, 12 cross-version and 24 paired) passed checks for directories, relative paths, sizes and SHA-256 outside the timer. Aggregate rate divides input bytes by the sum of corpus-specific median times. CSV includes ranges. Load and caching can change small differences. Both versions use the same ACA9 format.

The first attempt stopped after one complete round when a CPython restore hit Windows error 5 at directory publication. All data from that attempt were discarded. We added up to five bounded retries for Windows access errors at that step in 0.11 and repeated all three rounds. If a destination appears, publication stops. The final 0.11 reader recorded 0 retries including cross-checks. Any retry delays count toward latency.

## Reproduction

Use the preceding pinned downloads and both extended native modules. Supply only a trusted installation for `--reference`. The script packs sequentially, runs the same restore checks and removes its temporary directory. Download identities are in the previous report.

```sh
python -m examples.compare_performance downloads --reference ../ACA-0.10.0
```
