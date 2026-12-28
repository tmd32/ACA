# Measurements and decision rules

## 0.33 · Repeated member extraction

[Report](PUBLIC-0.33.md) · [한국어](PUBLIC-0.33.ko.md) · [Interactive calculator](PUBLIC-0.33.html) · [CSV](results/public-0.33.csv) · [Raw observations](results/public-0.33.json)

We measured 39 members from eight public datasets on existing 0.31 Fast and Deep archives over 1,862 trials. Across the 46 combinations that could skip groups, median default to selective time was **1.97×**. It was **0.99×** across the 32 combinations that needed all groups. Including initial verification, five reads of the same selection have a lower estimated cost for 37 of 78 combinations. See the [matched-reader study](PUBLIC-0.32.md) for archive sizes and full restore throughput.

Every observation includes either full verification or a fresh extraction. The archive was checked again after timing. On a member receipt request the reader checks the selection. Data outside the required groups may be damaged. Consult the [receipt protocol](RECEIPTS.md) before using it.

The [0.32 reader experiment](PUBLIC-0.32.md) and [한국어 보고서](PUBLIC-0.32.ko.md) compare 0.31 and 0.32 on 220 identical archives. All inputs were used in earlier studies. Deep throughput to files changed from 189.10 to 231.11 MiB/s on three separate 50 MiB texts, from 373.89 to 447.03 MiB/s on the same files together and from 444.42 to 448.62 MiB/s on five general collections. The memory test uses a single worker. An additional [worker study](../examples/worker_study.py) varies the worker limit across both readers. See the [interactive comparison](PUBLIC-0.32.html), [runner](../examples/compare_pipelines.py) and [all trials](results/public-0.32.json).

The [0.31 text study](PUBLIC-0.31.md) and [한국어 보고서](PUBLIC-0.31.ko.md) use three subsequent 50 MiB slices from previously studied sources. On separate files Deep used 23,111,748 bytes at 194.73 MiB/s to disk and 218.47 MiB/s in memory. Direct XZ 9e used 26,196,868 bytes at 161.88 MiB/s to disk and 177.48 MiB/s in memory. In a single folder Deep used 23,111,527 bytes at 369.86 MiB/s to disk and 218.25 MiB/s in memory. TAR with XZ 9e used 26,152,468 bytes at 190.85 MiB/s to disk and 176.52 MiB/s in memory. These layouts share the same data. All 220 current archives were read by 0.30 and portable 0.31. See the [interactive comparison](PUBLIC-0.31.html), [input builder](../examples/slice_inputs.py), [runner](../examples/compare_slices.py) and [all trials](results/public-0.31.json).

The [0.30 MIDI study](PUBLIC-0.30.md) and [한국어 보고서](PUBLIC-0.30.ko.md) cover all 1,150 performances in the Groove MIDI Dataset. On three framed splits, Deep used 1,934,555 bytes at 59.88 MiB/s to disk and 66.52 MiB/s in memory. Direct XZ 9e used 2,417,884 bytes at 57.23 MiB/s to disk and 57.65 MiB/s in memory. In one folder with the original MIDI files, Deep used 1,932,647 bytes at 13.16 MiB/s to disk and 66.32 MiB/s in memory. TAR with XZ 9e used 2,414,288 bytes at 10.79 MiB/s to disk and 58.89 MiB/s in memory. The input files overlap. See [interactive limits](PUBLIC-0.30.html), [inputs](../examples/groove_inputs.py), [runner](../examples/compare_groove.py) and [all trials](results/public-0.30.json).

The [0.29 GLB study](PUBLIC-0.29.md) and [한국어 보고서](PUBLIC-0.29.ko.md) cover seven complete public files. On the four geometry-heavy GLBs, Deep used 9,059,658 bytes at 62.95 MiB/s to disk and 66.87 MiB/s in memory. Direct XZ 9e used 10,149,296 bytes at 54.16 MiB/s to disk and 54.70 MiB/s in memory. On the three texture-heavy GLBs, Deep used 23,854,903 bytes at 26.58 MiB/s to disk and 27.76 MiB/s in memory. Direct XZ 9e used 24,819,832 bytes at 96.23 MiB/s to disk and 101.90 MiB/s in memory. The seven-file folder reuses these inputs. Keep it separate. See [interactive limits](PUBLIC-0.29.html), [inputs](../examples/geometry_inputs.py), [runner](../examples/compare_geometry.py) and [all trials](results/public-0.29.json).

