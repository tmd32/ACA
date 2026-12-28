# ACA 0.14 on public data

[Summary CSV](results/public-0.14.csv) · [Raw timings and input hashes](results/public-0.14.json) · [Reproduction script](../examples/compare_optimized.py) · [How AC11 works](OPTIMIZE.md) · [한국어](PUBLIC-0.14.ko.md)

Five corpora, 2,424 files and 1,297,263,073 bytes. **ACA 0.14 Balanced produced 257.904 MB**. It saved 3.62% against ACA 0.13 and 4.45% against TAR + XZ 9e. The balanced archives were smaller than XZ 9e on all five inputs. Aggregate extraction reached 493.3 MiB/s (+8.78% against 0.13, 5.56× the XZ pipeline).

## Size and full extraction

| Method | Bytes | % of input | Pack s | Restore s | MiB/s | Round range s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ACA 0.13 | 267,585,949 | 20.63% | 236.3 | 2.728 | 453.4 | 2.447–3.382 |
| ACA 0.14 | 257,904,217 | 19.88% | 572.8 | 2.508 | 493.3 | 2.352–3.118 |
| ACA 0.14 Fast | 260,410,928 | 20.07% | 799.3 | 2.388 | 518.0 | 2.201–3.482 |
| ACA 0.14 Deep | 251,789,036 | 19.41% | 1,896.8 | 4.809 | 257.3 | 4.689–5.550 |
| TAR + Zstd 6 | 362,035,305 | 27.91% | 12.7 | 3.603 | 343.4 | 3.330–4.196 |
| TAR + Zstd 22 | 278,156,751 | 21.44% | 736.4 | 3.800 | 325.6 | 3.393–4.446 |
| TAR + XZ 9e | 269,910,144 | 20.81% | 634.7 | 13.941 | 88.7 | 11.443–15.840 |

Smaller percentages mean smaller archives. Throughput uses the sum of per-case median times. The last column spans the seven complete rounds, so it can differ from that estimator. The single pack timings exclude planning and TAR assembly and overlap other activity. Treat them as cost estimates.

Deep saved another 2.37% over Balanced. Fast used only Zstd-based routes and took 0.97% more space than Balanced. Its Silesia archive exceeded XZ 9e. No profile wins on every metric.

## Where the difference came from

| Input | 0.13 bytes | 0.14 bytes | Zstd 22 bytes | XZ 9e bytes | Saved vs 0.13 | Saved vs XZ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 206,812,040 | 203,170,817 | 213,674,948 | 211,773,576 | 1.76% | 4.06% |
| Silesia | 52,300,978 | 48,149,428 | 52,283,216 | 48,408,536 | 7.94% | 0.54% |
| SQLite | 4,475,188 | 2,942,683 | 8,068,196 | 5,758,284 | 34.24% | 48.90% |
| CPython C/H | 3,524,371 | 3,248,820 | 3,557,316 | 3,429,892 | 7.82% | 5.28% |
| CLDR JSON | 473,372 | 392,469 | 573,075 | 539,856 | 17.09% | 27.30% |
| Excluding enwik9 | 60,773,909 | 54,733,400 | 64,481,803 | 58,136,568 | 9.94% | 5.85% |

Full extraction in MiB/s

| Input | 0.13 | 0.14 | Fast | Deep | Zstd 6 | Zstd 22 | XZ 9e | 0.14 vs 0.13 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| enwik9 | 547.8 | 677.2 | 668.4 | 285.3 | 546.7 | 533.8 | 96.4 | +23.6% |
| Silesia | 908.4 | 537.1 | 844.4 | 305.5 | 641.8 | 520.8 | 99.5 | -40.9% |
| SQLite | 249.7 | 672.9 | 628.5 | 356.4 | 435.4 | 313.0 | 81.3 | +169.5% |
| CPython C/H | 124.8 | 121.0 | 113.6 | 95.6 | 55.3 | 53.7 | 40.9 | -3.0% |
| CLDR JSON | 67.6 | 65.6 | 68.2 | 66.7 | 30.5 | 29.2 | 28.6 | -3.0% |
| Excluding enwik9 | 287.1 | 257.7 | 294.8 | 193.3 | 152.5 | 140.8 | 70.0 | -10.2% |

- enwik9 accounts for 77.1% of the input. The ten AC11 groups separated 14,428,077 number runs and reused text tokens. The measured peak working set of the pack process was 2.07 GiB with the 2,048 MiB scheduling target. It is a soft target.
- Silesia used three LZMA2 groups, four signal transforms with Zstd and two plain Zstd groups. Slower Silesia extraction is the main tradeoff for its 7.94% saving against 0.13.
- SQLite used four Zstd groups. It separated 1,288,279 local leaf records and encoded 606,759 references back to table records. Records include indexes, so this count can exceed the number of SQL rows.
- CLDR separated 457,805 fields into 56 streams. 41 streams used narrower reversible encodings. The JSON text, escape choices and ordering are preserved byte for byte.
- The five main corpora selected no cross-file predictions in Balanced. The next experiment isolates this feature.

## Versions of the same project

Separate test on 2,872 C and header files (80,769,535 bytes) from CPython 3.13.1, 3.13.2 and 3.13.3. All versions are archived together. These bytes are excluded from the main results.

