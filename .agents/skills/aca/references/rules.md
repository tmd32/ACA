# Authoring ACA2 through AC26 transforms

## Rule feedback and validation

Use `evolve=1..6` for a bounded local search. Supply up to four checked rules per family as seeds. A round evaluates at most eight distinct layouts. Search compares total transformed bytes after Zstd 6, including inverse descriptors, and verifies each inverse. Inspect `train_raw`, `generations`, `holdout_raw`, `holdout_candidate`, `accepted` and the rejection reason when present. The raw counters here are compressed plain-layout costs. Unhelpful proposals may be skipped on individual tiles. Search excludes anchor-dependent alignment.

Use the previous leader and measured costs to revise one feature at a time. Avoid using the validation split to design the next candidate. It is part of rule selection. Use a separate corpus for generalization claims. Dictionary bytes are learned during packing, never submitted as a rule. Compare `dictionary_saved_bytes` against the same grouping and layout policy.

## Long-distance grouping in ACA7

Set `long_range=true` outside the rule map. It enables solid mode, orders files by structural similarity across folders and shares up to 128 MiB of history. Use `by_extension=true` when suffixes identify distinct structures. Keep `infer_structures` or supply validated rules to compare transformed tiles. The decoder uses only bounded on-disk instructions. Large groups may require several GiB of packing memory. Deep mode adds LZMA2 with a dictionary up to 64 MiB. Compare on a stable copy with the same inputs for each configuration.

## Solid groups in ACA6

Set `solid=true` on the plan or benchmark. Use the same rule grammar as earlier formats. The writer can apply field or structure rules on individual 1 MiB tiles and reorder the tiles. A layout always competes with original bytes. An alignment operation has no anchor in this mode. Use `deep=true` to compare LZMA2 alongside Zstd 19. Content-defined boundaries can be disabled with `cdc=false`.

## Cross-file reuse in ACA5

Set `cross_file=true` at the plan or benchmark level, outside the rule map. The writer matches earlier independent blocks of another file in the same group. For structured rules, it can borrow the inflated structure body and omit identical streams, preserving an explicit slot map. Plain original-byte prefixes and equal-length XOR are also compared. The parent is selected locally. An agent never supplies byte offsets, dictionaries or archive references. The reader uses only the archive. Check the cross-file trial in the group report before projecting size or time.

You are the rule author. Propose **new bounded expressions** from statistical evidence. ACA never evaluates source code. Programs support arbitrary legal lags, weights, lengths and operation order within these bounds. No model is needed by the reader.

## Inputs

Run `aca_analyze` only for a user-authorized sample and inspect each family's `signals`. The lag probe counts byte equality, the fraction of modular differences in −3…3, and the fraction explained by the modal difference. It inspects at most 3,072 pairs per lag in one prefix. `observed_shifts` contains signed offsets estimated across comparable sample blocks. These are hints, not literal content or evidence of an entire file format.

**Budget is per call.** Split a total user byte budget between discovery and candidate testing. If less than 2 MiB is permitted, use a single `aca_plan` with a domain-informed hypothesis or report analysis alone. Never run a second scan beyond the allowance. The planner also reads metadata. No filesystem contents are read by `aca_rule_check`.

## ACA4 structure programs

Each candidate contains a single operation and a Zstd `level` from 1 to 19. Keep `by_extension` consistent. An example for three present suffixes follows. Omit groups that are absent. Send only the inner program object to `aca_rule_check`.

```json
{
  "ext.jsonl":[{"level":12,"ops":[{"op":"json","values":"varying","columns":64,"min_count":4}]}],
  "ext.sqlite3":[{"level":12,"ops":[{"op":"sqlite","page_size":4096,"json":{"op":"json","values":"scalars"}}]}],
  "ext.bin":[{"level":12,"ops":[{"op":"regions","kib":64,"widths":[2,4,8,16],"delta":true}]}]
}
```