The [0.28 sequence study](PUBLIC-0.28.md) and [한국어 보고서](PUBLIC-0.28.ko.md) separate original MIDI data from pitch and velocity projections of the same 1,113 files. Only the original view preserves the files. On pitch, Deep used 657,603 bytes at 94.73 MiB/s to disk and 146.09 MiB/s in memory. Direct XZ 9e used 719,480 bytes at 70.12 MiB/s to disk and 80.48 MiB/s in memory. On original MIDI, Deep used 3,805,844 bytes at 124.88 MiB/s to disk and 138.11 MiB/s in memory. Direct XZ 9e used 3,805,524 bytes at 119.71 MiB/s to disk and 128.77 MiB/s in memory. See [interactive limits](PUBLIC-0.28.html), [input definitions](../examples/sequence_inputs.py), [runner](../examples/compare_sequences.py) and [all trials](results/public-0.28.json).

The [0.27 prefix study](PUBLIC-0.27.md) and [한국어 보고서](PUBLIC-0.27.ko.md) compare four 50 MiB Pizza & Chili prefixes and a folder containing the same files. On the individual files Deep used 35,182,445 bytes at 188.24 MiB/s to disk and 203.06 MiB/s in memory. Direct XZ 9e used 37,727,844 bytes at 146.95 MiB/s to disk and 158.61 MiB/s in memory. The same four files in one Deep archive used 36,452,155 bytes at 259.20 MiB/s to disk and 185.98 MiB/s in memory. See [grouping and slowest-round comparisons](PUBLIC-0.27.html), [input definitions](../examples/prefix_inputs.py), [runner](../examples/compare_prefixes.py) and [all trials](results/public-0.27.json).

The [0.26 distribution study](PUBLIC-0.26.md) and [한국어 보고서](PUBLIC-0.26.ko.md) compare 40 unchanged PyPI packages as 10 groups of four and individually. Deep used 9,269,927 bytes at 57.14 MiB/s to disk and 61.25 MiB/s in memory on source bundles and 5,169,772 bytes at 57.54 MiB/s to disk and 63.79 MiB/s in memory on wheels. TAR + XZ 9e used 22,141,420 bytes at 50.80 MiB/s to disk and 58.34 MiB/s in memory and 8,042,592 bytes at 46.73 MiB/s to disk and 57.80 MiB/s in memory respectively. Keep the grouped and individual totals separate. See [grouping and speed controls](PUBLIC-0.26.html), [input definitions](../examples/package_inputs.py), [runner](../examples/compare_packages.py) and [all trials](results/public-0.26.json).

The [0.25 numeric study](PUBLIC-0.25.md) and [한국어 보고서](PUBLIC-0.25.ko.md) cover nine SDRBench fields, ten generated controls and three earlier suites. On the five CESM-ATM fields, Deep used 46,009,206 bytes at 939.15 MiB/s to disk and 737.30 MiB/s in memory. Direct XZ 9e used 74,253,812 bytes at 40.50 MiB/s to disk and 41.32 MiB/s in memory. Direct Zstd 22 used 93,508,504 bytes at 490.63 MiB/s to disk and 638.15 MiB/s in memory. On four XGC fields, Deep used 123,658,923 bytes at 424.13 MiB/s to disk and 176.56 MiB/s in memory. Direct XZ 9e used 131,646,724 bytes at 33.96 MiB/s to disk and 34.59 MiB/s in memory. Direct Zstd 22 used 136,874,370 bytes at 520.78 MiB/s to disk and 772.57 MiB/s in memory. Use the per-file results to separate small fields from large matrices. See the [interactive comparison](PUBLIC-0.25.html), [sources](../examples/field_inputs.py), [runner](../examples/compare_fields.py) and [results](results/public-0.25.json).

The [0.24 version history study](PUBLIC-0.24.md) and [한국어 보고서](PUBLIC-0.24.ko.md) cover two layouts of 284 files, eight generated controls and five earlier collections. With grouped versions, Deep used 4,498,498 bytes at 192.20 MiB/s to disk and 338.92 MiB/s in memory. TAR + XZ 9e used 4,578,764 bytes at 156.46 MiB/s to disk and 307.39 MiB/s in memory. TAR + Zstd 22 used 4,761,945 bytes at 243.58 MiB/s to disk and 1025.93 MiB/s in memory. Starting new groups at member boundaries yielded 5,164,145 bytes at 185.95 MiB/s to disk and 424.99 MiB/s in memory with Deep. Keep the two layouts separate. See the [interactive comparison](PUBLIC-0.24.html), [sources](../examples/history_inputs.py), [runner](../examples/compare_edits.py) and [results](results/public-0.24.json).

