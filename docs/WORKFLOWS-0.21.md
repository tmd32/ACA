# Workflows for ACA 0.21 and earlier

These archived examples describe the 0.21 release and earlier commands. Run the examples from the repository root. For current defaults see [the quick start](../README.md) and [compatibility options](TABLES.md#try-a-stable-snapshot).

**Let an agent write lossless compression rules. Restore the archive offline with Python.**

[한국어](WORKFLOWS-0.21.ko.md) · [MCP setup](MCP.md) · [Format](FORMAT.md) · [0.21 results](PUBLIC-0.21.md) · [Offline charts](PUBLIC-0.21.html) · [Benchmarks](BENCHMARKS.md) · [MIT](../LICENSE)

ACA is an experimental local archiver for related snapshots and structured byte streams. The agent in your MCP client can inspect aggregate sample statistics, write a byte predictor, rearrange record fields or specify how to align snapshots. ACA tests these rules against seven built-in recipes. It stores the information needed to undo each winning transform inside the archive. No model, training run, cloud service or API key is required by the decoder.

```text
Agent + SKILL.md ── stdio MCP ──┐
                               ├── sample → compare → plan → pack → verify
Local CLI ─────────────────────┘                       │
                                                   .aca file → standalone restore
```

## Try it in 30 seconds

Use CPython 3.14+ with [compression.zstd](https://docs.python.org/3/library/compression.zstd.html). From the repository root, run the following with no third-party packages.

```sh
python -m aca demo
```

The demo generates three synthetic snapshots, packs them, verifies the stream and compares every restored file with the generated original in a temporary directory. Look for `"verified": true` and `"original_bytes_equal": true`.

## Optimized archives in 0.21.0

In the [0.21 comparison](PUBLIC-0.21.md), Deep stored nine held-out texts in **2,773,646 bytes**, 10.94% below TAR + XZ 9e. On the separate five-corpus study it stored 241,998,207 bytes, 10.34% below XZ 9e. File extraction on those five inputs reached 474.67 MiB/s with Deep, 801.72 with Fast and 129.84 with XZ 9e. ACA used four group workers for file extraction. The [single-worker memory test](PUBLIC-0.21.html) reached 644.41 MiB/s for Zstd 22, 209.03 for Deep and 144.79 for XZ 9e.

For multilingual text, `--optimize` can assign shorter codes to frequent UTF-8 characters. Add `--goal smallest --deep` and the 0.21 native extension to search for repeated phrases and store the probability tables needed to reverse them. The reader uses the archive alone. Inspect `solid_methods` for `utf8_zstd`, `utf8_ans` and `phrases_ans`. See [how the encoder chooses](PHRASES.md) and [how to limit the feature set for earlier readers](TABLES.md#try-a-stable-snapshot).

On [seven held-out JSON documents](PUBLIC-0.20.md), 0.20 Balanced produced **873,257 bytes at 217.82 MiB/s** for file restoration. The archives were 20.95% smaller than 0.19 Balanced (220.28 MiB/s) and 29.71% smaller than TAR + XZ 9e (81.47 MiB/s). Six shrank and Budget was unchanged. US county borders accounted for 76.1% of the bytes saved. The other six still shrank by 9.82% combined. The [dashboard](PUBLIC-0.20.html) also compares the two readers on identical archives and lists row references and numeric columns by input.

On [five public inputs acquired after freezing the 0.19 encoder](PUBLIC-0.19.md), Balanced used **792,573 bytes at 190.68 MiB/s** for file restoration. ACA 0.18 used 913,019 bytes at 202.10 MiB/s and TAR + XZ 9e used 984,564 bytes at 77.07 MiB/s. Country borders accounted for 82.7% of the 120,446 bytes saved. The other gains came from stock prices and wind vectors. Earthquakes and Football kept their original sizes. Across all nine inputs, including four development cases, 0.19 Balanced used 2,206,406 bytes at 361.17 MiB/s. The [interactive comparison](PUBLIC-0.19.html) shows which settings meet a chosen throughput target.

On [four JSON inputs acquired after the 0.18 implementation was frozen](PUBLIC-0.18.md), Balanced used **1,172,429 bytes at 232.09 MiB/s** for file restoration. ACA 0.17 used 1,187,655 bytes at 239.97 MiB/s and TAR + XZ 9e used 1,358,764 bytes at 155.00 MiB/s. Movies accounted for all 15,226 bytes saved over 0.17. Disabling just the new dictionaries on 0.18 cost 7,134 bytes. Adding the two development cases brings the total to 1,978,271 bytes at 146.23 MiB/s. See the [case breakdown and memory tests](PUBLIC-0.18.html).

On [seven public SQLite databases](PUBLIC-0.17.md) totaling 181,481,472 bytes, 0.17 balanced used **17,078,075 bytes at 702.48 MiB/s** for file restores. That is 11.04% smaller and 11.94% faster than 0.16 balanced in the same run. Fast used 18,314,397 bytes at 1,093.92 MiB/s. TAR + XZ 9e used 28,275,880 bytes at 139.60 MiB/s. F1DB supplied over 99% of the savings on three new databases. XZ 9e compressed the other two more tightly than balanced. File tests include writes and up to four ACA workers. See [individual cases and serial memory results](PUBLIC-0.17.html).

On [four public SQLite files](PUBLIC-0.16.md) totaling 100,802,560 bytes, the 0.16 default produced 11,162,170 bytes and restored at 547.17 MiB/s. Fast produced 12,422,916 bytes at 841.49 MiB/s. TAR + XZ 9e produced 19,556,424 bytes at 115.31 MiB/s. Most of the improvement over 0.15 came from the development pair. On the two new inputs, the default saved 0.05% and lost 2.71% in file throughput. Zstd 6 led the single-thread memory comparison. See the [index guide](INDEXES.md) and [interactive comparison](PUBLIC-0.16.html).

Use `--optimize` with ACA 0.21 or later at both ends. A UTF-8 route or a phrase route with a native encoder selects AC18. Otherwise a [grid or row reference route](GRIDS.md) selects AC17. Otherwise an [exact decimal route](DECIMALS.md) selects AC16. Otherwise a [JSON dictionary route](VALUES.md) selects AC15. Otherwise an eligible [SQLite integer route](INTEGERS.md) selects AC14. An index route without the integer feature selects AC13. Otherwise a selected column route uses AC12 and other optimized plans use AC11. Keep the source stable while planning and packing. Use a consistent snapshot of any live database. Output paths must be new and outside `copies`.

```sh
python -m aca plan copies --optimize --by-extension --sample-mib 3 --save plan21.json
python -m aca pack project.aca copies --plan plan21.json -j 4 --pack-memory-mib 2048
python -m aca verify project.aca
python -m aca restore project.aca recovered --memory-mib 512 --group-workers 4
```

- SQLite groups can infer the field order in a secondary index, replace consecutive references with an interval and reuse values keyed by small integers. The encoder also compares combinations of frames to limit the time spent waiting on a slower group. See [SQLite selection and reader versions](INDEXES.md).
- For exact row matches or columns with a shared precision, `--structure-feature grids` can store backward row references and predict fractional digits. Check `solid_methods.grids_zstd` or `grids_lzma2`. A `grids=true` route needs the AC17 reader. [See examples and limits](GRIDS.md) or [use an earlier reader](TABLES.md).
- For decimal measurements and mixed arrays, `--structure-feature decimals` tries reversible integer predictions. It preserves signs, trailing zeros, quoted numbers and exponent spelling. Compare `decimals_zstd` and `decimals_lzma2` counts in the packing result. [See the guide](DECIMALS.md).
- For a 0.18 reader add `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers --structure-feature values` to `--optimize`.
- For recurring JSON values, `--structure-feature values` enables exact token dictionaries and optimized schema search. It can follow each field across nested objects or learn short numeric arrays. Text escapes, whitespace and number spelling survive the round trip.
- For a 0.17 reader add `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes --structure-feature integers` to `--optimize`.
- For a 0.16 reader add `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes` to `--optimize`. For only the two SQLite features, use `--structure-feature indexes --structure-feature integers` with a 0.17 reader.
- For a 0.15 reader add `--structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables` to `--optimize`. To enable just the 0.16 SQLite record and index search, use `--structure-feature indexes`.
- Balanced can separate CSV, TSV and JSON records into columns. It learns relationships between numeric fields, predicts repeated readings by key and stores exact residuals. The reader uses bounded integer operations. Unmatched pieces remain literal.
- Other candidates include SQLite record and index reuse, related JSON keys, Unicode pages, shifted file matches, numeric text and binary predictors. Mixed groups can recover text transforms inside a binary family.
- For a 0.14 reader, add `--structure-feature records --structure-feature schema --structure-feature predict` to `--optimize`. To try only column transforms among structural features, request `--structure-feature tables`. See [table detection, limits and compatibility](TABLES.md).
- For faster restores, add `--goal fast` to the plan. To spend more encoding time on size, use `--goal smallest --deep`. The encoder tries candidates on real input. Earlier choices and group boundaries can affect the outcome.
- Install the matching extended C module for the measured speeds. Python alone can restore these files, including all prediction records. The memory options are scheduling targets. They do not cap process memory.
- Inspect `chosen_codecs`, `optimization_trials`, `predictions` and `decoder_counts`. Full input reads occur during packing. Keep earlier format options for recipients with older readers.

On [four public table and JSON files](PUBLIC-0.15.md), ACA 0.15 Balanced reduced 189.31 MB to **6.95 MB** and restored at **714.9 MiB/s**. TAR + XZ 9e produced 15.49 MB and restored at 171.1 MiB/s. On the two held-out files ACA 0.15 used 12.5% fewer bytes than 0.14 with 2.9% lower file throughput. A serial in-memory control on all four measured 412.2 MiB/s for 0.15 and 564.0 for Zstd 6. The report also covers the five previous workloads and the cost of encoding.

On the [five public inputs in 0.14](PUBLIC-0.14.md), Balanced reduced 1,297.26 MB to **257.90 MB** and restored at **493.3 MiB/s**. TAR + XZ 9e produced 269.91 MB and restored at 88.7 MiB/s. The comparison used four ACA group workers and the Windows system TAR reader. Most bytes came from enwik9. Excluding it, Balanced restored at 257.7 MiB/s versus 287.1 for ACA 0.13 and 294.8 for 0.14 Fast. Check the tradeoff on representative data.

Under a hard output cap, `aca fit --group-workers 4 --memory-mib 512` can compare estimated parallel completion times for compatible encodings. Its default selection uses one worker. See [selection and limits](OPTIMIZE.md), [measurements and controls](PUBLIC-0.14.md) and [MCP settings](MCP.md#optimized-archives).

## Structural archives in 0.13.0

Use `--structural` for AC10 on a stable copy. It enables the compact planner, splits local SQLite leaf records into columns, shares repeated JSON object shapes and tests changes against matching blocks from earlier files. Full groups retain the regular encoding if the template fails to save space. Cross-file predictions have their own local size check. Keep independent originals.

```sh
python -m aca plan copies --structural --by-extension --sample-mib 3 --save structural.json
python -m aca pack structured.aca copies --plan structural.json
python -m aca verify structured.aca
python -m aca restore structured.aca recovered
```

Use ACA 0.13 or newer for AC10. The 0.13 C module is recommended for record reconstruction. For recipients using ACA 0.10–0.12 choose `--compact` alone. To isolate a feature repeat `--structure-feature` with `records`, `schema` or `predict`. See [algorithm and limits](STRUCTURAL.md), [measurements](PUBLIC-0.13.md) and [MCP setup](MCP.md).

## Compact archives in 0.12.0

Version 0.12 estimates size and restore cost per family in a balanced compact plan. During packing it times competing inverses on complete groups. SQLite inputs can be divided more evenly among four workers. During restore the reader can prepare a large directory tree while decompressing verified groups. The archive format remains ACA9. Create and execute new plans with 0.12. See the [0.11 comparison](PUBLIC-0.12.md), [earlier measurements](PUBLIC-0.11.md) and [algorithm details](COMPACT.md).

Use `--compact` to enable automatic routing and an embedded word table for suitable text. It writes ACA9, which needs an ACA 0.10 reader. For compatibility with 0.9 use `--auto` without `--compact`. No model, lookup file or network connection is needed during restore.

```sh
python -m aca plan copies --compact --by-extension --evolve 3 --sample-mib 3 --save compact.json
python -m aca pack compact.aca copies --plan compact.json
python -m aca verify compact.aca
python -m aca restore compact.aca recovered
```

On a machine with available RAM and cores, try `python -m aca restore compact.aca recovered8 --group-workers 8 --memory-mib 1280`. The default is four groups with a 512 MiB soft workspace target. Actual memory can be higher. Check `max_in_flight` to see how many groups were queued.

For Deep, add `--deep --goal smallest` when planning. Save the second plan and archive under new names. To combine two matching encodings under an explicit cap, see [the fit workflow](COMPACT.md) and the [public comparison](PUBLIC-0.10.md).

## Automatic selection and direct frame decoding in 0.9.0

```sh
python -m aca plan copies --auto --by-extension --evolve 3 --goal balanced --sample-mib 3 --save adaptive09.json
python -m aca pack adaptive09.aca copies --plan adaptive09.json
python -m aca verify adaptive09.aca --decoder auto
python -m aca restore adaptive09.aca recovered09 --decoder auto --memory-mib 512
```

`--auto` enables ACA8 and measures candidate codecs per family. It considers the data shape, verifies reversible transforms, and times their inverses. `balanced` weighs bytes and decode time. `fast` gives extra preference to the fastest near-size candidates. `smallest` includes LZMA2 and favors the fewest stored bytes. Check `routes`, `chosen_codecs` and `decoder_counts` for the actual plan and result. Compression can be expensive. Only `plan` and `benchmark` limit input sampling.

For the Deep configuration in the benchmark, replace `--goal balanced` with `--deep --goal smallest` on the plan command. Multiple full-group candidates can increase encoding time and memory use. The restore command stays the same.

The extended C wheel can decode complete ACA7/8 Zstd and LZMA2 frames, byte lanes and binary regions. `auto` on restore uses the stored frame tag and workspace estimate. `stream` forces the streaming frame implementation and retains available inverse kernels. `native` requires the extended frame decoders. All paths verify group and stream checksums. Archives remain readable by ACA 0.8 and the Python fallback without a model, sidecar or extension.

See [decoder build instructions and selection rules](AUTO.md) and the [0.9 public comparison](PUBLIC-0.9.md).

## Measured search and shared dictionaries in 0.8.0

Start with a stable copy. Only the first command limits the content sample. Packing reads the complete input tree.

```sh
python -m aca plan copies --by-extension --evolve 3 --shared-dict --goal smallest --sample-mib 3 --save adaptive.json
python -m aca pack adaptive.aca copies --plan adaptive.json
python -m aca verify adaptive.aca --memory-mib 512
python -m aca restore adaptive.aca recovered --memory-mib 512
```

- `--evolve 1..6` tries up to eight new layouts per generation and family. Search uses disjoint training and validation data. Every winner still competes with plain compression on real groups. This works locally. An optional [MCP feedback loop](MCP.md#measured-feedback) lets a host model suggest layouts between generations.
- `--shared-dict` writes ACA8. It trains small Zstd dictionaries on aligned samples across files and embeds one only after measured savings cover its record. Its default group limit is 64 MiB. `--group-mib` accepts 8, 16, 32, 64, 96 and 128. `--file-frames` ends a group at file boundaries while retaining shared references. It often costs space. Hold this setting constant when measuring dictionary gains.
- `--memory-mib` schedules concurrent solid decodes against an estimated workspace target. The default is 512 MiB. One group can exceed it and process memory includes other allocations. Use 0 to disable the workspace budget and retain the group limit. See the [format](FORMAT.md) and [public comparison](PUBLIC-0.8.md).

## Long-range matching in 0.7.0

Use `--long-range` to write ACA7. The encoder compares file structure within each family, visits related files together across folders, then pools up to 128 MiB of new bytes per group. Long-distance Zstd matches span file boundaries. Add `--infer-structures` for reversible layouts such as JSON value columns and SQLite page classes. Add `--deep` to try LZMA2 with a dictionary up to 64 MiB. The reader needs only the archive and a compatible decoder.

The 0.7 reader expands each ACA6 or ACA7 group once per restore. It checks names, extents and the output limit, writes verified ranges into a temporary sibling tree, then publishes the tree after the entire archive verifies. Check `decoded_groups` and `decoded_bytes` in the restore report. A separate verify command is another full check. Large groups can use several GiB of memory across workers. Limit packing with `-j 1` or use smaller groups if needed.

## Compact groups

For related files, try `--solid`. ACA6 pools up to 8 MiB of new bytes in each independent group. It finds repeated slices even after insertions. It compares the original order with a layout that places similar tiles together and can apply reversible structure programs. Each group keeps the smallest candidate. The reader verifies and decodes independent groups on up to four threads by default. No extra decoder dependency is required.

```sh
python -m aca plan copies --by-extension --infer-structures --long-range --goal smallest --sample-mib 16 --save grouped.json
python -m aca pack grouped.aca copies --plan grouped.json
python -m aca verify grouped.aca
python -m aca restore grouped.aca recovered
```

Stop at `plan` for a bounded sample. Packing reads every file under the selected roots. `--solid` compares raw storage with Zstd 19. Add `--deep` to compete with LZMA2 on both layouts, at higher CPU and memory cost. `--no-cdc` disables content-defined slices while retaining whole-block deduplication. `--solid` supersedes ACA5 prefix sharing at pack time. Recipe labels in a solid plan identify layout candidates. Explicit `store` overrides disable group compression for new bytes in the group. See the [format and memory limits](FORMAT.md).

The fastest choice depends on the workload. Run `python examples/compare_reuse.py evaluation --design design --long-range --deep` on small stable copies for a local comparison. The [harness](../examples/compare_reuse.py) reads all evaluation files and holds TAR in memory.

## Cross-file reuse in 0.5.0

For related snapshots, enable `--cross-file` on a plan. The encoder searches earlier files in the same group for a similar independent block. It can borrow the original bytes, XOR aligned bytes or reuse a decoded structure stream. JSON and SQLite property streams that match exactly can be omitted even if their column order changes. The archive carries all references. The reader needs no model, external dictionary or previous version of the source folder.

```sh
python -m aca plan copies --by-extension --infer-structures --cross-file --goal smallest --sample-mib 16 --save reuse.json
python -m aca pack reuse.aca copies --plan reuse.json
python -m aca verify reuse.aca
python -m aca restore reuse.aca restored
```

For a sample only, stop after `plan`. The plan replays the selected recipe with cross-file matching on the same bytes and reports results in each group's `cross_file` field. Packing reads all of `copies`. Compare `cross_saved_bytes` with final archive sizes. `exact_shared_bytes` counts original bytes of identical blocks handled by earlier versions too. `cross_stream_bytes` counts uncompressed structure bytes omitted, so adding these counters would overstate the savings. Use `--deep` to try level 19 when time allows. Results depend on file order, similarity and coverage of the sample.

To compare two frozen ACA plans and ZIP, TAR Zstd and TAR XZ on **prepared small copies**, install the package and run `python examples/compare_reuse.py evaluation --design design --deep`. The [sample harness](../examples/compare_reuse.py) reads the entire evaluation folder, buffers TAR in RAM, repeats each method three times and checks relative file paths and SHA-256 after extraction. Use stable sample folders with the same types. Remove `--design design` for an in-sample comparison.

## Structural transforms in 0.4.0

Use `--infer-structures` to test JSON property columns, SQLite page separation with optional JSON processing, and adaptive byte transforms in 16–256 KiB regions. The planner can combine these trials with `--infer-fields` for fixed records. Add `--deep` to include plain Zstd 19 and run automatically proposed structural transforms at level 19. Explicit rules keep their chosen level.

```sh
python -m aca plan copies --by-extension --infer-structures --deep --goal smallest --sample-mib 16 --save plan.json
python -m aca pack copies.aca copies --plan plan.json
python -m aca restore copies.aca recovered
```

Use stable copies. Planning samples a bounded amount of content. Packing reads the entire specified folder. A [custom structure map](../examples/structures.json) can be supplied with `--rules` after removing absent groups. The [rule reference](../.agents/skills/aca/references/rules.md) explains all parameters. Every structure block also competes with ordinary Zstd at its chosen level and raw storage. JSON is preserved byte for byte, including whitespace, duplicate keys and numeric spelling. SQLite page detection on fragments is heuristic and cannot guarantee a consistent snapshot of a database in use.

## Record inference in 0.3.0

Start from a stable sample folder. Use `--by-extension` to give recognized file types separate plans within one archive. Use `--infer-fields` to benchmark automatically generated column transforms. Both switches are optional.

```sh
python -m aca analyze samples --by-extension --sample-mib 4
python -m aca plan samples --by-extension --infer-fields --sample-mib 12 --goal smallest --save layout.json
python -m aca pack sample.aca samples --plan layout.json
python -m aca restore sample.aca restored
```

The analyzer ranks repeating record widths, estimates field boundaries and reports aggregate evidence to the MCP client. The client can submit custom [field rules](../examples/fields.json) or try automatic candidates in a single `aca_plan` call. Each program is tested for exact reversibility. The winning layout travels with each applicable block. Restoring needs no sampling, JSON, SDK or AI.

Each field can use byte planes, bytewise differences, XOR, second differences, little-endian word differences, or raw gathering. It can also use a previous field in the same row or a value several rows back. Supported rows have 1–16 fields of 1–8 bytes. Inference describes byte patterns and cannot determine semantic types. It can abstain on text, noise and inconsistent records. Use the 0.3.0 native extension for fast column decoding.

## Writing byte predictors

The [rule language](../.agents/skills/aca/references/rules.md) accepts up to four operations. For example, after observing strong correlations 12 and 24 bytes apart, the agent can propose the following [rule](../examples/predictor.json).

```json
{"numeric":[{"level":12,"ops":[
  {"op":"predict","taps":[[12,2],[24,-1]]},
  {"op":"lanes","width":12}
]}]}
```

This subtracts twice the previous record's byte minus its predecessor, modulo 256. It then groups equal byte positions across records and applies Zstd. The decoder adds the predictions back using already recovered bytes. The program takes 11 bytes per coded block, including the length byte. No rule can import libraries, run a command or request a model.

Run `python -m examples.rulebench --cases motion --repeats 1` to replay this experiment without an agent. A 6 MiB synthetic trace took 3.682 MiB with the built-ins and 1.169 MiB with the rule. Independent noise still grew slightly. See [measurements and limitations](BENCHMARKS.md).

**For fast prediction, install the optional extension** with `python -m pip install ./native` using a compatible C compiler and Python headers. Both backends read exactly the same archives. Pure Python prediction can be much slower. Files larger than 32 MiB can decode independent blocks on up to four workers.

## Give an agent access

In an activated virtual environment, install the local package with the MCP extra. The included example starts an isolated **real stdio client and server** with temporary files and exercises the full workflow.

```sh
python -m pip install ".[mcp]"
python examples/mcp_roundtrip.py
```

For your agent, prepare two disjoint directories and print a read-only server configuration. Replace the examples with directories you intend to share. Keep the output folder separate from the inputs.

```sh
mkdir input
mkdir output
aca connect --input-root input --output-root output --client codex
```

Register the printed configuration in your client. Use `--client json` for the `mcpServers` form. The [agent skill](../.agents/skills/aca/SKILL.md) is bundled in the repository and served as `aca://guide/skill`. To copy it into another project's new skill directory, run `aca skill .agents/skills/aca` from that project. Skill discovery and MCP registration are separate. See [client setup, limits and tool schemas](MCP.md).

> Use $aca to compare v1 and v2. Analyze up to 4 MiB for record widths and shifts. Propose and test new reversible rules against the built-ins on up to 12 more MiB. Favor small size and report measured decoding speed. Stop after the plan.

The agent can inspect trial results and request a new plan with explicit recipe choices. Include `--allow-write` in the server configuration only when creating archives or restoring files under the output root is intended. The server never needs write access to input folders.

## Standalone workflow

From the checkout, substitute two local directories for `v1` and `v2`. Choose distinct root names and fresh output paths. Keep the same inputs for planning and packing.

```sh
python -m aca plan v1 v2 --sample-mib 16 --goal smallest --save plan.json
python -m aca pack snapshots.aca v1 v2 --plan plan.json -j 4
python -m aca verify snapshots.aca
python -m aca list snapshots.aca --limit 20
python -m aca restore snapshots.aca recovered
python -m aca restore snapshots.aca one-file --member v2/data.bin
```

The last command assumes `v2/data.bin` exists. Use the exact forward-slash member name from `list`. Restoration preserves the archive-relative path. The decoder needs only the .aca file and this version of the Python package. Keep a copy of the reader with important archives.

| Goal | Command or option |
|---|---|
| Aggregate type mix, byte entropy and repeated sample blocks | `analyze v1 v2` |
| Time every recipe and verify sample round trips | `benchmark v1 v2` |
| Replay an agent's JSON rules for numeric inputs | `plan v1 --rules examples/predictor.json --goal smallest` |
| Favor size, encoding speed or a trade-off | `plan v1 v2 --goal smallest`, `fast` or `balanced` |
| Apply measured codec targets | `--min-decode-mib-s 400 --max-encode-seconds 3600` |
| Force a tested choice for a family | `--override database=snapshot --override packed=store` |
| Bound extracted bytes before writing | `restore snapshots.aca target --max-bytes 1073741824` |

## What happens to the data

Each file restarts at a 1 MiB boundary. ACA stores identical blocks once across the archive. A later version can encode changed blocks as a single XOR residual against an earlier independent block. An agent can add alignment to compensate for a short prefix. ACA validates the rule and records the shift found at compression time. Plain Zstd, byte shuffling and raw storage remain available. Use `--rules` for explicit proposals or `--evolve` for automatic search.

## Before using real data

- Version 0.21.0 reads ACA1 through ACA9 and AC10 through AC18. Compact plans require ACA9 support. Shared dictionary plans require a reader with ACA8 support. Other long-range plans write ACA7 and require a compatible reader. Ordinary solid plans write ACA6. Cross-file plans without solid mode write ACA5. Keep independent originals and a compatible reader. Use offline copies and compare recovered files before relying on an archive.
- Sampling traverses all in-scope metadata. The byte limit controls file content read by each analysis call. Estimates omit framing, exact shared-block savings, disk I/O, hashing and most filesystem overhead. Throughput targets are codec measurements, not deadlines.
- Files, names and empty directories are supported. ACLs, timestamps, alternate streams, sparse allocation and link identity are outside the format. Links and reparse points stop the operation unless explicitly skipped. Hard links reappear as individual files.
- Archives are unencrypted. Use trusted, stable local directories. See [security and limitations](../SECURITY.md) before enabling writes. Never publish personal archives, plans or generated client settings.

[Contribute](../CONTRIBUTING.md) · [Run the tests](../CONTRIBUTING.md#local-checks)
