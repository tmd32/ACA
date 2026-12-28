# ACA 0.10 public corpus benchmark

[Raw JSON](results/public-0.10.json) · [Summary CSV](results/public-0.10.csv) · [Reproduction script](../examples/compare_compact.py) · [Word frames and fitting](COMPACT.md)

The five corpora contained 2,424 files and 1,297,263,073 bytes. **ACA 0.10 Deep** made the smallest combined archives. **ACA 0.9** had the lowest total restore time. Among outputs smaller than XZ 9e, **ACA 0.10 Fit** restored fastest at 372.2 MiB/s.

Input SHA-256 hashes match the prior study. ACA 0.9.0 and all eight external settings were rerun on the same machine. Each corpus produced one archive. enwik9 contributes 77.1% of the bytes. Its samples informed word coding and native optimization during development, limiting generalization to new inputs.

## Combined results

| Method | MB | Stored | Restore s | MiB/s |
| --- | ---: | ---: | ---: | ---: |
| ACA 0.10 Deep | 256.783 | 19.79% | 5.864 | 211.0 |
| ACA 0.10 Fit | 268.443 | 20.69% | 3.324 | 372.2 |
| TAR + XZ 9e | 269.910 | 20.81% | 10.940 | 113.1 |
| ACA 0.10 | 270.602 | 20.86% | 3.178 | 389.3 |
| ACA 0.9 Deep | 273.025 | 21.05% | 5.314 | 232.8 |
| TAR + Zstd 22 | 278.157 | 21.44% | 2.925 | 423.0 |
| ACA 0.9 | 284.204 | 21.91% | 2.698 | 458.6 |
| TAR + XZ 6 | 289.286 | 22.30% | 9.933 | 124.6 |
| TAR + Zstd 19 LDM | 294.417 | 22.70% | 2.787 | 443.9 |
| TAR + Zstd 19 | 300.449 | 23.16% | 2.802 | 441.6 |
| TAR + Zstd 6 | 362.035 | 27.91% | 2.761 | 448.2 |
| ZIP Zstd 6 | 366.912 | 28.28% | 3.240 | 381.8 |
| ZIP Deflate 6 | 416.805 | 32.13% | 3.122 | 396.2 |

MB is decimal and MiB is 1,048,576 bytes. Lower stored percentages mean smaller archives. Throughput divides all input bytes by the sum of five median restore times, each measured three times. All ACA results here use the 512 MiB scheduling target. The CSV includes timing ranges.

**Fit** favors restore speed. It took the SQLite group from Deep and the other 15 groups from regular 0.10, saving another 2.160 MB over regular. It retained 81.2% of the throughput of regular 0.9. **Deep** saved another 11.66 MB compared with Fit, increasing total restore time from 3.32 s to 5.86 s.

## Changes from 0.9 and XZ 9e

| Reference → result | MB delta | Size change | Throughput change |
| --- | ---: | ---: | ---: |
| ACA 0.9 → ACA 0.10 | -13.601 | -4.79% | -15.11% |
| ACA 0.9 → ACA 0.10 Fit | -15.761 | -5.55% | -18.85% |
| ACA 0.9 Deep → ACA 0.10 Deep | -16.241 | -5.95% | -9.39% |
| TAR + XZ 9e → ACA 0.10 | +0.692 | +0.26% | +244.21% |
| TAR + XZ 9e → ACA 0.10 Fit | -1.467 | -0.54% | +229.07% |
| TAR + XZ 9e → ACA 0.10 Deep | -13.127 | -4.86% | +86.54% |
| TAR + Zstd 22 → ACA 0.10 Fit | -9.714 | -3.49% | -12.02% |

Regular 0.10 exceeded XZ 9e by 692,203 bytes. Fit saved 1,467,397 bytes and restored at 3.29 times the XZ 9e throughput. Its total restore time changed by +0.627 seconds from regular 0.9.

## How Fit chose its frames

Regular and Deep are fixed profiles. Fit is a separate size-targeted experiment. After both profiles finished, its combined cap was set to 269,910,143 bytes, one byte below the measured XZ 9e total on these inputs. Each resulting archive is independently decodable.