The [0.23 terrain and short-text study](PUBLIC-0.23.md) and [한국어 보고서](PUBLIC-0.23.ko.md) compare 909 archives and streams across 61 single files and five general collections. On six held-out 16-bit terrain grids, Deep used 20,621,315 bytes at 818.24 MiB/s to disk and 373.90 MiB/s in memory. XZ 9e used 36,694,264 bytes at 102.26 MiB/s to disk and 107.28 MiB/s in memory. Zstd 22 used 42,335,882 bytes at 566.22 MiB/s to disk and 721.04 MiB/s in memory. Deep was smaller than direct XZ 9e on each short text in both encodings. The five earlier general corpora grew by 211,215 bytes in Deep, all on Silesia. See the [interactive comparison](PUBLIC-0.23.html), [sources](../examples/plane_inputs.py), [runner](../examples/compare_planes.py) and [raw results](results/public-0.23.json).

The [0.22 UTF-16 and array study](PUBLIC-0.22.md) and [한국어 보고서](PUBLIC-0.22.ko.md) cover 545 complete archives and direct streams. On ten previously unused UTF-16 texts, 0.22 Deep stored 2,363,080 bytes and restored at 211.56 MiB/s to files and 383.47 MiB/s in memory. Direct XZ 9e used 2,429,980 bytes at 161.45 and 188.65 MiB/s. Direct Zstd 22 was faster at 500.75 and 788.05 MiB/s while using 2,574,255 bytes. The difference from 0.21 Deep fell to 283 bytes for the same text in UTF-8. See the [offline comparison](PUBLIC-0.22.html), [source preparation](../examples/unit_inputs.py), [runner](../examples/compare_units.py) and [individual measurements](results/public-0.22.json).

The [0.21 multilingual and corpus study](PUBLIC-0.21.md) and [한국어 보고서](PUBLIC-0.21.ko.md) cover 150 fresh archives. On nine held-out texts 0.21 Deep stored 2,773,646 bytes, 5.82% below 0.20 Deep and 10.94% below TAR + XZ 9e. On the five prior corpora it stored 241,998,207 bytes and restored at 474.67 MiB/s to files and 209.03 MiB/s in memory. XZ 9e used 269,910,144 bytes at 129.84 and 144.79 MiB/s. See the [offline dashboard](PUBLIC-0.21.html), [verified text preparation](../examples/fetch_texts.py), [comparison runner](../examples/compare_phrases.py) and [recorded trials](results/public-0.21.json).

The [0.20 JSON study](PUBLIC-0.20.md) and [한국어 보고서](PUBLIC-0.20.ko.md) compare 160 new archives. On seven new inputs 0.20 Balanced used 873,257 bytes at 217.82 MiB/s for files and 424.60 MiB/s in memory. TAR + XZ 9e used 1,242,332 bytes at 81.47 and 164.94 MiB/s. Including nine development documents, 0.20 Balanced used 2,858,833 bytes at 315.81 MiB/s for files. A separate comparison on the same sixteen 0.19 Balanced archives measured 314.91 MiB/s with the older reader and 320.02 MiB/s with 0.20. The [offline dashboard](PUBLIC-0.20.html) recomputes both comparisons for each input and measurement mode.

The [0.19 decimal study](PUBLIC-0.19.md) and [한국어 보고서](PUBLIC-0.19.ko.md) compare 90 fresh archives. On the five held-out documents, Balanced used 792,573 bytes at 190.68 MiB/s for files and 372.92 MiB/s in serial memory tests. Disabling decimal fields reproduced all five 0.18 sizes. [Three paired compression trials](../examples/field_screen.py) per development input isolated the early selection switch. The summed median group compression time went from 75.19 s to 19.44 s. See the [offline dashboard](PUBLIC-0.19.html), [runner](../examples/compare_decimals.py), [measurements](results/public-0.19.json), [CSV](results/public-0.19.csv) and [generator](../examples/decimal_dashboard.py).

