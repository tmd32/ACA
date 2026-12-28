# AC11 selection in ACA 0.14

From 0.32 the extended reader can [overlap two stages](PIPELINES.md) of the same text group. The reader decides when it knows the selected groups, worker limit and workspace target. Fit uses the candidate archive layouts to estimate where helpers are available. Selection can change the combination of groups and the final schedule. Measure the resulting archive at your intended restore settings.

ACA 0.31 can try a [different word order](WORD-ORDER.md) inside an optimized word frame. A native writer is required. Smallest verifies the smaller candidate. Balanced also tests whether its median inverse time falls within 5% of the original or improves on it. Fast skips the trial. Long-range, word-enabled text routes may close an open group before a large, dissimilar file. Inspect `boundary_splits` and `optimization_trials.word_order` separately. Both changes keep the previous reader and feature list.

From 0.30 the [MIDI feature](MIDI.md) can try channel event columns with an optional key list and pitch and velocity prediction. A native encoder is required. Fast and Balanced compare the smaller frame with a timed incumbent and can retry plain event columns. For readers through 0.29, select an explicit feature list without `midi`.

From 0.29 the [mesh feature](MESH.md) tries reversible GLB array layouts when the native encoder is available. The search accounts for shared chunks and compares full group sizes. Balanced and Fast also time candidate inverses. For an older reader choose an explicit list without `mesh`.

From 0.28, the size goal also checks [translated byte runs](SHIFTS.md). A match can replay earlier bytes after adding the same amount to each one. Search requires the optional encoder. Under Balanced, request `--structure-feature shifts` explicitly. Fast skips this search. A large member may be isolated even if a conventional codec wins the comparison.