The fitter checked matching raw hashes and group boundaries. It alternated three verified inverse probes per distinct encoding. Dynamic programming minimized the sum of median probe costs within budget. Parallel scheduling and file output are measured separately. The later end-to-end benchmark was not used to select frames.

| Corpus | Regular candidates | Deep candidates | Fit picks (regular / Deep) | Fit MB |
| --- | --- | --- | ---: | ---: |
| enwik9 | word-zstd-22 × 8 | word-lzma2-text × 8 | 8 / 0 | 206.812 |
| Silesia | zstd-19 × 1, zstd-22 × 3 | lzma2 × 4 | 4 / 0 | 52.317 |
| SQLite | zstd-19 × 1 | lzma2-text × 1 | 0 / 1 | 5.276 |
| CPython C/H | word-zstd-22 × 2 | word-lzma2-text × 2 | 2 / 0 | 3.524 |
| CLDR JSON | zstd-22 × 1 | lzma2-text × 1 | 1 / 0 | 0.514 |

The fit covered 16 groups. The cap includes 37,087 bytes of headers, metadata and fixed overhead. The state limit was never reached. An independent test enumerates all 65,536 combinations to check the minimum feasible sum of probe times. Producing Fit from scratch requires two complete candidate encodings, timing probes, output verification and extra temporary disk space.

## By corpus

Cells show compressed MB / restored MiB per second. Small speed differences on short runs may change with background load or file cache state.

| Method | enwik9 | Silesia | SQLite | CPython C/H | CLDR JSON |
| --- | ---: | ---: | ---: | ---: | ---: |
| ACA 0.10 | 206.812 / 432.5 | 52.317 / 1014.4 | 7.436 / 309.4 | 3.524 / 114.3 | 0.514 / 66.3 |
| ACA 0.10 Fit | 206.812 / 419.1 | 52.317 / 1169.2 | 5.276 / 94.4 | 3.524 / 126.5 | 0.514 / 75.4 |
| ACA 0.10 Deep | 199.248 / 230.5 | 48.471 / 262.5 | 5.276 / 98.4 | 3.315 / 106.8 | 0.473 / 66.7 |
| ACA 0.9 | 220.274 / 544.6 | 52.309 / 1127.3 | 7.434 / 310.0 | 3.668 / 108.8 | 0.518 / 69.0 |
| ACA 0.9 Deep | 215.294 / 267.5 | 48.471 / 261.2 | 5.276 / 91.3 | 3.510 / 108.5 | 0.473 / 66.4 |
| TAR + Zstd 6 | 285.806 / 743.7 | 61.231 / 756.4 | 9.653 / 498.1 | 4.543 / 68.2 | 0.803 / 39.7 |
| TAR + Zstd 19 | 235.274 / 741.3 | 52.842 / 759.1 | 8.090 / 414.1 | 3.625 / 63.0 | 0.619 / 39.8 |
| TAR + Zstd 19 LDM | 229.573 / 772.6 | 52.595 / 728.9 | 8.077 / 409.2 | 3.590 / 64.8 | 0.583 / 38.1 |
| TAR + Zstd 22 | 213.675 / 683.3 | 52.283 / 726.6 | 8.068 / 412.4 | 3.557 / 64.9 | 0.573 / 39.2 |
| TAR + XZ 6 | 230.154 / 141.5 | 49.213 / 122.6 | 5.765 / 98.4 | 3.531 / 53.5 | 0.623 / 38.3 |
| TAR + XZ 9e | 211.774 / 123.7 | 48.409 / 120.0 | 5.758 / 99.0 | 3.430 / 52.9 | 0.540 / 38.4 |
| ZIP Deflate 6 | 326.335 / 626.7 | 68.852 / 657.5 | 11.715 / 430.6 | 5.675 / 64.7 | 4.229 / 37.1 |
| ZIP Zstd 6 | 285.900 / 541.6 | 61.406 / 646.3 | 9.830 / 438.8 | 5.601 / 59.2 | 4.175 / 46.1 |

