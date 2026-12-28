# Connecting ACA

ACA exposes twelve tools through the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) over local stdio. The agent lives in your chosen client. ACA never takes model credentials. Aggregate results cross the MCP boundary, and your client may forward them to its provider. The listing tool intentionally returns member names.

## Install once per Python environment

Use an activated virtual environment with Python 3.14 or later. In the checkout:

```sh
python -m pip install ".[mcp]"
python examples/mcp_roundtrip.py
```

If installing from a wheel, use `python -m pip install "./aca_compression_agent-0.11.0-py3-none-any.whl[mcp]"`. The example script is in the source distribution. For faster prediction install the matching `aca-kernels` wheel or run `python -m pip install ./native` with a C compiler. Check `native_kernels` and `native_fields` in `aca_status`. Direct frame decoding additionally requires `native_frame_decode` from the [extended module](AUTO.md).

## Register the server

Choose two existing, disjoint local folders. The input root contains only data you intend to expose. The output root holds existing .aca files and any new files. Keep both outside home or drive roots and out of the repository whenever possible.

```sh
aca connect --input-root input --output-root output --client codex
aca connect --input-root input --output-root output --client json
```

Use one format. The first prints a TOML block for [Codex MCP configuration](https://developers.openai.com/codex/mcp/). The second prints a JSON object for clients using `mcpServers`. Merge the ACA entry into the appropriate local client config and reload the connection. Existing unrelated server entries should stay intact. Generated settings contain local paths. They reference the installed Python environment, so regenerate after moving or replacing that environment.

`connect` prints settings without editing the client. It passes `-I -B` to the installed interpreter to isolate the server from the client's working directory. To launch directly for an MCP client:

```sh
python -I -B -m aca mcp --input-root input --output-root output
```

The server waits for protocol messages. To test interactively, run the client example instead. The default denies archive creation and extraction. Enable them by adding `--allow-write` to the configuration generator or server command. The default selected restore limit is 8,192 MiB. Set `--max-restore-mib` explicitly for larger restores. This is a byte limit on selected logical contents, not a free-space check. Keep roots private and stable throughout each session.

## Give the agent its workflow

The checkout includes [SKILL.md](../.agents/skills/aca/SKILL.md) in a [Codex project skill directory](https://developers.openai.com/codex/skills/). To export from an installed package, run `aca skill .agents/skills/aca` from another project. It creates a new directory and refuses an existing destination. Other MCP clients can read `aca://guide/skill` or use the `compression_advisor` prompt. Check both the skill and the live server independently.

## Tool contract

All tools return JSON objects. Inputs are relative to the input root. Use forward slashes. `.` denotes the whole root. Archive and destination names are bare names under the output root.

| Tool | Required arguments | Optional controls |
|---|---|---|
| `aca_status` | none | Version, recipes, limits and write mode |
| `aca_analyze` | `sources` | `sample_mib`, `by_extension`, `skip_links`, `background` |
| `aca_rule_check` | `program` | Validate one candidate against synthetic inputs, no file reads |
| `aca_benchmark` | `sources` | Analysis controls plus optional `rules`, `infer_fields`, `infer_structures`, `solid`, `long_range`, `cdc`, `cross_file` and `deep` |
| `aca_plan` | `sources` | Benchmark controls plus `goal`, `overrides`, `min_decode_mib_s`, `max_encode_seconds` |
| `aca_pack` | `plan_id`, `archive` | `workers` 1–16, `background` |
| `aca_list` | `archive` | `offset`, `limit` 1–200, `background` |
| `aca_fit` | `first`, `second`, `archive`, `max_bytes` | `background` |
| `aca_verify` | `archive` | `background`, `decoder`, `memory_mib`, `group_workers` |
| `aca_restore` | `archive`, `destination` | `member`, `receipt`, `background`, `decoder`, `memory_mib`, `group_workers` |
| `aca_job` | `job_id` | Progress and terminal result |
| `aca_cancel` | `job_id` | Request cancellation at the next checkpoint |

One `aca_plan` request includes analysis and benchmarking. Each additional sample call reads a fresh sample. The following request stops at planning.

```json
{
  "sources": ["v1", "v2"],
  "sample_mib": 16,
  "goal": "smallest",
  "min_decode_mib_s": 400,
  "max_encode_seconds": 0,
  "overrides": {"packed": "store"},
  "background": true
}
```

Remove the override if that family is absent. `aca_pack` and `aca_restore` run in the background by default. An asynchronous response contains `job_id`, distinct from `plan_id`. Poll `aca_job` with that identifier. A successful plan is under `result` with state `done`. Keep the connection open. Use the returned plan ID for `aca_pack` only if authorized. Run `aca_verify` after completion. The server keeps the latest 16 jobs and 16 plans in memory. Restarting drops both caches. Failed or cancelled jobs require checking the output directory before retrying. One operation runs at a time.

## Let the agent write a rule

Read `aca://guide/rules` for [the grammar](../.agents/skills/aca/references/rules.md). For discovery, `aca_analyze` returns `signals.top_lags` and `signals.observed_shifts` per nonempty family. Reserve enough of the user's sample budget to test candidates. Only the client agent authors new expressions. The server needs no language model.

For a numeric file with strong peaks at 12 and 24 bytes, call `aca_rule_check` with the following object.

```json
{"program":{"level":12,"ops":[{"op":"predict","taps":[[12,2],[24,-1]]},{"op":"lanes","width":12}]}}
```

Then call `aca_plan` on a scoped folder containing numeric files.

```json
{
  "sources":["traces"], "sample_mib":4, "goal":"smallest",
  "rules":{"numeric":[{"level":12,"ops":[
    {"op":"predict","taps":[[12,2],[24,-1]]},
    {"op":"lanes","width":12}
  ]}]}
}
```

Check `groups.numeric.trials`, `recipes` and `programs`. A proposed rule can lose to a built-in. A winning program becomes part of the plan. Once packed, the reader needs neither the plan nor this MCP server. The CLI accepts the inner `rules` map via `--rules examples/predictor.json`. Files such as `examples/frozen.json` group these maps by benchmark case.

## Compare field layouts

For a single read budget, call `aca_plan` directly with `{"sources":["samples"],"by_extension":true,"infer_fields":true,"goal":"smallest","sample_mib":16}`. Each nonempty group exposes `layout`. Automatic proposals are `auto-fields` and potentially `auto-lag`. All planning trials use the same sampled bytes. Extension grouping and layout inference can be used independently.

To author alternatives, first inspect `aca_analyze` with `by_extension=true`. Keep that grouping when sending the [candidate map](../examples/fields.json) to `aca_plan`. The author can choose a different field width, prediction, reference, record lag or block prefix. See `aca://guide/rules` for the encoding contract. The server only accepts bounded operations. Calls that request a sample each have their own limit.

## Compare JSON, SQLite and mixed binaries

Check `aca_status.infer_structures` and `native_columns`. A single `aca_plan` request can compare multiple structural candidates using the same data.

```json
{"sources":["copies"],"sample_mib":16,"by_extension":true,"infer_structures":true,"deep":true,"goal":"smallest"}
```

For authoring, use the aggregate `structure` entry per group in `aca_analyze`. Review the [grammar](../.agents/skills/aca/references/rules.md) and [example map](../examples/structures.json). Submit only groups that exist. `structure_blocks` counts selected ACA4 blocks by effective transform. A uniform region program may encode using ACA2 operations and contribute to `program_blocks` only. The archive is self-contained after packing.

## Compare cross-file reuse

Check `aca_status.cross_file`. To evaluate the selected rule again with sharing enabled, pass the following to `aca_plan`. The second trial uses the same in-memory sample. `aca_benchmark` also accepts `cross_file` and tests sharing for its balanced choice.

```json
{"sources":["copies"],"sample_mib":16,"by_extension":true,"infer_structures":true,"cross_file":true,"goal":"smallest"}
```

The ordinary trials remain under `groups[group].trials`. The extra trial in `groups[group].cross_file` includes pair counts, payload savings and round-trip status. Plans preserve the flag for `aca_pack`. For every group containing data, the packer first uses exact block references where possible. Otherwise, the sharing pass can choose an independent earlier file as the prefix source. The selection depends on which files have been sampled and their order. No original file data or key names are returned in the trial.

`cross_trials` counts tested blocks with a candidate parent. `cross_blocks` counts wins, including `cross_xor` aligned deltas on the pack report and `cross_structures` structure body references. `cross_streams` counts explicitly omitted streams and `cross_stream_bytes` their uncompressed length. `cross_saved_bytes` compares winning payload sizes with the original per-block candidates. `cross_groups` gives those byte savings by group after packing. Use two actual archives for a whole-file comparison. `aca_restore` and `aca_verify` require no extra options for ACA5.

## Long-range planning and restoration

Inspect `aca_status.long_range`, `long_group_bytes`, `single_decode_solid` and the optional `native_pages` capability. On `aca_benchmark` or `aca_plan`, `long_range=true` enables solid mode and selects ACA7. The encoder orders files by structural similarity and can search up to 128 MiB per group. Use a small stable copy with enough RAM for the codec workspaces. A short trial cannot capture the full match distance.

```json
{"sources":["copies"],"sample_mib":16,"by_extension":true,"infer_structures":true,"long_range":true,"goal":"smallest"}
```

A restore on 0.11 reports `shared_output` when one output handle serves multiple batches and `publish_retries` for transient Windows rename retries. An ordinary ACA6 through ACA9 restore reports `decoded_groups` equal to `solid_groups` and `decoded_bytes` equal to the pack report's `unique_bytes`. By default ACA verifies every group for a selection as well. It stages the chosen bytes under the destination parent and renames the tree only after the group digests, stream checksum and output count pass.

## Pool related files with ACA6

Check `aca_status.solid`. `native_cdc` reports acceleration for finding content boundaries. Use `aca_plan` with the following arguments to sample once and compare candidate layouts within a group.

```json
{"sources":["copies"],"sample_mib":16,"by_extension":true,"infer_structures":true,"solid":true,"deep":true,"goal":"smallest"}
```

Each group's `solid` trial reports sample deduplication and the estimated payload including group and extent records. The estimate excludes path pages. The trial uses a single simulated directory per group. Actual cluster boundaries depend on order, file paths, input coverage and duplicates. `cdc=false` tests a whole-block-only control. `deep=false` uses Zstd 19 and raw storage in the solid engine. `deep=true` adds LZMA2. Both `aca_benchmark` and `aca_plan` accept these switches. `aca_pack` takes the retained plan ID. When both cross-file and solid modes are requested, ACA5 is measured separately and the writer uses ACA6 or ACA7 according to the long-range flag.

The pack report includes `solid_methods`, `solid_groups`, `unique_bytes`, `exact_shared_bytes`, `chunk_shared_bytes`, `chunk_references` and `extents`. Original bytes equal unique plus whole-block and partial reference bytes. This identity describes input coverage. Compare actual archive lengths to quantify compressed savings.

## Troubleshooting

- If the client cannot import ACA, install the wheel or local package with its MCP extra in the interpreter named in the generated config.
- If tools are missing, inspect the live tool list and confirm that the client reloaded its configuration. Installing the skill alone does not register the server.
- For long directory scans request background mode. For a metadata traversal restriction, send a separate prepared sample folder.
- A stale inventory requires a fresh plan against the same offline snapshot. A rejected goal requires reviewing the measured trade-off. Never relax a user constraint silently.

## Automatic selection

Inspect `aca_status.auto`, `native_frame_decode`, `native_regions` and `native_lanes`. Call `aca_benchmark` or `aca_plan` with `{"sources":["."],"auto":true,"by_extension":true,"evolve":3,"goal":"balanced","sample_mib":3}`. Inspect `routes` and each group's `route_trial`. Timings can change the route across machines. Use the same saved plan for comparisons when appropriate. The result of `aca_pack` adds actual counts in `chosen_codecs`. Rule feedback is still optional.

### Repeated member reads

Check `aca_status.member_receipts`. If the user wants to validate the entire backup, keep the normal full check. To read the same trusted backup repeatedly, retain `member_receipt` from the completed, successful `aca_verify` result separately. Supply it as `receipt` together with `member` on `aca_restore`. Only solid archives support this option. The result has `verification_scope="member"`, `selected_verified=true`, `archive_verified=false` and `verified=false`. Report the limited scope and the counts in `decoded_groups` and `skipped_groups`. The reader cannot diagnose damage to skipped data. See [receipt handling](RECEIPTS.md).

For `aca_verify` and `aca_restore`, pass `decoder` as `auto`, `stream` or `native`. Inspect `decoder_counts`. A missing extended module is an error for forced native mode. The automatic path works with the standard Python installation. Continue to respect the selected-byte quota.

## Measured feedback

Use `aca_plan` or `aca_benchmark` with `{"sources":["."],"by_extension":true,"sample_mib":3,"evolve":3,"shared_dict":true}`. The planner can search without an external model. The search runs up to six generations, eight distinct layouts per generation and family. A family override takes precedence. It scores reversible tile payloads at Zstd level 6 and checks the leading rule on a disjoint sample. Packing compares the accepted candidate with plain compression. Training a shared dictionary and measuring its net gain require the complete pack, so sample estimates exclude them.

To request client-generated candidates, enable `--allow-sampling` on `aca connect` or `aca mcp` and set `agent_feedback=true` on a foreground call with `evolve` enabled. This opt-in is independent of `--allow-write`. The client must implement sampling. Each request contains the family, lag hints, observed candidate labels, generation, baseline cost and previous leader with trial costs. The host can route these to a model provider. No literal source values, file names or external credentials are required. ACA sends at most six sampling requests per operation across families. Each allows 45 seconds. Increase the client timeout when using several rounds.

Return a plain JSON array of zero to four checked rules, up to 8 KiB. An empty array continues local search. Unsupported clients, denied requests and malformed responses fail the explicit operation. No host is contacted during packing, verification or restore. For clients without sampling, pass candidates through `rules` and use `groups[family].evolution` to inform the next call.

`group_mib` accepts 8, 16, 24, 32, 64, 80, 96 and 128. `shared_dict=true` selects ACA8 and defaults to 64. `file_frames=true` flushes at each file. `aca_verify` and `aca_restore` accept `memory_mib`, default 512. This controls estimated concurrent workspace and is independent of the server's extracted-byte quota. One group can exceed the target. Set `group_workers` to 1–8 for the solid group concurrency limit. The default is four.

## Optimized archives

Check `aca_status.optimize` and the intended reader version. AC26 requires ACA 0.30 or later. AC25 requires ACA 0.29 or later. AC24 requires ACA 0.28 or later. AC23 requires ACA 0.26 or later. AC22 requires ACA 0.25 or later. AC21 requires ACA 0.24 or later. AC20 requires ACA 0.23 or later. AC19 requires ACA 0.22 or later. AC18 requires ACA 0.21 or later. AC17 requires ACA 0.20 or later. AC16 requires ACA 0.19 or later. AC15 requires ACA 0.18 or later. AC14 requires ACA 0.17 or later. AC13 requires ACA 0.16 or later. AC12 requires ACA 0.15 or later. AC11 requires ACA 0.14 or later. `aca_plan` and `aca_benchmark` accept `optimize=true` with optional `features`, `goal` and `deep`. Use the normal input-root-relative source names. The following arguments request fast restoration and keep the server's default features for the fast profile.

```json
{"sources":["copies"],"by_extension":true,"sample_mib":3,"optimize":true,"goal":"fast"}
```

The plan reports the selected `routes`. To constrain the structural search, provide a nonempty subset of `["records", "schema", "predict", "tables", "indexes", "integers", "values", "decimals", "grids", "utf8", "units16", "surfaces", "alphabets", "edits", "precision", "deflate", "mesh", "midi", "phrases", "shifts"]`. For a 0.29 reader remove `midi`. For a 0.28 reader remove both `mesh` and `midi`. For a 0.26 or 0.27 reader include the first sixteen names and optionally `phrases`. Omit `shifts`. For a 0.25 reader include the first fifteen names and optionally `phrases`. Omit `deflate`. For a 0.24 reader include the first fourteen names and optionally `phrases`. Omit `precision`. For a 0.23 reader include the first thirteen names and optionally `phrases`. Omit `edits`. For a 0.22 reader include the first eleven names and optionally `phrases`. Omit `surfaces` and `alphabets`. For a 0.21 reader include the first ten names and optionally `phrases`. Omit `units16`. For a 0.20 reader choose the first nine explicitly. For a 0.19 reader choose the first eight explicitly. For a 0.18 reader choose the first seven explicitly. For a 0.17 reader select the first six names explicitly and set `optimize=true`. Use `features=["records","schema","predict","tables","indexes"]` with `optimize=true` for 0.16. Use `features=["records","schema","predict","tables"]` with `optimize=true` for 0.15. Set `features=["records","schema","predict"]` alongside `optimize=true` for AC11 compatibility. Choosing `tables` implies optimized planning. On regular files, a winning MIDI group sets AC26. Otherwise a winning geometry group sets AC25. Otherwise emitting `shifts_ans` sets AC24. Otherwise a route with `deflate=true` and a native DEFLATE encoder selects AC23. Otherwise a route with `precision=true` and a native numeric encoder selects AC22. Otherwise a route with `edits=true` and a native edit encoder selects AC21. Otherwise a route with `alphabets=true` or one with `surfaces=true` and a native surface encoder selects AC20. Otherwise a route with `units16=true` selects AC19. Otherwise a route with `utf8=true` or one with `phrases=true` and a native phrase encoder selects AC18. Otherwise `grids=true` selects AC17. Otherwise `decimals=true` selects AC16. Otherwise `values=true` selects AC15 for the whole archive. Otherwise a SQLite route with `integers=true` sets AC14. Without that feature, `indexes=true` sets AC13. Otherwise a table route sets AC12 and the remaining optimized plans use AC11. Numeric text and binary tile trials remain available on eligible families. `goal="smallest"` with `deep=true` extends the search. `goal="balanced"` is the default.

In a write-enabled session pass the returned `plan_id` and a fresh `archive` to `aca_pack`. The optional `pack_memory_mib` controls the estimated cost of concurrent solid groups, with a default of 2048 for AC11 through AC26 and 0 for earlier formats. Zero disables this check. At least one group runs. The estimate excludes some allocations. Inspect `peak_pending_estimate_bytes` and `max_group_concurrency`. Read `chosen_codecs`, `optimization_trials` and `predictions` after packing. Use `aca_verify` before reporting success.

From 0.26, `optimize=true` tests [compressed streams](DEFLATE.md) on binary and dense groups. Use `features=["deflate"]` for a focused test. Check `aca_status.native_deflate_encoder` for search and `native_deflate` for accelerated recovery. The `groups[group].route_trial.deflate.wrapper_hint` flag describes a sample. Check `optimization_trials.deflate` and actual `solid_methods.deflate_zstd` and `deflate_lzma2` counts. Recovery never expands an inner file.

From 0.25, `optimize=true` considers [numeric arrays](PRECISION.md) on binary and dense groups. Check `aca_status.native_precision_encoder` for packing and `native_precision` for accelerated recovery. `features=["precision"]` enables optimized planning. See `groups[group].route_trial.precision` for hints. Count `precision_zstd`, `precision_ans` and `precision_heads` in `solid_methods` to see which trials won. All three have a portable inverse.

From 0.24, `optimize=true` considers [cross-file edits](EDITS.md) for related members. Check `aca_status.native_edit_search` and `native_edits`. Selecting `features=["edits"]` also enables `predict` and optimized planning. The packer can use edit groups and Z records. Read `solid_methods.edits_group` and `predictions.edit_blocks` separately. A file boundary can close a group without removing references to earlier files. All AC21 methods have a portable reader.

From 0.23, `optimize=true` includes [fitted surfaces](SURFACES.md) and [sorted alphabets](ALPHABETS.md). Check `aca_status.native_surfaces_encoder` and `native_surfaces` for the grid path. Check `native_remap_ranks`, `native_ranked_encoder` and `native_alphabets` for ranking, optional phrase encoding and full-frame inverse support. The Python reader restores all AC20 layouts. `features=["alphabets"]` enables both `utf8` and `units16`. Include one explicitly to limit the trial to that layout. Look for `surfaces_ans`, `alphabets_zstd` or `alphabets_ans` in `solid_methods`.

From 0.22, `optimize=true` includes [ranked 16-bit data](UNITS.md). Check `aca_status.native_units16_encoder` and `native_units16` for native rank creation and complete frame decoding. The Python reader can restore AC19. Check `routes` for `units16=true` and `solid_methods` for `units16_zstd` or `units16_ans`. Ordinary frames can still win.

On 0.32, inspect `native_word_pipeline` and `native_rank_pipeline` in `aca_status`. To evaluate [two-stage text decoding](PIPELINES.md) restore the same archive first with `group_workers=1` and then with `group_workers=4`. Use `decoder="auto"`, the same `memory_mib` and separate empty output paths. Inspect `pipelined_groups` and `decoder_counts`. Both parallel group decoding and help inside one group can affect the result. A server without the extended module can still restore the same archives.

On 0.31, `aca_status.native_word_order` reports the encoder for [context-based word ordering](WORD-ORDER.md). With `optimize=true` and `goal="smallest"` or `goal="balanced"`, compare `optimization_trials.word_order` with actual archive length and extraction time. For long-range text also inspect `boundary_splits`. Keep the same `features`. The previous 0.30 decoder reads all 0.31 methods.

From 0.30, check `aca_status.native_midi_encoder` to try [MIDI columns](MIDI.md). Set `optimize=true` and use `features=["midi"]` to isolate them. For mixed collections include all desired features. Compare `optimization_trials.midi` with `solid_methods` and the actual archive length. `aca_status.native_midi` reports native decoding. Portable restoration works offline.

From 0.29, check `aca_status.native_mesh_encoder` before requesting [binary glTF](MESH.md) trials. Use `features=["mesh"]` for an isolated trial or include the other desired features for mixed assets. Check `aca_status.native_mesh` on the intended reader and compare `optimization_trials.mesh` with the final archive size. The offline Python reader also reconstructs AC25.

From 0.28, `optimize=true` with `goal="smallest"` can use [translated copies](SHIFTS.md). Check `aca_status.native_shift_encoder` and `native_shifts` separately. Try `features=["shifts"]` for a focused test. A route with `shifts=true` can defer its check to packing. Report selected `solid_methods.shifts_ans` groups, `shift_files`, the final signature and verified restore rate. Fast skips the search.

From 0.27, `aca_status.native_phrase_candidates` enables [an extra encoding path](PHRASES.md#search-changes-in-027) without changing the reader. Look at `optimization_trials.phrases.repriced_groups` and `repriced_saved_bytes` for gains within selected word groups. `screened_groups` counts exits before full ordinary search. Report archive size and verified restore speed separately. A plan can select a later signature even when it contains AC18 frames.

From 0.21, `optimize=true` includes [UTF-8 scalar coding](PHRASES.md) for eligible text. With `goal="smallest"` the default list adds `phrases`. Use `features=["utf8","phrases"]` to request only the text trials. An explicit `phrases` feature works for balanced word streams too. Fast mode skips phrase search. The phrase encoder requires `aca_status.native_phrase_encoder`. Check `native_utf8_encoder` for accelerated character ranking, `native_utf8` and `native_phrases` for full native frames and `native_phrase_tokens` for the token inverse. After packing report `solid_methods.utf8_zstd`, `utf8_ans` and `phrases_ans` where present. AC18 permits Python-only restoration.

From 0.20, `features=["grids"]` enables [row references and exact decimal scales](GRIDS.md) as well as `decimals` and `schema`. Add `values` to include field dictionaries. Inspect `aca_status.native_grids` and `native_frame_decode` for fast expansion. After `aca_pack`, check `solid_methods.grids_zstd` or `grids_lzma2`. Use `optimization_trials.grids` to distinguish `row_references` and `copied_row_bytes` from `canonical_columns` and `dyadic_columns`. Copied bytes count input coverage. To measure space saved, compare final archive sizes. The decoder uses the stored model and has no external AI dependency.

From 0.19, `features=["decimals"]` enables optimized JSON schemas with [exact decimal fields](DECIMALS.md). Use `features=["values","decimals"]` to include token dictionaries. Inspect `aca_status.native_decimals` and `native_frame_decode`. An eligible route has `decimals=true`. After packing, check `solid_methods.decimals_zstd`, `solid_methods.decimals_lzma2` and the `decimal_tokens` count under `optimization_trials.decimals`. Any `screened_groups` count measures actual early selections. The `values` flag can also allow dictionaries within an exact decimal group.

From 0.18, `features=["values"]` requests optimized JSON schema search with reversible token dictionaries. Check `aca_status.native_values` and `aca_status.native_frame_decode` for the accelerated reader. Check `routes[family].values` for sample eligibility and `solid_methods` for `values_zstd` or `values_lzma2` after packing. The counts under `optimization_trials.values` describe selected dictionaries. No dictionary contents are required in the request. See [JSON values](VALUES.md).

From 0.17, `features=["integers"]` enables optimized SQLite records and signed columns. Combine it with `indexes` to search both. Check `aca_status.native_integers` and `aca_status.native_frame_decode` for acceleration. The plan lists `routes[family].integers`. After packing, look for `integers_zstd` or `integers_lzma2` in `solid_methods`. See [integer fields](INTEGERS.md).

In 0.16, `features=["indexes"]` also enables records and optimized planning. Check `aca_status.native_indexes`, `aca_status.native_frame_decode` and `routes[family].indexes`. The returned `optimization_trials.indexes` counts actual row links, inferred field mappings and context repeats. `cost_trials` reports serial rechecks and any group combinations that changed the result. The reader requires neither SQL access nor an agent. See [SQLite selection](INDEXES.md).

For ACA 0.15 and later look for `tables` in `aca_status.structure_features`. The optional `groups[family].route_trial.table` records both probe sizes and `selected`. Inspect `routes[family].kind` and `optimization_trials.table` after packing. An 8 MiB table group may still use a conventional codec. `native_tables` reports whether the bounded C inverse is installed. `native_frame_decode` is also required for the direct frame path. See [table selection and limits](TABLES.md) and [public controls](PUBLIC-0.15.md).

Check `native_rows`, `native_keys`, `native_landmarks`, `native_signal`, `native_tagged` and `native_notation` for installed C functions. `native_landmarks` accelerates candidate search during encoding. Use `decoder_counts` on verify or restore to see the actual inverse paths. See [AC11 selection](OPTIMIZE.md) and [measurements](PUBLIC-0.14.md).

## Compact and fit

With `aca_status.restore_cost_model`, a balanced compact plan estimates candidate payload bytes and inverse work. Check `groups[family].route_trial.trials` and `routes[family].setup_ns_mib`. The timing proxy is based on measured reads. `aca_pack` reports `cost_trials` for complete group comparisons. If `aca_status.parallel_setup` is supported, the restore result reports whether it scheduled staging alongside decoding. See the [0.12 policy](COMPACT.md#cost-model-in-012).

For AC10, check `aca_status.structural` and `native_templates`. On `aca_plan` or `aca_benchmark` set `structural=true` to enable records, schema and predict. To limit the search, set `features=["records","schema"]` or another nonempty subset. Inspect `routes` and `features` in the plan. The prediction index is built from complete independent blocks at pack time. The pack response includes `template_trials` and `predictions`. Verify the archive and inspect `predicted_blocks`, `predicted_bytes` and `decoder_counts`. A partial restore still checks every prediction. AC10 needs a 0.13 reader. See the [structural workflow](STRUCTURAL.md).

For ACA9 use `compact=true` in `aca_plan` or `aca_benchmark`. This implies automatic routing. `aca_status.native_words` indicates fused native frame and word decoding. `native_word_encoder` reports optional C vocabulary encoding. The `word_shortcuts` pack statistic counts strong plain-text trials skipped after both controls. A host can pack two encodings of the same frozen input and call `aca_fit` in write mode with `first`, `second`, a new `archive` name and the maximum archive size in bytes. All names refer to the output root. The result is verified and can be restored independently. The CLI also permits several pairs under a combined cap. See [requirements](COMPACT.md).

### Parallel fit

When `aca_status.parallel_fit` is true, `aca_fit` additionally accepts `group_workers` (1–8, default 1) and `memory_mib` (0–65536, default 512). Set the worker count to 2 or more to compare expected parallel completion times under the chosen restore workspace target. The output is verified before publication. Inspect `changed_groups`, `serial_choice_estimate_ns`, `scheduled_estimate_ns` and `schedule_thinned`. These are selection statistics. Measure actual extraction time separately. The required `max_bytes` is a hard cap on the output file, independent of the soft workspace target. See [selection details](OPTIMIZE.md#combine-encodings-for-a-parallel-restore).
