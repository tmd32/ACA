# SQLite archives in ACA 0.16

A [grid route](GRIDS.md) selects AC17. Otherwise an [exact decimal route](DECIMALS.md) selects AC16. Otherwise a [JSON dictionary route](VALUES.md) selects AC15. For the newer integer search see [AC14](INTEGERS.md). To keep AC13 on a newer encoder, specify an explicit feature list without `integers`, `values`, `decimals` or `grids`.

Use AC13 when a snapshot contains SQLite table and index pages and the recipient has ACA 0.16 or later. The planner and encoder operate on bytes. They never run stored SQL. An index may copy a field only from a verified table record in the same group. All metadata needed for recovery is inside the archive.

## Try it

Start with a consistent, closed copy. ACA preserves bytes, including page gaps, free space and unrecognized pages. It cannot make a transactionally consistent database from files being changed during compression. Keep an independent original and restore into a fresh directory.

```sh
python -m aca plan copies --structure-feature indexes --by-extension --sample-mib 3 --save plan16.json
python -m aca pack project.aca copies --plan plan16.json -j 4 --pack-memory-mib 2048
python -m aca verify project.aca
python -m aca restore project.aca recovered --memory-mib 512 --group-workers 4
```

The sample limit applies to planning. Packing reads the complete inputs, compares full frames and can spend substantially more CPU time than a single compressor pass. The memory settings limit concurrent work by estimate. Leave room for Python objects, catalogs and OS caches. For best performance use the matching C extension built with its optional frame codecs. The portable reader works offline and does not require an agent, the plan, the original inputs or a database engine.

| Oldest intended reader | Plan flags |
| --- | --- |
| 0.16 | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables --structure-feature indexes` |
| 0.16, only the SQLite structural search | `--structure-feature indexes` |
| 0.15 | `--optimize --structure-feature records --structure-feature schema --structure-feature predict --structure-feature tables` |
| 0.14 | `--optimize --structure-feature records --structure-feature schema --structure-feature predict` |
| 0.13 | `--structural` |

Selecting `indexes` also enables `records` and optimized routing. Without `integers`, an eligible SQLite index route sets AC13 before any individual group is compressed. Otherwise a selected column route uses AC12 and the remaining optimized plans use AC11. The archive may mix earlier and newer methods. A 0.15 reader will reject an AC13 header.

## What gets tried

- **Consecutive references.** Some index pages mirror a run of table entries in a different physical order. The encoder tests a stable integer ordering of the first two fields. The entire page must agree, down to each serial type, field byte, row ID and pointer slot. A match stores one starting rank. The decoder recreates the ordered lookup with bounded counting passes. A separate check can also predict an adjacent base.
- **Reordered columns.** For pages with many missing prefix matches, ACA probes at most twelve cells, then tries a map of up to eight selected table fields. Each actual reference is checked against the corresponding index bytes. Unmatched cells retain their own stored fields. This supports different field orders and compound indexes. Multiple tables reusing a row ID can reduce coverage because the encoder only retains the latest candidate for that ID.
- **Repeated short values.** A compact nonnegative integer in one field can predict the next field. For example, a category number may imply a unit price. The encoder can describe both a short integer and a long value with a single repeat symbol. It first checks the size of the tag stream under Zstd. A new value or missing key falls back to the normal representation. This transform can work without an index.
- **Fallback.** Only canonical, fully local cells on supported leaf pages enter these layouts. Other pages and fragments keep their bytes. The original AC11 model, other eligible transforms and conventional codecs remain competitors. Page boundaries, index layout and group size affect which entries can be shared. See the [binary layout](FORMAT.md#ac13-sqlite-indexes-and-short-fields).

## Balance space and time

Fast restricts the search to Zstd for these frames. Smallest with Deep tries LZMA2 as well and selects by size. Balanced compares verified inverses of close candidates. For eligible, independent pairs of SQLite frames it rechecks the same layout under both codecs in alternating order after collecting pending results. It keeps the lowest of the worker median and two serial times to reduce interference from concurrent compression. This is a selection heuristic. The public comparison times full extractions separately.

Up to four neighboring groups can be optimized together. For n compatible pairs ACA considers all 2ⁿ combinations. The time score puts weight (n−1)/n on the longest inverse and 1/n on their average. The usual size and time objective uses that score. A smaller choice on a short task may leave the completion time nearly unchanged. A group with a competing dictionary cannot participate. Under a tighter memory target or different pack concurrency these batches can be smaller. Independent file I/O, real scheduling and the reader's worker count will affect the outcome.

## Inspect a run

| Result | Meaning |
| --- | --- |
| `routes[family].indexes` | This family can try AC13. |
| `solid_methods` | Selected frame counts. `indexes_zstd` and `indexes_lzma2` use AC13. |
| `optimization_trials.indexes` | Includes selected groups, total links, ordered rows, mapped rows and context repeats. Ranked and mapped rows are subsets of links. |
| `cost_trials.rechecked_groups` | Number of candidate pairs timed again after collection. |
| `cost_trials.rechecked_changes` | How often rechecking changed the independent choice. |
| `cost_trials.joint_batches` and `joint_changes` | Batches evaluated and individual decisions changed by the joint comparison. |
| `decoder_counts` | Actual recovery paths. Check `native_indexes` and `native_frame_decode` in `aca_status` when native speed matters. |

Counters with zero events may be absent. The saved bytes reported by an internal trial are relative to that group's previous candidate. Compare complete archives to measure the final difference. See the [public experiment](PUBLIC-0.16.md) and [reproduction code](../examples/compare_indexes.py).