| Corpus | Smallest | Fastest | Fit size¹ | Fit speed² |
| --- | --- | --- | ---: | ---: |
| enwik9 | ACA 0.10 Deep | TAR + Zstd 19 LDM | -2.34% | -23.03% |
| Silesia | TAR + XZ 9e | ACA 0.10 Fit | +8.07% | +3.72% |
| SQLite | ACA 0.10 Fit / ACA 0.10 Deep / ACA 0.9 Deep | TAR + Zstd 6 | -8.38% | -69.55% |
| CPython C/H | ACA 0.10 Deep | ACA 0.10 Fit | +2.75% | +16.34% |
| CLDR JSON | ACA 0.10 Deep / ACA 0.9 Deep | ACA 0.10 Fit | -4.84% | +9.36% |

¹ Compared with XZ 9e. ² Compared with regular ACA 0.9. The size cap applies to the combined output only. Fit uses the same frames as Deep for SQLite and as regular 0.10 for the other four inputs. Speed differences between these equivalent archives reflect run-to-run variation.

## Four corpora excluding enwik9

This subset measures sensitivity to the single large text file. It reuses the same observations and Fit choices.

| Method | MB | Stored | Restore s | MiB/s |
| --- | ---: | ---: | ---: | ---: |
| ACA 0.10 Deep | 57.536 | 19.36% | 1.727 | 164.2 |
| ACA 0.9 Deep | 57.731 | 19.42% | 1.748 | 162.1 |
| TAR + XZ 9e | 58.137 | 19.56% | 3.228 | 87.8 |
| TAR + XZ 6 | 59.132 | 19.89% | 3.192 | 88.8 |
| ACA 0.10 Fit | 61.631 | 20.73% | 1.049 | 270.2 |
| ACA 0.10 | 63.790 | 21.46% | 0.973 | 291.4 |
| ACA 0.9 | 63.930 | 21.51% | 0.947 | 299.5 |
| TAR + Zstd 22 | 64.482 | 21.69% | 1.529 | 185.4 |
| TAR + Zstd 19 LDM | 64.844 | 21.81% | 1.552 | 182.6 |
| TAR + Zstd 19 | 65.175 | 21.93% | 1.515 | 187.1 |
| TAR + Zstd 6 | 76.230 | 25.64% | 1.478 | 191.8 |
| ZIP Zstd 6 | 81.012 | 27.25% | 1.479 | 191.7 |
| ZIP Deflate 6 | 90.470 | 30.43% | 1.601 | 177.1 |

enwik9 accounted for 98.8% of the 16.241 MB saved from 0.9 Deep to 0.10 Deep. Without enwik9, Fit exceeded XZ 9e by 3.494 MB. Deep still beat XZ 9e by 0.601 MB on those four inputs combined. Silesia was the only individual corpus where Deep exceeded XZ 9e, by 62,847 bytes.

## Workspace target and restore speed

These runs use the same archive bytes and change only the ACA scheduling target. These conditions allow up to four groups with separate small-file writers. The targets of 512 and 768 MiB are soft workspace estimates. Peak memory is the Windows peak working set in one fresh process per condition.

| Method | 512 target (MiB/s) | 768 target (MiB/s) | enwik9 peak MiB (512 / 768) | Silesia peak MiB (512 / 768) |
| --- | ---: | ---: | ---: | ---: |
| ACA 0.10 | 389.3 | 396.6 | 513.1 / 663.4 | 262.6 / 262.6 |
| ACA 0.10 Fit | 372.2 | 451.5 | 512.6 / 663.5 | 262.5 / 263.5 |
| ACA 0.10 Deep | 211.0 | 256.4 | 509.5 / 554.5 | 241.1 / 242.8 |
| ACA 0.9 | 458.6 | 583.8 | 507.8 / 656.7 | 262.5 / 262.5 |
| ACA 0.9 Deep | 232.8 | 278.4 | 506.3 / 588.9 | 242.1 / 239.8 |

Increasing the Fit target changed throughput by +21.32%. With both at 768 MiB, Fit delivered 77.3% of regular 0.9 throughput. Check the measured peak working sets on memory-constrained systems.

For enwik9 the same 0.10 archives were restored with automatic and streaming frame decoders. Both can use native inverse transforms. The direct path expands the frame at the end of the output buffer and reconstructs words from the front. Buffer costs and concurrency can differ.