The [0.18 JSON study](PUBLIC-0.18.md) and [한국어 보고서](PUBLIC-0.18.ko.md) separate the four new sources from Flights and CLDR. On the four new documents, 0.18 Balanced used 1,172,429 bytes and restored at 232.09 MiB/s to files and 313.09 MiB/s in serial memory tests. Only Movies changed size. The 0.18 control with value dictionaries disabled isolates a 7,134-byte change, while codec choices also changed between versions. The [offline dashboard](PUBLIC-0.18.html) opens on the new inputs. See the [runner](../examples/compare_values.py), [measurements](results/public-0.18.json), [CSV](results/public-0.18.csv) and [generator](../examples/value_dashboard.py).

The [0.17 SQLite study](PUBLIC-0.17.md) and [한국어 보고서](PUBLIC-0.17.ko.md) include six cases, three of them acquired after the integer-column implementation was fixed. Each of ten settings had nine file and nine serial memory restores per case. Of the 1,150,874 bytes saved by 0.17 balanced on new inputs compared with 0.16, F1DB contributed 1,148,293. The AC13 control disables the new column model while retaining 0.17 code. See the [offline dashboard](PUBLIC-0.17.html), [runner](../examples/compare_integers.py), [measurements](results/public-0.17.json), [CSV](results/public-0.17.csv) and [generator](../examples/integer_dashboard.py).

The [0.16 SQLite study](PUBLIC-0.16.md) and [한국어 보고서](PUBLIC-0.16.ko.md) separate the development pair from two additional public snapshots. Each of eight settings ran nine times per case for both file restores and preloaded single-thread decoding. The 0.16 default reduced size by 7.08% over 0.15 across all four files, with only 0.05% savings and a 2.71% file-throughput loss on the holdouts. Use the [offline dashboard](PUBLIC-0.16.html) to check how a size limit affects which measured method is fastest. The [runner](../examples/compare_indexes.py), [trial records](results/public-0.16.json), [CSV](results/public-0.16.csv) and [dashboard generator](../examples/index_dashboard.py) are included.

The [ACA 0.15 report](PUBLIC-0.15.md) and [한국어 보고서](PUBLIC-0.15.ko.md) compare 0.15 with 0.14, Zstd 6, Zstd 22 and XZ 9e on four public structured files and the original five workloads. The [reproduction script](../examples/compare_tables.py) accepts `--suite tables` for the column trials and `--suite classic` for the original workloads. Use `--memory-test` in the table suite for a serial control without file I/O. The [stage study](../examples/table_study.py) compares the transforms under the same Zstd level and cuts. Follow the [table guide](TABLES.md) for reader compatibility.

Download the [standalone dashboard](PUBLIC-0.15.html) and open it locally to compare methods and individual datasets in Korean or English. Rebuild a copy from the published trial records with `python -m examples.public_dashboard dashboard.html`. No input datasets, browser dependencies or network requests are needed to view the report.

The [AC11 report](PUBLIC-0.14.md) and [한국어 보고서](PUBLIC-0.14.ko.md) compare ACA 0.14 Balanced, Fast and Deep against ACA 0.13 and TAR with Zstandard or XZ, using seven full restore rounds and per-file SHA-256 checks. Independent tests cover default versus short groups on three CPython releases, a single group worker, extraction without the C extension and a combined byte cap. The [driver](../examples/compare_optimized.py), [CSV](results/public-0.14.csv) and [trial records](results/public-0.14.json) are included.

See the [AC10 results](PUBLIC-0.13.md) and [한국어 결과](PUBLIC-0.13.ko.md) for the five public workloads against 0.12, plus separate schema and cross-file controls with fixed generated inputs.

The [0.12 comparison](PUBLIC-0.12.md) and [한국어 결과](PUBLIC-0.12.ko.md) include paired trials against 0.11, a separate small-file total, per-family decisions and compatibility checks.

The [0.11 comparison](PUBLIC-0.11.md) and [한국어 결과](PUBLIC-0.11.ko.md) report new 0.10 and 0.11 runs, cross-version restores, a fixed group encoding test and the 96 MiB trade-off.

The [0.10 comparison](PUBLIC-0.10.md) and [한국어 결과](PUBLIC-0.10.ko.md) include ACA 0.9 reruns, fixed profiles, size-constrained selection, isolated peak measurements and matched memory controls.

The [0.9 public comparison](PUBLIC-0.9.md) repeats the five input manifests with ACA 0.8, ACA 0.9, eight external settings and same-archive controls. See also [한국어 실험 결과](PUBLIC-0.9.ko.md).