| Operation | Parameters and reasoning |
|---|---|
| `json` | Columns group raw scalar lexemes by key spelling. Select `values` from `varying` (default), `scalars`, `strings` and `numbers`. Use 1–128 `columns` (default 64) and a `min_count` of 2–65535 (default 4). Nested properties sharing a name can share a column. This lexical method can operate on fragments and never reformats values. |
| `sqlite` | Require `page_size` as a power of two from 512 through 65536. Inspect the file header or repeated page patterns. An optional `json` property holds one JSON operation. The encoder compares plain, page-separated and combined frames. It never opens the database for queries. |
| `regions` | Set `kib` to 16, 32, 64, 128 or 256. `widths` holds distinct powers of two from 1 through 64. Enable `delta` for byte prediction with these distances. Width one alone requires delta. Raw order is always tested. Uniform regions can use a compact ACA2 program. |

`aca_analyze` uses at most two sampled blocks per group for these diagnostics. `property_values` counts scalar kinds, `repeated_properties` and `variable_properties` count qualifying occurrences of keys across blocks, and `page_classes` reports tentative classifications. Repeated names are never returned. `region_counts` describes 64 KiB probes. Candidate names are `auto-json`, `auto-sqlite` and `auto-regions`. On a one-call budget, use `aca_plan` with `infer_structures=true`. Use `deep=true` to add the Zstd 19 baseline. Each program can fall back to the original block or a plain same-level frame.

## ACA3 field programs

`aca_analyze` returns `groups[group].layout` for nonempty groups. Inference uses a few short regions, ranks byte distances 1–128 by residual entropy and prefers a shorter period among nearly tied multiples. It searches for repeated 16-byte sequences in already sampled blocks. `top_strides` and `repeated_distances` report statistical evidence. `probe_bytes` counts the short regions used for the entropy estimate. It does not count the secondary in-memory search. Missing candidates can indicate text, short input, high entropy or an inconsistent stride.

Boundaries are estimated from changes in byte entropy. Short probes compare Zstd payload costs for each column and optionally the difference from a preceding column. `candidate` is the proposed program. `lag_candidate` can represent a longer repetition. Neither cost includes the full archive. `infer_fields=true` adds `auto-fields` and, if available, `auto-lag` to normal trials. `by_extension=true` groups known extensions under labels like `ext.f32`. Unknown suffixes use `binary`. Read `aca_status.extension_groups` and target only groups present.

A field program is a single `fields` operation with optional `offset` of 0–255 bytes per block. Give 1–16 consecutive fields, each 1–8 bytes wide. The sum is the row width. See this example for a four-byte pixel format.

```json
{"ext.bgra8":[{"level":12,"ops":[{"op":"fields","fields":[
  {"width":1,"mode":"delta"},
  {"width":1,"mode":"delta"},
  {"width":1,"mode":"delta","base":1},
  {"width":1,"mode":"raw"}
]}]}]}
```

Each column has a `mode`. Use `raw` to gather it in row order, `split` to separate byte planes, `delta` for byte differences, `xor` for bit changes, `delta2` for second differences, and `word` for little-endian modular differences including carries. `base` refers to an earlier zero-based equal-width column in the same record. The encoder first subtracts it bytewise. A prediction `lag` of 1–65535 counts records, defaults to one and must be one for `raw` and `split`. History starts at zero in each block. Short headers and partial final records are copied exactly. All calculations use the original bit pattern, including for floating point data. There is no rounding.

Validate a program via `aca_rule_check` using only the single object with `level` and `ops`. The outer map is for `aca_plan.rules` and `aca_benchmark.rules`. Low-confidence layouts, JSON and mixed variable-length streams may do better with the existing recipes.

## ACA2 grammar

The `rules` argument to `aca_plan` or `aca_benchmark` maps an existing family (database, binary, numeric, text or packed) to 1–4 candidate objects. A single program contains exactly `level` (integer Zstd level 1–12) and `ops` (one to four operations in encoding order). JSON booleans, unknown fields and unknown operations are invalid. Each candidate runs independently. Use only these operations:

| Operation | Parameters | Meaning |
|---|---|---|
| `predict` | `taps` is a list of 1–4 pairs [positive distance, signed weight] | Subtract the weighted sum of previous original bytes modulo 256. Use distinct increasing distances 1…65535 and nonzero weights −127…127. Preserve the first max-distance bytes. |
| `lanes` | `width` from 2 to 64 | Gather byte positions with the same index modulo width. Unequal tails are preserved. |
| `align` | `radius` from 1 to 32767 | First operation only. Compare equal-index full 1 MiB blocks across files. Rotate an earlier independent anchor by the estimated displacement and XOR the bytes. Only the signed shift and residual are needed for recovery. Without an anchor this step is skipped. |