| enwik9 | Stream MiB/s | Auto MiB/s | In flight (stream / auto) |
| --- | ---: | ---: | ---: |
| ACA 0.10 | 205.0 | 432.5 | 1 / 3 |
| ACA 0.10 Deep | 94.3 | 230.5 | 1 / 3 |

## Higher concurrency

This follow-up used a 1,280 MiB workspace target throughout. ACA 0.9 supports at most four concurrent groups. We enabled up to eight in 0.10. The configurable worker limit was added after the main trials began. The default of four, native module and compressed files stayed unchanged. All five inputs were restored three times per setting.

| Method | Group limit | Total MB | Restore s | MiB/s | Speed vs regular 0.9 at four |
| --- | ---: | ---: | ---: | ---: | ---: |
| ACA 0.9 | 4 | 284.204 | 1.831 | 675.8 | +0.00% |
| ACA 0.10 Fit | 8 | 268.443 | 1.993 | 620.9 | -8.12% |
| ACA 0.10 Deep | 8 | 256.783 | 3.246 | 381.1 | -43.60% |

At the same 1,280 MiB target, Fit retained 91.9% of regular 0.9 throughput. On enwik9 its measured peak working set was 1204 MiB compared with 656 MiB for regular 0.9. Much of the gain depends on spare RAM and CPU cores.

Only enwik9 contained more than four groups. We therefore compared four and eight directly on that file at the same workspace target. Each peak comes from one fresh process. Small inputs and I/O-bound restores may see little benefit.

| enwik9 | Max in flight | MiB/s | Peak MiB |
| --- | ---: | ---: | ---: |
| ACA 0.9 | 4 | 955.2 | 656.1 |
| ACA 0.10 Fit | 4 | 615.8 | 663.0 |
| ACA 0.10 Fit | 8 | 973.0 | 1204.5 |
| ACA 0.10 Deep | 4 | 353.1 | 565.6 |
| ACA 0.10 Deep | 8 | 569.9 | 960.9 |

Example command `python -m aca restore chosen.aca recovered8 --group-workers 8 --memory-mib 1280`. Choose a new output directory. Use the extended ACA module with native word frame support.

## Restoring without the extension

All five Fit archives were restored and verified once using standard Python without the ACA extension. The enwik9 compatibility check took 75.92 seconds. Use the extended C module with Zstd and LZMA2 for the speeds in the main comparison.

## Variation between rounds

The columns below divide total input by the sum of five times within the same round. The headline calculation takes the per-corpus medians first and can differ from the median of these three figures. With three runs, uncontrolled background activity and a warm file cache, small gaps are inconclusive.

| Method | Round 1 | Round 2 | Round 3 | Headline |
| --- | ---: | ---: | ---: | ---: |
| ACA 0.10 | 353.0 | 387.0 | 400.2 | 389.3 |
| ACA 0.10 Fit | 361.7 | 372.7 | 375.4 | 372.2 |
| ACA 0.10 Deep | 198.6 | 206.8 | 236.6 | 211.0 |
| ACA 0.9 | 431.0 | 455.5 | 488.2 | 458.6 |
| ACA 0.9 Deep | 226.4 | 231.1 | 273.5 | 232.8 |
| TAR + Zstd 6 | 449.3 | 448.4 | 448.2 | 448.2 |
| TAR + Zstd 19 | 444.9 | 345.8 | 431.4 | 441.6 |
| TAR + Zstd 19 LDM | 359.3 | 443.9 | 451.6 | 443.9 |
| TAR + Zstd 22 | 393.4 | 423.2 | 432.3 | 423.0 |
| TAR + XZ 6 | 124.7 | 116.1 | 125.3 | 124.6 |
| TAR + XZ 9e | 107.0 | 113.0 | 125.3 | 113.1 |
| ZIP Deflate 6 | 389.9 | 396.1 | 407.1 | 396.2 |
| ZIP Zstd 6 | 364.2 | 360.1 | 444.8 | 381.8 |
| ACA 0.9 768 MiB | 565.7 | 582.6 | 662.7 | 583.8 |
| ACA 0.9 Deep 768 MiB | 278.2 | 272.6 | 322.7 | 278.4 |
| ACA 0.10 768 MiB | 196.5 | 393.3 | 510.2 | 396.6 |
| ACA 0.10 Deep 768 MiB | 227.8 | 254.1 | 296.1 | 256.4 |
| ACA 0.10 Fit 768 MiB | 447.2 | 438.0 | 487.2 | 451.5 |
| ACA 0.9 1280 MiB / 4 workers | 680.4 | 672.3 | 672.2 | 675.8 |
| ACA 0.10 Fit 1280 MiB / 8 workers | 619.0 | 615.3 | 682.9 | 620.9 |
| ACA 0.10 Deep 1280 MiB / 8 workers | 399.5 | 379.9 | 376.6 | 381.1 |