See the [0.8.0 public benchmark](PUBLIC-0.8.md) and [한국어 결과](PUBLIC-0.8.ko.md) for complete Silesia and enwik9 results, selected CPython sources, sample SQLite databases, CLDR JSON, dictionary controls and working set measurements.

The published tables below come from the 0.2.0 and 0.1.0 releases. The 0.3.0 reader favors expensive transformed blocks in its verified cache. To evaluate field discovery, split the inputs by source file before selecting rules. Use `analyze --by-extension` for evidence and `plan --by-extension --infer-fields` for automatic trials. Keep planning and fixed-rule packing times separate when comparing frozen policies. Never publish private samples or per-file paths.

See the [Korean comparison tables](RESULTS.ko.md) and individual runs for [synthetic fixtures](results/synthetic.json), [three Silesia files](results/silesia.json), [offline decoding](results/offline.json) and [a larger file](results/large.json).

## ACA 0.2.0

Run from a checkout. The main comparison works offline without MCP. Install the optional native module to reproduce the fast predictor. Each command uses fresh temporary directories and refuses to overwrite a saved JSON report.

```sh
python -m pip install ./native
python -m examples.rulebench --cases motion shifted --repeats 1
python -m examples.rulebench --legacy ../previous/ACA --save synthetic.json
python -m examples.rulebench --legacy ../previous/ACA --public ../silesia --save silesia.json
python -m examples.large
```