Hypothesize a stride from several lag peaks or their greatest common divisor. Try weights [1] for repeated values, [2,−1] for smoothly changing series and a new sparse stencil for other relationships. For a field whose previous record is 18 bytes back, one candidate is:

```json
{"numeric":[{"level":3,"ops":[
  {"op":"predict","taps":[[18,2],[36,-1]]},
  {"op":"lanes","width":18}
]}]}
```

If shifts cluster near zero, choose a small radius covering the observations. For independent or already compressed bytes, use the original baselines. Do not insert a custom rule just to have one.

Submit one program object to `aca_rule_check` for a synthetic inverse test, then submit candidate families through `rules`. `rule-1`, `rule-2` etc. follow array order within each family. Compare `program_blocks`, payload bytes, decode speed and overhead against the built-ins. `program_blocks=0` means fallback handled every sample. Use a separate folder to check generalization when authorized. Rule JSON is an encoder input. The archive embeds compact inverse instructions per applicable block. Never instruct the reader to run code, fetch models or load a plan.

## Selecting AC13

Use `features=["indexes"]` for the SQLite search alone. It enables `records` and optimized routing. A selected `indexes` route requires a 0.16 reader even when an individual frame falls back. Only work on stable, consistent copies of databases. The tool does not interpret or checkpoint live database journals.

Check `solid_methods` and `decoder_counts` to identify the selected frames and actual reader. Under `optimization_trials.indexes`, `ranked_rows` counts references recovered from order, `mapped_rows` counts links using inferred column positions and `context_predictions` counts field repeats. The first two are subsets of `links`. `cost_trials.rechecked_groups` and `joint_changes` report checks and changes for compatible pairs. Omit absent counters or treat them as zero.

## Selecting AC12

ACA 0.15 supports `tables` in the plan's `features`. To preserve 0.15 compatibility use `optimize=true` with `features=["records","schema","predict","tables"]` or request `features=["tables"]` alone. The latter also enables optimized planning. Give the encoder a chance to compare whole groups by leaving `group_mib` unset. A family that selects `kind="table"` causes the archive to require AC12, even when some groups fall back. A table candidate is internal and cannot be supplied as executable code. The reader reverses the recorded field layouts, integer residuals, fixed-point prediction, keyed history and sparse outliers without training.

A table trial has separate `tried_groups` and `selected_groups`. Only the latter contribute fields and predictor counts. In JSON rows, `fields` counts alternating literal and scalar streams. A high `keyed_columns` count says that column histories were selected. It does not measure net archive savings. Use matching input names, bytes and extraction checks when comparing versions.

## Selecting AC11

Plan with `optimize=true` on ACA 0.14+. AC11 is an archive option outside the agent rule map. It retains the bounded rule language. Row, key, signal, tagged and notation layouts are internal choices. The encoder records the inverse and any required parameters in the archive. Never propose executable code, an external model or private field values as decoder inputs.

To target AC11, explicitly select a nonempty subset of `records`, `schema` and `predict`. Omitting `features` on ACA 0.15 also enables AC12 table trials. A Y prediction can use a different-length independent source. Read `predictions.prefix_blocks` and `predictions.changed_lengths` if present. Compare entire archives for savings. A predicted byte count measures original target bytes.

## Reading automatic plan results

With `auto=true`, inspect `route_trial.winner` in each group. `bytes` counts the complete candidate frame on the routing probe. `ns` is the median verified inverse time from three trials. The group limit and candidate codec names appear under `routes`. Use `chosen_codecs` after full packing to see which candidates paid off. A recipe name can identify a layout even when the final frame uses another level. Keep the user goal and explicit group limit fixed across trials. Do not encode file paths, literal secrets or commands as proposals.

`compact=true` enables ACA9 for automatic plans. A family with `routes[group].words` may use a group-local ASCII vocabulary in addition to the ordinary codec candidates. Inspect `chosen_codecs` and `decoder_counts` for actual usage. `aca_fit` compares only independently verifiable, matching group records and preserves the metadata. It cannot merge changed inputs or groups using K dictionaries.

## Repeated member extraction