| Method and group target | Bytes | Pack s | Restore s | MiB/s |
| --- | ---: | ---: | ---: | ---: |
| 0.13 / 128 MiB | 3,553,069 | 28.15 | 0.4018 | 191.7 |
| 0.14 / 96 MiB | 3,284,675 | 37.65 | 0.4363 | 176.5 |
| 0.13 / 8 MiB | 4,997,415 | 10.94 | 0.4853 | 158.7 |
| 0.14 / 8 MiB, prediction off | 4,740,996 | 20.50 | 0.4242 | 181.6 |
| 0.14 / 8 MiB, prediction on | 3,384,287 | 17.30 | 0.4516 | 170.6 |
| TAR + Zstd 6 | 13,615,675 | 0.64 | 1.2383 | 62.2 |
| TAR + Zstd 22 | 3,598,699 | 17.43 | 1.1968 | 64.4 |
| TAR + XZ 9e | 3,471,140 | 27.71 | 1.3382 | 57.6 |

With 8 MiB groups, turning on prediction saved **28.62%**. Restore throughput changed by -6.07%. The encoder reused 187 blocks across files. Of 185 prefix references, 177 crossed a length change. The longest reference spanned 36,664,850 bytes. The control keeps the same AC11 source route and only enables a SQLite feature that cannot apply.

The default 96 MiB groups yielded 3,284,675 bytes, 7.55% smaller than the 0.13 default. No prediction was needed within that window. Forcing small groups to trigger prediction costs space on this input.

## Choosing groups under a 256 MB cap

Both selectors used the same local timing probes on the Balanced and Deep pair for each case. The serial model minimizes estimated cumulative decode time. The parallel model considers when the last group finishes with four workers and 512 MiB of workspace. Both outputs were then restored with four workers. The new selector changed 8 of 26 choices. Measuring, selecting, writing and checking the parallel result took 45.03 s after both input archives existed.

| Selection | Bytes | Predicted s | Measured s | MiB/s | Round range s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Serial | 255,991,170 | 1.706 | 2.982 | 414.8 | 2.905–3.587 |
| Parallel | 255,979,560 | 1.394 | 2.630 | 470.5 | 2.512–3.404 |

The parallel choice changed observed throughput by +13.41%. Its round total was lower in 6 of 7 rounds. The size ceiling is exact. Predictions omit file creation, writes, cross-file patches and contention. Probe results can change which groups are selected between runs.

## One group worker

| Method | 1 worker s | 1 worker MiB/s | 4 workers s | 4 workers MiB/s |
| --- | ---: | ---: | ---: | ---: |
| ACA 0.13 | 4.643 | 266.5 | 2.728 | 453.4 |
| ACA 0.14 | 5.672 | 218.1 | 2.508 | 493.3 |

The single-worker control uses the same archives and three rounds. ACA can still overlap output operations. All results measure local end-to-end extraction with the indicated tools.

## How to read the numbers

- AMD Ryzen 7 7800X3D, 64 GiB RAM, Windows 11, CPython 3.15.0, Zstd 1.5.7. System `bsdtar 3.8.9 - libarchive 3.8.9 zlib/1.2.13.1-motley liblzma/5.8.3 bz2lib/1.0.8 libzstd/1.5.7 cng/2.0 libb2/bundled`. Other work was running. Case and method order rotate and restore jobs run one at a time. No cache flush or common fsync barrier.
- ACA runs in-process with the matching extended native module. The main comparison uses four group workers and a 512 MiB soft workspace. The TAR baselines encode the same paths into a PAX stream then use Zstd with a frame checksum or XZ preset 9 with EXTREME. Extraction includes one system tar process launch per archive. The results are sensitive to I/O, especially for many small files. This is a pipeline comparison on one host.
- Pack timing covers one run for each case. Planning used a 3 MiB sample, three local rule iterations, extension groups and four pack workers. Some archives were made with compatible development builds. All 0.14 extraction timings here use the final read implementation. The CPython version test used a 2 MiB sample and a fixed prediction control. No model calls are needed.
- The clock covers setup, file writes, built-in checks and publication. After each run the harness checked the entire directory tree, names, lengths and SHA-256 on a new destination. **401 timed and 12 compatibility checks passed**. The latter cover six AC10 archives with ACA 0.14 and six AC11 archives with the optional ACA kernels disabled.
- For scale, the separate enwik9 check with the ACA kernels disabled took 141.0 seconds. It ran once and is excluded from all performance tables.
- All files are public and were also used while developing the algorithms. Different file counts change the share of time spent on filesystem work. No extrapolation to a private archive or a cold disk is implied. MB = 1,000,000 bytes and MiB = 1,048,576 bytes.

## Reproduce from the source root

Use Python 3.14 or later with `compression.zstd` and both extended native builds. Point `--reference` to a separate trusted directory containing the ACA 0.13 package and its native module. Pin the six files under `sources` in the [raw report](results/public-0.14.json) and add the XZ source archives from [CPython 3.13.1](https://www.python.org/downloads/release/python-3131/) and [3.13.3](https://www.python.org/downloads/release/python-3133/). Save those two as `Python-3.13.1.tar.xz` and `Python-3.13.3.tar.xz`. The harness checks their SHA-256 digests. Allow space for the original trees, all encoded variants and a fresh extraction.

```powershell
python -m examples.compare_optimized --downloads downloads --reference ../ACA-0.13-install --profiles --single --versions --portable --fit-bytes 256000000 --rounds 7 > results.jsonl
```

Use `--tar` to choose a compatible TAR reader and `--scratch` to choose an existing working directory. The driver removes its temporary subdirectory after use. Downloaded inputs and the output log stay in place.
