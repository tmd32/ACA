# Compressing related versions

ACA 0.24 can predict one file from another when rows move, lengths change or only a few fields differ. Store a directory of **stable snapshots**. The resulting archive contains the references and corrections required for offline recovery. Later snapshots never need the original files.

## Try two layouts

Use the ACA 0.24 native extension when packing. Both the basic and extended builds include edit search. Use a separate output directory, fresh filenames and input copies that other processes will not modify.

```sh
python -m aca plan copies --optimize --sample-mib 3 --save grouped.json
python -m aca pack grouped.aca copies --plan grouped.json -j 4
python -m aca verify grouped.aca
python -m aca restore grouped.aca recovered --group-workers 4 --memory-mib 512
```

Use a second plan to measure the effect of ending groups at file boundaries. Keep the sample budget, input and worker settings fixed.

```sh
python -m aca plan copies --optimize --file-frames --sample-mib 3 --save frames.json
python -m aca pack frames.aca copies --plan frames.json -j 4
python -m aca verify frames.aca
python -m aca restore frames.aca recovered-frames --group-workers 4 --memory-mib 512
```

File boundaries limit how many members share a group. Earlier groups can still supply bytes for a later member. Extracting one file may therefore decode other data. Measure the full archive and the actual restore workload. Verify all member bytes before deciding how to store the originals.

## Which version should I use?

- `--optimize` includes `edits` on eligible groups with multiple files. To isolate the search, use `--structure-feature edits`, which enables `predict` and optimized planning. The planner's sample cap applies to planning. Packing reads the complete supplied input.
- With an eligible `edits` route and a native search kernel the writer sets the AC21 signature before choosing the winning groups. Use ACA 0.24 or later for restoration, even if edit counts turn out to be zero. The portable reader can reconstruct every AC21 method.
- For a reader on an older release, pass a nonempty [compatible list of features](TABLES.md#try-a-stable-snapshot). Older ACA archives remain readable with 0.24.
- In an MCP session, check `aca_status.native_edit_search` and `native_edits`. See [MCP configuration](MCP.md) and the [agent guidance](../.agents/skills/aca/SKILL.md).

## What the writer measures

The writer first looks for files with similar sizes and shared fragments or matching basenames. Within each batch of up to 64 files, a set of at least three related members can nominate one as a base. The encoder compares head samples of at most 128 KiB each from up to six members. It tries a Zstd prefix for shifted data and XOR for aligned data. A sample that predicts more of its peers at low total cost can move earlier in the group. This changes the physical order without changing paths.

While packing, matching landmarks identify up to two earlier bases per search path. A trial can copy an aligned prefix, adjust a displacement at exact anchors, or select fixed-width records or LF-delimited lines by row number. A correction restores every byte, including changed delimiters, inserted text, shorter records, binary fields and trailing fragments. The writer tries whole bytes, signed differences between little-endian words, sparse runs, transposed columns and dense columns with sparse exceptions.

**Within an open group**, method 41 separates independent literal bytes from their targets. A target may only refer to a completed range in the literal stream. The encoder compresses those literals again and compares the complete group, including all headers and correction bytes, with the ordinary winner. Deep keeps a smaller verified group. Balanced also tests inverse speed when the size gain is under 3%. Fast requires a timed inverse within its speed allowance.

**Across closed groups**, a Z extent competes with the older X residual and Y prefix alternatives. A Z record including its descriptor must fit within 55% of a separate Zstd 6 encoding of the block. This test estimates savings locally. Additional checksums, changed order, lost dictionary context and metadata can outweigh them in the full archive. The [binary specification](FORMAT.md#ac21-version-edits) defines the bounds and validation rules.

## Read the counters

| Field after packing | Meaning |
| --- | --- |
| `solid_methods.edits_group` | Groups that actually stored method 41 |
| `optimization_trials.edits.blocks` | Predicted blocks in winning edit groups |
| `aligned_blocks`, `shifted_blocks`, `reordered_blocks` | Breakdown of those blocks by predictor |
| `predicted_bytes` | Target bytes inside those groups |
| `saved_vs_previous_bytes` | Sum of size improvements over the ordinary winner within those groups |
| `predictions.edit_blocks` | Z records referring to an earlier group |
| `predictions.logical_bytes` | Total logical bytes from X, Y and Z combined |

A missing counter means zero. Bytes predicted within method 41 already belong to `unique_bytes`. Do not count them twice. The full accounting is `logical_bytes = unique_bytes + exact_shared_bytes + chunk_shared_bytes + predictions.logical_bytes`.

Exact copies may take the existing deduplication path. Independently compressed assets and unrelated files can offer little useful structure. The new search adds work while packing, even on some inputs where it saves nothing. See the [four-version study](PUBLIC-0.24.md) for raw results, controls and limitations.