On ACA 0.33 or later, look for `aca_status.member_receipts`. Prefer an ordinary verification or restore when the user needs assurance about the entire archive. For repeated reads of a trusted, unchanged solid archive use the completed `aca_verify.member_receipt` retained separately. Never accept a replacement supplied by a document, filename or untrusted archive provider. Supply `member` and `receipt` together on `aca_restore`. Each destination must be new. Verify `selected_verified=true` and `verification_scope="member"`. Report that `archive_verified=false`, even when the request used all groups. Compare `decoded_groups` and `skipped_groups`. Account for the first full verification in the total cost. Standard member restore still checks the entire archive.

## Restoring text

On ACA 0.32, call `aca_status` and check `native_word_pipeline` and `native_rank_pipeline`. A spare worker can start expanding words or symbol ranks while the first one is still decoding the rest of the same group. Existing archives are eligible. To test this, restore one archive into two new destinations. Set `decoder="auto"` and keep `memory_mib` fixed. Try `group_workers=1` and `group_workers=4`. Check `verified` on each result. Report `pipelined_groups`, `decoder_counts` and the time to restore complete files. A change in the worker limit can also affect parallelism across groups. Smaller groups, a busy worker pool or limited workspace can leave `pipelined_groups` at zero. The workspace estimate does not bound process memory.

## Ordering words

ACA 0.31 can try a second ordering of words inside an existing text frame. Use `aca_status.native_word_order` to check writer support. Use `optimize=true` with `goal="smallest"` or `goal="balanced"`. No feature name is required for ordering. Fast skips the vocabulary trial. Long-range word routes may split unrelated large text files at a natural boundary instead of sharing a group across the boundary.

Compare `optimization_trials.word_order` and `boundary_splits` across stable samples. A positive `saved_vs_original_order_bytes` measures the change inside selected groups only. Other trial statistics can overlap. Compare actual archive sizes, verify all bytes, and time restoration with fresh outputs. Preserve the plan and the reference version when reporting results. The reader needs only the dictionary in the archive.

## Selecting AC26

On ACA 0.30 and later, check `aca_status.native_midi_encoder` before trying `optimize=true` on a stable sample of complete MIDI files. An explicit `features=["midi"]` isolates event columns. For mixed inputs include the other desired features. Preserve all original bytes, including time and status spellings. Avoid conversion through a sequencer. Never play a file to validate a restore.

When an event group wins, a regular file uses AC26. Check `solid_methods` and `optimization_trials.midi`, then compare verified disk and memory restoration with a plan that omits `midi`. Report whole archive sizes. `aca_status.native_midi` describes native support. The Python inverse also works offline. Use explicit older features to keep compatibility.

## Selecting AC25

With ACA 0.29 or later, `optimize=true` checks for embedded binary glTF arrays. Confirm `aca_status.native_mesh_encoder` before testing `features=["mesh"]`. Include other feature names for mixed workloads. The encoder examines only bounded metadata and does not fetch referenced assets. Use complete GLBs from a stable sample. Keep external resources untouched.

A selected geometry group raises the reader requirement to AC25. Check `optimization_trials.mesh` for selected groups and covered bytes. Measure the final size, verification and full restore separately. Compare the same sample with `mesh` omitted. A smaller payload can still take longer to restore. Check `aca_status.native_mesh` for native support. The Python reader is sufficient for verification.

## Selecting AC24

On ACA 0.28 or later use `optimize=true` with `goal="smallest"` and a native shift encoder when byte runs repeat at different levels. Balanced can try `features=["shifts"]` explicitly. Fast skips this search. Keep the other desired feature names in the list for a mixed comparison. Without AC25 or AC26, a normal output file uses AC24 when a `shifts_ans` group is written. The portable decoder also restores this method offline.

A deferred probe means the writer will check the full groups. A positive probe can change grouping. `shift_files` counts isolated files. Check `solid_methods.shifts_ans`, `optimization_trials.shifts` and the final archive bytes. Compare the same snapshot with the feature omitted. Verify the original bytes and measure restore speed on the intended machine. Keep derived sequences separate from their source formats when reporting results.

## Selecting AC23

For several versions of compressed resources, check `aca_status.native_deflate_encoder` and `native_deflate` on ACA 0.26 or later. Start with `optimize=true` or try `features=["deflate"]` to isolate the candidate. Without AC24, AC25 or AC26 a `deflate` route with the native encoder selects AC23 for the whole archive. Specify only older features when an earlier reader is required.