Omit `--legacy` unless you have a trusted ACA 0.1.0 source checkout at the given location. That option executes its code. For the optional public-data comparison, place the uncompressed files `sao`, `osdb` and `dickens` from the [Silesia corpus](https://sun.aei.polsl.pl/~sdeor/index.php?page=silesia) in the given directory. Compare the file digests with the JSON report. No corpus files are redistributed.

These additional commands require `python -m pip install ".[mcp]"`. The first two run read-only stdio MCP sessions. The last creates archives on temporary synthetic inputs, closes the server and restores in separate processes with and without site packages.

```sh
python -m examples.probe
python -m examples.probe --rules examples/candidates.json
python -m examples.probe --rules examples/frozen.json
python -m examples.offline --save offline.json
```

### What the measurements include

An agent inspected lag and shift statistics, proposed expressions, then evaluated them against the built-ins. The synthetic design seed was 8119. [Frozen rules](../examples/frozen.json) are replayed on the same data families with seed 2027. The [public candidates](../examples/public_rules.json) use hints from the first MiB of each file. The public files include their design prefixes and are not an independent test set. The generated motion trace deliberately contains a strong trend. The runtime never needs to know its field layout in advance.

In these runs, Windows on an AMD Ryzen 7 7800X3D used CPython 3.15.0, Zstd 1.5.7 and the optional ACA kernels. Each case ran three times with shuffled method order, warm filesystem caches and no forced cache eviction. The report uses the median for each metric. Every method extracts to a fresh directory. The comparison of relative file names and SHA-256 digests happens after timing. Archive sizes include container overhead.

| JSON key | Method |
|---|---|
| `deflate`, `zip` | ZIP, per-file Deflate 6 and per-file Zstd 6 |
| `tar` | TAR with Zstd 6 |
| `long`, `long12`, `long19` | TAR with Zstd levels 6, 12 and 19, long-distance matching and a 64 MiB window setting |
| `xz` | TAR with XZ preset 6 |
| `legacy` | Original ACA 0.1.0 |
| `control` | ACA 0.2.0 with built-in candidates only |
| `agent` | Same 0.2.0 plus the frozen candidates, if any |

TAR is assembled and decoded in memory using standard Python modules. ACA streams to disk, flushes the archive and verifies it before extraction. ACA creation time includes planning and packing, with up to 32 MiB of synthetic input or 1 MiB per public file used for trials, `goal=smallest` and four packing workers. Time spent by the agent designing the JSON, generating inputs and starting interpreters is excluded. Small files can fit inside the 32 MiB restore cache. Use `examples.large` for a separate 96 MiB comparison on a single archive. These results do not predict speed on a cold disk or a large directory tree.

On the synthetic trace the predictor reduced the archive from 3.682 MiB to 1.169 MiB. On `sao` a 28-lane transform improved 5.065 MiB to 4.602 MiB. XZ produced the smallest archives on all three public files. On `osdb` the proposed rule lost, and on `dickens` the agent submitted no extra rule. Compare `agent` with `control` to isolate the effect of rule selection. The new verified-block cache also affects speed relative to 0.1.0.

## Historical 0.1.0 comparison

The earlier three-way fixture generator remains available as `python -m examples.compare`. Running it in this checkout will use the current ACA version.

Windows, CPython 3.15.0. ZIP used the standard library with compression level 6. ACA used `goal=smallest`, a 32 MiB sample ceiling and four compression workers. The sample ceiling fits both synthetic sets. Times are a single run with operating-system caches, not repeatable speed guarantees.

| Dataset | Method | Archive bytes | Create s | Restore s |
|---|---|---:|---:|---:|
| Related snapshots | ZIP Deflate | 16,804,082 | 0.377 | 0.034 |
| Related snapshots | ZIP Zstd | 16,780,762 | 0.037 | 0.034 |
| Related snapshots | ACA | 4,208,352 | 0.954 | 0.066 |
| Independent noise | ZIP Deflate | 16,782,874 | 0.360 | 0.030 |
| Independent noise | ZIP Zstd | 16,778,154 | 0.023 | 0.027 |
| Independent noise | ACA | 16,778,297 | 0.824 | 0.054 |

The related set contains 21,954,560 bytes. It deliberately favors shared blocks. Four copies of a synthetic random 4 MiB image have 4 KiB changes, repeated byte patterns and repeated event logs. The .db suffix selects a family. These files are synthetic bytes rather than functioning databases. ZIP compresses members independently. ACA stored common blocks once and chose residuals for changed data. The 16,777,216-byte control consists of four independent random files. Each archive grew slightly. ACA was slower to create on both sets. This experiment says nothing about the exact ratio of an unrelated real project.

## Planning

The metadata pass keeps a size-weighted reservoir of up to 512 files in each extension family. The sampler allocates 40% of the read budget equally across nonempty families and 60% in proportion to logical bytes. It favors some aligned offsets to expose snapshot similarities. Sampling is capped at 1,024 chunks per family. A small or skewed sample can miss rare content. Each operation samples independently.

Every trial checks an actual round trip. The seven built-ins are `store`, `zstd-1`, `zstd-6`, `zstd-12`, `shuffle4`, `shuffle8` and `snapshot`. A caller can supply up to four more programs for each family. SHA-256 sharing applies after selection. Automatically selected anchor-based candidates must show at least one beneficial delta between differing blocks. Custom programs must also be used for at least one sample block. An agent or human can force a tested recipe with an override.

- `smallest` minimizes sample payload size and breaks ties using measured encode throughput.
- `fast` maximizes encode throughput within ten percentage points of the smallest feasible ratio.
- `balanced` minimizes `ratio + 2 / encode_speed + 8 / decode_speed` with speeds in MiB/s. These are heuristic weights.
- A nonzero time target requires every selected family to meet the total logical MiB divided by that time in seconds. A nonzero decode target also applies per family. The plan records missed targets, and the packer rejects those plans.

Codec trials exclude filesystem work, hashing, base reads and thread scheduling. In particular, direct storage can appear exceptionally fast in memory. A payload projection ignores exact reference savings, paths and headers. Header overhead can dominate tiny files. Compare the archive against actual allocated storage separately on compressed or deduplicated filesystems.

## Comparing solid groups

Use the [sample harness](../examples/compare_reuse.py) with disjoint copies in `design` and `evaluation` after installing ACA. Keep these small enough to fit a TAR in memory. Both folders should contain the same extension groups.

```sh
python examples/compare_reuse.py evaluation --design design --solid --deep --rounds 3
```

This command freezes candidate layouts, runs ACA with and without sharing, includes both ACA6 modes, and checks reconstructed relative file names and content hashes against the prepared copy. It reports per-run wall time and medians. File enumeration and hashing vary by container. The sample harness uses Python standard-library codecs. Results can differ from tuned multithreaded command-line utilities.

Compare an additional solid plan with `--no-cdc` to isolate the effect of chunk reuse on actual file size. Include repeated snapshots and diverse inputs. Use `--long-range` with the comparison harness to include ACA7 and ACA6 with the same chosen rules. Check `decoded_groups` and `decoded_bytes` against the pack report. Reader 0.6 used a 64 MiB verification cache for ACA6. Reader 0.7 dispatches each group once. Reuse the identical ACA6 archive across readers to isolate this change. Report the OS cache conditions separately. Avoid extrapolating a curated sample to a whole disk.