From 0.27, the optional [phrase encoder](PHRASES.md#search-changes-in-027) compares an extra path including the compressed model. The optimized Fast policy for large multi-file binary families starts with 24 MiB groups to expose more independent work.

From 0.26, `--optimize` tests [DEFLATE bodies](DEFLATE.md) on eligible binary and dense inputs. It can reuse tokens across versions of compressed files. From 0.25, `--optimize` considers [32-bit and 64-bit numeric arrays](PRECISION.md) on eligible binary inputs. From 0.24, `--optimize` tries [version edits](EDITS.md) across eligible files. From 0.23, `--optimize` tries [fitted 16-bit grid predictors](SURFACES.md) and [sorted alphabet tables](ALPHABETS.md). From 0.22, it tries [16-bit unit dictionaries](UNITS.md). From 0.21, it tries [short UTF-8 codes and optional phrase models](PHRASES.md). To use an earlier reader, [list the supported features](TABLES.md#try-a-stable-snapshot) explicitly.

From 0.20, `--optimize` can reuse [repeated rows and shared decimal scales](GRIDS.md). From 0.19, `--optimize` can try [exact decimal fields](DECIMALS.md) and mixed arrays. Eligible JSON groups can screen complete layouts at two Zstd levels. Use `--goal smallest --deep` for the exhaustive comparison. From 0.18, `--optimize` can try [JSON token dictionaries](VALUES.md) on repeated object fields and short arrays. From 0.17, `--optimize` can use [signed integer prediction](INTEGERS.md) on eligible SQLite groups. From 0.16, it also tests [AC13 SQLite indexes](INDEXES.md). From 0.15, it also searches [AC12 table layouts](TABLES.md). For an AC11-only plan add `--structure-feature records --structure-feature schema --structure-feature predict`. The measurements and default group sizes on this page describe 0.14.

Use AC11 for a stable collection of files when a 0.14 or newer reader will be available. The archive contains data, numeric descriptors, codec frames and any required dictionaries. Extraction runs locally without an AI model, network connection, source files or saved plan.

## Choose a goal

```sh
python -m aca plan copies --optimize --by-extension --sample-mib 3 --save balanced.json
python -m aca plan copies --optimize --goal fast --by-extension --sample-mib 3 --save fast.json
python -m aca plan copies --optimize --goal smallest --deep --by-extension --sample-mib 3 --save deep.json
python -m aca pack balanced.aca copies --plan balanced.json --pack-memory-mib 2048
python -m aca verify balanced.aca
python -m aca restore balanced.aca recovered --memory-mib 512 --group-workers 4
```

The three plans are alternatives. Use fresh paths outside the source tree. Only the first is packed in this example. Each plan reads a bounded sample and the whole source inventory. Full packing scans all input bytes, can reread candidate bases, and can take substantially longer than one strong codec pass. Run a full comparison on a representative copy before committing space for large archives. A size estimate on sampled bytes cannot account for all of the redundancy across files.

| Plan | Text group target | Binary group target | Main choice |
| --- | ---: | ---: | --- |
| Balanced | 96 MiB | 24 MiB | Strong Zstd for words, cost-aware choices for structured inputs and a size threshold for binary LZMA2 |
| Fast | 80 MiB | 64 MiB | Only Zstd for final codec trials, with reversible transforms where useful |
| Smallest with Deep | 96 MiB | 24 MiB | More full group comparisons including LZMA2 and text-tuned LZMA2 where eligible |

These defaults describe non-store groups without `--file-frames` or an explicit `--group-mib`. Dense data, SQLite and JSON have their own targets. Plans with records enabled use smaller SQLite groups for all three goals, often cut below 8 MiB for parallelism. A large explicit group can rule out a transform. The refined records layout needs a group of at most 8 MiB and key or signal layouts allow up to 64 MiB. The earlier group methods remain available. Use `--structure-feature records`, `schema` or `predict` to restrict the structural trials. Repeat the flag to select more than one. All three are enabled when `--optimize` is used without that flag.

### How the encoder chooses

1. Sample each family. Try the built-in or agent-proposed reversible recipes and classify the sample. `--optimize` enables the compact, automatic and shared dictionary planner. It can be combined with `--evolve` and data-only rule proposals. No agent is required. See [MCP](MCP.md#optimized-archives).
2. During packing reuse identical blocks first. For candidate predictions compare only earlier independent bytes outside the open group. Try the existing XOR residual on equal lengths and a single-use raw Zstd prefix on plausible same- or different-length blocks. The latter can follow inserted or deleted bytes. It must cost at most half of standalone Zstd level 6 including prediction overhead. Residuals have a 70% threshold. These are local estimates. The best complete archive can instead come from fitting related files in one wide group.
3. Try codec frames, candidate layouts and dictionary alternatives on the actual groups. Charge transform metadata in group choices. A shared dictionary must recoup its own bytes. For balanced binary groups up to 32 MiB the slower LZMA2 path must save at least one sixteenth over the best available Zstd path. On balanced database and JSON groups, check measured inverse costs of near-size candidates using the [compact cost model](COMPACT.md). The chosen archive can vary with machine load.
4. A large plain text group without a rule or dictionary may skip an expensive candidate. Three sampled regions must first support a word vocabulary. The encoder compares complete low-level Zstd controls and includes any numeric frame overhead. An optimized text shortcut requires a control at least 0.5% smaller than the ordinary word control and a final result no larger than 90% of level-6 Zstd on the original group. Smaller groups and Deep text trials compare full candidates. This is a heuristic search with no guarantee of an absolute minimum.

## What the new layouts preserve

| Input | Technique | Fallback and limits |
| --- | --- | --- |
| SQLite copies | Split local table and index leaf cells into fields, preserve gaps, reconstruct cell pointers and reuse exact table prefixes in matching index records. Small integers can select a previous field value from the next column's history. | Noncanonical cells, oversize fields, overflow layouts and skipped pages remain literal or use another candidate. ACA never opens a live database connection. |
| Related JSON files | Share identical key prefixes and closing quotes. Similar key stems feed common scalar streams even when object shapes differ. Encode adjacent non-ASCII characters within a common 128-code-point window. | Retain raw columns for invalid UTF-8 or reserved controls. Compare the full windowed result with the unmodified column layout. Escapes, key ordering, spelling, whitespace and unmatched fragments are preserved. |
| Text and source | Collect repeated short tagged values. Separate decimal runs including leading zeros, select numeric predictors per 1,024 values and preserve indentation changes. Apply a group-local word dictionary to the remaining bytes. | Reject excess column counts and unusable markers. Tagged and numeric text can be combined. No parse and serialization pass occurs. |
| Binary data | Probe 512 KiB tiles for relative address operands, signed 16-bit changes, adjacent rows with different pitches, record lanes and equal-width lines. | Transforms are tested on complete frames. Mixed tiles can retain record or grid transforms and discard a line layout. The order of every row and incomplete tail is preserved. |

The [format](FORMAT.md#ac11-optimized-archives) specifies all inverse steps, including limits. The [public measurements](PUBLIC-0.14.md) distinguish improvements in the combined pipeline from individual controls. A transform can be selected on one machine and rejected on another.

## Memory and restore options

`--pack-memory-mib` defaults to 2048 for AC11 and 0 for older modes. It limits pending solid work by charging the source length for stored groups or three times the source length plus 10 times that length clamped to 96–640 MiB for codec search tables. Actual resident memory can be higher. The inventory, duplicate index, training, intermediate frames, threads and native libraries also allocate memory. One group can always run. Zero disables the target. `--workers` defaults to four and solid packing uses at most four group workers.

The restore target is a separate `--memory-mib`, default 512. `--group-workers` controls concurrent groups from 1 to 8, default four. Independent file writers and directory creation can overlap. A one-group-worker run can still use auxiliary I/O threads. Neither target is a process memory limit. Ordinary member extraction verifies all groups, checksums and predictions. An explicit [receipt](RECEIPTS.md) allows checking just the selection and its dependencies.

Install the matching extended C module as described in [native builds](AUTO.md). It can combine frame inflation, word expansion and number insertion while writing the final text buffer. Other native functions reassemble rows, columns and signal tiles. The portable Python implementation remains a compatibility path. Use `decoder_counts` to see which group decoders ran. The optional word and field kernels can still help on a streaming path. Check a clean environment without `aca-kernels` for a strictly portable test.

## Interpreting a run

- `optimization_trials` records attempts, selected groups and counts. `saved_vs_previous_bytes` is a local comparison against the previous winning candidate for those groups. It excludes prediction effects, changes to group boundaries and shortcuts without a full comparison.
- `predictions.logical_bytes` is the size of targets supplied by cross-file predictions. `metadata_bytes` counts their uncompressed record bytes. Neither measures net savings. Compare the final `archive_bytes` of complete archives made from the same sources.
- `fit` can mix two matching AC11 encodings under a byte budget. They must have identical metadata and group boundaries and no shared K records. Balanced and Deep are intended to share cuts. A different file order, prediction, explicit group limit or dictionary selection can prevent fitting. Use `verify` and compare the restored tree against the stable inputs before relying on any result.

## Combine encodings for a parallel restore

When the destination has a fixed archive size limit, two compatible versions of the same snapshot can provide different choices in each group. For the plans above, create `deep.aca` separately, then try the following with enough free space for both inputs, a new output archive and temporary work.

```sh
python -m aca pack deep.aca copies --plan deep.json
python -m aca fit --max-bytes 256000000 --group-workers 4 --memory-mib 512 --pair balanced.aca deep.aca fitted.aca
python -m aca verify fitted.aca --group-workers 4 --memory-mib 512
```

The number 256000000 is an example in bytes. The choice can fail if even the smallest available combination exceeds the cap. Repeat `--pair` for a single combined cap over multiple independent outputs. Each output is independently decodable. Fit checks both archives, requires matching uncompressed groups and identical metadata, writes each selected group verbatim, verifies the new files and publishes them through exclusive hard links. Any archive already at an output path is left untouched.

The default `fit --group-workers 1` minimizes a sum of measured group inverse times. With 2–8 workers the planner also models in-order group dispatch, workspace admission and the time until the last group finishes. Pairs run sequentially in the model. Each timing probe includes group integrity checking. Identical frames occupy a worker too. The model omits actual writes, file creation, cross-file patch costs and competition for CPU and memory bandwidth. It uses the current reader's workspace estimates including predictor scratch space and numeric side streams.

Each state tracks additional bytes above the minimum, elapsed time, outstanding tasks and the source selected for each group. At archive boundaries, retain a set of nondominated size and time choices. Cap the search at 2,048 states, with a smaller bound for long archives. When thinning is necessary inside a group sequence, preserve a minimum-size option and sample the rest across the size range. The planner also evaluates the original serial selection under the parallel model and keeps it if the alternate schedule estimates a worse time. No hard throughput guarantee follows from that estimate. The byte cap is checked against actual output files.

- `serial_choice_estimate_ns` and `scheduled_estimate_ns` compare the two selections under the same parallel model. `changed_groups` counts changed choices. `schedule_thinned` and `frontier_thinned` describe the parallel and serial search respectively.
- `--memory-mib 0` removes workspace gating. If a single group is larger than the target it can still run alone. Match the worker and workspace settings you intend to use for extraction. The output remains usable with different settings.

See the [fixed-budget experiment](PUBLIC-0.14.md) for measured restore times and the limits of the estimate.