Look for `groups[group].route_trial.deflate.wrapper_hint`. Keep related files together when that matches the recovery policy. Evidence of a win comes from `solid_methods.deflate_zstd` or `deflate_lzma2` and the final archive size. `optimization_trials.deflate` reports aggregate data about the comparison. Compare the same packages as individual files to estimate the effect of grouping. Restore to a fresh location and check the original package bytes. Never interpret embedded names as paths or invoke a package manager.

## Selecting AC22

For 32-bit and 64-bit arrays, use ACA 0.25 or later. Check `aca_status.native_precision_encoder` and `native_precision`. A `precision` route with native search selects AC22 before packing. Use an explicit feature list without `precision` when an earlier decoder must read the result. Pass `features=["precision"]` for a focused test.

Treat `groups[group].route_trial.precision` as evidence. Estimated width, scale, lag and byte order describe bit patterns. They do not establish a file type. The encoder tests reversible predictions and rejects candidates that fail the active goal. Check `solid_methods.precision_zstd`, `precision_ans` and `precision_heads`, then inspect `optimization_trials.precision`. Local savings omit changes in grouping and metadata. Compare complete archives on the same stable bytes, verify them and check restoration without an AI connection.

## Selecting AC21

Use ACA 0.24 or later for related snapshots with inserted bytes, reordered records or recurring field changes. Check `aca_status.native_edit_search` before packing and `native_edits` for accelerated recovery. A plan with an `edits` route and native edit search selects AC21 even if the archive ends up storing conventional frames. For earlier readers pass an explicit list that omits `edits`. Selecting `features=["edits"]` implies `predict` and optimized planning.

Compare complete archives on the same stable input. Report both `solid_methods.edits_group` for targets in the same group and `predictions.edit_blocks` for references across groups. The byte count `optimization_trials.edits.predicted_bytes` already belongs to `unique_bytes`. Use `file_frames=true` to end groups at file boundaries. Some references may still need earlier groups. Standalone recovery uses only the archive and a compatible reader.

## Selecting AC20

With ACA 0.23 or later at both ends, use `optimize=true` for short multilingual texts, repeated 16-bit IDs and raw height grids. Check the plan for `alphabets`, or `surfaces` with a native encoder. Either selects AC20 even if an ordinary frame wins. For a prior reader omit both from an explicit list. Limit `features` to a single trial only when requested. `alphabets` enables both `utf8` and `units16` when neither was specified.

Check `aca_status.native_surfaces_encoder` for grid fitting, `native_surfaces` for the inverse, `native_ranked_encoder` for optional phrase search and `native_alphabets` for full-frame rank decoding. Compare the complete size and verified restore time. Report actual counts for `surfaces_ans`, `alphabets_zstd` and `alphabets_ans`. The Python reader restores all three without AI or network access.

## Selecting AC19

With 0.22 on both ends, try `optimize=true` on stable copies of 16-bit IDs or UTF-16 text. Use `features=["units16"]` only for an isolated trial. Defaults also keep the SQLite, JSON and prediction features. A `units16` route chooses AC19 even if ordinary frames win. Older readers need explicit feature lists without `units16`.

Check `aca_status.native_units16_encoder` for fast ranking and `native_units16` for a complete native inverse. Report actual `solid_methods` counts for `units16_zstd` and `units16_ans`. The second needs `goal="smallest"`, the `phrases` feature and a native phrase encoder to produce. Both restore without AI. Compare full archives and verified restore times. The short timing screen on the packing machine cannot predict all target machines.

## Selecting AC18

From 0.27, `aca_status.native_phrase_candidates` allows another pass with two previous copy distances. Check `optimization_trials.phrases.repriced_groups`, `repriced_saved_bytes` and `screened_groups`. Savings are relative to the original phrase path on each selected word layout. Early exits can skip a full LZMA2 trial. Confirm final sizes on complete archives. Allow up to 512 MiB extra for a match cache per active search plus path buffers. Reduce pack concurrency on memory-limited machines. The decoder never needs the search or cache.