## Method and limits

- Windows 11 build 26300, Ryzen 7 7800X3D, 64 GiB RAM, CPython 3.15.0 and Zstd 1.5.7. Each ACA version restored using its own extended C module.

- All ACA plans used extension grouping, at most 3 MiB for planning, three generations and the same local proposal callback. No external model was called. Restore needs no training data.

- 0.9 used `--auto` and 0.10 used `--compact`. Regular used `--goal balanced` and Deep used `--deep --goal smallest`. The native short-prefix inverse was optimized after the 0.10 encoding jobs began. Timed restores used the final decoder and the same archived bytes.

- Timing-sensitive Zstd choices on enwik9, Silesia and CLDR changed the 0.9 regular total by +26,451 bytes from the preceding publication. The 0.9 Deep and eight external archive lengths matched.

- Sorted PAX TAR used fixed timestamps. Zstd used a single frame with checksum and XZ a single stream. LDM used a 64 MiB window. ZIP compressed individual files. Sizes include all dictionaries and metadata and exclude reader executables.

- Windows bsdtar 3.8.9 restored TAR and ZIP Deflate. Python zipfile handled ZIP Zstd. Timings include folder creation, archive reads, internal checks, file writes and bsdtar startup. ACA and zipfile ran in process. Thread counts and internal checks differ.

- After packing and fitting, each round ran 92 conditions in shuffled order, one at a time. No cache purge or fsync was performed. Encoding jobs overlapped so their durations are excluded.

- Every output matched the original tree after the timer stopped, including directories, relative paths, lengths and SHA-256. The 357 restores comprise 195 primary runs, 75 higher-budget runs, six stream controls, 20 memory trials, five portable Fit restores without the ACA extension, 51 concurrency trials and five additional peak measurements.

## Inputs and reproduction

Inputs include all enwik9 and Silesia files, both SQLite databases, CPython 3.13.2 C and header files in Objects, Include, Parser, Modules and Python, and all main JSON files in CLDR Numbers 46.1.0. Downloads and benchmark archives are excluded from distribution.

| Corpus | Files | Input bytes | Sources |
| --- | ---: | ---: | --- |
| enwik9 | 1 | 1,000,000,000 | [enwik9.zip](https://mattmahoney.net/dc/enwik9.zip) |
| Silesia | 12 | 211,938,580 | [silesia.zip](https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip) |
| SQLite | 2 | 25,710,592 | [Chinook.sqlite](https://raw.githubusercontent.com/lerocha/chinook-database/master/ChinookDatabase/DataSources/Chinook_Sqlite.sqlite) · [northwind.sqlite](https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db) |
| CPython C/H | 959 | 26,921,242 | [cpython.tar.xz](https://www.python.org/ftp/python/3.13.2/Python-3.13.2.tar.xz) |
| CLDR JSON | 1,450 | 32,692,659 | [cldr.tgz](https://registry.npmjs.org/cldr-numbers-full/-/cldr-numbers-full-46.1.0.tgz) |

Save the files under their displayed names in `downloads`. The script checks SHA-256. Install the extended 0.10 module and provide a trusted folder containing ACA 0.9.0 and its native module. Run from the source root. Omit `--profile` outside Windows. The script cleans its temporary directory and preserves user-supplied downloads. Probe timings and Fit choices may change on another run.

```sh
python -m examples.compare_compact downloads --reference ../ACA-0.9.0 --controls --profile --portable --parallel
```