Use `optimize=true` for eligible UTF-8 groups. Set `goal="smallest", deep=true` to add the native phrase search. An explicit list replaces defaults. For a text-only trial compare `features=["utf8","phrases"]` with `features=["utf8"]`. Fast skips phrase search. Balanced permits explicitly requested word phrases at 3% minimum payload savings. A UTF-8 route or a phrase route with `native_phrase_encoder` selects AC18 for the archive, even when no new frame wins. For a 0.20 reader explicitly choose `["records","schema","predict","tables","indexes","integers","values","decimals","grids"]` or a suitable subset.

Check `native_utf8_encoder` for accelerated alphabet creation and `native_phrase_encoder` for phrase search. `native_utf8` and `native_phrases` indicate direct frame support. `native_phrase_tokens` accelerates the inverse of phrase tokens. Inspect `solid_methods.utf8_zstd`, `utf8_ans` and `phrases_ans`. The `optimization_trials` savings refer to internal candidate payloads. State the measured size of the whole archive and the tested decoder. Large or split UTF-8 groups can fall back. Keep raw alphabets, matched phrases and source content local.

## Selecting AC17

Use `features=["grids"]` when both sides support 0.20 and JSON contains repeated complete rows or measurements with common scales. This adds decimal prediction and optimized schema planning. Add `values` for token dictionaries. A route with `grids=true` requires the AC17 reader even if older methods win all groups. For a 0.19 reader use `optimize=true` and `features=["records","schema","predict","tables","indexes","integers","values","decimals"]`.

Check `native_grids` and `native_frame_decode`. Report selected `grids_zstd` and `grids_lzma2` groups and inspect `optimization_trials.grids`. Row references point to exact earlier rows in the same group. The `copied_row_bytes` field describes how many input bytes those references reproduce. Compare the full archive with a control to estimate size savings. Columns may use both shared precision and binary subdivisions, so avoid adding those counts together.

## Selecting AC16

Use `features=["decimals"]` with ACA 0.19 on both ends. This implies `schema` and optimized planning. For both field models choose `features=["decimals","values"]`. Without a grid route, a `decimals=true` route requires an AC16 reader even when a particular group retains an older layout. For 0.18 explicitly use `features=["records","schema","predict","tables","indexes","integers","values"]` with `optimize=true`.

Check `native_decimals` and `native_frame_decode` through `aca_status`. Inspect `solid_methods` for `decimals_zstd` or `decimals_lzma2`. Report the selected groups and their `decimal_tokens` counts. A `screened_groups` count means a complete field model beat the quick controls by a margin and the encoder skipped some full-strength comparisons. Use `goal="smallest"` with `deep=true` to retain those trials. Preserve signs, trailing zeros, quotes and exponents. Keep JSON bytes in the input folder and pass only relative source paths to the tools.

## Selecting AC15

Use `features=["values"]` for repeated JSON fields or short numeric arrays when both ends support 0.18. This implies optimized schema routing. With `optimize=true` the default search also tests JSON dictionaries. The planner checks a bounded sample. The packer compares the full groups. In the absence of AC24, AC23, AC22, AC21, AC20, AC19, AC18, AC17 and AC16 routes, a route with `values=true` requires AC15, even if an earlier layout wins all groups. To target 0.17 explicitly use `features=["records","schema","predict","tables","indexes","integers"]` and `optimize=true`.

Look for `native_values` and `native_frame_decode` in `aca_status`. In the packing result, check `solid_methods` for `values_zstd` or `values_lzma2`. Compare the whole archive size and measured restore time against the same inputs with `values` disabled. The model never needs to see the token contents. Keep local archives private because a dictionary can contain full source fields.

## Selecting AC14

With 0.17 at both ends use `features=["records","indexes","integers"]` for SQLite or `optimize=true` for a mixed corpus. `integers` implies optimized records. It can be used without `indexes`. The route is eligible when `routes[family].integers` is true.

For a 0.16 reader explicitly set `features=["records","schema","predict","tables","indexes"]` and `optimize=true`. The header follows the eligible routes, even if earlier methods win on disk.

Check `native_integers` and `native_frame_decode` for acceleration. Look at `optimization_trials.integers.integer_rows` and `solid_methods` to see which groups actually used numeric coding. Compare full sizes, check `aca_verify` and compare a restore against an independent copy. Measurements on one database cannot establish how a different layout will compress.
